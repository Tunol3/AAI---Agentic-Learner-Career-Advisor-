"""Chat model used by the agents, chosen in .env (see .env.example)."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def get_chat_model() -> BaseChatModel:
    load_dotenv(ENV_FILE)
    provider = os.getenv("LLM_PROVIDER", "").lower()
    model = os.getenv("LLM_MODEL", "")
    if provider not in ("gemini", "openai", "ollama") or not model:
        raise RuntimeError(
            "Copy .env.example to .env and set LLM_PROVIDER (gemini, openai or ollama) "
            "and LLM_MODEL"
        )
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("Set GEMINI_API_KEY in .env")
        return ChatGoogleGenerativeAI(model=model, api_key=key)
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=model)
    from langchain_ollama import ChatOllama

    return ChatOllama(model=model, temperature=0)
