"""Optional language-model client for the Explainer.

Default provider is `template`: no model, no network, and the Explainer composes
its answer by quoting the retrieved passages. `ollama` and `openai` are thin
HTTP clients so a real model can be switched on with one environment variable.
The backend's local question generator and grader do not call a model: they are
stand-ins, and QUESTION_GENERATOR_BASE_URL / GRADER_BASE_URL replace them with the
LLM-backed service in quiz_service/.
"""
from __future__ import annotations

import logging

import httpx

log = logging.getLogger("tutor.llm")


class LLM:
    name = "template"
    available = False

    def complete(self, system: str, prompt: str, *, temperature: float = 0.0, max_tokens: int = 600) -> str:
        raise RuntimeError("no language model is configured")


class TemplateLLM(LLM):
    name = "template"
    available = False


class OllamaLLM(LLM):
    name = "ollama"
    available = True

    def __init__(self, base_url: str, model: str, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def complete(self, system: str, prompt: str, *, temperature: float = 0.0, max_tokens: int = 600) -> str:
        response = httpx.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return str(response.json().get("message", {}).get("content", "")).strip()


class OpenAICompatibleLLM(LLM):
    name = "openai"
    available = True

    def __init__(self, base_url: str, model: str, api_key: str = "", timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def complete(self, system: str, prompt: str, *, temperature: float = 0.0, max_tokens: int = 600) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers=headers,
            json={
                "model": self.model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return str(response.json()["choices"][0]["message"]["content"]).strip()


def build_llm(provider: str, base_url: str, model: str, api_key: str, timeout: float) -> LLM:
    provider = (provider or "template").lower()
    if provider == "ollama":
        log.info("explainer model: ollama %s at %s", model, base_url)
        return OllamaLLM(base_url, model, timeout)
    if provider in {"openai", "openai_compatible", "vllm"}:
        log.info("explainer model: openai-compatible %s at %s", model, base_url)
        return OpenAICompatibleLLM(base_url, model, api_key, timeout)
    log.info("explainer model: template (no model configured)")
    return TemplateLLM()
