"""Extraction eval: does the LLM turn a conversation into the right filters?

Runs every labelled conversation in `datasets/extraction.jsonl` through the real
extraction service (the production prompt, model and Pydantic validation, wired by the
production DI container) and scores the resulting filter state field by field.

Each case runs several times (`--repeats`), because the same prompt at temperature 0 can
still answer differently, and a case that passes 2 runs out of 3 is a finding of its own.

    uv run python -m evals.run_extraction                  # provider from .env
    uv run python -m evals.run_extraction --provider replicate --repeats 5
    uv run python -m evals.run_extraction --tag multi_turn --tag typo

Needs only the LLM provider's API key, no database: city names are looked up in the
seed JSON (see `SeedCityRepository`).
"""

import argparse
import asyncio
import json
import time
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

from dependency_injector import providers

from app.domain.exceptions.invalid_llm_output_error import InvalidLLMOutputError
from app.domain.exceptions.llm_unavailable_error import LLMUnavailableError
from app.domain.services.structured_extraction_interface import StructuredExtractionInterface
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.infrastructure.llm.prompts import EXTRACTION_SYSTEM_PROMPT_TEMPLATE
from evals.build_container import build_container
from evals.case_result import CaseResult
from evals.console import print_report
from evals.datasets import DATASETS_DIR, filter_by_tags, load_jsonl
from evals.eval_report import EvalReport
from evals.eval_settings import EvalSettings, load_app_settings
from evals.extraction_case import SCORED_FIELDS, ExtractionCase
from evals.extraction_run import ExtractionRun
from evals.run_metadata import RunMetadata, sha256_of
from evals.scoring import percentile, score_extraction
from evals.seed_city_repository import SeedCityRepository

_RESULTS_DIR = Path(__file__).resolve().parent / "results"
# The date the dataset's relative-date labels ("this weekend", "next June") were written for.
# The extractor's clock is pinned to it, so those cases don't start failing as time passes.
DATASET_AS_OF = date(2026, 12, 16)


async def run_case_once(
    service: StructuredExtractionInterface,
    case: ExtractionCase,
    *,
    history_turns: int,
) -> ExtractionRun:
    """Replays the conversation turn by turn, exactly as the use-cases feed the extractor."""

    session_id = f"eval-{uuid4()}"
    snapshot: ConversationSnapshot | None = None
    started = time.perf_counter()

    try:
        for turn in case.turns:
            snapshot = await service.extract(
                session_id=session_id,
                user_message=turn.user,
                prior_snapshot=snapshot,
            )
            if turn.assistant is not None:
                snapshot = snapshot.with_reply(
                    user_message=turn.user,
                    assistant_reply=turn.assistant,
                    max_history_turns=history_turns,
                )
    except LLMUnavailableError:
        # An outage says nothing about the model: abort the run, don't score it as a miss.
        raise
    except InvalidLLMOutputError as exc:
        latency_ms = (time.perf_counter() - started) * 1000

        return ExtractionRun(
            passed=case.accept_invalid_output,
            latency_ms=latency_ms,
            verdicts=(),
            output=f"rejected by schema: {exc.reason[:160]}",
            invalid_output=True,
        )

    latency_ms = (time.perf_counter() - started) * 1000
    assert snapshot is not None  # `turns` has min_length=1, so the loop ran at least once
    verdicts = score_extraction(case, snapshot)

    return ExtractionRun(
        passed=all(verdict.passed for verdict in verdicts),
        latency_ms=latency_ms,
        verdicts=verdicts,
        output=json.dumps(snapshot.known_filters(), ensure_ascii=False, sort_keys=True),
    )


def summarize_case(case: ExtractionCase, runs: list[ExtractionRun]) -> CaseResult:
    failures: Counter[str] = Counter()
    for run in runs:
        if run.invalid_output and not run.passed:
            failures[run.output] += 1
        for verdict in run.verdicts:
            if not verdict.passed:
                failures[
                    f"{verdict.field}: expected {verdict.expected!r}, got {verdict.actual!r}"
                ] += 1
    outputs = Counter(run.output for run in runs)

    return CaseResult(
        id=case.id,
        tags=case.tags,
        passed_runs=sum(run.passed for run in runs),
        total_runs=len(runs),
        failures=tuple(f"{text}  ({count}/{len(runs)})" for text, count in failures.most_common()),
        outputs=tuple(f"{text}  ({count}/{len(runs)})" for text, count in outputs.most_common()),
    )


