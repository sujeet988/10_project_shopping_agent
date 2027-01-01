"""Groq chat models. An Azure OpenAI adapter can sit next to this file later."""

from langchain_groq import ChatGroq


def groq_model(name: str) -> ChatGroq:
    return ChatGroq(model=name, temperature=0)
