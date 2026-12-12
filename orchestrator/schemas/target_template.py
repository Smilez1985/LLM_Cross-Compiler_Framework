#!/usr/bin/env python3
"""
The variables of the general target template (targets/_template): what a module declares about each output format
it builds, kept in its target.yml under `template_variables:` and rendered by the module generator
(orchestrator/Core/module_generator.py) into the config stage as data.

The template holds the pattern of every stage for any hardware; what depends on the board or the SoC is a variable:
the vendor's converter and its arguments, the input formats it takes, its output's extension, its quantization types,
the runtime libraries the board needs (with their versions, their path in the build image and whether the vendor's
licence allows passing them on), the paths on the board, the format's `sdk:` needs for the pre-flight check and the
vendor files that may not be passed on (only referenced; the person fetches them under their own licence acceptance).
GGUF with llama.cpp is the pattern's built-in instance (converter `llama.cpp`). Next to the formats, `source_images`
names a vendor's or a community's image pinned by digest, or published only as a file and pinned by the file's
sha256, and the files the build image takes from it (read without running it, Core/build_preload.py); BuildPreload is
target.yml's `build_preload:` block, the Python packages of the build image for the build's preload of a computer
without a network.

Every value is a plain word or address: no quote, no `$`, no backtick, no space in a word, no bracket in a text
(a bracketed text reads as a template placeholder). The module generator checks every value again with the shell
deny patterns of today's fields.
"""

import re
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from orchestrator.schemas.targets import InputFormat, SdkNeeds

# The placeholders a converter argument may hold; the convert stage puts the build's values in their place.
PLACEHOLDERS = ("input", "output", "output_dir", "quant", "model_name", "work_dir")
BUILTIN_CONVERTER = "llama.cpp"   # the GGUF instance of the pattern: the template's own GGUF stages
FORMAT_ID_RE = r"^[a-z][a-z0-9_]{0,23}$"
# A converter: a program of the build image by its absolute path or by a plain name on its PATH, or a module or a
# script of the target folder.
COMMAND_RE = re.compile(r"^(?:/(?:[A-Za-z0-9._+-]+/)*[A-Za-z0-9._+-]+|modules/[a-z0-9_]{1,64}_module\.sh"
                        r"|scripts/[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\.py|[A-Za-z0-9][A-Za-z0-9._+-]{0,63})$")
# One argument word: letters, digits and . , : = + / @ % _ - and the {placeholders}; nothing the shell would read.
ARG_RE = re.compile(r"^[A-Za-z0-9_.,:=+/@%{}-]{1,256}$")
ABS_PATH_RE = r"^/(?:[A-Za-z0-9._+-]+/)*[A-Za-z0-9._+-]+$"
FILE_NAME_RE = r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,99}$"
VERSION_RE = r"^[A-Za-z0-9][A-Za-z0-9.+_~-]{0,31}$"
QUANT_RE = r"^[A-Za-z0-9_]{1,32}$"
HTTPS_RE = (r"^https://[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?(?::\d{1,5})?"
            r"(?:/[A-Za-z0-9._~%/+=-]*)?$")
# A label or note: printable text without quotes, backslash, $, backtick, brackets or braces.
TEXT_RE = r"^[^\"'\\$`\[\]{}<>\x00-\x1f\x7f]*$"
SHA256_HEX_RE = r"^[0-9a-f]{64}$"


def _no_dots(value: str, what: str) -> str:
    if ".." in value.split("/"):
        raise ValueError(f"{what}: no '..' in a path")
    return value


