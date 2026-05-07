import asyncio
import json
import os
import re
from pathlib import Path
import pandas as pd
from providers import call_model
from usage import log_usage, daily_user_tokens, DAILY_USER_TOKEN_CAP

BATCH_MAX_QUESTIONS = int(os.environ.get("BATCH_MAX_QUESTIONS", "5"))

REQUIRED_COLS = {"question", "canonical_answer"}

JUDGE_PROMPT = """You evaluate one model's answer against a canonical answer.

Question: {question}
Canonical answer: {canonical}
Model answer: {answer}
{style_block}

Score on a 0-10 integer scale. Return ONLY a JSON object with these keys:
- semantic: meaning alignment with the canonical
- quality: clarity, correctness, completeness as a standalone answer{style_key}

No prose outside the JSON.
"""

STYLE_BLOCK_TPL = "Required style: {style}"
STYLE_KEY = "\n- style: how well the answer follows the required style"


def _parse_json(text: str):
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _lexical(answer: str, canonical: str) -> float:
    a = set(re.findall(r"\w+", answer.lower()))
    c = set(re.findall(r"\w+", canonical.lower()))
    if not a and not c:
        return 1.0
    return round(len(a & c) / max(1, len(a | c)), 4)


def _length_ratio(answer: str, canonical: str) -> float:
    return round(len(answer.split()) / max(1, len(canonical.split())), 3)


def read_excel(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path)
    missing = REQUIRED_COLS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    df = df.head(BATCH_MAX_QUESTIONS).copy()
    df["question"] = df["question"].astype(str)
    df["canonical_answer"] = df["canonical_answer"].astype(str)
    if "style" in df.columns:
        df["style"] = df["style"].fillna("").astype(str)
    return df


async def _ask(name, prompt, user):
    text, usage = await call_model(name, prompt, user=user)
    log_usage(name, usage, user=user)
    return text


async def _judge_pair(judge, question, canonical, answer, style, user):
    style_block = STYLE_BLOCK_TPL.format(style=style) if style else ""
    style_key = STYLE_KEY if style else ""
    prompt = JUDGE_PROMPT.format(
        question=question,
        canonical=canonical,
        answer=answer,
        style_block=style_block,
        style_key=style_key,
    )
    text, usage = await call_model(judge, prompt, user=user)
    log_usage(judge, usage, user=user)
    parsed = _parse_json(text) or {}
    return {
        "semantic": parsed.get("semantic"),
        "quality": parsed.get("quality"),
        "style": parsed.get("style") if style else None,
    }


async def _run_one_question(question, canonical, style, contestants, judge, user):
    answers = await asyncio.gather(*[_ask(m, question, user) for m in contestants])
    judgments = await asyncio.gather(*[
        _judge_pair(judge, question, canonical, a, style, user) for a in answers
    ])
    rows = []
    q_short = question if len(question) <= 60 else question[:60] + "…"
    for model, answer, j in zip(contestants, answers, judgments):
        rows.append({
            "question": q_short,
            "model": model,
            "semantic": j["semantic"],
            "lexical": _lexical(answer, canonical),
            "length_ratio": _length_ratio(answer, canonical),
            "quality": j["quality"],
            "style": j["style"],
            "answer_preview": (answer[:120] + "…") if len(answer) > 120 else answer,
        })
    return rows


async def _run_batch(df, contestants, judge, user):
    has_style = "style" in df.columns
    all_rows = []
    for _, r in df.iterrows():
        style = r["style"] if has_style and r["style"] else ""
        rows = await _run_one_question(
            r["question"], r["canonical_answer"], style, contestants, judge, user
        )
        all_rows.extend(rows)
    return pd.DataFrame(all_rows)


def _summary(detail_df: pd.DataFrame) -> pd.DataFrame:
    if detail_df.empty:
        return pd.DataFrame()
    has_style = detail_df["style"].notna().any()
    agg = {
        "n": ("model", "count"),
        "avg_semantic": ("semantic", "mean"),
        "avg_lexical": ("lexical", "mean"),
        "avg_length_ratio": ("length_ratio", "mean"),
        "avg_quality": ("quality", "mean"),
    }
    if has_style:
        agg["avg_style"] = ("style", "mean")
    summary = detail_df.groupby("model").agg(**agg).reset_index()
    for c in summary.columns:
        if c == "model" or c == "n":
            continue
        summary[c] = summary[c].round(2)
    return summary.sort_values("avg_quality", ascending=False, na_position="last").reset_index(drop=True)


def run_batch(file, contestants, judge, user):
    if not user:
        return pd.DataFrame(), pd.DataFrame(), "Sign in with Hugging Face to use the arena."
    if file is None:
        return pd.DataFrame(), pd.DataFrame(), "Upload an .xlsx file with `question` and `canonical_answer` columns."
    if not contestants:
        return pd.DataFrame(), pd.DataFrame(), "Pick at least one contestant."
    used = daily_user_tokens(user)
    if used >= DAILY_USER_TOKEN_CAP:
        return pd.DataFrame(), pd.DataFrame(), f"Daily cap reached for **{user}** ({used:,} / {DAILY_USER_TOKEN_CAP:,} tokens)."
    try:
        path = Path(file.name) if hasattr(file, "name") else Path(file)
        df = read_excel(path)
    except Exception as e:
        return pd.DataFrame(), pd.DataFrame(), f"Could not read Excel: {e}"
    detail = asyncio.run(_run_batch(df, contestants, judge, user))
    summary = _summary(detail)
    note = f"Ran {len(df)} question(s) × {len(contestants)} contestant(s) = {len(detail)} pair(s). Judge: **{judge}**."
    return detail, summary, note
