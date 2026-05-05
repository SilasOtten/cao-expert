from __future__ import annotations

import asyncio
import json
import logging
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from .client import CaoExpertClient
from .config import Settings
from .dataset import Question
from .judge import Judge, JudgeResult

logger = logging.getLogger(__name__)


class Result(BaseModel):
    question_id: str
    category: str
    cao: str | None
    question: str
    answer: str | None
    error: str | None
    judge: JudgeResult | None
    duration_seconds: float


def _new_run_dir(base: str | Path = "runs") -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
    path = Path(base) / timestamp
    path.mkdir(parents=True, exist_ok=True)
    return path


async def run_eval(
    questions: list[Question],
    settings: Settings,
    *,
    runs_base: str | Path = "runs",
) -> Path:
    if not questions:
        raise ValueError("no questions to evaluate")

    run_dir = _new_run_dir(runs_base)
    results_path = run_dir / "results.jsonl"
    summary_path = run_dir / "summary.json"

    judge = Judge(settings)
    results: list[Result] = []
    current_cao: str | None = None

    async with CaoExpertClient(settings=settings) as client:
        with results_path.open("w", encoding="utf-8") as fp:
            for idx, question in enumerate(questions, start=1):
                logger.info(
                    "[%d/%d] %s | %s",
                    idx, len(questions), question.id, question.category,
                )
                start = asyncio.get_event_loop().time()
                answer: str | None = None
                judge_result: JudgeResult | None = None
                error: str | None = None

                try:
                    if question.cao and question.cao != current_cao:
                        await client.switch_cao(question.cao)
                        current_cao = question.cao

                    answer = await client.ask(question.question)
                    judge_result = await judge.judge(question, answer)

                except Exception as e:
                    error = f"{type(e).__name__}: {e}"
                    logger.exception("error on %s", question.id)

                duration = asyncio.get_event_loop().time() - start
                result = Result(
                    question_id=question.id,
                    category=question.category,
                    cao=question.cao,
                    question=question.question,
                    answer=answer,
                    error=error,
                    judge=judge_result,
                    duration_seconds=round(duration, 2),
                )
                results.append(result)
                fp.write(result.model_dump_json() + "\n")
                fp.flush()

    summary = _build_summary(results)
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    logger.info("run complete: %s", run_dir)
    return run_dir


def _build_summary(results: list[Result]) -> dict:
    overall = Counter()
    by_category: dict[str, Counter] = defaultdict(Counter)
    errors = 0

    for r in results:
        if r.error or not r.judge:
            errors += 1
            overall["error"] += 1
            by_category[r.category]["error"] += 1
            continue
        overall[r.judge.verdict] += 1
        by_category[r.category][r.judge.verdict] += 1

    return {
        "total": len(results),
        "errors": errors,
        "overall": dict(overall),
        "by_category": {cat: dict(c) for cat, c in by_category.items()},
    }


def load_results(run_dir: str | Path) -> list[Result]:
    path = Path(run_dir) / "results.jsonl"
    out: list[Result] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(Result.model_validate_json(line))
    return out
