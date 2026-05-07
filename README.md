---
title: Answer Arena
sdk: gradio
sdk_version: 4.44.0
app_file: app.py
pinned: false
hf_oauth: true
hf_oauth_scopes:
  - openid
  - profile
---

# Answer Arena

<!-- badges-start -->
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white&style=flat)](https://www.python.org/)
[![Gradio](https://img.shields.io/badge/Gradio-4.44.0-F97316?logo=gradio&logoColor=white&style=flat)](https://gradio.app/)
[![🤗 Spaces](https://img.shields.io/badge/%F0%9F%A4%97%20Spaces-aelena%2Fanswer--arena-yellow?style=flat)](https://huggingface.co/spaces/aelena/answer-arena)
[![Last commit](https://img.shields.io/github/last-commit/aelena/answer-arena?style=flat)](https://github.com/aelena/answer-arena/commits/main)
[![Repo size](https://img.shields.io/github/repo-size/aelena/answer-arena?style=flat)](https://github.com/aelena/answer-arena)
[![Open issues](https://img.shields.io/github/issues/aelena/answer-arena?style=flat)](https://github.com/aelena/answer-arena/issues)
<!-- badges-end -->

Fan one prompt out to multiple LLMs in parallel, rank with a judge model, track per-model token spend. Two modes: **Single** (one prompt, free-form judge ranking) and **Batch** (xlsx of question + canonical answer, scored on semantic / lexical / length / quality, plus style if provided). Restricted to Hugging Face PRO users.

## Architecture
- `app.py` — Gradio UI, HF OAuth gate, PRO check, three tabs (Single / Batch / Dashboard)
- `arena.py` — single-prompt orchestrator (parallel contestants + judge), enforces per-user daily token cap
- `batch.py` — xlsx-driven evaluator; deterministic lexical/length scoring + LLM-judged semantic/quality/style
- `providers.py` — OpenRouter (primary) + HF Inference (fallback) dispatch
- `models.py` — model registry with pricing per 1M tokens (UPDATE WITH CURRENT RATES)
- `usage.py` — append-only JSONL log, per-user daily totals
- `dashboard.py` — per-model and per-user spend summary

## Batch mode
Upload an `.xlsx` with these columns:
- `question` *(required)*
- `canonical_answer` *(required)*
- `style` *(optional — if present and non-empty for a row, the judge also emits a style score)*

For each (question, contestant) pair, you get four-to-five marks:
- **semantic** (0–10, judge): meaning alignment with the canonical answer
- **lexical** (0–1, deterministic): Jaccard token overlap with canonical
- **length_ratio** (deterministic): word-count of model answer ÷ canonical
- **quality** (0–10, judge): clarity, correctness, completeness as a standalone answer
- **style** (0–10, judge): only when the row's `style` cell is filled

Row cap is `BATCH_MAX_QUESTIONS` (default 5). A starter file is included at `test_questions.xlsx`.

## Access control
The Space gates calls in two layers so randoms can't burn your OpenRouter credits:

1. **HF OAuth + PRO check.** The README frontmatter has `hf_oauth: true`, so users must sign in with Hugging Face. Each call hits `/api/whoami-v2` and rejects anyone whose `isPro` is false. Set `REQUIRE_PRO=false` to disable, or `ALLOWLIST_USERS=alice,bob` to let specific non-PRO users through.
2. **Per-user daily token cap.** `DAILY_USER_TOKEN_CAP` (default 200000) limits total input+output tokens per HF username per UTC day, read from `usage.jsonl`.

For an extra ceiling, set a credit limit on the OpenRouter key itself in the OpenRouter dashboard — that's the absolute blast-radius cap.

## Secrets
- `OPENROUTER_API_KEY` — primary model access (covers Anthropic / OpenAI / Google / Meta / Mistral / Qwen / etc.)
- `HF_TOKEN` — used by the fallback HF Inference path for any `provider: "hf"` entries in `models.py`

Optional:
- `ALLOWLIST_USERS` — comma-separated HF usernames that bypass the PRO check
- `REQUIRE_PRO` — set to `false` to allow any signed-in HF user (default `true`)
- `DAILY_USER_TOKEN_CAP` — per-user daily token budget (default `200000`)
- `BATCH_MAX_QUESTIONS` — max rows read from an uploaded xlsx (default `5`)
- `OPENROUTER_APP_TITLE` / `OPENROUTER_APP_REFERER` — shown in OpenRouter's dashboard
- `USAGE_LOG` — path for the JSONL log (default `usage.jsonl`; set to `/data/usage.jsonl` with persistent storage)

On Hugging Face, set them under **Space settings → Variables and secrets**. For local runs, put them in a `.env` file (gitignored).

## Local run

### 1. Create and activate a virtualenv
Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
macOS / Linux:
```bash
python -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies
```
pip install -r requirements.txt
```

### 3. Provide config via `.env`
Create a `.env` file in the project root:
```
OPENROUTER_API_KEY=sk-or-...
HF_TOKEN=hf_...
LOCAL_DEV_USER=your-hf-username
DAILY_USER_TOKEN_CAP=200000
```
`app.py` calls `load_dotenv()` on startup. HF OAuth's redirect flow only works on a deployed Space, so locally the LoginButton won't complete. Setting `LOCAL_DEV_USER` makes the app treat all unauthenticated requests as that username (skipping the PRO check too) — convenient for development. Do **not** set this on the deployed Space, or auth is bypassed for everyone.

### 4. Run
```
python app.py
```
Gradio prints a local URL (default http://127.0.0.1:7860).

## Pricing
The numbers in `models.py` are placeholders. OpenRouter's per-model rates are at https://openrouter.ai/models — copy the current input/output rates from there. The dashboard sums `(input_tokens * in_rate + output_tokens * out_rate) / 1_000_000` per call.

## Persistent usage log
By default the JSONL log lives in the Space's ephemeral filesystem and is wiped on restart. The per-user daily cap reads from this log, so wiping it resets everyone's quota. To keep history (and make the cap survive restarts), attach Persistent Storage in Space settings and set `USAGE_LOG=/data/usage.jsonl`.
