"""Configurable LLM provider for the Orchestrate marketing agent.

The agent works with **no** model configured (deterministic evidence engine).
When credentials are present in the environment, the agent will call the model to
synthesize interpretations, creative analysis and narratives.  Nothing here is
called unless a provider is configured, and calls/tokens are always accounted for
so the run report is truthful.

Supported providers (all optional):

    OPENAI_API_KEY      + OPENAI_MODEL       (default gpt-4o-mini)
    ANTHROPIC_API_KEY   + ANTHROPIC_MODEL    (default claude-3-5-sonnet-latest)
    GOOGLE_API_KEY      + GOOGLE_MODEL       (Gemini generateContent)
    ORCHESTRATE_LLM_BASE_URL / ORCHESTRATE_LLM_API_KEY / ORCHESTRATE_LLM_MODEL
                        (any OpenAI-compatible chat endpoint)
    ORCHESTRATE_VISION_MODEL  (optional image-capable model name)

No network happens at import time.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
import urllib.error
from typing import Optional, Tuple, Dict, Any


class LLMResult:
    def __init__(self, text: str, model: str, provider: str,
                 input_tokens: int = 0, output_tokens: int = 0):
        self.text = text
        self.model = model
        self.provider = provider
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


class LLMClient:
    """Thin, dependency-free wrapper over several chat providers."""

    def __init__(self) -> None:
        self.provider = None
        self.model = None
        self.api_key = None
        self.base_url = None
        self.vision_model = os.environ.get("ORCHESTRATE_VISION_MODEL")
        self._configure()

        # Accounting (always truthful)
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.errors = 0
        self.last_error: Optional[str] = None
        # Approximate price per 1M tokens (USD); used only for the report.
        self.price_in = 0.0
        self.price_out = 0.0

    def _configure(self) -> None:
        if os.environ.get("OPENAI_API_KEY"):
            self.provider = "openai"
            self.api_key = os.environ["OPENAI_API_KEY"]
            self.model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
            self.base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
            self.price_in, self.price_out = 0.15, 0.60  # gpt-4o-mini order of magnitude
        elif os.environ.get("ANTHROPIC_API_KEY"):
            self.provider = "anthropic"
            self.api_key = os.environ["ANTHROPIC_API_KEY"]
            self.model = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
            self.base_url = "https://api.anthropic.com/v1/messages"
            self.price_in, self.price_out = 3.0, 15.0
        elif os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"):
            self.provider = "google"
            self.api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
            self.model = os.environ.get("GOOGLE_MODEL", "gemini-1.5-flash")
            self.price_in, self.price_out = 0.075, 0.30
        elif os.environ.get("ORCHESTRATE_LLM_API_KEY"):
            self.provider = "openai_compatible"
            self.api_key = os.environ["ORCHESTRATE_LLM_API_KEY"]
            self.model = os.environ.get("ORCHESTRATE_LLM_MODEL", "gpt-4o-mini")
            self.base_url = os.environ.get("ORCHESTRATE_LLM_BASE_URL", "https://api.openai.com/v1")
            self.price_in = float(os.environ.get("ORCHESTRATE_LLM_PRICE_IN", "0"))
            self.price_out = float(os.environ.get("ORCHESTRATE_LLM_PRICE_OUT", "0"))

    # ------------------------------------------------------------------ utils
    def available(self) -> bool:
        return self.provider is not None

    def vision_available(self) -> bool:
        return bool(self.provider and self.vision_model)

    def estimate_cost(self) -> float:
        return round(self.input_tokens / 1e6 * self.price_in +
                     self.output_tokens / 1e6 * self.price_out, 6)

    def usage(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.input_tokens + self.output_tokens,
            "estimated_cost_usd": self.estimate_cost(),
            "errors": self.errors,
            "last_error": self.last_error,
        }

    # --------------------------------------------------------------- provider
    def _post_json(self, url: str, headers: Dict[str, str], payload: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def complete(self, system: str, user: str, max_tokens: int = 512,
                 temperature: float = 0.2) -> Optional[LLMResult]:
        """Return an LLMResult, or None when no provider is configured."""
        if not self.available():
            return None
        try:
            if self.provider in ("openai", "openai_compatible"):
                url = self.base_url.rstrip("/") + "/chat/completions"
                payload = {
                    "model": self.model,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": user}],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                out = self._post_json(url, {
                    "Authorization": "Bearer " + self.api_key,
                    "Content-Type": "application/json",
                }, payload)
                text = out["choices"][0]["message"]["content"]
                usage = out.get("usage", {})
                res = LLMResult(text, self.model, self.provider,
                                usage.get("prompt_tokens", 0),
                                usage.get("completion_tokens", 0))
            elif self.provider == "anthropic":
                payload = {
                    "model": self.model,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "system": system,
                    "messages": [{"role": "user", "content": user}],
                }
                out = self._post_json(self.base_url, {
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                }, payload)
                text = "".join(b.get("text", "") for b in out.get("content", []))
                usage = out.get("usage", {})
                res = LLMResult(text, self.model, self.provider,
                                usage.get("input_tokens", 0),
                                usage.get("output_tokens", 0))
            elif self.provider == "google":
                url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                       f"{self.model}:generateContent?key={self.api_key}")
                payload = {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"parts": [{"text": user}]}],
                    "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
                }
                out = self._post_json(url, {"Content-Type": "application/json"}, payload)
                text = out["candidates"][0]["content"]["parts"][0]["text"]
                um = out.get("usageMetadata", {})
                res = LLMResult(text, self.model, self.provider,
                                um.get("promptTokenCount", 0),
                                um.get("candidatesTokenCount", 0))
            else:  # pragma: no cover
                return None
        except Exception as exc:  # network/credential errors are non-fatal
            self.errors += 1
            self.last_error = f"{type(exc).__name__}: {exc}"
            return None

        self.calls += 1
        self.input_tokens += res.input_tokens
        self.output_tokens += res.output_tokens
        return res

    def caption_image(self, image_b64: str, mime: str = "image/png",
                      prompt: str = "Describe the marketing creative briefly.") -> Optional[LLMResult]:
        """Vision caption when a vision model + provider are configured."""
        if not self.vision_available():
            return None
        # OpenAI-style multimodal message (works for most compatible endpoints).
        try:
            if self.provider in ("openai", "openai_compatible"):
                url = self.base_url.rstrip("/") + "/chat/completions"
                payload = {
                    "model": self.vision_model,
                    "messages": [{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url",
                             "image_url": {"url": f"data:{mime};base64,{image_b64}"}},
                        ],
                    }],
                    "max_tokens": 200,
                }
                out = self._post_json(url, {
                    "Authorization": "Bearer " + self.api_key,
                    "Content-Type": "application/json",
                }, payload)
                text = out["choices"][0]["message"]["content"]
                usage = out.get("usage", {})
                self.calls += 1
                self.input_tokens += usage.get("prompt_tokens", 0)
                self.output_tokens += usage.get("completion_tokens", 0)
                return LLMResult(text, self.vision_model, self.provider,
                                 usage.get("prompt_tokens", 0),
                                 usage.get("completion_tokens", 0))
        except Exception as exc:
            self.errors += 1
            self.last_error = f"{type(exc).__name__}: {exc}"
        return None


# Process-wide default client.  Re-created on demand so tests can override env.
_DEFAULT: Optional[LLMClient] = None


def get_client(refresh: bool = False) -> LLMClient:
    global _DEFAULT
    if _DEFAULT is None or refresh:
        _DEFAULT = LLMClient()
    return _DEFAULT


if __name__ == "__main__":
    c = get_client(refresh=True)
    print("LLM available:", c.available(), "provider:", c.provider, "model:", c.model)
    print("Vision available:", c.vision_available())
    if c.available():
        r = c.complete("You are a terse assistant.", "Say OK once.")
        print(r.text if r else "call failed", c.usage())
    else:
        print("No provider configured — deterministic engine will be used.")
