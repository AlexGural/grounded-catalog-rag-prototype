from pathlib import Path

from pydantic import BaseModel

DATASETS_DIR = Path(__file__).resolve().parent / "datasets"


def load_jsonl[T: BaseModel](path: Path, model: type[T]) -> list[T]:
    """One case per line, validated on load: a typo in a label fails loudly, not as a 0 score."""

    cases = [
        model.model_validate_json(line) for line in path.read_text().splitlines() if line.strip()
    ]
    ids = [getattr(case, "id", None) for case in cases]
    duplicates = {case_id for case_id in ids if ids.count(case_id) > 1}
    if duplicates:
        raise ValueError(f"{path.name}: duplicate case ids {sorted(map(str, duplicates))}")

    return cases


def filter_by_tags[T: BaseModel](cases: list[T], tags: list[str]) -> list[T]:
    if not tags:
        return cases

    return [case for case in cases if set(getattr(case, "tags", ())) & set(tags)]
