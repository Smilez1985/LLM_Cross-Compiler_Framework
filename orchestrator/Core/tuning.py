#!/usr/bin/env python3
"""
Auto-Tuning: which quantization of a model, and whether with an importance matrix, gives the best quality that still
fits the board, measured instead of guessed (DESIGN "Targets, hardware and templates", the row "Auto-Tuning").

The whole rule in one place, Qt-free and without the build engine, so the build service, the build engine, the CLI,
the Auto-Tuning tab and the AI tools share it:

- plan_candidates: the board profile's recommended types (in its order, as far as the format offers them) whose memory
  estimate fits, is tight or unknown, plus the person's own types whatever their estimate (nothing is refused); without
  a profile DEFAULT_TYPES; at most MAX_CANDIDATES. A type below 5 bits per weight is measured with the importance
  matrix (build_defaults' rule); imatrix "both" measures those types also without one.
- reference_type: the F16, or a Q8_0 made from it when the F16's weights do not fit into the tight share of this
  computer's memory.
- logits_bytes and disk_need: what the run puts on disk (the F16, the Q8_0 reference, the logits file, the largest
  candidate), checked by the disk rule before the start.
- perplexity_args: the one KLD invocation of llama-perplexity, for Ditto's measurement and mirrored by tune.sh.
- read_results / parse_statistics: the tuning job's files (the runtime layer's tune.sh) into numbers; llama-perplexity's
  output is untrusted text, and only numbers are taken from it.
- choose: the choice rule. quality_verdict: the KLD verdict the Ditto rows reuse (KLD_GOOD, KLD_FLOOR, SPEED_FLOOR).
- make_report, with_speed, report_lines, ai_facts: the report (llm-framework.tuning-report/1), the measured board
  speeds merged in whenever it is shown, the person's lines and the AI's facts (numbers and words, never a path).
"""

import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from orchestrator.utils.said import Number, joined, pack, said_of, say, unpack

SCHEMA = "llm-framework.tuning-report/1"
REPORT_FILE = "tuning_report.json"
KIND = "tuning"                 # build_info.json "kind" of a tuning run (no model file)
RESULTS_FOLDER = "tuning"       # tune.sh's results in the tuning job's output folder

# The thresholds (DESIGN, the row "Start thresholds for Ditto's local model"): a KLD up to KLD_GOOD is good, up to
# KLD_FLOOR usable (the quality floor of the choice rule), above it below the floor; a measured speed below SPEED_FLOOR
# tokens per second is not recommended.
KLD_GOOD = 0.05
KLD_FLOOR = 0.10
SPEED_FLOOR = 8.0

# The cost of a run: llama-perplexity's own context, 16 chunks (16 x 255 scored tokens) by default
CTX_DEFAULT = 512
CTX_CHOICES = (256, 512, 1024)
CHUNKS_DEFAULT = 16
CHUNKS_MIN = 4
CHUNKS_MAX = 48
MAX_CANDIDATES = 8
DEFAULT_TYPES = ("Q8_0", "Q6_K", "Q5_K_M", "Q4_K_M", "IQ4_XS", "Q4_0")
IMATRIX_MODES = ("auto", "both")
REFERENCES = ("F16", "Q8_0")
# Verdicts of the memory estimate a candidate may have without the person naming it
FITTING = ("fits", "tight", "unknown")
GIB = 1024 ** 3


class TuningError(ValueError):
    """A tuning run that cannot be planned; the message says why and what to do."""


# --- the candidates --------------------------------------------------------------------------------------------------