class Converter(BaseModel):
    """The program that converts a model into the format, and its arguments."""
    model_config = ConfigDict(extra="forbid")

    command: str = Field(max_length=300, description="'llama.cpp' (GGUF, built in), a program of the build image "
                                                     "(absolute path or a plain name on its PATH), "
                                                     "modules/NAME_module.sh or scripts/NAME.py of the target")
    args: List[str] = Field(default_factory=list, max_length=32,
                            description="Arguments, one word each; placeholders: " + ", ".join(
                                "{" + p + "}" for p in PLACEHOLDERS))

    @field_validator("command")
    @classmethod
    def _command(cls, v: str) -> str:
        v = v.strip()
        if v != BUILTIN_CONVERTER and not COMMAND_RE.fullmatch(v):
            raise ValueError("command: 'llama.cpp', an absolute path in the build image, a plain program name, "
                             "modules/NAME_module.sh or scripts/NAME.py")
        return _no_dots(v, "command")

    @field_validator("args")
    @classmethod
    def _args(cls, v: List[str]) -> List[str]:
        for word in v:
            if not ARG_RE.fullmatch(word):
                raise ValueError(f"args: '{word[:60]}' is not one plain word (letters, digits and . , : = + / @ % _ - "
                                 "and the placeholders)")
            for name in re.findall(r"\{([^{}]*)\}", word):
                if name not in PLACEHOLDERS:
                    raise ValueError(f"args: unknown placeholder {{{name}}} (known: {', '.join(PLACEHOLDERS)})")
            if re.sub(r"\{[a-z_]+\}", "", word).count("{") or re.sub(r"\{[a-z_]+\}", "", word).count("}"):
                raise ValueError(f"args: '{word[:60]}' has a brace outside a placeholder")
            _no_dots(word, "args")
        return v


class RuntimeLibrary(BaseModel):
    """A library the board needs to run the format's models."""
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=FILE_NAME_RE, description="File name, e.g. libvendorrt.so")
    version: str = Field(pattern=VERSION_RE, description="Its version, e.g. 2.1.0")
    image_path: str = Field(pattern=ABS_PATH_RE, max_length=300,
                            description="Where it is in the build image, e.g. /opt/vendor/lib/libvendorrt.so")
    redistributable: bool = Field(default=False, description="Whether the vendor's licence allows passing it on in a "
                                                             "package (then it is copied into the package)")
    source_url: Optional[str] = Field(default=None, pattern=HTTPS_RE, max_length=500,
                                      description="Where the person fetches it under their own licence acceptance "
                                                  "(required when it may not be passed on)")
    licence_url: Optional[str] = Field(default=None, pattern=HTTPS_RE, max_length=500,
                                       description="Where the vendor's licence of the library is")

    @model_validator(mode="after")
    def _source(self):
        _no_dots(self.image_path, "image_path")
        if not self.redistributable and not self.source_url:
            raise ValueError(f"runtime library {self.name}: may not be passed on, so source_url says where the person "
                             "fetches it")
        return self


LICENCE_FILE_RE = r"^licences/[A-Za-z0-9][A-Za-z0-9._-]{0,99}\.txt$"


class VendorFile(BaseModel):
    """A vendor file the format needs that may not be passed on: only referenced, never copied into a package, a pack,
    a preload or a bundle; the person fetches it under their own licence acceptance (Core/vendor_files.py), it is kept
    in their own vendor store, and a build stages it into the build image at `dest` when it names one."""
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=FILE_NAME_RE, description="The file's name as the vendor publishes it, e.g. "
                                                        "vendor_sdk-2.1.0-py3-none-linux_x86_64.whl")
    url: str = Field(pattern=HTTPS_RE, max_length=500,
                     description="The vendor's download page (where the person signs in and downloads it), or the "
                                 "file itself when `direct` is set")
    licence_url: str = Field(pattern=HTTPS_RE, max_length=500, description="Where the vendor's licence of the file is")
    purpose: str = Field(default="", max_length=200, pattern=TEXT_RE, description="What the file is for, in a few words")
    sha256: Optional[str] = Field(default=None, pattern=SHA256_HEX_RE,
                                  description="The file's sha256 when the vendor publishes it (then a file with "
                                              "another one is refused); empty: the person confirms the file's own")
    dest: Optional[str] = Field(default=None, pattern=ABS_PATH_RE, max_length=300,
                                description="Where the build image gets it, e.g. /opt/vendor/sdk.whl (a toolchain the "
                                            "build needs); empty: only for the board, the person installs it there")
    size: Optional[int] = Field(default=None, ge=1, le=64 * 1024 ** 3,
                                description="The file's size in bytes when the vendor publishes it (needed with direct)")
    executable: bool = Field(default=False, description="The build image runs it (a compiler or converter program)")
    direct: bool = Field(default=False, description="The address is the file itself on a public server without a "
                                                    "sign-in: the framework may download it after the person accepted the "
                                                    "licence")
    licence_file: Optional[str] = Field(default=None, pattern=LICENCE_FILE_RE,
                                        description="The licence text in the target folder (licences/NAME.txt), when "
                                                    "the licence allows shipping its text; empty: read from licence_url")

    @model_validator(mode="after")
    def _dots(self):
        if self.dest:
            _no_dots(self.dest, "dest")
        if self.direct and not (self.sha256 and self.size):
            raise ValueError(f"vendor file {self.name}: direct needs its sha256 and size (the framework downloads only a "
                             "pinned file; without them the person downloads it)")
        return self


