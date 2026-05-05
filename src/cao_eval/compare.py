from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from .runner import Result, load_results


def _verdict(r: Result) -> str:
    return "error" if r.error or not r.judge else r.judge.verdict


def compare_runs(run_a: str | Path, run_b: str | Path) -> dict:
    a = {r.question_id: r for r in load_results(run_a)}
    b = {r.question_id: r for r in load_results(run_b)}

    common_ids = sorted(set(a) & set(b))

    regressions: list[dict] = []
    improvements: list[dict] = []
    unchanged: Counter = Counter()
    cat_delta: dict[str, Counter] = defaultdict(Counter)

    rank = {"error": 0, "fout": 1, "deels": 2, "correct": 3}

    for qid in common_ids:
        va, vb = _verdict(a[qid]), _verdict(b[qid])
        if va == vb:
            unchanged[va] += 1
            continue
        diff = {
            "id": qid,
            "category": a[qid].category,
            "question": a[qid].question,
            "from": va,
            "to": vb,
        }
        if rank[vb] < rank[va]:
            regressions.append(diff)
            cat_delta[a[qid].category]["regression"] += 1
        else:
            improvements.append(diff)
            cat_delta[a[qid].category]["improvement"] += 1

    return {
        "run_a": str(run_a),
        "run_b": str(run_b),
        "regressions": regressions,
        "improvements": improvements,
        "unchanged": dict(unchanged),
        "by_category": {c: dict(d) for c, d in cat_delta.items()},
        "only_in_a": sorted(set(a) - set(b)),
        "only_in_b": sorted(set(b) - set(a)),
    }


def format_compare(diff: dict) -> str:
    lines: list[str] = []
    lines.append(f"Vergelijk: {diff['run_a']} -> {diff['run_b']}")
    lines.append("")
    lines.append(
        f"Regressies: {len(diff['regressions'])} · "
        f"Verbeteringen: {len(diff['improvements'])} · "
        f"Ongewijzigd: {sum(diff['unchanged'].values())}"
    )
    lines.append("")
    if diff["regressions"]:
        lines.append("REGRESSIES:")
        for r in diff["regressions"]:
            lines.append(f"  [{r['from']} -> {r['to']}] {r['id']} ({r['category']}) — {r['question']}")
        lines.append("")
    if diff["improvements"]:
        lines.append("VERBETERINGEN:")
        for r in diff["improvements"]:
            lines.append(f"  [{r['from']} -> {r['to']}] {r['id']} ({r['category']}) — {r['question']}")
        lines.append("")
    if diff["only_in_a"]:
        lines.append(f"Alleen in run A: {', '.join(diff['only_in_a'])}")
    if diff["only_in_b"]:
        lines.append(f"Alleen in run B: {', '.join(diff['only_in_b'])}")
    return "\n".join(lines)
