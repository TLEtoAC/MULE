"""Server-side Groq chat client for SAR drafting."""
import os
from pathlib import Path

from dotenv import load_dotenv


def groq_chat():
    folder = Path(__file__).resolve().parent
    load_dotenv(folder / ".env")
    load_dotenv(folder.parent / "backend" / ".env")
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set GROQ_API_KEY in SAR/.env or the server environment")
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        base_url="https://api.groq.com/openai/v1",
        api_key=key,
        model=os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b",
        temperature=0,
        timeout=60,
        max_retries=2,
        use_responses_api=False,
    )