class BoardPaths(BaseModel):
    """Where the package goes on the board."""
    model_config = ConfigDict(extra="forbid")

    install_dir: str = Field(default="/opt/llmcf", pattern=ABS_PATH_RE, max_length=200,
                             description="Where the package is installed on the board")
    model_dir: str = Field(default="/opt/llmcf/models", pattern=ABS_PATH_RE, max_length=200,
                           description="Where the models go on the board")
    lib_dir: str = Field(default="/opt/llmcf/lib", pattern=ABS_PATH_RE, max_length=200,
                         description="Where the runtime libraries go on the board")

    @model_validator(mode="after")
    def _dots(self):
        for value in (self.install_dir, self.model_dir, self.lib_dir):
            _no_dots(value, "board_paths")
        return self


class FormatVariables(BaseModel):
    """One output format of a module: the board- and SoC-dependent values the template's convert and target stages
    take."""
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=FORMAT_ID_RE, description="Format id as builds name it, e.g. gguf or hef")
    label: str = Field(min_length=1, max_length=80, pattern=TEXT_RE,
                       description="The format as the person reads it, e.g. HEF (Hailo NPU)")
    converter: Converter = Field(description="The program that converts a model into the format")
    input: List[InputFormat] = Field(min_length=1, max_length=3, description="Input formats: hf, onnx, gguf")
    output_extension: str = Field(pattern=r"^[a-z0-9]{1,12}$", description="The extension of the converted file, "
                                                                           "e.g. hef")
    quantizations: List[str] = Field(min_length=1, max_length=100,
                                     description="The quantization types the converter offers, e.g. int8 int16")
    default_quantization: str = Field(description="The type a build takes when none is chosen (one of the types)")
    runtime_libraries: List[RuntimeLibrary] = Field(default_factory=list, max_length=32,
                                                    description="The libraries the board needs to run the format's "
                                                                "models")
    board_paths: BoardPaths = Field(default_factory=BoardPaths, description="Where the package goes on the board")
    sdk: Optional[SdkNeeds] = Field(default=None, description="What the format's SDK needs on the board, for the "
                                                              "check before a build (empty: not checked)")
    vendor_files: List[VendorFile] = Field(default_factory=list, max_length=16,
                                           description="Vendor files that may not be passed on: the person fetches "
                                                       "them under their own licence acceptance")
    notes: str = Field(default="", max_length=300, pattern=TEXT_RE, description="A note the Builder shows with the "
                                                                                 "format")
    quantize_on: Literal["cpu", "gpu"] = Field(
        default="cpu", description="Where the converter quantizes on the building computer: cpu (in RAM, as llama.cpp, "
                                   "RKNN and RKLLM) or gpu (in graphics memory, as AWQ, GPTQ and EXL3)")
    gpu_memory: Optional[Literal["model", "layer"]] = Field(
        default=None, description="With gpu: the whole model in graphics memory (model) or calibrated layer by layer "
                                  "(layer, as AWQ, GPTQ and EXL3); empty with gpu means model")

    @field_validator("quantizations")
    @classmethod
    def _quants(cls, v: List[str]) -> List[str]:
        bad = [q for q in v if not re.fullmatch(QUANT_RE, q)]
        if bad:
            raise ValueError(f"quantizations: plain type names (letters, digits, _): {', '.join(bad[:5])}")
        if len(set(v)) != len(v):
            raise ValueError("quantizations: each type once")
        return v

    @model_validator(mode="after")
    def _consistent(self):
        problems = []
        if self.default_quantization not in self.quantizations:
            problems.append(f"default_quantization {self.default_quantization!r} is not in quantizations")
        if len(set(self.input)) != len(self.input):
            problems.append("input: each format once")
        builtin = self.converter.command == BUILTIN_CONVERTER
        if builtin and self.id != "gguf":
            problems.append("the llama.cpp converter makes the format gguf only")
        if self.id == "gguf" and not builtin:
            problems.append("gguf is the template's llama.cpp format: its converter is llama.cpp")
        if builtin and self.converter.args:
            problems.append("the llama.cpp converter takes no arguments here (the GGUF stages call it)")
        if builtin and self.output_extension != "gguf":
            problems.append("the gguf format's extension is gguf")
        if self.gpu_memory is not None and self.quantize_on != "gpu":
            problems.append("gpu_memory is set but quantize_on is not gpu")
        if builtin and self.quantize_on == "gpu":
            problems.append("the llama.cpp converter quantizes on the CPU")
        names = [lib.name for lib in self.runtime_libraries]
        if len(set(names)) != len(names):
            problems.append("runtime_libraries: each name once")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def capability(self) -> Dict[str, Any]:
        """The format's entry in target.yml's capabilities block (orchestrator/schemas/targets.py FormatCapability)."""
        cap: Dict[str, Any] = {"label": self.label, "input": list(self.input), "quantizations": list(self.quantizations),
                               "default_quantization": self.default_quantization}
        if self.converter.command == BUILTIN_CONVERTER:
            cap.update({"imatrix": True, "dataset": "optional"})
        if self.notes:
            cap["notes"] = self.notes
        if self.sdk is not None:
            cap["sdk"] = self.sdk.model_dump(exclude_none=True)
        if self.quantize_on == "gpu":
            cap.update({"quantize_on": "gpu", "gpu_memory": self.gpu_memory or "model"})
        return cap

    def helper_files(self) -> List[str]:
        """The files of the template a converter of the target folder needs (the Rockchip helpers start their
        converter scripts)."""
        command = self.converter.command
        if command.startswith(("modules/", "scripts/")):
            return [command] + list(HELPER_SCRIPTS.get(command, ()))
        return []


