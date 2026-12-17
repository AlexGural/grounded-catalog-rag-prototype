"""Compare two eval reports: what got better, what got worse, case by case.

    uv run python -m evals.compare evals/baselines/extraction-openai.json evals/results/<new>.json

A regression is a case that passed in most runs of the baseline and fails in most runs
of the candidate (majority vote, so one noisy run doesn't count). Exits with status 1 if
there are any, so the same command can gate a CI job or a pre-merge check.

Two reports are only comparable on the same dataset: if its hash differs, the overall
numbers moved partly because the questions changed, and the script says so.
"""

import argparse
import sys
from pathlib import Path

from evals.case_result import CaseResult
from evals.console import format_metric
from evals.eval_report import EvalReport


def regressions(baseline: EvalReport, candidate: EvalReport) -> list[tuple[CaseResult, CaseResult]]:
    return [
        (before, after)
        for before, after in _paired(baseline, candidate)
        if before.majority_pass and not after.majority_pass
    ]


def fixes(baseline: EvalReport, candidate: EvalReport) -> list[tuple[CaseResult, CaseResult]]:
    return [
        (before, after)
        for before, after in _paired(baseline, candidate)
        if not before.majority_pass and after.majority_pass
    ]


def _paired(baseline: EvalReport, candidate: EvalReport) -> list[tuple[CaseResult, CaseResult]]:
    before_by_id = {case.id: case for case in baseline.cases}

    return [(before_by_id[case.id], case) for case in candidate.cases if case.id in before_by_id]


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare a candidate eval report to a baseline.")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()

    baseline = EvalReport.load(args.baseline)
    candidate = EvalReport.load(args.candidate)
    if baseline.kind != candidate.kind:
        print(f"can't compare a {baseline.kind} report with a {candidate.kind} one")
        return 2

    print(f"\n=== {candidate.kind}: {args.baseline.name} -> {args.candidate.name} ===")
    if baseline.metadata.dataset_sha256 != candidate.metadata.dataset_sha256:
        print("WARNING: different dataset versions — overall numbers are not directly comparable;")
        print("         the per-case diff below only covers cases present in both.")

    changed_config = {
        key: (baseline.metadata.config.get(key), value)
        for key, value in candidate.metadata.config.items()
        if baseline.metadata.config.get(key) != value
    }
    for key, (old_value, new_value) in changed_config.items():
        print(f"config  {key}: {old_value} -> {new_value}")

    print("\nsummary")
    for key, after in candidate.summary.items():
        before = baseline.summary.get(key)
        delta = "" if before is None else _delta(key, after - before)
        before_text = "-" if before is None else format_metric(key, before)
        print(f"  {key:<24} {before_text:>9} -> {format_metric(key, after):>9}  {delta}")

    for name, values in candidate.breakdowns.items():
        moved = [
            (key, baseline.breakdowns.get(name, {}).get(key), value)
            for key, value in sorted(values.items())
        ]
        moved = [(key, before, after) for key, before, after in moved if before != after]
        if moved:
            print(f"\n{name} (changed only)")
            for key, before, after in moved:
                before_text = "-" if before is None else format_metric(key, before)
                print(f"  {key:<24} {before_text:>9} -> {format_metric(key, after):>9}")

    regressed = regressions(baseline, candidate)
    fixed = fixes(baseline, candidate)
    _print_cases("fixed", fixed)
    _print_cases("REGRESSED", regressed)
    if not regressed and not fixed:
        print("\nno case changed its majority verdict")

    return 1 if regressed else 0


def _print_cases(label: str, pairs: list[tuple[CaseResult, CaseResult]]) -> None:
    if not pairs:
        return
    print(f"\n{label} ({len(pairs)})")
    for before, after in pairs:
        print(
            f"  {after.id}: {before.passed_runs}/{before.total_runs} -> "
            f"{after.passed_runs}/{after.total_runs}"
        )
        for failure in after.failures:
            print(f"        - {failure}")


def _delta(key: str, difference: float) -> str:
    if abs(difference) < 1e-9:
        return ""
    sign = "+" if difference > 0 else "-"
    if "latency" in key:
        return f"{sign}{abs(difference):.0f} ms"
    if key.startswith("n_"):
        return f"{sign}{abs(difference):.0f}"

    return f"{sign}{abs(difference) * 100:.1f} pp"


if __name__ == "__main__":
    sys.exit(main())
