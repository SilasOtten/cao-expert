from pathlib import Path

import pytest

from cao_eval.dataset import filter_questions, load_questions

QUESTIONS_DIR = Path(__file__).parent.parent / "questions"


def test_load_questions_reads_all_yamls():
    questions = load_questions(QUESTIONS_DIR)
    categories = {q.category for q in questions}
    assert categories == {
        "Loon",
        "Vakantie",
        "Opzegtermijn",
        "Ziekte",
        "Overuren",
        "Pensioen",
        "Proeftijd",
        "Reiskosten",
    }
    assert len(questions) >= 40


def test_question_ids_unique():
    questions = load_questions(QUESTIONS_DIR)
    ids = [q.id for q in questions]
    assert len(ids) == len(set(ids))


def test_filter_by_category():
    questions = load_questions(QUESTIONS_DIR)
    only_vak = filter_questions(questions, category="Vakantie")
    assert all(q.category == "Vakantie" for q in only_vak)
    assert len(only_vak) > 0


def test_filter_limit():
    questions = load_questions(QUESTIONS_DIR)
    limited = filter_questions(questions, limit=3)
    assert len(limited) == 3


def test_filter_category_case_insensitive():
    questions = load_questions(QUESTIONS_DIR)
    assert filter_questions(questions, category="vakantie")


def test_duplicate_id_raises(tmp_path):
    (tmp_path / "a.yaml").write_text(
        "category: A\nquestions:\n  - id: x-1\n    question: q1\n"
    )
    (tmp_path / "b.yaml").write_text(
        "category: B\nquestions:\n  - id: x-1\n    question: q2\n"
    )
    with pytest.raises(ValueError, match="Duplicate question id"):
        load_questions(tmp_path)
