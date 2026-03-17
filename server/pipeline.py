"""Voice pipeline — orchestrates STT → Router → Adapter → TTS for a request."""

from __future__ import annotations

import base64
import logging
from typing import Any

from server.adapters.homeassistant import HAResult, HAServiceCall, HomeAssistantAdapter
from server.adapters.openclaw import OpenClawAdapter, OpenClawRequest
from server.providers.stt_base import STTProvider
from server.providers.tts_base import TTSProvider
from server.routers.intent_router import IntentRouter, IntentType, RoutedIntent

logger = logging.getLogger(__name__)


class VoicePipeline:
    """End-to-end voice processing pipeline."""

    def __init__(
        self,
        stt: STTProvider,
        tts: TTSProvider,
        router: IntentRouter,
        ha: HomeAssistantAdapter,
        openclaw: OpenClawAdapter,
    ) -> None:
        self.stt = stt
        self.tts = tts
        self.router = router
        self.ha = ha
        self.openclaw = openclaw

    async def process_audio(
        self,
        audio_bytes: bytes,
        satellite_id: str = "",
        room: str = "",
    ) -> dict[str, Any]:
        """Full pipeline: audio → text → intent → action → speech.

        Returns dict with keys: transcript, intent, response_text, audio_b64
        """
        # 1. STT
        result = await self.stt.transcribe(audio_bytes)
        transcript = result.text
        if not transcript:
            return {"transcript": "", "intent": None, "response_text": "", "audio_b64": ""}

        # 2. Route
        intent = self.router.route(transcript)

        # 3. Execute
        response_text = await self._execute_intent(intent, satellite_id, room)

        # 4. TTS
        tts_result = await self.tts.synthesize(response_text)
        audio_b64 = base64.b64encode(tts_result.audio_bytes).decode() if tts_result.audio_bytes else ""

        return {
            "transcript": transcript,
            "intent": {
                "type": intent.intent_type.value,
                "confidence": intent.confidence,
                "entities": intent.entities,
            },
            "response_text": response_text,
            "audio_b64": audio_b64,
        }

    async def _execute_intent(self, intent: RoutedIntent, satellite_id: str, room: str) -> str:
        """Execute the routed intent and return a natural language response."""
        if intent.intent_type == IntentType.FAST_HOME:
            return await self._handle_home(intent)
        elif intent.intent_type == IntentType.OPENCLAW:
            return await self._handle_openclaw(intent, satellite_id, room)
        else:
            return await self._handle_fallback(intent, satellite_id, room)

    async def _handle_home(self, intent: RoutedIntent) -> str:
        """Handle home-automation intents via Home Assistant."""
        entities = intent.entities
        domain = entities.get("domain", "light")
        action = entities.get("action", "toggle")
        target = entities.get("target_name", "")

        # Try to find the entity
        entity_id = await self.ha.find_entity(target) if target else None
        if not entity_id:
            # Construct a guess
            entity_id = f"{domain}.{target.replace(' ', '_')}" if target else f"{domain}.unknown"

        # Map action to HA service
        service = action
        data: dict[str, Any] = {}

        if "brightness_pct" in entities:
            service = "turn_on"
            data["brightness_pct"] = entities["brightness_pct"]
        if "temperature" in entities:
            service = "set_temperature"
            data["temperature"] = entities["temperature"]

        call = HAServiceCall(domain=domain, service=service, entity_id=entity_id, data=data or None)
        result: HAResult = await self.ha.call_service(call)

        if result.needs_confirmation:
            return result.message
        elif result.success:
            return result.message
        else:
            return f"Sorry, I couldn't do that. {result.message}"

    async def _handle_openclaw(self, intent: RoutedIntent, satellite_id: str, room: str) -> str:
        """Handle agentic tasks via OpenClaw."""
        req = OpenClawRequest(
            transcript=intent.transcript,
            satellite_id=satellite_id,
            room=room,
        )
        resp = await self.openclaw.process(req)
        return resp.text

    async def _handle_fallback(self, intent: RoutedIntent, satellite_id: str, room: str) -> str:
        """Handle general chat via OpenClaw (if enabled) or a static response."""
        req = OpenClawRequest(
            transcript=intent.transcript,
            satellite_id=satellite_id,
            room=room,
            context={"intent": "fallback_chat"},
        )
        resp = await self.openclaw.process(req)
        return resp.text
