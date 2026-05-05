from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

import typer

from .client import CaoExpertClient
from .compare import compare_runs, format_compare
from .config import load_settings
from .dataset import Question, filter_questions, load_questions
from .judge import Judge
from .report import write_report
from .runner import run_eval

app = typer.Typer(help="cao-eval — evaluatietool voor cao-expert.akorda.nl")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@app.command("login-test")
def login_test() -> None:
    """Open browser, wacht op handmatige login, bevestig sessie en sluit."""
    settings = load_settings()

    async def _run() -> None:
        async with CaoExpertClient(settings=settings) as client:
            typer.echo(f"sessie OK ({client._page.url if client._page else '?'})")  # type: ignore[union-attr]

    asyncio.run(_run())


@app.command("ask")
def ask(question: str) -> None:
    """Stel één vraag handmatig en print expert-antwoord + judge-oordeel."""
    settings = load_settings()

    async def _run() -> None:
        judge = Judge(settings)
        async with CaoExpertClient(settings=settings) as client:
            answer = await client.ask(question)
            typer.echo("\n=== Antwoord cao-expert ===")
            typer.echo(answer)
            q = Question(id="adhoc", category="adhoc", question=question)
            result = await judge.judge(q, answer)
            typer.echo("\n=== Judge ===")
            typer.echo(f"Verdict : {result.verdict} (score {result.score})")
            typer.echo(f"Uitleg  : {result.uitleg}")
            if result.gemiste_feiten:
                typer.echo("Gemist  :")
                for f in result.gemiste_feiten:
                    typer.echo(f"  - {f}")

    asyncio.run(_run())


@app.command("run")
def run(
    category: str | None = typer.Option(None, help="Filter op categorie."),
    limit: int | None = typer.Option(None, help="Maximaal aantal vragen."),
    questions_dir: Path = typer.Option(Path("questions"), help="Map met YAMLs."),
) -> None:
    """Stel alle (of gefilterde) vragen, oordeel en schrijf rapport."""
    settings = load_settings()
    questions = filter_questions(
        load_questions(questions_dir), category=category, limit=limit
    )
    typer.echo(f"draaien: {len(questions)} vragen")

    run_dir = asyncio.run(run_eval(questions, settings))
    html_path, _ = write_report(run_dir)
    typer.echo(f"\nrapport: {html_path}")


@app.command("report")
def report(run_dir: Path = typer.Argument(..., help="Pad naar runs/<timestamp>/")) -> None:
    """(Her)genereer rapport voor een bestaande run."""
    html_path, md_path = write_report(run_dir)
    typer.echo(f"html: {html_path}")
    typer.echo(f"md  : {md_path}")


@app.command("compare")
def compare(
    run_a: Path = typer.Argument(..., help="Eerste run (oudere)."),
    run_b: Path = typer.Argument(..., help="Tweede run (nieuwere)."),
    json_output: bool = typer.Option(False, "--json", help="Output als JSON."),
) -> None:
    """Vergelijk twee runs en toon regressies / verbeteringen."""
    diff = compare_runs(run_a, run_b)
    if json_output:
        typer.echo(json.dumps(diff, ensure_ascii=False, indent=2))
    else:
        typer.echo(format_compare(diff))


if __name__ == "__main__":
    app()
