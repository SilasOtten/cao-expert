import pytest

from cao_eval.judge import JudgeResult


def test_correct_result():
    r = JudgeResult.model_validate(
        {"score": 2, "verdict": "correct", "uitleg": "klopt", "gemiste_feiten": []}
    )
    assert r.score == 2 and r.verdict == "correct"


def test_fout_result_with_gemist():
    r = JudgeResult.model_validate(
        {"score": 0, "verdict": "fout", "uitleg": "verkeerd %",
         "gemiste_feiten": ["70% in jaar 2"]}
    )
    assert r.score == 0
    assert r.gemiste_feiten == ["70% in jaar 2"]


def test_invalid_score_rejected():
    with pytest.raises(Exception):
        JudgeResult.model_validate(
            {"score": 5, "verdict": "correct", "uitleg": "x", "gemiste_feiten": []}
        )


def test_invalid_verdict_rejected():
    with pytest.raises(Exception):
        JudgeResult.model_validate(
            {"score": 2, "verdict": "OK", "uitleg": "x", "gemiste_feiten": []}
        )
