"""Retrieval eval: given perfect filters, does search return the right experiences?

Each case in `datasets/retrieval.jsonl` holds hand-written filters (what extraction
*should* produce) and the titles that count as a correct answer. Scoring retrieval on
gold filters keeps its errors apart from extraction errors: if this eval is green and the
end-to-end result is wrong, the problem is upstream.

Metrics, over cases that have a correct answer:
  hit@1, hit@3  share of cases with a relevant title at rank 1 / in the top 3
  mrr           mean reciprocal rank: 1.0 if always first, 0.5 if always second, ...
and over negative cases (nonsense, off-domain): share that correctly returned nothing.

    uv run python -m evals.run_retrieval                       # threshold from .env
    uv run python -m evals.run_retrieval --thresholds 0.45 0.5 0.55 0.6 0.65

The second form is a threshold sweep: the same cases at each similarity cut-off, so the
value in `.env` is chosen from numbers (hit rate vs. false positives), not by eye.

Needs the stack's Postgres running with seeded data (`make up`).
"""

import argparse
import asyncio
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from app.domain.entities.experience import Experience
from app.domain.repositories.city_repository import CityRepository
from app.domain.repositories.experience_repository import ExperienceRepository
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.price import Price
from app.infrastructure.config import Settings
from evals.build_container import build_container
from evals.case_result import CaseResult
from evals.console import format_metric, print_report
from evals.datasets import DATASETS_DIR, filter_by_tags, load_jsonl
from evals.eval_report import EvalReport
from evals.eval_settings import EvalSettings, load_app_settings
from evals.retrieval_case import RetrievalCase
from evals.run_metadata import RunMetadata
from evals.scoring import first_relevant_rank, hit_at_k, reciprocal_rank

_RESULTS_DIR = Path(__file__).resolve().parent / "results"
_PASS_AT_K = 3


async def snapshot_for(
    case: RetrievalCase, city_repository: CityRepository
) -> ConversationSnapshot:
    """The state extraction would have produced, geocoded the same way production does."""

    city = await city_repository.find_by_name(case.location) if case.location else None

    return ConversationSnapshot(
        session_id="eval",
        semantic_query=case.semantic_query,
        category=case.category,
        location=case.location,
        date_from=case.date_from,
        date_to=case.date_to,
        max_price=Price(amount=Decimal(str(case.max_price)))
        if case.max_price is not None
        else None,
        reference_coordinates=city.coordinates if city else None,
        max_distance_km=case.max_distance_km,
        party_type=case.party_type,
    )


async def search(
    repository: ExperienceRepository,
    snapshot: ConversationSnapshot,
    embedding: list[float],
    *,
    limit: int,
) -> list[Experience]:
    # Same arguments `SearchExperiencesUseCase._search` passes — keep the two in step.
    return await repository.search(
        semantic_embedding=embedding,
        category=snapshot.category,
        location=snapshot.location,
        date_from=snapshot.date_from,
        date_to=snapshot.date_to,
        max_price=snapshot.max_price,
        reference_coordinates=snapshot.reference_coordinates,
        max_distance_km=snapshot.max_distance_km,
        has_semantic_intent=snapshot.has_semantic_intent,
        limit=limit,
    )


def score_case(case: RetrievalCase, titles: list[str]) -> tuple[CaseResult, int | None]:
    """A positive case passes with a relevant title in the top 3; a negative one, when empty."""

    rank = first_relevant_rank(titles, case.relevant)
    if case.relevant:
        passed = hit_at_k(rank, _PASS_AT_K)
        failure = f"no relevant title in top {_PASS_AT_K} (first at rank {rank})"
    else:
        passed = not titles
        failure = "expected no results"

    result = CaseResult(
        id=case.id,
        tags=case.tags,
        passed_runs=int(passed),
        total_runs=1,
        failures=() if passed else (failure,),
        outputs=(" > ".join(titles) or "(no results)",),
    )

    return result, rank


