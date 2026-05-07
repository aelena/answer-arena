from dotenv import load_dotenv
load_dotenv()

import gradio_client.utils as _gcu
_orig_get_type = _gcu.get_type
def _safe_get_type(schema):
    if isinstance(schema, bool):
        return "Any" if schema else "None"
    return _orig_get_type(schema)
_gcu.get_type = _safe_get_type

_orig_jspt = _gcu._json_schema_to_python_type
def _safe_jspt(schema, defs=None):
    if isinstance(schema, bool):
        return "Any" if schema else "None"
    return _orig_jspt(schema, defs)
_gcu._json_schema_to_python_type = _safe_jspt

import os
import gradio as gr
from huggingface_hub import whoami
from arena import run_arena
from batch import run_batch, BATCH_MAX_QUESTIONS
from dashboard import dashboard_view
from models import MODELS

ALLOWLIST = {u.strip() for u in os.environ.get("ALLOWLIST_USERS", "").split(",") if u.strip()}
REQUIRE_PRO = os.environ.get("REQUIRE_PRO", "true").lower() != "false"
LOCAL_DEV_USER = os.environ.get("LOCAL_DEV_USER")

DEFAULT_CONTESTANTS = ["lfm-2-24b", "gemma-4-26b"]
DEFAULT_JUDGE = "deepseek-v4-pro"


def _check_access(profile: gr.OAuthProfile | None, token: gr.OAuthToken | None):
    if profile is None or token is None:
        if LOCAL_DEV_USER:
            return LOCAL_DEV_USER, None
        return None, "Sign in with Hugging Face to use the arena."
    username = profile.username
    if username in ALLOWLIST:
        return username, None
    if not REQUIRE_PRO:
        return username, None
    try:
        info = whoami(token=token.token)
    except Exception as e:
        return None, f"Could not verify your HF account: {e}"
    if not info.get("isPro"):
        return None, f"**{username}** — this Space is restricted to Hugging Face PRO users."
    return username, None


def _arena_handler(prompt, contestants, judge,
                   profile: gr.OAuthProfile | None, token: gr.OAuthToken | None):
    user, err = _check_access(profile, token)
    if err:
        return {}, err
    return run_arena(prompt, contestants, judge, user)


def _batch_handler(file, contestants, judge,
                   profile: gr.OAuthProfile | None, token: gr.OAuthToken | None):
    user, err = _check_access(profile, token)
    if err:
        import pandas as pd
        return pd.DataFrame(), pd.DataFrame(), err
    return run_batch(file, contestants, judge, user)


def _whoami_label(profile: gr.OAuthProfile | None):
    if profile is None:
        if LOCAL_DEV_USER:
            return f"Local dev mode — acting as **{LOCAL_DEV_USER}**."
        return "Not signed in."
    return f"Signed in as **{profile.username}**."


def single_tab():
    with gr.Column():
        prompt = gr.Textbox(label="Prompt", lines=5)
        contestants = gr.CheckboxGroup(
            choices=list(MODELS.keys()),
            value=DEFAULT_CONTESTANTS,
            label="Contestants",
        )
        judge = gr.Dropdown(
            choices=list(MODELS.keys()),
            value=DEFAULT_JUDGE,
            label="Judge",
        )
        go = gr.Button("Run", variant="primary")
        answers = gr.JSON(label="Answers")
        ranking = gr.Markdown(label="Judge ranking")
        go.click(_arena_handler, [prompt, contestants, judge], [answers, ranking])


def batch_tab():
    with gr.Column():
        gr.Markdown(
            f"Upload an `.xlsx` with columns **question**, **canonical_answer**, "
            f"and optional **style**. Up to **{BATCH_MAX_QUESTIONS}** rows are evaluated."
        )
        file = gr.File(label="Questions xlsx", file_types=[".xlsx"])
        contestants = gr.CheckboxGroup(
            choices=list(MODELS.keys()),
            value=DEFAULT_CONTESTANTS,
            label="Contestants",
        )
        judge = gr.Dropdown(
            choices=list(MODELS.keys()),
            value=DEFAULT_JUDGE,
            label="Judge",
        )
        go = gr.Button("Run batch", variant="primary", interactive=False)
        note = gr.Markdown()
        summary = gr.Dataframe(label="Per-model summary", interactive=False)
        detail = gr.Dataframe(label="Per-pair detail", interactive=False, wrap=True)
        file.change(
            lambda f: gr.update(interactive=f is not None),
            inputs=[file],
            outputs=[go],
        )
        go.click(_batch_handler, [file, contestants, judge], [detail, summary, note])


with gr.Blocks(title="Answer Arena") as demo:
    gr.Markdown("# Answer Arena")
    with gr.Row():
        gr.LoginButton()
        status = gr.Markdown(_whoami_label(None))
    with gr.Tab("Single"):
        single_tab()
    with gr.Tab("Batch"):
        batch_tab()
    with gr.Tab("Dashboard"):
        dashboard_view()
    demo.load(_whoami_label, inputs=None, outputs=status)


if __name__ == "__main__":
    demo.launch()