@dataclass
class Candidate:
    """One type to measure. `origin`: board (the profile recommends it), yours (the person named it) or default.
    `estimate`: the memory estimate's verdict and numbers on the board (state, need_mib, ram_mib, weights_bytes)."""
    quantization: str
    imatrix: bool
    origin: str = "board"
    estimate: Dict[str, Any] = field(default_factory=dict)
    note: str = ""
    # a per-tensor recipe (Core/tensor_types.py, canonical entries): measured like any type (the row "Large models")
    tensor_types: List[str] = field(default_factory=list)

    @property
    def tensor_id(self) -> str:
        """The short id of the per-tensor types (tune.sh's TUNE_TT_<id>, the label's +<id>); "" without them."""
        if not self.tensor_types:
            return ""
        import hashlib
        return hashlib.sha256(" ".join(self.tensor_types).encode("utf-8")).hexdigest()[:8]

    @property
    def label(self) -> str:
        base = f"{self.quantization}-imatrix" if self.imatrix else self.quantization
        return f"{base}+{self.tensor_id}" if self.tensor_types else base

    @property
    def spec(self) -> str:
        """The candidate as tune.sh reads it (TUNE_CANDIDATES): TYPE:i with the importance matrix, TYPE:- without,
        then :ID for its per-tensor types (TUNE_TT_ID)."""
        spec = f"{self.quantization}:{'i' if self.imatrix else '-'}"
        return f"{spec}:{self.tensor_id}" if self.tensor_types else spec

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _estimate_dict(est: Any) -> Dict[str, Any]:
    if est is None:
        return {"state": "unknown", "reason": "no board"}
    out = {"state": getattr(est, "state", "unknown")}
    for key in ("need_mib", "ram_mib", "weights_bytes", "reason"):
        value = getattr(est, key, None)
        if value not in (None, ""):
            out[key] = value
    code = getattr(est, "reason_code", "")
    if code and out.get("reason"):   # the estimate's own sentence, which a window shows in its language
        out["reason"] = say(f"mem.reason.{code}", board=getattr(est, "board", ""))
    return out


def parse_recipe(text: str) -> Tuple[str, List[str]]:
    """A per-tensor candidate as the person writes it, TYPE+PATTERN=TYPE,PATTERN=TYPE: (the base type, the canonical
    entries); TuningError when it is not one."""
    from orchestrator.Core.tensor_types import TensorTypeError, normalize
    base, sep, rest = str(text or "").strip().partition("+")
    if not sep or not base.strip() or not rest.strip():
        raise TuningError(say("tune.no_recipe", text=text))
    try:
        entries = normalize([rest])
    except TensorTypeError as e:
        raise TuningError(said_of(e)) from None
    return base.strip(), entries


