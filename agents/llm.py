"""Chat model used by the agents, chosen in .env (see .env.example)."""

import os

from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel


def get_chat_model() -> BaseChatModel:
    load_dotenv()
    provider = os.getenv("LLM_PROVIDER", "").lower()
    model = os.getenv("LLM_MODEL", "")
    if provider not in ("openai", "ollama") or not model:
        raise RuntimeError("Set LLM_PROVIDER (openai or ollama) and LLM_MODEL in .env")
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=model)
    from langchain_ollama import ChatOllama

    return ChatOllama(model=model, temperature=0)
