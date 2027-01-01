#!/usr/bin/env python3
"""
The optimization level in recipes (DESIGN "Community, recipes and packs"): the whole rule in one place, so the recipe
schema (schemas/recipes.py), BuildService.start_recipe, the Builder, `llm-cli build start --recipe` and the tool
start_recipe_build share it instead of each knowing it.

- The field: a recipe's optional `options.optimization`, one of the levels the build knows (OPTIMIZATION_LEVELS in
  schemas/targets.py). A recipe made from a finished build takes it from its build_info.json (the build's recorded
  options).
- The format version: a recipe that names a level is written as format 2; one without stays format 1, byte for byte as
  before, so older llmcf versions still read it. A recipe with per-tensor types (options.tensor_types, the large
  models: Core/tensor_types.py) is format 3, whatever its level, and one that names the line of its format's toolkit
  (options.toolkit) is format 4. This version reads formats 1 to 4; a later format is refused with a sentence naming
  the llmcf version it needs (FORMAT_NEEDS).
- In the build: the level is a variable like the others. The person's choice wins, else the recipe's level, else the
  board profile's level as for any build (board_profiles.optimization_for). The recipe's value of the variable is what
  a build that leaves it takes (the recipe's level, else the board profile's), so a level that differs from it is a
  changed variable and the result is not compared with the recipe's reference.

The recipe schema (schemas/recipes.py) is the bottom layer and cannot call this module: it declares the field and the
format number, and every recipe is read (read: community_manager.read_recipe) and made from a build (from_build_info:
the export) through here, so the rule is applied wherever a recipe enters or leaves the framework.
"""

from typing import Any, Dict, Mapping, Optional, Tuple

from orchestrator.schemas.targets import OPTIMIZATION_LEVELS
from orchestrator.utils.said import said_of, say

# The variable's name among RECIPE_VARIABLES and in the recipe record's "changed" list.
VARIABLE = "optimization"

# Each recipe format and the llmcf version that first reads it ("": every one that builds recipes). A later format adds
# its row here when it is made, so a recipe in it tells the person exactly which llmcf version to get.
FORMAT_NEEDS: Dict[int, str] = {
    1: "",        # any framework version that builds recipes
    2: "3.4.0",   # options.optimization
    3: "3.4.0",   # options.tensor_types (the per-tensor types of the large models)
    4: "3.4.0",   # options.toolkit (the line of the format's toolkit, e.g. RKLLM 1.x)
}
FORMAT_WITHOUT_LEVEL = 1
FORMAT_WITH_LEVEL = 2
FORMAT_WITH_TENSOR_TYPES = 3
FORMAT_WITH_TOOLKIT = 4
READS = tuple(sorted(FORMAT_NEEDS))

# Where the level came from (resolve): the person, the recipe, the board profile.
YOURS, RECIPES, BOARDS = "yours", "recipe", "board"


class RecipeFormatError(ValueError):
    """A recipe.yml in a format this llmcf version does not read; the message names the version it needs."""


def format_sentence(version: Any) -> str:
    """Why a recipe in format `version` is not read here, naming the llmcf version it needs."""
    from orchestrator import __version__
    known = ", ".join(str(v) for v in READS)
    first = FORMAT_NEEDS.get(version) if isinstance(version, int) else None
    needs = None if first is None else say("svc.recipe_format.since", version=first) if first else \
        say("svc.recipe_format.any")
    if needs is None and isinstance(version, int) and not isinstance(version, bool) and version > max(READS):
        needs = say("svc.recipe_format.newer", version=__version__)
    if needs is None:
        return say("svc.recipe_format.none", format=repr(version), version=__version__, known=known)
    return say("svc.recipe_format.later", format=version, needs=needs, version=__version__, known=known)


def check_format(version: Any) -> int:
    """The recipe format `version` when this version reads it; RecipeFormatError naming the needed version otherwise."""
    if isinstance(version, bool) or not isinstance(version, int) or version not in READS:
        raise RecipeFormatError(format_sentence(version))
    return version


def check_raw(data: Any) -> None:
    """Checks the format of a recipe.yml as read (before its schema): a later format is refused with the sentence
    naming the llmcf version it needs instead of a schema error about fields this version does not know."""
    if isinstance(data, Mapping) and "schema_version" in data:
        check_format(data.get("schema_version"))


def format_for(level: Optional[str], tensor_types: Any = None, toolkit: Optional[str] = None) -> int:
    """The format a recipe is written in: 4 with a toolkit line, else 3 with per-tensor types, else 2 when it names a
    level, else 1 (readable by older versions)."""
    if toolkit:
        return FORMAT_WITH_TOOLKIT
    if tensor_types:
        return FORMAT_WITH_TENSOR_TYPES
    return FORMAT_WITH_LEVEL if level else FORMAT_WITHOUT_LEVEL


def check_level_format(version: int, level: Optional[str], tensor_types: Any = None,
                       toolkit: Optional[str] = None) -> None:
    """A format-1 recipe cannot name a level, per-tensor types need format 3 and a toolkit line format 4: older
    versions refuse the fields, so such a file is no valid recipe."""
    if level and version < FORMAT_WITH_LEVEL:
        raise RecipeFormatError(say("svc.recipe_format.level", needed=FORMAT_WITH_LEVEL, format=version))
    if tensor_types and version < FORMAT_WITH_TENSOR_TYPES:
        raise RecipeFormatError(say("svc.recipe_format.types", needed=FORMAT_WITH_TENSOR_TYPES, format=version))
    if toolkit and version < FORMAT_WITH_TOOLKIT:
        raise RecipeFormatError(say("svc.recipe_format.toolkit", needed=FORMAT_WITH_TOOLKIT, format=version))