def plan_candidates(*, offered: Sequence[str], recommended: Sequence[str], yours: Sequence[str],
                    estimate_for: Callable[[str, bool], Any], reads_imatrix: Callable[[str], bool],
                    imatrix: str = "auto",
                    recipes: Sequence[Tuple[str, List[str]]] = ()) -> Tuple[List[Candidate], List[str]]:
    """(candidates, notes). `offered`: the types the target's gguf format offers; `recommended`: the board profile's
    order (empty without a profile: DEFAULT_TYPES); `yours`: the person's own types, always measured (a type the format
    does not offer is a TuningError, never left out silently); `estimate_for(type, imatrix)`: the memory estimate
    (MemoryEstimate or None); `reads_imatrix(type)`: whether a build of the type gets the importance matrix by default;
    `imatrix`: auto (that rule) or both (those types with and without)."""
    if imatrix not in IMATRIX_MODES:
        raise TuningError(say("tune.matrix_choice", known=', '.join(IMATRIX_MODES)))
    by_fold = {str(q).casefold(): str(q) for q in offered}
    notes: List[str] = []
    wanted: List[Tuple[str, str]] = []
    for q in yours:
        name = by_fold.get(str(q).strip().casefold())
        if name is None:
            raise TuningError(say("tune.no_type", type=q, known=', '.join(offered)))
        wanted.append((name, "yours"))
    source = [q for q in recommended if q.casefold() in by_fold] or [q for q in DEFAULT_TYPES if q.casefold() in by_fold]
    origin = "board" if any(q.casefold() in by_fold for q in recommended) else "default"
    for q in source:
        wanted.append((by_fold[q.casefold()], origin))
    out: List[Candidate] = []
    seen = set()
    for name, how in wanted:
        modes = [reads_imatrix(name)]
        if imatrix == "both" and modes[0]:
            modes.append(False)
        for with_matrix in modes:
            key = (name, with_matrix)
            if key in seen:
                continue
            est = _estimate_dict(estimate_for(name, with_matrix))
            state = est.get("state", "unknown")
            if how != "yours" and state not in FITTING:
                notes.append(say("tune.left_out", type=name, need=est.get('need_mib', '?'),
                                 ram=est.get('ram_mib', '?')))
                seen.add(key)
                continue
            note = ""
            if state == "tight":
                note = say("tune.tight")
            elif state == "does_not_fit":
                note = say("tune.too_big_yours")
            elif state == "unknown":
                note = say("tune.unknown", why=est.get("reason") or say("tune.no_numbers"))
            seen.add(key)
            out.append(Candidate(name, with_matrix, how, est, note))
    # per-tensor recipes (`recipes`: (type, entries), parse_recipe): the person's, always measured, with the importance
    # matrix by the type's rule
    for q, entries in recipes:
        name = by_fold.get(str(q).strip().casefold())
        if name is None or name.upper() in ("F16", "BF16", "F32", "Q8_0"):
            raise TuningError(say("tune.no_quantize_type", type=q, known=', '.join(offered)))
        cand = Candidate(name, reads_imatrix(name), "yours", _estimate_dict(estimate_for(name, reads_imatrix(name))),
                         say("tune.per_tensor", types=", ".join(entries)), list(entries))
        if any(c.label == cand.label for c in out):
            continue
        out.insert(0, cand)
    if len(out) > MAX_CANDIDATES:
        dropped = [c.label for c in out[MAX_CANDIDATES:] if c.origin != "yours"]
        keep = [c for c in out if c.origin == "yours"]
        keep += [c for c in out if c.origin != "yours"][:max(0, MAX_CANDIDATES - len(keep))]
        out = [c for c in out if c in keep]
        if dropped:
            notes.append(say("tune.too_many", most=MAX_CANDIDATES, dropped=', '.join(dropped)))
    if not out:
        raise TuningError(say("tune.nothing"))
    return out, notes


# --- the reference and the cost --------------------------------------------------------------------------------------

def reference_type(f16_bytes: Optional[int], host_ram_mib: Optional[float]) -> Tuple[str, str]:
    """(F16 or Q8_0, why): the F16 when its weights fit into the tight share of this computer's memory (or either is
    unknown), else a Q8_0 made from it (its own distance from F16 is a thirtieth of KLD_GOOD in llama.cpp's tables)."""
    from orchestrator.Core.memory_estimate import TIGHT_SHARE
    if not f16_bytes or not host_ram_mib:
        return "F16", say("tune.f16_unknown")
    if f16_bytes / (1024 * 1024) <= host_ram_mib * TIGHT_SHARE:
        return "F16", say("tune.f16")
    return "Q8_0", say("tune.q8", size=Number(f"{f16_bytes / GIB:.1f}"), memory=Number(f"{host_ram_mib / 1024:.1f}"))