def build_report(
    cases: list[RetrievalCase],
    titles_by_case: dict[str, list[str]],
    metadata: RunMetadata,
) -> EvalReport:
    scored = [(case, *score_case(case, titles_by_case[case.id])) for case in cases]
    positive_ranks = [rank for case, _, rank in scored if case.relevant]
    negatives = [result for case, result, _ in scored if not case.relevant]
    results = [result for _, result, _ in scored]

    tag_totals: Counter[str] = Counter()
    tag_passes: Counter[str] = Counter()
    for result in results:
        for tag in result.tags:
            tag_totals[tag] += 1
            tag_passes[tag] += result.passed_runs

    summary = {
        "n_cases": float(len(cases)),
        "pass_rate": _mean([float(result.passed_runs) for result in results]),
        "hit@1": _mean([float(hit_at_k(rank, 1)) for rank in positive_ranks]),
        "hit@3": _mean([float(hit_at_k(rank, 3)) for rank in positive_ranks]),
        "mrr": _mean([reciprocal_rank(rank) for rank in positive_ranks]),
        "negative_accuracy": _mean([float(result.passed_runs) for result in negatives]),
    }

    return EvalReport(
        kind="retrieval",
        metadata=metadata,
        summary=summary,
        breakdowns={
            "by_tag": {tag: tag_passes[tag] / tag_totals[tag] for tag in sorted(tag_totals)}
        },
        cases=tuple(results),
    )


async def main() -> None:
    args = _parse_args()
    settings = load_app_settings()
    thresholds: list[float] = args.thresholds or [settings.semantic_distance_threshold]

    container = build_container(settings, database_url=EvalSettings().eval_database_url)
    city_repository = container.city_repository()
    embedding_service = container.embedding_service()
    cases = filter_by_tags(load_jsonl(args.dataset, RetrievalCase), args.tag)

    # Embeddings don't depend on the threshold: compute once, reuse across the sweep.
    snapshots = {case.id: await snapshot_for(case, city_repository) for case in cases}
    embeddings = {
        case.id: await embedding_service.embed(snapshots[case.id].effective_query(case.message))
        for case in cases
    }

    reports: list[EvalReport] = []
    for threshold in thresholds:
        container.config.semantic_distance_threshold.from_value(threshold)
        repository = container.experience_repository()
        titles_by_case = {
            case.id: [
                experience.title
                for experience in await search(
                    repository,
                    snapshots[case.id],
                    embeddings[case.id],
                    limit=settings.search_result_limit,
                )
            ]
            for case in cases
        }
        report = build_report(cases, titles_by_case, _metadata(args, settings, threshold))
        reports.append(report)

        out = _RESULTS_DIR / f"retrieval-t{threshold:g}-{datetime.now(UTC):%Y%m%d-%H%M%S}.json"
        report.save(out)
        if len(thresholds) == 1:
            print_report(report)
            print(f"\nreport written to {out}")

    if len(thresholds) > 1:
        _print_sweep(thresholds, reports)

    await container.engine().dispose()


def _print_sweep(thresholds: list[float], reports: list[EvalReport]) -> None:
    keys = ["pass_rate", "hit@1", "hit@3", "mrr", "negative_accuracy"]
    print("\nthreshold sweep (cosine distance cut-off; lower = stricter)")
    print("  " + "threshold".ljust(11) + "".join(key.rjust(19) for key in keys))
    for threshold, report in zip(thresholds, reports, strict=True):
        cells = "".join(format_metric(key, report.summary[key]).rjust(19) for key in keys)
        print(f"  {threshold:<11g}{cells}")
    print("\nfull per-threshold reports are in evals/results/")


def _metadata(args: argparse.Namespace, settings: Settings, threshold: float) -> RunMetadata:
    return RunMetadata.collect(
        dataset=args.dataset,
        config={
            "embedding_model": settings.embedding_model_name,
            "semantic_distance_threshold": f"{threshold:g}",
            "search_result_limit": str(settings.search_result_limit),
            "nearest_fallback_max_km": f"{settings.nearest_fallback_max_km:g}",
            "tags": ",".join(args.tag) or "all",
        },
    )


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument("--dataset", type=Path, default=DATASETS_DIR / "retrieval.jsonl")
    parser.add_argument("--thresholds", type=float, nargs="+", default=None)
    parser.add_argument("--tag", action="append", default=[], help="only cases with this tag")
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(main())
