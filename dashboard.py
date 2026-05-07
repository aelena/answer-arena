import gradio as gr
import pandas as pd
from usage import load_usage

PER_MODEL_COLS = ["model", "calls", "input_tokens", "output_tokens", "cost_usd"]
PER_USER_COLS = ["user", "calls", "input_tokens", "output_tokens", "cost_usd"]

def _empty(cols):
    return pd.DataFrame({c: pd.Series(dtype="float64" if c == "cost_usd" else ("int64" if c != "user" and c != "model" else "object")) for c in cols})

def _agg(rows, key, cols):
    if not rows:
        return _empty(cols)
    df = pd.DataFrame(rows)
    df["input"] = df.get("input", 0).fillna(0).astype("int64")
    df["output"] = df.get("output", 0).fillna(0).astype("int64")
    df["cost_usd"] = df.get("cost_usd", 0.0).fillna(0.0).astype("float64")
    out = (
        df.groupby(key)
        .agg(
            calls=(key, "count"),
            input_tokens=("input", "sum"),
            output_tokens=("output", "sum"),
            cost_usd=("cost_usd", "sum"),
        )
        .reset_index()
        .sort_values("cost_usd", ascending=False)
    )
    out["cost_usd"] = out["cost_usd"].round(6)
    return out[cols]

def _per_model():
    return _agg(load_usage(), "model", PER_MODEL_COLS)

def _per_user():
    rows = [r for r in load_usage() if r.get("user")]
    return _agg(rows, "user", PER_USER_COLS)

def _total_md():
    rows = load_usage()
    total = sum(r.get("cost_usd", 0.0) for r in rows)
    return f"### Total spend: **${total:.4f}** across **{len(rows)}** calls"

def _refresh():
    return _total_md(), _per_model(), _per_user()

def dashboard_view():
    with gr.Column():
        total = gr.Markdown(_total_md())
        with gr.Row():
            model_table = gr.Dataframe(_per_model(), label="Per-model", interactive=False)
            user_table = gr.Dataframe(_per_user(), label="Per-user", interactive=False)
        refresh = gr.Button("Refresh")
        refresh.click(_refresh, outputs=[total, model_table, user_table])