# The format helpers of the template and the converter scripts they start (copied only when a format names them).
HELPER_SCRIPTS = {"modules/rknn_module.sh": ("scripts/rknn_converter.py",),
                  "modules/rkllm_module.sh": ("scripts/export_rkllm.py",)}


IMAGE_PIN_RE = (r"^(?:[a-z0-9.-]+(?::\d{1,5})?/)?[a-z0-9]+(?:[._-]+[a-z0-9]+)*(?:/[a-z0-9]+(?:[._-]+[a-z0-9]+)*)*"
                r"(?::[A-Za-z0-9_][A-Za-z0-9._-]{0,127})?@sha256:[0-9a-f]{64}$")
PLATFORM_RE = r"^linux/(?:amd64|arm64)$"


class ImageFile(BaseModel):
    """One file taken from a source image: where it is in that image, its sha256, where it goes in llmcf's image."""
    model_config = ConfigDict(extra="forbid")

    path: str = Field(pattern=ABS_PATH_RE, max_length=300, description="Its path in the source image")
    sha256: str = Field(pattern=SHA256_HEX_RE)
    dest: str = Field(pattern=ABS_PATH_RE, max_length=300, description="Its path in llmcf's build image")
    executable: bool = False
    redistributable: bool = Field(default=False, description="Whether its licence allows passing it on; a file that "
                                                             "may not stays with the person")

    @model_validator(mode="after")
    def _dots(self):
        _no_dots(self.path, "path")
        _no_dots(self.dest, "dest")
        return self


class ImageArchive(BaseModel):
    """An image published only as a file (a docker save or OCI image layout archive), named by the file's sha256;
    the person gives the file, a path is never part of the target."""
    model_config = ConfigDict(extra="forbid")

    sha256: str = Field(pattern=SHA256_HEX_RE, description="The sha256 of the file as the vendor publishes it")
    config: Optional[str] = Field(default=None, pattern=r"^sha256:[0-9a-f]{64}$",
                                  description="The digest of the image's config (its image ID); needed when the file "
                                              "holds more than one image for the platform")
    name: Optional[str] = Field(default=None, pattern=FILE_NAME_RE,
                                description="The file's name as the vendor publishes it (only shown)")


