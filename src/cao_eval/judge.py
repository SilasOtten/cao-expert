from __future__ import annotations

import json
import logging
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

from .config import Settings
from .dataset import Question

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """Je bent een Nederlandse arbeidsrecht- en CAO-expert. Je beoordeelt
of het antwoord van een chatbot op een CAO-gerelateerde vraag inhoudelijk
correct is, gebruikmakend van jouw kennis van Nederlandse CAO-systematiek
(Wet minimumloon, BW boek 7, Arbeidstijdenwet, sectorale CAO's, fiscale
regels rond reiskosten/thuiswerken, Wet Verbetering Poortwachter, Wet
Toekomst Pensioenen, etc.).

Werkwijze:
1. Lees de vraag en bepaal welke feiten een correct antwoord moet bevatten.
2. Bepaal of het CAO-onafhankelijk is (wettelijk minimum) of CAO-specifiek.
   Als de vraag CAO-specifiek is en geen CAO is opgegeven, accepteer dan
   antwoorden die expliciet aangeven "afhankelijk van CAO" en daarna een
   redelijke bandbreedte of voorbeelden noemen.
3. Vergelijk het gegeven antwoord met die feiten.
4. Wees streng op feitelijke onjuistheden (verkeerde percentages, termijnen,
   bedragen) maar mild op stijl/volledigheid.
5. Geef altijd je oordeel via de score_answer tool. Geen losse tekst.

Verdict-rubric:
- "correct"  (score 2): Alle kernfeiten kloppen; eventuele aanvullingen zijn juist.
- "deels"    (score 1): Kernpunt klopt, maar er ontbreekt belangrijke nuance,
                         of een secundair feit is onjuist.
- "fout"     (score 0): Kernfeit is onjuist, misleidend of ontbreekt geheel.
"""


JUDGE_TOOL = {
    "name": "score_answer",
    "description": (
        "Lever een gestructureerd oordeel over het antwoord van de cao-expert."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "score": {
                "type": "integer",
                "enum": [0, 1, 2],
                "description": "0 = fout, 1 = deels, 2 = correct",
            },
            "verdict": {
                "type": "string",
                "enum": ["correct", "deels", "fout"],
                "description": "Categorische uitspraak die overeenkomt met score.",
            },
            "uitleg": {
                "type": "string",
                "description": (
                    "Korte motivering (max 4 zinnen) waarom dit verdict is gegeven."
                ),
            },
            "gemiste_feiten": {
                "type": "array",
                "items": {"type": "string"},
                "description": (
                    "Lijst van feiten die ontbreken of onjuist zijn. "
                    "Leeg bij verdict 'correct'."
                ),
            },
        },
        "required": ["score", "verdict", "uitleg", "gemiste_feiten"],
        "additionalProperties": False,
    },
}


class JudgeResult(BaseModel):
    score: Literal[0, 1, 2]
    verdict: Literal["correct", "deels", "fout"]
    uitleg: str
    gemiste_feiten: list[str] = Field(default_factory=list)


class Judge:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    async def judge(self, question: Question, answer: str) -> JudgeResult:
        cao_line = (
            f"CAO-context: {question.cao}"
            if question.cao
            else "CAO-context: niet opgegeven (algemeen)"
        )
        notes_line = (
            f"\nReferentie-feiten (voor jouw oriëntatie, niet zichtbaar voor de chatbot):\n{question.notes}"
            if question.notes
            else ""
        )

        user_content = (
            f"Categorie: {question.category}\n"
            f"{cao_line}\n"
            f"Vraag aan cao-expert: {question.question}\n\n"
            f"Antwoord van cao-expert:\n{answer}"
            f"{notes_line}\n\n"
            "Beoordeel het antwoord via de score_answer tool."
        )

        try:
            response = await self._client.messages.create(
                model=self.settings.judge_model,
                max_tokens=1024,
                system=[
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                tools=[JUDGE_TOOL],
                tool_choice={"type": "tool", "name": "score_answer"},
                messages=[{"role": "user", "content": user_content}],
            )
        except anthropic.APIError as e:
            logger.error("judge API error: %s", e)
            raise

        for block in response.content:
            if block.type == "tool_use" and block.name == "score_answer":
                payload = block.input
                if isinstance(payload, str):
                    payload = json.loads(payload)
                return JudgeResult.model_validate(payload)

        raise RuntimeError(
            "judge did not call score_answer tool; "
            f"stop_reason={response.stop_reason}"
        )
