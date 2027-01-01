#!/usr/bin/env python3
"""
Building an installed community recipe (MCP design 2.8, work package T9): `start_recipe_build`, and the optional
`lcf://packs/index` resource.

A recipe is a target template: it names a target (the build code) and the values one person tested with it, a Hugging
Face model at a commit, format, board, quantization, importance matrix, context length and optimization level. Each of
those values is a variable the caller may change (model, revision, format, board, quantization, use_imatrix,
own_dataset_path, optimization) except the context length, which the recipe tuned to the board's memory; a value left
out is the recipe's (the level: the recipe's, else the board profile's; Core/recipe_optimization.py).
`start_recipe_build` maps an installed recipe and the changes to a build request (BuildService.recipe_request) and
takes start_build's normal two-phase path: the same plan with the commit, download size, disk rule, hardware estimate,
licence, gating, mounts, target trust and image build in the question, the same disk reservation, the same standing
approval scope (grants.BUILD_RULE). A recipe pack installed under a standing approval (`installed_via: grant:<id>`) is
covered by a build standing approval only after the person confirmed one build of it (confirmed_builds). A calibration
dataset given as dataset_path is the recipe's own and must be exactly the file it pins (sha256); a file of the
caller's own is named as own_dataset_path. The question lists the changed variables, a target whose files are not the
recipe's, the optimization level and whether it is the recipe's, and the recipe's reference results, which the build
compares its result with.

Recipe values (model, target, ids) come from a community pack: the question labels them as pack text.
"""

import dataclasses
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from orchestrator.tools.output import fact
from orchestrator.tools.registry import ToolError
from orchestrator.utils.said import say

RECIPE_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"
RECIPE_TEXT = "from the recipe pack"


class RecipeBuildIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    recipe_id: str = Field(pattern=RECIPE_ID_PATTERN,
                           description="The id of an installed recipe pack, exactly as list_packs shows it "
                                       "(kind recipe, installed_only true)")
    dataset_path: Optional[str] = Field(default=None, max_length=1024,
                                        description="Only when the recipe names a calibration dataset: that file as "
                                                    "<label>:<relative path> (e.g. datasets:calib/de.txt) or its file "
                                                    "id; never a path")
    use_gpu: bool = Field(default=False, description="Use the GPU of this computer for the conversion")
    probe: Optional[str] = Field(default=None, pattern=r"^(local|[0-9a-f]{16})$",
                                 description="The board's hardware probe by its id (get_hardware_probe), as for "
                                             "start_build: the build is tuned to it (a recipe pins none). Omitted: "
                                             "the newest stored probe of a board of the recipe's SoC, if there is one")
    # The variables of the template: left out, the recipe's value (DESIGN "Community, recipes and packs")
    model: Optional[str] = Field(default=None, min_length=1, max_length=512,
                                 description="Another model instead of the recipe's: a Hugging Face repo id or a local "
                                             "model as <label>:<relative path> or its file id; never a path. Omitted: "
                                             "the recipe's model at its commit")
    revision: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{40}$",
                                    description="Commit of the model; omitted: the recipe's commit for the recipe's "
                                                "model, the default branch for another model")
    format: Optional[str] = Field(default=None, min_length=1, max_length=32,
                                  description="Another output format of the recipe's target; omitted: the recipe's")
    board: Optional[str] = Field(default=None, max_length=64,
                                 description="Another board of the recipe's target; omitted: the recipe's")
    quantization: Optional[str] = Field(default=None, max_length=32,
                                        description="Another quantization type; omitted: the recipe's (the target's "
                                                    "default when the format is changed)")
    use_imatrix: Optional[bool] = Field(default=None,
                                        description="Importance matrix yes or no; omitted: the recipe's (the "
                                                    "person's default when the format is changed)")
    own_dataset_path: Optional[str] = Field(default=None, max_length=1024,
                                            description="A calibration file of your own instead of the recipe's, as "
                                                        "<label>:<relative path> or its file id (\"\" for none); "
                                                        "never together with dataset_path")
    optimization: Optional[Literal["fast", "balanced", "size", "speed", "aggressive"]] = Field(
        default=None, description="Another optimization level; omitted: the recipe's level, else the level of the "
                                  "board's optimization profile")
    toolkit: Optional[str] = Field(default=None, pattern=r"^\d{1,3}(\.[x\d]{1,4}){0,3}$",
                                   description="Another version line of the format's toolkit, where the format offers "
                                               "more than one (e.g. 1.x for rkllm); omitted: the recipe's, or the "
                                               "newest line when the format is changed")

    def choices(self):
        """The variables this call changes (schemas.recipes.RecipeChoices)."""
        from orchestrator.schemas.recipes import RecipeChoices
        return RecipeChoices(model=self.model, revision=self.revision, format=self.format, board=self.board,
                             quantization=self.quantization, use_imatrix=self.use_imatrix,
                             own_dataset_path=self.own_dataset_path, optimization=self.optimization,
                             toolkit=self.toolkit)


