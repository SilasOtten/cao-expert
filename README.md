# cao-eval

Evaluatietool voor de cao-expert chatbot op `https://cao-expert.akorda.nl`.

De tool stelt een set CAO-vragen aan de chatbot via de bestaande web-UI, laat
Claude per antwoord oordelen of het correct is (LLM-as-judge), aggregeert de
resultaten per CAO-onderwerp en produceert een leesbaar rapport.

## Scope

De tool bedient **alleen** de chat-functie:

- Vragen stellen.
- De actieve CAO wisselen via de in-app selector (indien aanwezig).

De tool raakt geen instellingen, admin-pagina's, system-prompt-velden of
test-gebruiker-functionaliteit aan. Een URL-guard in de client breekt de run
af als de browser per ongeluk buiten de chatpagina belandt.

## Installatie

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
cp .env.example .env
# vul ANTHROPIC_API_KEY in .env in
```

## Gebruik

Bij elk commando opent een zichtbare browser en log je zelf in (e-mail +
wachtwoord, SSO of MFA — wat dan ook). Druk **Enter** in de terminal zodra je
op de chatpagina staat. Geen wachtwoorden of cookies worden op disk
opgeslagen.

```bash
# Smoke-test: open browser, login, bevestig sessie, sluit
cao-eval login-test

# Stel één vraag (open browser → login → 1 vraag → judge → stdout)
cao-eval ask "Hoeveel vakantiedagen krijg ik bij 32 uur?"

# Mini-run op één categorie
cao-eval run --category Vakantie --limit 3

# Volledige run
cao-eval run

# Twee runs vergelijken
cao-eval compare runs/2026-05-05T12-00 runs/2026-05-05T13-00

# Laatste rapport openen
cao-eval report
```

## Vragen toevoegen

In `questions/<categorie>.yaml` — zie `questions/vakantie.yaml` als voorbeeld.

```yaml
category: Vakantie
questions:
  - id: vak-006
    cao: "Metalektro"   # optioneel
    question: "..."
    notes: "..."        # optioneel, context voor de judge
```

## Resultaten

Elke run schrijft naar `runs/<timestamp>/`:

- `results.jsonl` — incrementeel, één regel per vraag (crash-safe).
- `summary.json` — aggregaten per categorie.
- `report.html`, `report.md` — leesbaar rapport.

`runs/` zit in `.gitignore`.