def logits_bytes(vocab: int, chunks: int, ctx: int) -> int:
    """The size of llama-perplexity's --kl-divergence-base file (tools/perplexity/perplexity.cpp at the pin): the
    magic and three numbers, the tokens of every chunk, and per chunk (ctx - 1 - ctx/2) rows of 2*((vocab+1)/2)+4
    16-bit values."""
    nv = 2 * ((int(vocab) + 1) // 2) + 4
    return 8 + 12 + int(chunks) * int(ctx) * 4 + int(chunks) * (int(ctx) - 1 - int(ctx) // 2) * nv * 2


def disk_need(*, f16_bytes: int, reference: str, vocab: Optional[int], chunks: int, ctx: int,
              largest_candidate: int) -> int:
    """Bytes the run puts on disk at once: the F16, the Q8_0 reference (about half of it), the logits, the largest
    candidate (each candidate is deleted after its measurement). Without a vocabulary 152,064 tokens are assumed (the
    largest common one)."""
    ref = int(f16_bytes * 34 / 64) if reference == "Q8_0" else 0
    return int(f16_bytes) + ref + logits_bytes(vocab or 152064, chunks, ctx) + int(largest_candidate)


def check_limits(chunks: int, ctx: int) -> None:
    if not CHUNKS_MIN <= int(chunks) <= CHUNKS_MAX:
        raise TuningError(say("tune.chunks", least=CHUNKS_MIN, most=CHUNKS_MAX, default=CHUNKS_DEFAULT))
    if int(ctx) not in CTX_CHOICES:
        raise TuningError(say("tune.context", known=', '.join(str(c) for c in CTX_CHOICES), default=CTX_DEFAULT))


@dataclass
class TuningPlan:
    """What a tuning run measures and with what: carried by the build request and the build configuration
    (BuildConfiguration.tuning, as as_dict) to the build engine, which hands env() to the tuning job."""
    candidates: List[Candidate]
    reference: str = "F16"
    reference_reason: str = ""
    chunks: int = CHUNKS_DEFAULT
    ctx: int = CTX_DEFAULT
    imatrix: str = "auto"
    disk_bytes: int = 0
    vocab: Optional[int] = None
    notes: List[str] = field(default_factory=list)
    model: str = ""
    board: str = ""
    target: str = ""

    @property
    def uses_imatrix(self) -> bool:
        return any(c.imatrix for c in self.candidates)

    def env(self) -> Dict[str, str]:
        env = {"TUNE_REFERENCE": self.reference, "TUNE_CANDIDATES": " ".join(c.spec for c in self.candidates),
               "TUNE_CHUNKS": str(int(self.chunks)), "TUNE_CTX": str(int(self.ctx))}
        for c in self.candidates:   # each per-tensor recipe's entries (tune.sh's TUNE_TT_<id>)
            if c.tensor_types:
                from orchestrator.Core.tensor_types import env_value
                env[f"TUNE_TT_{c.tensor_id}"] = env_value(c.tensor_types)
        return env

    def as_dict(self) -> Dict[str, Any]:
        out = asdict(self)
        out["candidates"] = [c.as_dict() for c in self.candidates]
        return out

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TuningPlan":
        values = dict(data)
        values["candidates"] = [Candidate(**c) for c in values.get("candidates") or []]
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in values.items() if k in known})

    def lines(self) -> List[str]:
        """The plan as the person and the AI's question see it (labels and numbers)."""
        names = [say("tune.noted", label=c.label, note=c.note) if c.note else c.label for c in self.candidates]
        out = [say("tune.candidates", names=joined(names, by="comma")),
               say("tune.reference", what=self.reference_reason or self.reference),
               say("tune.evaluation", chunks=self.chunks, ctx=self.ctx),
               say("tune.disk", size=Number(f"{self.disk_bytes / GIB:.1f}"))]
        return out + list(self.notes)


# --- the results of the tuning job -----------------------------------------------------------------------------------

_NUM = r"([-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)"
_PATTERNS = {
    "kld": re.compile(r"^Mean\s+KLD:\s*" + _NUM + r"\s*±\s*" + _NUM, re.M),
    "top1": re.compile(r"^Same top p:\s*" + _NUM + r"\s*±\s*" + _NUM + r"\s*%", re.M),
    "ppl": re.compile(r"^Mean PPL\(Q\)\s*:\s*" + _NUM + r"\s*±\s*" + _NUM, re.M),
    "ppl_base": re.compile(r"^Mean PPL\(base\)\s*:\s*" + _NUM + r"\s*±\s*" + _NUM, re.M),
    "ppl_ratio": re.compile(r"^Mean PPL\(Q\)/PPL\(base\)\s*:\s*" + _NUM + r"\s*±\s*" + _NUM, re.M),
    "final": re.compile(r"Final estimate:\s*PPL\s*=\s*" + _NUM + r"(?:\s*\+/-\s*" + _NUM + r")?"),
    "chunks": re.compile(r"(?:computing over|calculating perplexity over)\s+(\d+)\s+chunks"),
}