class SourceImage(BaseModel):
    """A vendor's or a community's image that already has files the build image needs: pinned by digest in a registry
    (`image`) or by the sha256 of the file it is published as (`archive`), read without running it, only the named
    files taken (scripts/image_files.py, Core/build_preload.py)."""
    model_config = ConfigDict(extra="forbid")

    image: Optional[str] = Field(default=None, pattern=IMAGE_PIN_RE, max_length=400,
                                 description="name@sha256:DIGEST (manifest or index)")
    archive: Optional[ImageArchive] = Field(default=None, description="An image published only as a file")
    platform: Optional[str] = Field(default=None, pattern=PLATFORM_RE,
                                    description="linux/amd64 or linux/arm64; default: the build computer's")
    licence_url: Optional[str] = Field(default=None, pattern=HTTPS_RE, max_length=500)
    purpose: str = Field(default="", max_length=200, pattern=TEXT_RE)
    files: List[ImageFile] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def _unique(self):
        if (self.image is None) == (self.archive is None):
            raise ValueError("a source image is named by image (name@sha256:DIGEST) or by archive (the file's "
                             "sha256), one of the two")
        if len({f.path for f in self.files}) != len(self.files):
            raise ValueError(f"{self.key}: each file path once")
        return self

    @property
    def key(self) -> str:
        """What names the image in a plan and a recipe: its pinned reference, or file:sha256:HEX for a file."""
        if self.image or self.archive is None:   # one of the two is set (_unique)
            return self.image or ""
        return f"file:sha256:{self.archive.sha256}"

    @property
    def label(self) -> str:
        """The image as the person reads it: its name without the digest, or the file by its name and sha256."""
        if self.image or self.archive is None:   # one of the two is set (_unique)
            return (self.image or "").split("@")[0]
        return archive_label(self.archive.name or "", self.archive.sha256)


def archive_label(name: str, sha256: str) -> str:
    """An image file as the person reads it: its name, when the target gives one, and the start of its sha256."""
    return f"the image file {name + ' ' if name else ''}(sha256 {sha256[:12]}...)"


DependencyKind = Literal["system_package", "pip_package", "vendor_file", "base_image", "board_driver"]
DependencyOrigin = Literal["distribution", "package_index", "vendor_page"]
# Where a statement came from: the number of a crawled excerpt, a key of the board's probe, or the template itself. An
# entry without one stays a named gap (nobody read it).
DEPENDENCY_SOURCE_RE = r"^(?:excerpt:\d{1,9}|probe:[A-Z][A-Z0-9_]{0,63}|template)$"
DEPENDENCY_VERSION_RE = r"^[A-Za-z0-9][A-Za-z0-9.+_~:-]{0,63}$"
APT_NAME_RE = r"^[a-z0-9][a-z0-9+.-]{1,99}(?::[a-z0-9-]{1,20})?$"
PIP_NAME_RE = r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?$"
CHECK_WORD_RE = r"^[A-Za-z0-9_.,:=+/@%-]{1,200}$"
# The programs a check may start: they only look (no shell, no interpreter, no downloader, nothing that changes a file).
CHECK_PROGRAMS = ("dpkg", "dpkg-query", "pkg-config", "test", "ls", "stat", "which", "ldconfig", "modinfo", "lsmod",
                  "pip", "pip3")
# kind -> the origins it may come from
KIND_ORIGINS = {"system_package": ("distribution",), "pip_package": ("package_index",),
                "vendor_file": ("vendor_page",), "base_image": ("distribution", "vendor_page"),
                "board_driver": ("distribution", "vendor_page")}


