from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel


class Question(BaseModel):
    id: str
    category: str
    question: str
    cao: str | None = None
    notes: str | None = None


def load_questions(directory: str | Path = "questions") -> list[Question]:
    path = Path(directory)
    if not path.exists():
        raise FileNotFoundError(f"Question directory not found: {path}")

    questions: list[Question] = []
    seen_ids: set[str] = set()
    for yaml_file in sorted(path.glob("*.yaml")):
        data = yaml.safe_load(yaml_file.read_text(encoding="utf-8"))
        category = data["category"]
        for item in data.get("questions", []):
            q = Question(
                id=item["id"],
                category=category,
                question=item["question"],
                cao=item.get("cao"),
                notes=item.get("notes"),
            )
            if q.id in seen_ids:
                raise ValueError(f"Duplicate question id: {q.id} in {yaml_file}")
            seen_ids.add(q.id)
            questions.append(q)
    return questions


def filter_questions(
    questions: list[Question],
    *,
    category: str | None = None,
    limit: int | None = None,
) -> list[Question]:
    result = questions
    if category:
        needle = category.lower()
        result = [q for q in result if q.category.lower() == needle]
    if limit:
        result = result[:limit]
    return result
