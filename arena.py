import asyncio
from typing import List
from providers import call_model
from usage import log_usage, daily_user_tokens, DAILY_USER_TOKEN_CAP

JUDGE_PROMPT = """You are evaluating responses from multiple AI models to the same prompt.
Rank them best-to-worst. For each, give a one-line strength and a one-line weakness.

Output as markdown:
1. Ranked table (rank | model | one-sentence verdict)
2. Per-model notes (### Model name, then strength/weakness)

Original prompt:
{prompt}

Responses:
{responses}
"""

async def _ask(name: str, prompt: str, user: str):
    text, usage = await call_model(name, prompt, user=user)
    log_usage(name, usage, user=user)
    return name, text

async def _run(prompt: str, contestants: List[str], judge: str, user: str):
    results = await asyncio.gather(*[_ask(m, prompt, user) for m in contestants])
    answers = {name: text for name, text in results}
    formatted = "\n\n".join(f"### {name}\n{text}" for name, text in results)
    judge_text, judge_usage = await call_model(
        judge, JUDGE_PROMPT.format(prompt=prompt, responses=formatted), user=user
    )
    log_usage(judge, judge_usage, user=user)
    return answers, judge_text

def run_arena(prompt, contestants, judge, user):
    if not user:
        return {}, "Sign in with Hugging Face to use the arena."
    if not prompt or not contestants:
        return {}, "Need a prompt and at least one contestant."
    used = daily_user_tokens(user)
    if used >= DAILY_USER_TOKEN_CAP:
        return {}, f"Daily cap reached for **{user}** ({used:,} / {DAILY_USER_TOKEN_CAP:,} tokens). Try again after UTC midnight."
    return asyncio.run(_run(prompt, contestants, judge, user))
