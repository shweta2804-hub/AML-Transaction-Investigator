"""Provider-independent LLM interface.

- DeterministicClient (default): no model, fully reproducible template text.
- OllamaClient (optional): HTTP to a local Ollama server; used only if configured
  and reachable.
The LLM only EXPLAINS verified evidence / formats reports. It never queries the DB
or invents facts. Callers validate structured output and fall back deterministically
on unavailability or malformed responses.
"""
from __future__ import annotations

import os
from typing import Protocol

import httpx


class LLMClient(Protocol):
    name: str

    def complete(self, system: str, user: str) -> str:
        ...


class DeterministicClient:
    """No-op LLM: returns the deterministic fallback text supplied by the caller."""

    name = "deterministic"

    def complete(self, system: str, user: str) -> str:  # noqa: D401
        return ""


class OllamaClient:
    """Minimal Ollama HTTP client (local, no API key)."""

    name = "ollama"

    def __init__(self, host: str, model: str, timeout: float = 60.0):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout

    def complete(self, system: str, user: str) -> str:
        resp = httpx.post(
            f"{self.host}/api/generate",
            json={"model": self.model, "prompt": user, "system": system,
                  "stream": False},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json().get("response", "")


def build_client() -> LLMClient:
    """Select a client from env. Defaults to deterministic (no model needed)."""
    provider = os.environ.get("AML_LLM_PROVIDER", "none").strip().lower()
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://host.docker.internal:11434")
        model = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
        return OllamaClient(host, model)
    return DeterministicClient()


def safe_complete(client: LLMClient, system: str, user: str) -> tuple[str, bool]:
    """Return (text, used_llm). Falls back to ('', False) on any failure/empty."""
    if not isinstance(client, OllamaClient):
        return "", False
    try:
        text = client.complete(system, user)
        if text and text.strip():
            return text, True
    except Exception:
        pass
    return "", False