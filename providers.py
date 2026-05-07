import os
from models import MODELS

OPENROUTER_BASE = "https://openrouter.ai/api/v1"
APP_TITLE = os.environ.get("OPENROUTER_APP_TITLE", "Answer Arena")
APP_REFERER = os.environ.get("OPENROUTER_APP_REFERER", "https://huggingface.co/spaces/answer-arena")

_openrouter_client = None
_hf_client = None

def _openrouter():
    global _openrouter_client
    if _openrouter_client is None:
        from openai import AsyncOpenAI
        _openrouter_client = AsyncOpenAI(
            base_url=OPENROUTER_BASE,
            api_key=os.environ["OPENROUTER_API_KEY"],
            default_headers={"HTTP-Referer": APP_REFERER, "X-Title": APP_TITLE},
        )
    return _openrouter_client

def _hf():
    global _hf_client
    if _hf_client is None:
        from huggingface_hub import AsyncInferenceClient
        _hf_client = AsyncInferenceClient(token=os.environ.get("HF_TOKEN"))
    return _hf_client

async def call_model(name: str, prompt: str, user: str | None = None):
    spec = MODELS[name]
    if spec["provider"] == "openrouter":
        return await _call_openrouter(spec["id"], prompt, user)
    return await _call_hf(spec["id"], prompt)

async def _call_openrouter(model_id, prompt, user):
    kwargs = {
        "model": model_id,
        "max_tokens": 2048,
        "messages": [{"role": "user", "content": prompt}],
    }
    if user:
        kwargs["user"] = user
    resp = await _openrouter().chat.completions.create(**kwargs)
    return resp.choices[0].message.content, {
        "input": resp.usage.prompt_tokens,
        "output": resp.usage.completion_tokens,
    }

async def _call_hf(model_id, prompt):
    out = await _hf().chat_completion(
        messages=[{"role": "user", "content": prompt}],
        model=model_id,
        max_tokens=2048,
    )
    return out.choices[0].message.content, {
        "input": out.usage.prompt_tokens,
        "output": out.usage.completion_tokens,
    }