def perplexity_args(*, model: str, ctx: int, chunks: int, logits: str, text: Optional[str] = None) -> List[str]:
    """The one KLD invocation of llama-perplexity (its arguments after the program): with `text` the reference pass
    (--kl-divergence-base records the logits of `model` on `text` in `logits`), without it the comparison pass (`model`
    against the recorded logits, whose file also holds the tokens). Ditto's measurement (evals/tier_check.py) runs
    these; the runtime layer's tune.sh, which runs in the build container without Python, has the same in its function
    perplexity_pass, and a test keeps the two the same.

    The batch is the context (`-b`), so every batch holds one sequence: with llama-perplexity's default (a batch of
    2048 holding four chunks of 512) a hybrid model with recurrent layers (Qwen3.5 at the pin b11429) gives garbage
    from the second chunk on (measured: a perplexity of 9146 instead of 27.8, NaN for its Q8_0), while a transformer
    gives the same numbers either way."""
    args = ["-m", str(model)]
    if text is not None:
        args += ["-f", str(text)]
    args += ["-c", str(int(ctx)), "-b", str(int(ctx)), "--chunks", str(int(chunks)), "--kl-divergence-base",
             str(logits)]
    if text is None:
        args.append("--kl-divergence")
    return args


def _finite(value: str) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def parse_statistics(text: str) -> Dict[str, Any]:
    """The numbers of llama-perplexity's statistics (its --kl-divergence summary, or the final estimate of a
    --kl-divergence-base run): kld and kld_unc, top1 and top1_unc (percent), ppl, ppl_base, ppl_ratio, chunks. Only
    numbers are kept; text is never carried on."""
    out: Dict[str, Any] = {}
    for key, pattern in _PATTERNS.items():
        match = pattern.search(text or "")
        if not match:
            continue
        if key == "chunks":
            out["chunks"] = int(match.group(1))
            continue
        value = _finite(match.group(1))
        if value is None:
            continue
        out[key] = value
        unc = match.group(2) if match.lastindex and match.lastindex >= 2 else None
        if unc is not None and _finite(unc) is not None:
            out[f"{key}_unc"] = _finite(unc)
    if "final" in out:
        out["ppl_reference"] = out.pop("final")
        out.pop("final_unc", None)
    return out


