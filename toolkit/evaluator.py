"""Run paired prompt comparisons and write a Markdown benchmark report."""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from statistics import mean
from tempfile import NamedTemporaryFile
from textwrap import indent
from typing import Callable

from pydantic import BaseModel, TypeAdapter, ValidationError

from .client import (
    DEFAULT_MODEL,
    GenerationError,
    InvalidResponseError,
    generate_text,
    rate_limit_buffer,
    require_api_key,
)
from .workflows import (
    DebugResult,
    ResumeResult,
    SummaryResult,
    debug_code,
    optimize_resume_bullets,
    summarize_text,
)

REPORT_PATH = Path(__file__).resolve().parent.parent / "reports/prompt_evaluation_report.md"
RunPrompt = Callable[[], tuple[str | BaseModel, float]]


@dataclass(frozen=True)
class Case:
    group: str
    name: str
    schema: type[BaseModel]
    variants: tuple[tuple[str, RunPrompt], ...]


@dataclass(frozen=True)
class Measurement:
    case: Case
    variant: str
    valid_json: bool | None
    completeness: float | None
    richness: int | None
    seconds: float | None
    output: str = ""
    note: str = ""


def _cases() -> tuple[Case, ...]:
    resume = (
        "Built a Flask service that imports inventory CSVs. Added row validation "
        "and a rejected-row report. Imports handled 2,000 rows per run on a test dataset.",
        "Junior backend developer",
        "Python, Flask, CSV",
    )
    summary_inputs = (
        (
            "Queue retries",
            "A worker retries transient 503 responses twice with backoff. Each export "
            "stores its job ID before uploading, so a second attempt writes to the same "
            "object key. The team still needs an alert for failed final attempts.",
        ),
        (
            "Cache pilot",
            "A team piloted caching on one read-only dashboard endpoint. During the "
            "pilot, median response time dropped from 240 ms to 85 ms. Cached data "
            "can be 60 seconds old. The team will review freshness complaints before rollout.",
        ),
    )
    debug_inputs = (
        (
            "Mutable default",
            "def add_item(item, items=[]):\n    items.append(item)\n    return items\n",
            "Callers without an explicit list should receive a new list on every call.",
        ),
        (
            "Empty average",
            "def average(values):\n    return sum(values) / len(values)\n\n"
            "average([])  # ZeroDivisionError",
            "Return None for an empty list and the arithmetic mean for a nonempty list.",
        ),
    )

    cases = [
        Case(
            "Resume", "CSV import project", ResumeResult,
            (
                ("Zero-shot", partial(optimize_resume_bullets, *resume, few_shot=False)),
                ("Few-shot", partial(optimize_resume_bullets, *resume)),
            ),
        )
    ]
    for name, source in summary_inputs:
        cases.append(Case(
            "Summarization", name, SummaryResult,
            (
                ("v1", partial(generate_text, f"Summarize this: {source}", temperature=0.1)),
                ("v2", partial(summarize_text, source)),
            ),
        ))
    for name, code, context in debug_inputs:
        cases.append(Case(
            "Debugging", name, DebugResult,
            (
                ("v1", partial(
                    generate_text, f"Debug this Python code. {context}\n{code}", temperature=0.1
                )),
                ("v2", partial(debug_code, "Python", code, context)),
            ),
        ))
    return tuple(cases)


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"{value} is outside the JSON standard.")


def _score(raw: str, schema: type[BaseModel]) -> tuple[bool, float, int]:
    richness = min(len(re.findall(r"\w+", raw)), 80)
    try:
        data = json.loads(raw, parse_constant=_reject_json_constant)
    except ValueError:
        return False, 0.0, richness
    if not isinstance(data, dict):
        return True, 0.0, richness

    matched = 0
    content: set[str] = set()
    for value in data.values():
        items = value if isinstance(value, list) else [value]
        content.update(item.strip().casefold() for item in items if isinstance(item, str))
    for name, field in schema.model_fields.items():
        if name not in data:
            continue
        try:
            TypeAdapter(field.annotation).validate_python(data[name], strict=True)
        except ValidationError:
            continue
        matched += 1
    richness = min(sum(len(re.findall(r"\w+", item)) for item in content), 80)
    return True, matched / len(schema.model_fields), richness


