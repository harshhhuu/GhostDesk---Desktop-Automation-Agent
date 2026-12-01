"""
GhostDesk LLM Provider — Model-agnostic abstraction layer.

Supports Gemini (default) and any OpenAI-compatible API (OpenRouter/Nemotron).
The planner and executor call `provider.generate()` without knowing which model is behind it.
"""

import base64
import json
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any

from backend.db.database import get_setting
from backend.config import DEFAULT_MODEL


class LLMProvider(ABC):
    """Base class for all LLM providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        images: Optional[List[bytes]] = None,
        json_mode: bool = False,
        temperature: float = 0.2,
    ) -> str:
        """Generate a response from the LLM.

        Args:
            prompt: The user prompt / task description.
            system_prompt: Optional system instructions.
            images: Optional list of image bytes (for vision).
            json_mode: If True, request structured JSON output.
            temperature: Sampling temperature (lower = more deterministic).

        Returns:
            The generated text response.
        """
        ...


class GeminiProvider(LLMProvider):
    """Google Gemini provider using the google-genai SDK."""

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL):
        from google import genai
        self.client = genai.Client(api_key=api_key)
        self.model = model

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        images: Optional[List[bytes]] = None,
        json_mode: bool = False,
        temperature: float = 0.2,
    ) -> str:
        from google.genai import types

        # Build content parts
        contents: List[Any] = []

        # Add images if provided (vision)
        if images:
            for img_bytes in images:
                contents.append(types.Part.from_bytes(data=img_bytes, mime_type="image/png"))

        # Add text prompt
        contents.append(prompt)

        # Build generation config
        config_kwargs: Dict[str, Any] = {"temperature": temperature}
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        config = types.GenerateContentConfig(**config_kwargs)

        import asyncio
        from backend.config import FALLBACK_MODEL

        # Build candidate fallback cascade, ensuring deduplication
        candidate_models = [self.model, FALLBACK_MODEL, "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]
        models_to_try = []
        for m in candidate_models:
            if m and m not in models_to_try:
                models_to_try.append(m)

        last_error = None

        for model_name in models_to_try:
            for attempt in range(2):
                try:
                    response = await self.client.aio.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                    text = ""
                    try:
                        text = response.text or ""
                    except Exception:
                        pass
                    if not text and response.candidates and response.candidates[0].content:
                        parts = response.candidates[0].content.parts or []
                        text = "".join(getattr(p, "text", "") for p in parts if hasattr(p, "text"))
                    if text:
                        return text
                except Exception as e:
                    last_error = e
                    err_str = str(e).lower()
                    if "429" in err_str or "quota" in err_str:
                        print(f"Gemini API quota exhausted on {model_name} ({e}), switching to fallback model immediately...")
                        break
                    elif "503" in err_str or "unavailable" in err_str or "demand" in err_str:
                        print(f"Gemini API transient error on {model_name} ({e}), retrying (attempt {attempt + 1}/2)...")
                        await asyncio.sleep(1.0)
                        continue
                    else:
                        break

        if last_error:
            raise last_error
        return ""


class OpenRouterProvider(LLMProvider):
    """OpenAI-compatible provider for OpenRouter (Nemotron, etc.)."""

    def __init__(self, api_key: str, model: str = "nvidia/llama-3.1-nemotron-70b-instruct:free"):
        import httpx
        self.api_key = api_key
        self.model = model
        self.base_url = "https://openrouter.ai/api/v1"
        self._client = httpx.AsyncClient(timeout=60.0)

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        images: Optional[List[bytes]] = None,
        json_mode: bool = False,
        temperature: float = 0.2,
    ) -> str:
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        # Build user message content
        user_content: Any
        if images:
            # Multimodal message
            parts: List[Dict[str, Any]] = []
            for img_bytes in images:
                b64 = base64.b64encode(img_bytes).decode("utf-8")
                parts.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{b64}"}
                })
            parts.append({"type": "text", "text": prompt})
            user_content = parts
        else:
            user_content = prompt

        messages.append({"role": "user", "content": user_content})

        body: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        response = await self._client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


# --- Local fallback ---

class OllamaProvider(LLMProvider):
    """Local Ollama provider selected by the offline fallback setting."""

    def __init__(self, model: str = "llama3.2"):
        self.model = model

    async def generate(self, prompt: str, system_prompt: Optional[str] = None,
                       images: Optional[List[bytes]] = None, json_mode: bool = False,
                       temperature: float = 0.2) -> str:
        import httpx

        user_message: Dict[str, Any] = {"role": "user", "content": prompt}
        if images:
            user_message["images"] = [base64.b64encode(image).decode("ascii") for image in images]
        messages = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + [user_message]
        body: Dict[str, Any] = {"model": self.model, "messages": messages, "stream": False,
                                "options": {"temperature": temperature}}
        if json_mode:
            body["format"] = "json"

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post("http://127.0.0.1:11434/api/chat", json=body)
                response.raise_for_status()
                content = response.json().get("message", {}).get("content", "")
                if not content:
                    raise RuntimeError("Ollama returned an empty response.")
                return content
        except httpx.ConnectError as exc:
            raise RuntimeError("Ollama is not running at 127.0.0.1:11434. Start Ollama and install the configured model, then retry.") from exc


class FallbackProvider(LLMProvider):
    """Use a local provider if the configured online provider fails."""

    def __init__(self, primary: LLMProvider, fallback: LLMProvider):
        self.primary = primary
        self.fallback = fallback

    async def generate(self, prompt: str, system_prompt: Optional[str] = None,
                       images: Optional[List[bytes]] = None, json_mode: bool = False,
                       temperature: float = 0.2) -> str:
        try:
            return await self.primary.generate(prompt, system_prompt, images, json_mode, temperature)
        except Exception as primary_error:
            try:
                return await self.fallback.generate(prompt, system_prompt, images, json_mode, temperature)
            except Exception as fallback_error:
                raise RuntimeError(f"AI provider failed ({primary_error}); Ollama fallback failed ({fallback_error}).") from fallback_error


# --- Factory ---

def get_provider(model_name: Optional[str] = None) -> LLMProvider:
    """Factory: returns the correct LLM provider based on model name.

    Reads API key from the database. Falls back to Gemini Flash if no model specified.
    """
    model = model_name or get_setting("model", None) or DEFAULT_MODEL
    api_key = get_setting("gemini_api_key", "")
    fallback = get_setting("fallback", "ollama")

    if not api_key and fallback == "ollama":
        return OllamaProvider(get_setting("ollama_model", "llama3.2") or "llama3.2")
    if not api_key:
        raise ValueError("No API key configured. Set it in Settings → Gemini API Key.")

    # Route to the correct provider
    if model.startswith("nvidia/") or model.startswith("openrouter/"):
        # OpenRouter models — use the same key field for simplicity
        openrouter_key = get_setting("openrouter_api_key", api_key)
        return OpenRouterProvider(api_key=openrouter_key, model=model)
    else:
        # Default to Gemini
        primary = GeminiProvider(api_key=api_key, model=model)
        if fallback == "ollama":
            return FallbackProvider(primary, OllamaProvider(get_setting("ollama_model", "llama3.2") or "llama3.2"))
        return primary