class Dependency(BaseModel):
    """One thing a target's SDK and toolchain need, as data: what it is, which version, where the statement comes from,
    where it is fetched, how to see whether it is there, and whether its licence lets it be passed on. A package of the
    build image's system or a pip package with a source the framework can check becomes a pinned step of the build
    image's Dockerfile; a vendor file stays the guided fetch with the person's own yes (Core/vendor_files.py); a driver
    or firmware of the board is shown, checked by the pre-flight check and never installed behind the person's back."""
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100, description="The package, file, image or driver by its own name")
    version: str = Field(pattern=DEPENDENCY_VERSION_RE, description="The pinned version (a Debian version may hold "
                                                                    "~, + and :)")
    kind: DependencyKind
    origin: DependencyOrigin = Field(description="distribution (the system's repository), package_index (pip, with a "
                                                 "sha256) or vendor_page (the vendor's download page)")
    source: Optional[str] = Field(default=None, pattern=DEPENDENCY_SOURCE_RE,
                                  description="excerpt:N, probe:KEY or template; none: a named gap")
    url: Optional[str] = Field(default=None, pattern=HTTPS_RE, max_length=500,
                               description="The vendor's download page (required for a vendor page)")
    sha256: Optional[str] = Field(default=None, pattern=SHA256_HEX_RE,
                                  description="The wheel's sha256 (required for a pip package), or the vendor file's "
                                              "own when the vendor publishes it")
    licence_url: Optional[str] = Field(default=None, pattern=HTTPS_RE, max_length=500,
                                       description="Where the vendor's licence of a vendor file is (required for it: "
                                                   "the person reads it before the guided fetch)")
    dest: Optional[str] = Field(default=None, pattern=ABS_PATH_RE, max_length=300,
                                description="Where the build image gets a vendor file, e.g. /opt/vendor/sdk.whl "
                                            "(a toolchain the build needs); empty: only for the board")
    check: List[str] = Field(default_factory=list, max_length=12,
                             description="'Is it there?' as a program and its arguments, no shell: exit code 0 is yes")
    redistributable: bool = Field(default=False, description="Whether the licence lets it be passed on")
    note: str = Field(default="", max_length=200, pattern=TEXT_RE, description="A short note the list shows")

    @field_validator("check")
    @classmethod
    def _check(cls, v: List[str]) -> List[str]:
        bad = [w for w in v if not re.fullmatch(CHECK_WORD_RE, w)]
        if bad:
            raise ValueError(f"check: plain words only (no quote, space, $, backtick or ;): {bad[0][:60]}")
        if v and not re.fullmatch(COMMAND_RE.pattern, v[0]):
            raise ValueError("check: the first word is a program by name or absolute path")
        if v and v[0].rsplit("/", 1)[-1] not in CHECK_PROGRAMS:
            raise ValueError(f"check: a check only looks; its program is one of {', '.join(CHECK_PROGRAMS)}")
        return v

    @model_validator(mode="after")
    def _consistent(self):
        problems = []
        if self.origin not in KIND_ORIGINS[self.kind]:
            problems.append(f"a {self.kind} comes from {' or '.join(KIND_ORIGINS[self.kind])}, not {self.origin}")
        if self.kind == "system_package" and not re.fullmatch(APT_NAME_RE, self.name):
            problems.append("a system package is named as Debian names it (lower case, digits, + . -)")
        if self.kind == "pip_package":
            if not re.fullmatch(PIP_NAME_RE, self.name):
                problems.append("a pip package is named as the index names it")
            if not self.sha256:
                problems.append("a pip package carries the sha256 of its wheel: it is installed hash-checked")
        if self.origin == "vendor_page" and not self.url:
            problems.append("a vendor page needs url, the address of the vendor's download page")
        if self.kind == "vendor_file":
            if self.redistributable:
                problems.append("a vendor file is licence-bound: it may not be passed on (use a runtime library with "
                                "redistributable for what may)")
            if not self.licence_url:
                problems.append("a vendor file needs licence_url: the person reads the licence before the guided fetch")
            if not re.fullmatch(FILE_NAME_RE, self.name):
                problems.append("a vendor file is named as the vendor publishes the file (letters, digits, . _ + -)")
        elif self.licence_url or self.dest:
            problems.append("licence_url and dest belong to a vendor file")
        if self.dest and ".." in self.dest.split("/"):
            problems.append("dest: no '..' in a path")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @property
    def is_gap(self) -> bool:
        """An entry nobody read: it has no source (a statement without a source is not made)."""
        return self.source is None


