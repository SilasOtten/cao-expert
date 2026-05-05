from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from .runner import Result, load_results

_VERDICT_ORDER = {"error": 0, "fout": 1, "deels": 2, "correct": 3}


def _sort_key(r: Result) -> tuple[int, str, str]:
    if r.error or not r.judge:
        verdict = "error"
    else:
        verdict = r.judge.verdict
    return (_VERDICT_ORDER[verdict], r.category, r.question_id)


def write_report(run_dir: str | Path) -> tuple[Path, Path]:
    run_path = Path(run_dir)
    summary = json.loads((run_path / "summary.json").read_text(encoding="utf-8"))
    results = load_results(run_path)
    results_sorted = sorted(results, key=_sort_key)

    env = Environment(
        loader=PackageLoader("cao_eval", "templates"),
        autoescape=select_autoescape(["html", "xml", "j2"]),
    )
    html_template = env.get_template("report.html.j2")
    html = html_template.render(
        run_dir=str(run_path),
        summary=summary,
        results_sorted=results_sorted,
    )
    html_path = run_path / "report.html"
    html_path.write_text(html, encoding="utf-8")

    md_path = run_path / "report.md"
    md_path.write_text(_render_markdown(run_path, summary, results_sorted), encoding="utf-8")
    return html_path, md_path


def _render_markdown(run_path: Path, summary: dict, results: list[Result]) -> str:
    lines: list[str] = []
    lines.append(f"# cao-eval rapport — {run_path}")
    lines.append("")
    lines.append(
        f"**Totaal:** {summary['total']} vragen — "
        f"correct: {summary['overall'].get('correct', 0)}, "
        f"deels: {summary['overall'].get('deels', 0)}, "
        f"fout: {summary['overall'].get('fout', 0)}, "
        f"error: {summary['overall'].get('error', 0)}"
    )
    lines.append("")
    lines.append("## Per categorie")
    lines.append("")
    lines.append("| Categorie | correct | deels | fout | error |")
    lines.append("|---|---:|---:|---:|---:|")
    for cat in sorted(summary["by_category"]):
        c = summary["by_category"][cat]
        lines.append(
            f"| {cat} | {c.get('correct', 0)} | {c.get('deels', 0)} | "
            f"{c.get('fout', 0)} | {c.get('error', 0)} |"
        )
    lines.append("")
    lines.append("## Failures eerst")
    lines.append("")
    for r in results:
        verdict = "error" if r.error or not r.judge else r.judge.verdict
        if verdict == "correct":
            continue
        lines.append(f"### [{verdict}] {r.question_id} — {r.category}")
        lines.append("")
        lines.append(f"> {r.question}")
        lines.append("")
        if r.error:
            lines.append(f"**Error:** {r.error}")
        else:
            lines.append(f"**Antwoord:** {r.answer}")
            lines.append("")
            lines.append(f"**Judge:** {r.judge.uitleg}")
            if r.judge.gemiste_feiten:
                lines.append("")
                lines.append("**Gemist:**")
                for f in r.judge.gemiste_feiten:
                    lines.append(f"- {f}")
        lines.append("")
    return "\n".join(lines)
