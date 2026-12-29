# Playloop — Interest-to-game content engine

A portfolio prototype for discovering what people enjoy playing, assembling short game cards, checking content quality, and adapting the next feed based on player feedback.

## Quick demo

Open `docs/index.html` directly in a browser: no installation or key needed. This portable demo has 18 playable cards, six interests, local feedback, Thompson-sampling recommendations, and the measured offline benchmark. Feedback is stored in the current browser, not centrally.

For the full backend:

```bash
python app.py
```

Open http://127.0.0.1:8000. Python 3.10+; standard library only. The server stores anonymous events in SQLite locally.

### Optional live LLM generation

The fixture cards were created for this project with LLM assistance and manually curated. The offline mode does not call a model. To try live generation, configure your own provider key in a terminal. Do not commit credentials.

```bash
export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4.1-mini"
python app.py
```

On PowerShell use `$env:OPENAI_API_KEY="your-key"`, then `python app.py`. Select a topic and click **Generate with LLM**. The server sends source records in a constrained prompt, parses structured JSON, validates every candidate, and makes one corrective retry if fewer than three distinct candidates pass. Only valid cards are returned. It deliberately limits live model freedom to titles, hooks and selecting catalog-backed games; it does not invent unverifiable trivia answers. The optional OpenAI-compatible adapter requires provider access and may incur API charges. It was implemented but not exercised against a live model in the development environment.

## System design

```mermaid
flowchart LR
    A[Selected interests] --> B[Grounded game catalog]
    B --> C[LLM candidate generation / offline fixtures]
    C --> D[Schema + source-grounded validation]
    D -->|Reject| E[Error feedback and one retry]
    E --> C
    D -->|Accept| F[Rank by Thompson sampling]
    F --> G[Playable feed]
    G --> H[Anonymous impression / completion / reaction]
    H --> I[(SQLite event log)]
    I --> F
```

- **Discovery:** six explicit interests initialize ranking priors; event rewards update topic-and-mechanic arms.
- **Generation:** a curated micro-game catalog covers trivia, numerical puzzles and word scrambles. A model may personalize titles and hooks, with source-controlled questions, options, answers and explanations.
- **Quality gate:** rejects unknown source IDs, wrong answers, modified source facts, duplicate choices and inconsistent topics. A strict gate favors quality over novelty. The catalog is assumed correct and itself requires editorial review.
- **Learning:** Beta-Bernoulli Thompson sampling balances exploitation and exploration. A positive reward means completion or a like; skips and dislikes are negative. Explicit reactions supersede completion. An interest adds one prior success. Rankings are not a personalized neural model; learning aggregates local events.
- **Measurement:** deduplicated anonymous events keyed by card and play session. The dashboard does not label these as CTR or retention.

## Reproducing evaluation

```bash
python evaluate.py
python -m unittest discover -s tests -v
```

### Content quality

The baseline is a schema-only validator. The improved gate compares each card against its catalog record. The benchmark contains 18 clean cards and 108 deliberately corrupted variants (six corruption types; wrong answer, duplicate choice, unknown source, mismatched topic, modified question, modified explanation). This is a deterministic synthetic regression test, not a held-out live LLM reliability test.

| Metric | Schema only | Grounded gate |
| --- | ---: | ---: |
| False accepts | 108 | 0 |
| Clean cards retained | 18/18 | 18/18 |
| Invalid cards rejected | 0/108 | 108/108 |
| Acceptance precision | 14.3% | 100% |

### Adaptive ranking

100 seeded simulations, 250 impressions each. Each simulated environment has fixed hidden reward probabilities per topic/mechanic arm, drawn uniformly between 0.12 and 0.82. For each seed, compare a uniform random card policy with Thompson sampling using the same hidden probabilities and reward draws.

| Policy | Mean simulated engagement |
| --- | ---: |
| Random card selection | 46.48% |
| Adaptive ranking | 64.02% |
| Difference | +17.54 percentage points |
| Approx. paired 95% CI | +16.35 to +18.72 pp |

This illustrates the ranking policy under an intentionally simplified stationary simulator. It is not evidence of real-world uplift. No real players were recruited for this project. Future validation should preregister a random-vs-adaptive A/B test with distinct user-level assignments, completion and repeat-play metrics, guardrails and sample-size calculations.

## Repository map

- `engine.py` — catalog, strict validation, optional model adapter, ranking
- `app.py` — local HTTP server and SQLite events
- `static/index.html` — backend-connected demo
- `docs/index.html` — static portable demo (for GitHub Pages)
- `data/catalog.json` — curated starter corpus
- `data/evaluation.json` — generated experimental results
- `evaluate.py` — reproducible evaluation
- `tests/` — unit and regression checks
- `build_demo.py` — rebuild static demo

## Publishing to GitHub

Create a public repository called `playloop-content-engine`, extract this archive, and upload the contents of the inner `playloop` folder (do not upload API keys or a local SQLite database). Under Settings → Pages, choose deployment from the main branch and `/docs` folder. The repository link provides source and README; the Pages URL provides a playable fixture demo. The local Python server is not hosted by GitHub Pages.

## Limitations and next steps

The current content catalog is small and manually curated; interest discovery is explicit rather than mined from external trends. The live provider integration is untested without a key. No evidence of real-player product-market fit or a causal engagement lift. For production, add consented behavioral signals, content moderation, rate limits, per-user models, catalog expansion, robust model observability, experiment assignment and actual player evaluation.