def _info(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")[:4096]
    except OSError:
        return values
    for line in text.splitlines():
        key, _, value = line.partition(" ")
        if re.fullmatch(r"[a-z_]{1,20}", key):
            values[key] = value.strip()[:128]
    return values


def _int(value: Any) -> int:
    try:
        return max(0, int(str(value).strip()))
    except (TypeError, ValueError):
        return 0


def read_results(folder: Path, plan: TuningPlan) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """(reference, rows) from tune.sh's results folder: one row per candidate of the plan, in its order; a candidate
    without results is "not_measured", one whose output has no KLD "measure_failed"."""
    folder = Path(folder)
    ref_info = _info(folder / "reference.info")
    reference = {"type": ref_info.get("type") or plan.reference, "bytes": _int(ref_info.get("bytes")),
                 "logits_bytes": _int(ref_info.get("logits_bytes")), "seconds": _int(ref_info.get("seconds"))}
    try:
        reference.update(parse_statistics((folder / "reference.log").read_text(encoding="utf-8", errors="replace")))
    except OSError:
        pass
    rows: List[Dict[str, Any]] = []
    for cand in plan.candidates:
        info = _info(folder / f"{cand.label}.info")
        row: Dict[str, Any] = {"quantization": cand.quantization, "imatrix": cand.imatrix, "label": cand.label,
                               "origin": cand.origin, "estimate": dict(cand.estimate), "note": cand.note}
        if cand.tensor_types:
            row["tensor_types"] = list(cand.tensor_types)
        if not info:
            row["status"] = "not_measured"
            rows.append(row)
            continue
        row.update({"bytes": _int(info.get("bytes")), "seconds": _int(info.get("seconds")),
                    "status": info.get("status") if info.get("status") in ("done", "quantize_failed", "measure_failed")
                    else "measure_failed"})
        try:
            stats = parse_statistics((folder / f"{cand.label}.log").read_text(encoding="utf-8", errors="replace"))
        except OSError:
            stats = {}
        row.update({k: v for k, v in stats.items() if k != "ppl_reference"})
        if row["status"] == "done" and "kld" not in row:
            row["status"] = "measure_failed"   # llama-perplexity ends with 0 even when it could not compare
        if row["status"] == "done":
            row["verdict"] = quality_verdict(row["kld"])
        rows.append(row)
    return reference, rows


# --- the choice rule -------------------------------------------------------------------------------------------------

def quality_verdict(kld: Optional[float]) -> str:
    """good (up to KLD_GOOD), usable (up to KLD_FLOOR), below_floor, or unknown (not measured)."""
    if kld is None:
        return "unknown"
    if kld <= KLD_GOOD:
        return "good"
    return "usable" if kld <= KLD_FLOOR else "below_floor"


@dataclass
class Choice:
    """The recommendation (None when no candidate qualifies), why, and the best measured candidate."""
    label: Optional[str]
    reason: str
    best_measured: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _verdict_word(kld: Optional[float]) -> str:
    """quality_verdict in words."""
    return say(f"tune.verdict.{quality_verdict(kld)}")


def _fit_rank(row: Mapping[str, Any]) -> int:
    state = (row.get("estimate") or {}).get("state", "unknown")
    return {"fits": 0, "tight": 1, "unknown": 1}.get(state, 2)


def choose(rows: Iterable[Mapping[str, Any]], *, kld_floor: float = KLD_FLOOR,
           speed_floor: float = SPEED_FLOOR) -> Choice:
    """The choice rule: of the measured rows those that fit (none fits: tight or unknown; never one that does not fit)
    with a KLD at most `kld_floor` and, where a board speed was measured, at least `speed_floor` tokens per second; the
    lowest KLD wins, the smaller file when two are within their uncertainties. Only a recommendation: the person may
    build any measured type."""
    measured = [r for r in rows if r.get("status") == "done" and r.get("kld") is not None]
    if not measured:
        return Choice(None, say("tune.none_measured"))
    best = min(measured, key=lambda r: r["kld"])
    reasons = []
    eligible = []
    for r in measured:
        if _fit_rank(r) > 1:
            reasons.append(say("tune.out.memory", label=r["label"]))
            continue
        if r["kld"] > kld_floor:
            reasons.append(say("tune.out.quality", label=r["label"], kld=Number(f"{r['kld']:.4f}"),
                               floor=Number(kld_floor)))
            continue
        speed = r.get("tokens_s")
        if speed is not None and speed < speed_floor:
            reasons.append(say("tune.out.speed", label=r["label"], speed=Number(f"{speed:.1f}"),
                               floor=Number(f"{speed_floor:g}")))
            continue
        eligible.append(r)
    if not eligible:
        return Choice(None, say("tune.none_qualifies", why=joined(reasons, by="semicolon")), best["label"])
    rank = min(_fit_rank(r) for r in eligible)
    pool = [r for r in eligible if _fit_rank(r) == rank]
    top = min(pool, key=lambda r: r["kld"])
    margin = float(top.get("kld_unc") or 0)
    close = [r for r in pool if r["kld"] - top["kld"] <= margin + float(r.get("kld_unc") or 0)]
    pick = min(close, key=lambda r: (int(r.get("bytes") or 0) or math.inf, r["kld"]))
    why = [say("tune.best_fits" if rank == 0 else "tune.best_tight", label=pick["label"],
               kld=Number(f"{pick['kld']:.4f}"), verdict=_verdict_word(pick["kld"]))]
    if pick is not top:
        why.append(say("tune.larger", label=top["label"], kld=Number(f"{top['kld']:.4f}")))
    speed = pick.get("tokens_s")
    why.append(say("tune.speed", speed=Number(f"{speed:.1f}")) if speed is not None else say("tune.speed_unknown"))
    return Choice(pick["label"], say("tune.sentence", text=joined(why, by="semicolon")), best["label"])


# --- the report ------------------------------------------------------------------------------------------------------

def make_report(plan: TuningPlan, reference: Mapping[str, Any], rows: List[Dict[str, Any]], *,
                build_id: str, text_sha256: str, llama_cpp: Optional[str] = None,
                now: Optional[datetime] = None) -> Dict[str, Any]:
    """The report a tuning run writes next to its build_info.json."""
    choice = choose(rows)
    return {
        "schema": SCHEMA, "build_id": build_id,
        "created": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "model": plan.model, "target": plan.target, "board": plan.board,
        # `said` and `notes_said` (utils/said.py pack): the same sentences for a window in another language
        "reference": {**dict(reference), "reason": plan.reference_reason, "said": pack(plan.reference_reason)},
        "evaluation": {"text_sha256": text_sha256, "chunks": plan.chunks, "ctx": plan.ctx},
        "imatrix": plan.imatrix, "llama_cpp": llama_cpp,
        "thresholds": {"kld_good": KLD_GOOD, "kld_floor": KLD_FLOOR, "speed_floor": SPEED_FLOOR},
        "candidates": rows, "recommendation": choice.as_dict(), "notes": list(plan.notes),
        "notes_said": [pack(note) for note in plan.notes],
    }


def with_speed(report: Mapping[str, Any], measured: Iterable[Any]) -> Dict[str, Any]:
    """The report with tokens per second from the board tests (board_profiles.newest_measured rows: model, board,
    quantization, gen_ts) of its model and board, and the recommendation chosen again with them. Only measured
    numbers; a candidate without a row keeps none."""
    out = json.loads(json.dumps(report))
    board = str(out.get("board") or "").casefold()
    model = str(out.get("model") or "")
    speeds: Dict[str, float] = {}
    for row in measured:
        if str(getattr(row, "board", "")).casefold() == board and getattr(row, "model", None) == model \
                and getattr(row, "gen_ts", None) is not None:
            speeds.setdefault(str(row.quantization).casefold(), float(row.gen_ts))
    for cand in out.get("candidates") or []:
        speed = speeds.get(str(cand.get("quantization") or "").casefold())
        if speed is not None:
            cand["tokens_s"] = speed
        else:
            cand.pop("tokens_s", None)
    out["recommendation"] = choose(out.get("candidates") or []).as_dict()
    return out


def load_report(path: Path) -> Dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise TuningError(say("tune.no_report", name=Path(path).name))
    return data


def write_report(folder: Path, report: Mapping[str, Any]) -> Path:
    path = Path(folder) / REPORT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return path


def _mb(value: Any) -> str:
    return f"{int(value or 0) / (1024 * 1024):.0f} MB" if value else "-"


def row_text(row: Mapping[str, Any]) -> str:
    """One candidate as a line: label, size, estimate, KLD, top-1 agreement, speed."""
    est = row.get("estimate") or {}
    state = est.get("state") if est.get("state") in ("fits", "tight", "does_not_fit") else "unknown"
    memory = say(f"tune.memory.{state}")
    if row.get("status") != "done":
        status = row.get("status")
        known = status if status in ("quantize_failed", "measure_failed", "not_measured") else "other"
        return say("tune.row_failed", label=row.get("label"), what=say(f"tune.status.{known}"), memory=memory)
    speed = row.get("tokens_s")
    return say("tune.row", label=row["label"], size=_mb(row.get("bytes")), memory=memory,
               kld=Number(f"{row['kld']:.4f}"), unc=Number(f"{float(row.get('kld_unc') or 0):.4f}"),
               verdict=_verdict_word(row["kld"]), top1=Number(f"{float(row.get('top1') or 0):.1f}"),
               speed=say("tune.row_speed", speed=Number(f"{speed:.1f}")) if speed is not None
               else say("tune.row_no_speed"))


def report_lines(report: Mapping[str, Any]) -> List[str]:
    rec = report.get("recommendation") or {}
    ref = report.get("reference") or {}
    ev = report.get("evaluation") or {}
    lines: List[str] = [
        say("tune.report", model=report.get("model"), board=report.get("board") or report.get("target")),
        say("tune.report_reference", what=unpack(ref.get("said")) or ref.get("reason") or ref.get("type"),
            chunks=ev.get("chunks"), ctx=ev.get("ctx"))]
    lines += [say("tune.report_row", row=row_text(r)) for r in report.get("candidates") or []]
    if rec.get("label"):
        lines.append(say("tune.recommended", why=rec.get("reason")))
    else:
        best = say("tune.best_measured", label=rec["best_measured"]) if rec.get("best_measured") else ""
        lines.append(joined([say("tune.no_recommendation", why=rec.get("reason")), best]))
    if any(r.get("status") == "done" and r.get("tokens_s") is None for r in report.get("candidates") or []):
        lines.append(say("tune.how_speed"))
    notes = [unpack(kept) for kept in report.get("notes_said") or []]
    if len(notes) != len(report.get("notes") or []) or not all(notes):
        notes = list(report.get("notes") or [])
    lines += [say("tune.note", text=note) for note in notes]
    return lines


def ai_facts(report: Mapping[str, Any]) -> Dict[str, Any]:
    """Numbers and words for an AI caller, never a path."""
    rows = []
    for r in report.get("candidates") or []:
        rows.append({k: r.get(k) for k in ("label", "quantization", "imatrix", "status", "bytes", "kld", "kld_unc",
                                           "top1", "ppl_ratio", "tokens_s", "verdict", "tensor_types")
                     if r.get(k) is not None}
                    | {"memory": (r.get("estimate") or {}).get("state", "unknown")})
    return {"model": report.get("model"), "board": report.get("board"), "target": report.get("target"),
            "reference": (report.get("reference") or {}).get("type"), "candidates": rows,
            "recommendation": report.get("recommendation"), "thresholds": report.get("thresholds")}


def build_choice(report: Mapping[str, Any], label: Optional[str] = None) -> Tuple[str, bool]:
    """(quantization, imatrix) of the recommended candidate, or of `label` (any measured candidate: the person may pick
    every one). TuningError when there is none."""
    row = chosen_row(report, label)
    return str(row["quantization"]), bool(row.get("imatrix"))


def chosen_row(report: Mapping[str, Any], label: Optional[str] = None) -> Mapping[str, Any]:
    """The report's row of the recommended candidate, or of `label`: its type, importance matrix and per-tensor types
    (tensor_types) are what "Build the recommended" builds. TuningError when there is none."""
    wanted = label or (report.get("recommendation") or {}).get("label")
    if not wanted:
        raise TuningError(say("tune.no_choice"))
    for r in report.get("candidates") or []:
        if str(r.get("label")).casefold() == str(wanted).casefold():
            return r
    raise TuningError(say("tune.no_candidate", label=wanted))


__all__ = ["CHUNKS_DEFAULT", "CHUNKS_MAX", "CHUNKS_MIN", "CTX_CHOICES", "CTX_DEFAULT", "Candidate", "Choice",
           "DEFAULT_TYPES", "IMATRIX_MODES", "KIND", "KLD_FLOOR", "KLD_GOOD", "MAX_CANDIDATES", "REPORT_FILE",
           "RESULTS_FOLDER", "SCHEMA", "SPEED_FLOOR", "TuningError", "TuningPlan", "ai_facts", "build_choice", "chosen_row",
           "parse_recipe",
           "check_limits", "choose", "disk_need", "load_report", "logits_bytes", "make_report", "parse_statistics",
           "perplexity_args",
           "plan_candidates", "quality_verdict", "read_results", "reference_type", "report_lines", "row_text",
           "with_speed", "write_report"]