class TemplateVariables(BaseModel):
    """The `template_variables:` block of a generated target.yml: the formats the module was made with and the files
    its build image takes from source images."""
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    formats: List[FormatVariables] = Field(min_length=1, max_length=8)
    source_images: List[SourceImage] = Field(default_factory=list, max_length=8)
    dependencies: List[Dependency] = Field(default_factory=list, max_length=100,
                                           description="What the SDK and toolchain need (Core/target_dependencies.py)")

    @model_validator(mode="after")
    def _unique(self):
        ids = [f.id for f in self.formats]
        if len(set(ids)) != len(ids):
            raise ValueError("formats: each id once")
        keys = [(d.kind, d.name) for d in self.dependencies]
        if len(set(keys)) != len(keys):
            raise ValueError("dependencies: each name once per kind")
        dests = [f.dest for image in self.source_images for f in image.files]
        if len(set(dests)) != len(dests):
            raise ValueError("source_images: each dest once")
        return self


# One requirement line of pip: a name with optional extras and version clauses, or `name @ https://...`; nothing a
# shell or pip's option parser would read (no leading -, no quote, no ; marker).
REQUIREMENT_RE = (r"^[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[A-Za-z0-9._,-]+\])?"
                  r"(?:\s*(?:===|==|~=|!=|>=|<=|<|>)\s*[A-Za-z0-9.*+!_-]+(?:\s*,\s*(?:===|==|~=|!=|>=|<=|<|>)\s*"
                  r"[A-Za-z0-9.*+!_-]+)*|\s@\shttps://[A-Za-z0-9._~%/+=:#-]+)?$")
LLAMA_FILE_RE = r"^requirements(?:/[A-Za-z0-9_.-]+)*\.txt$|^requirements\.txt$"


class PipGroup(BaseModel):
    """Requirement lines the build image's pip installs from one index (llama.cpp's own requirement files by their
    path at the pinned commit)."""
    model_config = ConfigDict(extra="forbid")

    requirements: List[str] = Field(default_factory=list, max_length=200)
    index_url: Optional[str] = Field(default=None, pattern=HTTPS_RE, max_length=500)
    extra_index_urls: List[str] = Field(default_factory=list, max_length=4)
    llama_cpp_requirements: List[str] = Field(default_factory=list, max_length=8)
    platforms: List[str] = Field(default_factory=list, max_length=2,
                                 description="Only for these build computers (linux/amd64, linux/arm64); empty: all")

    @model_validator(mode="after")
    def _lines(self):
        if any(not re.fullmatch(PLATFORM_RE, p) for p in self.platforms):
            raise ValueError("platforms: linux/amd64 or linux/arm64")
        bad = [r for r in self.requirements if len(r) > 300 or not re.fullmatch(REQUIREMENT_RE, r)]
        bad += [u for u in self.extra_index_urls if not re.fullmatch(HTTPS_RE, u)]
        bad += [f for f in self.llama_cpp_requirements if not re.fullmatch(LLAMA_FILE_RE, f) or ".." in f]
        if bad:
            raise ValueError(f"not a plain requirement, https index or llama.cpp requirement file: {bad[0][:80]}")
        if not self.requirements and not self.llama_cpp_requirements:
            raise ValueError("a pip group names requirements or llama.cpp requirement files")
        return self