def recipe_tool_specs(registry, service, fields: Dict[str, Any], limits, handle_out) -> List[Any]:
    """The ToolSpec of start_recipe_build (registered by framework_tools.register_framework_tools)."""
    from orchestrator.schemas.build import StartBuildIn
    from orchestrator.tools.grants import BUILD_RULE
    from orchestrator.tools.policy import ToolTier
    from orchestrator.tools.registry import ToolSpec
    from orchestrator.tools.spec import CallFacts, Fact, FieldMeta, GrantRule
    from orchestrator.tools.tools_builds import problem_error, start_accepted

    def refusal(e: Exception) -> ToolError:
        return ToolError(str(e), code=getattr(e, "code", "failed") or "failed", next=getattr(e, "next", "") or "",
                         field=getattr(e, "field", "") or "")

    def mapped(inp: RecipeBuildIn):
        from orchestrator.Core.build_service import BuildServiceError
        try:
            request, recipe, prov = service.recipe_request(inp.recipe_id, inp.dataset_path, inp.use_gpu,
                                                           choices=inp.choices())
        except BuildServiceError as e:
            raise refusal(e) from None
        if inp.probe:   # checked by the plan like start_build's (another board's probe is refused)
            request = request.model_copy(update={"probe": inp.probe})
        return request, recipe, prov

    def prepare_recipe(inp: RecipeBuildIn, ctx) -> CallFacts:
        from orchestrator.Core.build_service import BuildServiceError
        request, recipe, prov = mapped(inp)
        record = {"id": prov.id, "installed_via": str(getattr(prov, "installed_via", "") or ""),
                  "pack_sha256": str(getattr(prov, "pack_sha256", "") or "")}
        # the level the build takes (the caller's, else the recipe's, else the board profile's): the plan shows it
        level = service.recipe_level(recipe, request, inp.choices())[0]
        plan = service.plan(StartBuildIn(**request.model_dump(), optimization=level), recipe=record)
        if plan.problems:
            raise problem_error(plan.problems)
        try:
            validated, _ = service._validated(request, False)
            if recipe.options.dataset is not None and inp.own_dataset_path is None:
                service.check_recipe_dataset(recipe, validated.dataset_path)
        except BuildServiceError as e:
            raise refusal(e) from None
        changed = service.recipe_changes(recipe, validated, inp.choices())
        base = plan.call_facts()
        facts = [Fact("Recipe", say("ask.recipe.what_standing" if record["installed_via"] else "ask.recipe.what",
                                    id=recipe.id, author=recipe.author, day=f"{recipe.created:%Y-%m-%d}",
                                    licence=recipe.model.license, trust=prov.trust),
                      RECIPE_TEXT),
                 Fact("Recipe options", say("ask.recipe.options",
                                            imatrix=say("ask.yes" if recipe.options.use_imatrix else "ask.no"),
                                            context=recipe.options.max_context_length or say("ask.recipe.default"))),
                 Fact("Optimization level", service.recipe_level_text(recipe, validated, inp.choices())),
                 Fact("Changed from the recipe", ", ".join(changed) if changed else
                      say("ask.recipe.unchanged"))]
        target_note = service.recipe_target_note(recipe)
        if target_note:
            facts.append(Fact("Target files", target_note))
        for line in service.recipe_reference_lines(recipe)[:3]:
            facts.append(Fact("Recipe reference", line, RECIPE_TEXT))
        if recipe.options.dataset is not None and inp.own_dataset_path is None:
            facts.append(Fact("Calibration dataset", say("ask.recipe.dataset", name=recipe.options.dataset.name,
                                                         sha256=recipe.options.dataset.sha256), RECIPE_TEXT))
        bound = dict(base.bound)
        bound["recipe_id"] = prov.id
        bound["recipe_sha256"] = service.recipe_digest(recipe)  # every field, checked again at commit
        # The build plan's warnings, numbers and digest keys stay (first_build_unconfirmed covers the recipe pack too);
        # the whole recipe is part of what a decision is bound to.
        return dataclasses.replace(
            base, consequence=say("ask.recipe.does", recipe=recipe.id, build=base.consequence),
            consequence_template=f"Builds the community recipe {recipe.id}: " + base.consequence_template,
            facts=tuple(facts) + tuple(base.facts), bound=bound,
            digest_keys=tuple(base.digest_keys) + ("recipe_id", "recipe_sha256"),
            names={**dict(base.names), "recipe": recipe.id}, tool="")

    def start_recipe_build(inp: RecipeBuildIn, ctx):
        bound = ctx.facts.bound if ctx.facts is not None else {}
        if "download" not in bound or not bound.get("recipe_id"):
            raise ToolError("The build is not bound to the facts the person was shown; nothing was started.",
                            code="failed", next="Call start_recipe_build again through the framework's tool registry.")
        from orchestrator.Core.build_service import BuildServiceError
        expect = {"model": bound.get("model"), "revision": bound.get("revision"), "target": bound.get("target"),
                  "format": bound.get("format"), "board": bound.get("board"),
                  "quantization": bound.get("quantization"), "optimization": bound.get("optimization"),
                  "toolkit": bound.get("toolkit"),
                  "recipe_sha256": bound.get("recipe_sha256")}

        def start(reservation):
            try:
                return service.start_recipe(bound["recipe_id"], dataset_path=inp.dataset_path, use_gpu=inp.use_gpu,
                                            owner=ctx.owner, disk_reservation=reservation, expect=expect,
                                            probe=inp.probe, choices=inp.choices(),
                                            preflight_accepted=list(bound.get("preflight") or []))
            except BuildServiceError as e:
                raise refusal(e) from None
        return start_accepted(service, bound, ctx, start)

    def build_grant_facts(inp, ctx):
        bound = getattr(getattr(ctx, "facts", None), "bound", None) or {}
        grant = bound.get("grant")
        return dict(grant) if isinstance(grant, dict) else None

    return [ToolSpec(
        "start_recipe_build", "Build a community recipe",
        "Builds with an installed community recipe, a target template: its target and, for every value you leave "
        "out, the recipe's (its Hugging Face model at the recipe's commit, format, board, quantization, importance "
        "matrix, context length, optimization level). model, revision, format, board, quantization, use_imatrix, "
        "own_dataset_path, optimization and toolkit change a value; built unchanged, the result is compared with the "
        "recipe's reference. Same question and checks as start_build (download size, disk, hardware estimate, "
        "licence, gating, image build). "
        "dataset_path only for the recipe's own calibration file; probe names the board's hardware probe "
        '(get_hardware_probe) as for start_build. Returns a request id. Example: {"recipe_id": '
        '"qwen2.5-0.5b-instruct-rk3588-gguf-q4_k_m", "quantization": "Q8_0"}',
        ToolTier.LOCAL_WRITE, RecipeBuildIn, handle_out, start_recipe_build, takes_context=True, open_world=True,
        prepare=prepare_recipe, limits=limits,
        fields={"recipe_id": FieldMeta(kind="id", list_tool="list_packs"), "dataset_path": fields["dataset_path"],
                "probe": FieldMeta(kind="id", list_tool="get_hardware_probe"),
                # the variables: checked by the service against the recipe's target (no target among the arguments)
                "model": fields["model"], "revision": fields["revision"],
                "format": FieldMeta(list_tool="get_target_capabilities"),
                "board": FieldMeta(list_tool="get_target_capabilities"),
                "quantization": FieldMeta(list_tool="get_target_capabilities"),
                "toolkit": FieldMeta(list_tool="get_target_capabilities"),
                "own_dataset_path": fields["dataset_path"]},
        examples=({"recipe_id": "qwen2.5-0.5b-instruct-rk3588-gguf-q4_k_m"},
                  {"recipe_id": "qwen2.5-0.5b-instruct-rk3588-gguf-q4_k_m", "quantization": "Q8_0"}),
        grant=GrantRule(rule=BUILD_RULE, facts=build_grant_facts,
                        warning=say("grant.may.recipe")),
        summary=lambda o: f"Recipe build request {fact(o.request_id)} is {fact(o.status)}.",
        consequence="Converts and quantizes a community recipe's model in a Docker build on this computer; it "
                    "downloads the model first and may take a long time.")]


def register_packs_index_resource(registry) -> None:
    """The optional `lcf://packs/index` resource (design 4.2): the cached signed index and the installed packs, as
    list_packs without a refresh; community text stays marked as untrusted."""
    from orchestrator.tools.registry import ResourceSpec
    if "list_packs" not in {s.name for s in registry.list()}:
        return
    registry.register_resource(ResourceSpec(
        "lcf://packs/index", "packs-index", "Community pack index",
        "The cached signed community index and the installed packs (the first page of list_packs, never "
        "refreshed); titles, authors and descriptions are external text.", "text/plain", tool="list_packs",
        arguments=lambda params: {"page": 1}))


__all__ = ["RecipeBuildIn", "recipe_tool_specs", "register_packs_index_resource"]
