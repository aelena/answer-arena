import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from models import MODELS

LOG_PATH = Path(os.environ.get("USAGE_LOG", "usage.jsonl"))
DAILY_USER_TOKEN_CAP = int(os.environ.get("DAILY_USER_TOKEN_CAP", "200000"))

def log_usage(name: str, usage: dict, user: str = "anonymous"):
    spec = MODELS[name]
    cost = (usage["input"] * spec["in"] + usage["output"] * spec["out"]) / 1_000_000
    entry = {
        "ts": time.time(),
        "user": user,
        "model": name,
        **usage,
        "cost_usd": round(cost, 6),
    }
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as f:
        f.write(json.dumps(entry) + "\n")

def load_usage():
    if not LOG_PATH.exists():
        return []
    with LOG_PATH.open() as f:
        return [json.loads(line) for line in f if line.strip()]

def _utc_day_start() -> float:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()

def daily_user_tokens(user: str) -> int:
    cutoff = _utc_day_start()
    return sum(
        r.get("input", 0) + r.get("output", 0)
        for r in load_usage()
        if r.get("user") == user and r.get("ts", 0) >= cutoff
    )

def over_daily_cap(user: str) -> bool:
    return daily_user_tokens(user) >= DAILY_USER_TOKEN_CAP