def normalize(level: Any) -> Optional[str]:
    """A known level in lower case, or None."""
    text = str(level or "").strip().lower()
    return text if text in OPTIMIZATION_LEVELS else None


def level_of(recipe: Any) -> Optional[str]:
    """The level a recipe names, or None (a format-1 recipe)."""
    return normalize(getattr(getattr(recipe, "options", None), "optimization", None))


def level_from_build_info(info: Mapping[str, Any]) -> Optional[str]:
    """The level a finished build was made with: its recorded options (build_identity's build_options), else a
    top-level "optimization"; None for a build that recorded none (an older build: its recipe stays format 1)."""
    from orchestrator.Core.build_identity import MANIFEST_KEY
    options = info.get(MANIFEST_KEY)
    if isinstance(options, Mapping) and normalize(options.get(VARIABLE)):
        return normalize(options.get(VARIABLE))
    return normalize(info.get(VARIABLE))


def recipe_default(recipe: Any, board_level: str) -> Tuple[str, str]:
    """(level, source) a recipe build takes when the person leaves the level: the recipe's, else the board's."""
    named = level_of(recipe)
    return (named, RECIPES) if named else (normalize(board_level) or str(board_level), BOARDS)


def resolve(recipe: Any, chosen: Optional[str], board_level: str) -> Tuple[str, str]:
    """(level, source) of a recipe build: the person's choice, else the recipe's level, else the board profile's."""
    mine = normalize(chosen)
    if mine:
        return mine, YOURS
    return recipe_default(recipe, board_level)


def changed(recipe: Any, level: str, board_level: str) -> bool:
    """True when the build's level is not the one the recipe's build takes (a changed variable: no comparison)."""
    return normalize(level) != recipe_default(recipe, board_level)[0]


def describe(recipe: Any, level: str, source: str, board_level: str) -> str:
    """The level in words for the CLI's summary, the start question and the Builder log: which level and whether it is
    the recipe's."""
    named = level_of(recipe)
    if source == RECIPES:
        return say("svc.level.recipe", level=level)
    if source == YOURS:
        if named:
            return say("svc.level.recipe", level=level) if level == named else \
                say("svc.level.yours", level=level, named=named)
        return say("svc.level.yours_none", level=level, board=board_level) if level != board_level else \
            say("svc.level.yours_board", level=level)
    return say("svc.level.board", level=level)


def read(data: Any):
    """The Recipe of a recipe.yml as loaded: its format checked first (check_raw: a later format names the llmcf version
    it needs), then its schema, then that its level fits its format. Raises RecipeFormatError or pydantic's
    ValidationError."""
    from orchestrator.schemas.recipes import Recipe
    check_raw(data)
    recipe = Recipe.model_validate(data)
    check_level_format(recipe.schema_version, recipe.options.optimization, recipe.options.tensor_types,
                       recipe.options.toolkit)
    if recipe.options.tensor_types:   # the per-tensor types checked as a build checks them
        from orchestrator.Core.tensor_types import TensorTypeError, normalize
        try:
            normalize(recipe.options.tensor_types)
        except TensorTypeError as e:
            raise RecipeFormatError(say("svc.recipe_format.tensor", why=said_of(e))) from None
    return recipe


def from_build_info(info: Mapping[str, Any], **kwargs: Any):
    """A recipe from a finished build's build_info.json (Recipe.from_build_info) with the build's level: format 2 when
    the build recorded one, else format 1 exactly as before the field."""
    from orchestrator.schemas.recipes import Recipe
    recipe = Recipe.from_build_info(dict(info), **kwargs)
    level = level_from_build_info(info)
    entries, line = recipe.options.tensor_types, recipe.options.toolkit
    if not level and not entries and not line:
        return recipe
    data = recipe.model_dump(mode="json", exclude_none=True)
    data["schema_version"] = format_for(level, entries, line)
    if level:
        data["options"] = {**data.get("options", {}), VARIABLE: level}
    return read(data)


def canonical(data: Dict[str, Any]) -> Dict[str, Any]:
    """A recipe's JSON dump without the format-2 field when it is empty, so the digest of a format-1 recipe stays what
    it was before the field existed (BuildService.recipe_digest)."""
    options = data.get("options")
    empty = [k for k in (VARIABLE, "tensor_types", "toolkit") if isinstance(options, dict) and k in options
             and options.get(k) is None]
    # a field of a later format left empty: the digest of an earlier recipe stays what it was
    if empty and isinstance(options, dict):
        data = {**data, "options": {k: v for k, v in options.items() if k not in empty}}
    return data


__all__ = ["BOARDS", "FORMAT_NEEDS", "FORMAT_WITHOUT_LEVEL", "FORMAT_WITH_LEVEL", "FORMAT_WITH_TENSOR_TYPES",
           "FORMAT_WITH_TOOLKIT", "READS",
           "RECIPES",
           "RecipeFormatError", "VARIABLE", "YOURS", "canonical", "changed", "check_format", "check_level_format",
           "check_raw", "describe", "format_for", "format_sentence", "from_build_info", "level_from_build_info",
           "level_of", "normalize", "read", "recipe_default", "resolve"]
