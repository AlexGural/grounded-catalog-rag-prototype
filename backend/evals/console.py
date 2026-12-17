"""Human-readable output for the eval CLIs (the JSON report is the machine-readable one)."""

from evals.eval_report import EvalReport

_PERCENT_KEYS_EXCLUDED = ("latency",)


def print_report(report: EvalReport, *, show_failures: bool = True) -> None:
    meta = report.metadata
    print(f"\n=== {report.kind} eval — {meta.dataset} ({meta.dataset_sha256}) ===")
    print("config: " + ", ".join(f"{key}={value}" for key, value in meta.config.items()))

    print("\nsummary")
    for key, value in report.summary.items():
        print(f"  {key:<24} {format_metric(key, value)}")

    for name, values in report.breakdowns.items():
        print(f"\n{name}")
        for key, value in sorted(values.items(), key=lambda item: item[1]):
            print(f"  {key:<24} {format_metric(key, value)}")

    failing = [case for case in report.cases if case.passed_runs < case.total_runs]
    if show_failures and failing:
        print(f"\nfailing or flaky cases ({len(failing)}) — read these: this is the error analysis")
        for case in sorted(failing, key=lambda c: c.pass_rate):
            print(f"  [{case.passed_runs}/{case.total_runs}] {case.id}  ({', '.join(case.tags)})")
            for failure in case.failures:
                print(f"        - {failure}")


def format_metric(key: str, value: float) -> str:
    if any(marker in key for marker in _PERCENT_KEYS_EXCLUDED):
        return f"{value:.0f} ms"
    if key.startswith("n_"):
        return f"{value:.0f}"

    return f"{value:.1%}"