class BuildPreload(BaseModel):
    """target.yml `build_preload:`: the Python packages the build image installs, for the build's preload of a
    computer without a network (Core/build_preload.py): the image's Python and glibc and the pip groups."""
    model_config = ConfigDict(extra="forbid")

    python: str = Field(default="3.11", pattern=r"^3\.(?:1[0-4]|[89])$")
    glibc: str = Field(default="2.36", pattern=r"^2\.\d{1,3}$")
    pip: List[PipGroup] = Field(default_factory=list, max_length=16)
    gpu_python: Optional[str] = Field(default=None, pattern=r"^3\.(?:1[0-4]|[89])$",
                                      description="The Python of the GPU image (Dockerfile.gpu); default: python")
    gpu_glibc: Optional[str] = Field(default=None, pattern=r"^2\.\d{1,3}$")
    gpu_pip: List[PipGroup] = Field(default_factory=list, max_length=16,
                                    description="The pip groups of the GPU image; empty: pip")
    tools: List[str] = Field(default_factory=lambda: ["pip", "setuptools", "wheel", "poetry-core"], max_length=16,
                             description="Fetched one by one without dependencies: what the image's pip upgrades to "
                                         "and builds local packages with")

    @model_validator(mode="after")
    def _tools(self):
        bad = [r for r in self.tools if not re.fullmatch(REQUIREMENT_RE, r)]
        if bad:
            raise ValueError(f"tools: not a plain requirement: {bad[0][:80]}")
        return self

    def section(self, gpu: bool = False) -> Optional[Dict[str, Any]]:
        """What the preload fetches for the image (gpu: Dockerfile.gpu), as the recipe holds it; None without groups."""
        groups = (self.gpu_pip or self.pip) if gpu else self.pip
        if not groups:
            return None
        return {"python": (self.gpu_python or self.python) if gpu else self.python,
                "glibc": (self.gpu_glibc or self.glibc) if gpu else self.glibc,
                "groups": [g.model_dump(exclude_none=True) for g in groups], "tools": list(self.tools)}


def gguf_format(quantizations: List[str]) -> Dict[str, Any]:
    """The GGUF instance of the pattern (llama.cpp), as a module without other formats records it."""
    return {"id": "gguf", "label": "GGUF (llama.cpp)", "converter": {"command": BUILTIN_CONVERTER},
            "input": ["hf"], "output_extension": "gguf", "quantizations": list(quantizations),
            "default_quantization": quantizations[0]}


# Ready values for the formats the template already has helpers for: a format entry may be just one of these names.
PRESETS: Dict[str, Dict[str, Any]] = {
    "rknn": {"id": "rknn", "label": "RKNN (Rockchip NPU, ONNX vision/audio models)",
             "converter": {"command": "modules/rknn_module.sh"}, "input": ["onnx"], "output_extension": "rknn",
             "quantizations": ["fp16", "i8"], "default_quantization": "fp16",
             "sdk": {"toolkit": "RKNN-Toolkit2", "version": "2.3.2", "runtime_key": "RKNN_RUNTIME_VERSION",
                     "runtime_name": "librknnrt"}},
    "rkllm": {"id": "rkllm", "label": "RKLLM (Rockchip NPU, LLMs)",
              "converter": {"command": "modules/rkllm_module.sh"}, "input": ["hf"], "output_extension": "rkllm",
              "quantizations": ["w8a8", "w8a8_g128", "w8a8_g256", "w8a8_g512", "w4a16", "w4a16_g32", "w4a16_g64",
                                "w4a16_g128"], "default_quantization": "w8a8",
              "sdk": {"toolkit": "RKLLM-Toolkit", "version": "1.3.1", "runtime_key": "RKLLM_RUNTIME_VERSION",
                      "runtime_name": "librkllmrt"}},
}


def resolve_formats(entries: Optional[List[Union[str, Dict[str, Any], FormatVariables]]]) -> List[Dict[str, Any]]:
    """The declared formats as plain values: an entry is a format's values or the name of a preset (gguf takes the
    template's GGUF values with its default types)."""
    out: List[Dict[str, Any]] = []
    for entry in entries or []:
        if isinstance(entry, FormatVariables):
            out.append(entry.model_dump(exclude_none=True))
        elif isinstance(entry, str):
            name = entry.strip().lower()
            if name == "gguf":
                out.append(gguf_format(["Q4_K_M", "Q4_0", "Q5_K_M", "Q6_K", "Q8_0", "F16"]))
            elif name in PRESETS:
                out.append(dict(PRESETS[name]))
            else:
                raise ValueError(f"formats: '{entry[:40]}' is no preset (gguf, {', '.join(PRESETS)}); give the "
                                 "format's values instead")
        elif isinstance(entry, dict):
            out.append(dict(entry))
        else:
            raise ValueError("formats: each entry is a format's values or a preset name")
    return out
