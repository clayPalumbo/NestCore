"""OpenClaw adapter — routes voice transcripts to a dedicated OpenClaw agent (Piper).

The voice satellite server doesn't do LLM inference itself. Instead it forwards
transcripts to an OpenClaw agent (default agentId: "voice-satellite", a.k.a. Piper)
which has its own personality, tools, memory, and workspace at
~/.openclaw/workspace-voice-satellite/.

Communication uses OpenClaw's session/agent APIs — specifically the
sessions_send endpoint to post a message to the agent and receive a response.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import httpx

from shared.config import OpenClawConfig

logger = logging.getLogger(__name__)


@dataclass
class OpenClawRequest:
    transcript: str
    satellite_id: str = ""
    room: str = ""
    context: dict[str, Any] = field(default_factory=dict)


@dataclass
class OpenClawResponse:
    text: str
    actions: list[dict[str, Any]] = field(default_factory=list)
    success: bool = True


class OpenClawAdapterBase(ABC):
    """Abstract interface — swap in your own implementation."""

    @abstractmethod
    async def process(self, request: OpenClawRequest) -> OpenClawResponse:
        ...

    @abstractmethod
    async def startup(self) -> None:
        ...

    @abstractmethod
    async def shutdown(self) -> None:
        ...


class OpenClawAdapter(OpenClawAdapterBase):
    """Routes voice transcripts to the Piper agent via OpenClaw's session APIs.

    Piper (agentId: "voice-satellite") is a dedicated OpenClaw agent with its own
    personality, tools, and memory. This adapter sends the transcript as a
    message to Piper and returns the agent's response as spoken text.

    API flow:
        POST {endpoint}/v1/sessions/send
        {
            "agentId": "voice-satellite",
            "message": "<transcript>",
            "context": { "satellite_id": "...", "room": "...", "channel": "voice" }
        }

    The agent responds with:
        { "response": "...", "actions": [...] }
    """

    def __init__(self, config: OpenClawConfig) -> None:
        self._config = config
        self._client: httpx.AsyncClient | None = None

    async def startup(self) -> None:
        if self._config.enabled:
            self._client = httpx.AsyncClient(
                base_url=self._config.endpoint,
                headers={"Authorization": f"Bearer {self._config.api_key}"},
                timeout=self._config.timeout,
            )
            logger.info(
                "OpenClaw adapter ready — endpoint=%s agentId=%s (Piper)",
                self._config.endpoint,
                self._config.agent_id,
            )
        else:
            logger.info("OpenClaw adapter disabled — using fallback echo mode")

    async def shutdown(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    async def process(self, request: OpenClawRequest) -> OpenClawResponse:
        if not self._config.enabled or not self._client:
            return OpenClawResponse(
                text=(
                    f'I heard: "{request.transcript}". '
                    "The Piper agent is not configured yet. "
                    "Enable OpenClaw integration to route voice commands to Piper."
                ),
                success=True,
            )

        try:
            payload = {
                "agentId": self._config.agent_id,
                "message": request.transcript,
                "context": {
                    "channel": "voice",
                    "satellite_id": request.satellite_id,
                    "room": request.room,
                    **request.context,
                },
            }
            logger.info(
                "Sending to Piper (agent=%s): %r",
                self._config.agent_id,
                request.transcript[:120],
            )
            resp = await self._client.post("/v1/sessions/send", json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data.get("response", data.get("text", data.get("message", "")))
            actions = data.get("actions", [])
            logger.info("Piper response (%d chars, %d actions)", len(text), len(actions))
            return OpenClawResponse(text=text, actions=actions, success=True)
        except httpx.TimeoutException:
            logger.error("Piper agent timed out after %.1fs", self._config.timeout)
            return OpenClawResponse(
                text="Sorry, the request took too long. Please try again.",
                success=False,
            )
        except Exception as exc:
            logger.error("OpenClaw request to Piper failed: %s", exc)
            return OpenClawResponse(
                text="Sorry, I couldn't process that request right now.",
                success=False,
            )
