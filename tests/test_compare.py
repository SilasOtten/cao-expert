import json

from cao_eval.compare import compare_runs
from cao_eval.runner import Result


def _write_run(path, results: list[Result]):
    path.mkdir(parents=True, exist_ok=True)
    with (path / "results.jsonl").open("w") as f:
        for r in results:
            f.write(r.model_dump_json() + "\n")
    (path / "summary.json").write_text(json.dumps({"total": len(results)}))


def _r(qid, verdict, category="X"):
    judge = None
    error = None
    if verdict == "error":
        error = "boom"
    else:
        judge = {"score": {"correct": 2, "deels": 1, "fout": 0}[verdict],
                 "verdict": verdict, "uitleg": "x", "gemiste_feiten": []}
    return Result(
        question_id=qid, category=category, cao=None, question="?",
        answer=None if error else "a", error=error, judge=judge,
        duration_seconds=0.1,
    )


def test_compare_detects_regressions_and_improvements(tmp_path):
    a = tmp_path / "run_a"
    b = tmp_path / "run_b"
    _write_run(a, [_r("q1", "correct"), _r("q2", "fout"), _r("q3", "correct")])
    _write_run(b, [_r("q1", "fout"),   _r("q2", "correct"), _r("q3", "correct")])

    diff = compare_runs(a, b)
    assert [r["id"] for r in diff["regressions"]] == ["q1"]
    assert [r["id"] for r in diff["improvements"]] == ["q2"]
    assert diff["unchanged"] == {"correct": 1}


def test_compare_handles_disjoint_ids(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    _write_run(a, [_r("only-a", "correct")])
    _write_run(b, [_r("only-b", "correct")])

    diff = compare_runs(a, b)
    assert diff["only_in_a"] == ["only-a"]
    assert diff["only_in_b"] == ["only-b"]
    assert not diff["regressions"] and not diff["improvements"]
