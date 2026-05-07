"""Deploy this repo to the HF Space aelena/answer-arena.

Usage (from project root, .venv activated):
    python deploy.py
"""
from huggingface_hub import upload_folder

REPO_ID = "aelena/answer-arena"

IGNORE = [
    ".venv/*",
    "__pycache__/*",
    ".env",
    ".env.*",
    "usage.jsonl",
    "*.pyc",
    ".git/*",
    ".github/*",
    ".claude/*",
    "deploy.py",
]

if __name__ == "__main__":
    commit_url = upload_folder(
        folder_path=".",
        repo_id=REPO_ID,
        repo_type="space",
        commit_message="Deploy from CLI",
        ignore_patterns=IGNORE,
    )
    print(f"Deployed: {commit_url}")