def build_report(
    cases: list[ExtractionCase],
    runs_by_case: dict[str, list[ExtractionRun]],
    metadata: RunMetadata,
) -> EvalReport:
    results = [summarize_case(case, runs_by_case[case.id]) for case in cases]
    all_runs = [run for runs in runs_by_case.values() for run in runs]

    field_totals: Counter[str] = Counter()
    field_passes: Counter[str] = Counter()
    for run in all_runs:
        for verdict in run.verdicts:
            field_totals[verdict.field] += 1
            field_passes[verdict.field] += verdict.passed

    tag_totals: Counter[str] = Counter()
    tag_passes: Counter[str] = Counter()
    for case in cases:
        for tag in case.tags:
            for run in runs_by_case[case.id]:
                tag_totals[tag] += 1
                tag_passes[tag] += run.passed

    latencies = [
        run.latency_ms / len(case.turns) for case in cases for run in runs_by_case[case.id]
    ]
    summary = {
        "n_cases": float(len(cases)),
        "n_runs": float(len(all_runs)),
        # Share of individual runs that passed every scored field.
        "pass_rate": _ratio(sum(run.passed for run in all_runs), len(all_runs)),
        # Share of cases that passed in every run: what a user can rely on.
        "stable_pass_rate": _ratio(
            sum(r.passed_runs == r.total_runs for r in results), len(results)
        ),
        "flaky_case_rate": _ratio(sum(r.flaky for r in results), len(results)),
        # Schema rejections, wanted or not: a rising number means the prompt is losing the model.
        "invalid_output_rate": _ratio(sum(run.invalid_output for run in all_runs), len(all_runs)),
        "latency_p50_per_turn": percentile(latencies, 50),
        "latency_p95_per_turn": percentile(latencies, 95),
    }
    breakdowns = {
        # Accuracy per field, over runs where the output passed the schema.
        "by_field": {
            field: _ratio(field_passes[field], field_totals[field])
            for field in SCORED_FIELDS
            if field_totals[field]
        },
        "by_tag": {tag: _ratio(tag_passes[tag], tag_totals[tag]) for tag in sorted(tag_totals)},
    }

    return EvalReport(
        kind="extraction",
        metadata=metadata,
        summary=summary,
        breakdowns=breakdowns,
        cases=tuple(results),
    )


async def main() -> None:
    args = _parse_args()
    settings = load_app_settings()
    if args.provider:
        settings = settings.model_copy(update={"llm_provider": args.provider})

    container = build_container(settings, database_url=EvalSettings().eval_database_url)
    container.city_repository.override(providers.Object(SeedCityRepository()))
    container.today.override(providers.Object(lambda: args.as_of))
    service: StructuredExtractionInterface = container.extraction_service()

    cases = filter_by_tags(load_jsonl(args.dataset, ExtractionCase), args.tag)
    semaphore = asyncio.Semaphore(args.concurrency)

    async def limited(case: ExtractionCase) -> ExtractionRun:
        async with semaphore:
            return await run_case_once(
                service, case, history_turns=settings.conversation_history_turns
            )

    try:
        runs = await asyncio.gather(*(limited(case) for case in cases for _ in range(args.repeats)))
    except LLMUnavailableError as exc:
        print(f"\nprovider unavailable, eval aborted, no report written:\n  {exc.reason[:300]}")
        raise SystemExit(2) from exc
    runs_by_case: dict[str, list[ExtractionRun]] = {case.id: [] for case in cases}
    for index, run in enumerate(runs):
        runs_by_case[cases[index // args.repeats].id].append(run)

    model = (
        settings.openai_model
        if settings.llm_provider == "openai"
        else settings.replicate_generation_model
    )
    metadata = RunMetadata.collect(
        dataset=args.dataset,
        config={
            "provider": settings.llm_provider,
            "model": model,
            "prompt_sha256": sha256_of(EXTRACTION_SYSTEM_PROMPT_TEMPLATE),
            "repeats": str(args.repeats),
            "as_of": args.as_of.isoformat(),
            "tags": ",".join(args.tag) or "all",
        },
    )
    report = build_report(cases, runs_by_case, metadata)
    print_report(report)

    out = args.out or _RESULTS_DIR / (
        f"extraction-{settings.llm_provider}-{datetime.now(UTC):%Y%m%d-%H%M%S}.json"
    )
    report.save(out)
    print(f"\nreport written to {out}")


def _ratio(numerator: int | float, denominator: int | float) -> float:
    return numerator / denominator if denominator else 0.0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument("--dataset", type=Path, default=DATASETS_DIR / "extraction.jsonl")
    parser.add_argument("--provider", choices=["openai", "replicate"], default=None)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--tag", action="append", default=[], help="only cases with this tag")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--as-of", type=date.fromisoformat, default=DATASET_AS_OF)
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(main())