def _measure(case: Case, variant: str, run: RunPrompt) -> Measurement:
    note = ""
    try:
        result, seconds = run()
        output = result if isinstance(result, str) else result.model_dump_json(indent=2)
    except InvalidResponseError as exc:
        output, seconds, note = exc.raw_text, exc.latency_seconds, str(exc)
    except GenerationError as exc:
        return Measurement(case, variant, None, None, None, None, note=str(exc))
    valid, completeness, richness = _score(output, case.schema)
    return Measurement(case, variant, valid, completeness, richness, seconds, output, note)


def _display(value: object, spec: str = "") -> str:
    return "n/a" if value is None else format(value, spec)


def _rows(results: list[Measurement]) -> list[tuple[str, ...]]:
    return [
        (
            row.case.group, row.case.name, row.variant,
            _display(row.valid_json), _display(row.completeness, ".0%"),
            _display(row.richness), _display(row.seconds, ".3f"),
            "Error" if row.note else "OK",
        )
        for row in results
    ]


_COLUMNS = ("Workflow", "Case", "Variant", "Valid JSON", "Completeness", "Richness", "Seconds", "Status")


def _write_report(results: list[Measurement], path: Path) -> None:
    table = [_COLUMNS, tuple("---" for _ in _COLUMNS), *_rows(results)]
    report = [
        "# Prompt evaluation report",
        "",
        f"Model: `{DEFAULT_MODEL}`  ",
        f"Run (UTC): {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}",
        "",
        "## Method",
        "",
        "- Each variant gets the same case input, model, and temperature (0.1).",
        "- The résumé pair shares the role, instructions, and schema. Only the few-shot variant includes examples.",
        "- v1 sends a plain-text task. v2 combines a role, delimiters, output constraints, and SDK schema enforcement.",
        "- Valid JSON requires the whole response to parse. Schema completeness is the percentage of expected fields present with the correct types.",
        "- Richness counts words in free-form text or unique string values in a JSON object, up to 80 words. Review the outputs separately for correctness.",
        "- Latency includes retry delays inside the request. The one-second pause between requests is excluded.",
        "- Valid structured responses are reserialized from their validated models. Invalid responses are scored from the original text. API failures are marked n/a.",
        "- These fixed examples use one run per variant. Compare the outputs before drawing conclusions about correctness.",
        "",
        "## Case results",
        "",
        *("| " + " | ".join(row) + " |" for row in table),
        "",
        "## Variant averages",
        "",
        "| Workflow | Variant | Responses | Valid JSON | Completeness | Richness | Seconds |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for group, variant in dict.fromkeys((row.case.group, row.variant) for row in results):
        attempts = [row for row in results if row.case.group == group and row.variant == variant]
        scored = [row for row in attempts if row.valid_json is not None]
        if scored:
            valid = f"{mean(bool(row.valid_json) for row in scored):.0%}"
            complete = f"{mean(row.completeness for row in scored if row.completeness is not None):.0%}"
            rich = f"{mean(row.richness for row in scored if row.richness is not None):.1f}"
            seconds = f"{mean(row.seconds for row in scored if row.seconds is not None):.3f}"
        else:
            valid = complete = rich = seconds = "n/a"
        report.append(
            f"| {group} | {variant} | {len(scored)}/{len(attempts)} | {valid} | {complete} | {rich} | {seconds} |"
        )

    report.extend(["", "## Outputs", ""])
    for row in results:
        report.extend([f"### {row.case.name} ({row.variant})", ""])
        if row.note:
            report.extend([row.note, ""])
        if row.output.strip():
            report.extend([indent(row.output, "    "), ""])

    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temp:
        temporary_path = Path(temp.name)
        try:
            temp.write("\n".join(report))
            temp.close()
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)


def run_evaluation(path: Path = REPORT_PATH) -> bool:
    """Write the benchmark and return whether all requests produced usable results."""
    require_api_key()
    results: list[Measurement] = []
    for case in _cases():
        for variant, run in case.variants:
            if results:
                rate_limit_buffer()
            results.append(_measure(case, variant, run))

    rows = [_COLUMNS, *_rows(results)]
    widths = [max(map(len, column)) for column in zip(*rows)]
    _write_report(results, path)
    for row in rows:
        print("  ".join(value.ljust(width) for value, width in zip(row, widths)).rstrip())
    print(f"\nReport written to {path}")
    return all(not row.note for row in results)
