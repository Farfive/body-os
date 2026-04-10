from __future__ import annotations

import logging
import os

import httpx

from src.nervous_system.signals import Signal, SignalType
from src.organs.base import Organ

logger = logging.getLogger("body_os.brain")


class Brain(Organ):
    """The LLM cortex. Receives signals, reasons, returns decisions.
    Wraps Anthropic (default), OpenAI, or any provider.
    """

    name = "brain"
    vital = True

    def __init__(
        self,
        provider: str = "anthropic",
        model: str = "claude-sonnet-4-20250514",
        system_prompt: str | None = None,
        ollama_base_url: str = "http://localhost:11434",
    ) -> None:
        super().__init__()
        self.provider = provider
        self.model = model
        self.system_prompt = system_prompt or (
            "You are a BodyOS agent. You receive signals from your body's organs "
            "and respond with decisions. Be concise."
        )
        self._client = None
        self._ollama_base_url = ollama_base_url
        self._thought_count = 0

    async def on_start(self) -> None:
        if self.provider == "anthropic":
            try:
                import anthropic
                self._client = anthropic.AsyncAnthropic(
                    api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
                )
            except ImportError:
                logger.warning("anthropic package not installed — brain will echo inputs")
        elif self.provider == "openai":
            try:
                import openai
                self._client = openai.AsyncOpenAI(
                    api_key=os.environ.get("OPENAI_API_KEY", ""),
                )
            except ImportError:
                logger.warning("openai package not installed — brain will echo inputs")
        elif self.provider == "ollama":
            self._client = httpx.AsyncClient(base_url=self._ollama_base_url, timeout=120.0)
        elif self.provider == "echo":
            self._client = None  # echo mode for testing
        logger.info(f"Brain online — provider={self.provider}, model={self.model}")

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)

        if signal.type == SignalType.ALARM:
            logger.warning(f"Brain received alarm: {signal.payload}")
            return None

        if signal.type == SignalType.THINK:
            response_text = await self._reason(signal.payload.get("input", ""))
            self._thought_count += 1
            return signal.reply(
                {"output": response_text},
                signal_type=SignalType.DECISION,
            )

        return None

    async def _reason(self, user_input: str) -> str:
        if self._client is None:
            # Echo mode — useful for testing without API keys
            return f"[echo] {user_input}"

        if self.provider == "anthropic":
            return await self._reason_anthropic(user_input)
        elif self.provider == "openai":
            return await self._reason_openai(user_input)
        elif self.provider == "ollama":
            return await self._reason_ollama(user_input)
        return f"[unsupported provider: {self.provider}] {user_input}"

    async def _reason_anthropic(self, user_input: str) -> str:
        response = await self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=self.system_prompt,
            messages=[{"role": "user", "content": user_input}],
        )
        return response.content[0].text

    async def _reason_openai(self, user_input: str) -> str:
        response = await self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_input},
            ],
            max_tokens=1024,
        )
        return response.choices[0].message.content

    async def _reason_ollama(self, user_input: str) -> str:
        response = await self._client.post(
            "/api/chat",
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_input},
                ],
                "stream": False,
            },
        )
        response.raise_for_status()
        return response.json()["message"]["content"]

    async def on_stop(self) -> None:
        if self.provider == "ollama" and self._client is not None:
            await self._client.aclose()

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        base.update({
            "provider": self.provider,
            "model": self.model,
            "thoughts": self._thought_count,
        })
        return base
