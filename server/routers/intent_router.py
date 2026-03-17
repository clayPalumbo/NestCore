"""Intent router — classify utterances into fast_home / openclaw / fallback_chat."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from shared.config import RouterConfig

logger = logging.getLogger(__name__)


class IntentType(str, Enum):
    FAST_HOME = "fast_home"
    OPENCLAW = "openclaw"
    FALLBACK_CHAT = "fallback_chat"


@dataclass
class RoutedIntent:
    intent_type: IntentType
    transcript: str
    confidence: float = 1.0
    entities: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Home-automation entity extraction (lightweight, no NLP dependency)
# ---------------------------------------------------------------------------

_DOMAIN_MAP = {
    "light": ["light", "lamp", "lights", "lamps", "bulb"],
    "switch": ["switch", "plug", "outlet"],
    "fan": ["fan", "fans"],
    "cover": ["garage", "blinds", "shades", "curtain", "cover", "door"],
    "lock": ["lock", "deadbolt"],
    "climate": ["thermostat", "temperature", "ac", "heat", "heating", "cooling"],
    "media_player": ["speaker", "tv", "television", "sonos", "roku"],
    "vacuum": ["vacuum", "roomba", "roborock"],
    "scene": ["scene", "mood"],
    "script": ["script", "routine"],
}

_ACTION_MAP = {
    "turn_on": ["turn on", "switch on", "enable", "start", "activate", "brighten"],
    "turn_off": ["turn off", "switch off", "disable", "stop", "deactivate"],
    "toggle": ["toggle"],
    "open_cover": ["open"],
    "close_cover": ["close"],
    "lock": ["lock"],
    "unlock": ["unlock"],
    "set_temperature": ["set temperature", "set temp", "set the temp"],
}


def _extract_home_entities(text: str) -> dict[str, Any]:
    """Best-effort entity extraction from a home-automation utterance."""
    text_lower = text.lower()
    entities: dict[str, Any] = {}

    # Find action
    for action, patterns in _ACTION_MAP.items():
        for pat in patterns:
            if pat in text_lower:
                entities["action"] = action
                # Remove the action phrase to help isolate the target
                text_lower = text_lower.replace(pat, "", 1).strip()
                break
        if "action" in entities:
            break

    # Find domain
    for domain, keywords in _DOMAIN_MAP.items():
        for kw in keywords:
            if kw in text_lower:
                entities["domain"] = domain
                entities["device_keyword"] = kw
                break
        if "domain" in entities:
            break

    # Extract target name — everything after "the" (heuristic)
    m = re.search(r"(?:the\s+)?(\w[\w\s]*?)(?:\s+(?:to|at|in|on|off))?$", text_lower)
    if m:
        entities["target_name"] = m.group(1).strip()

    # Brightness / temperature values
    m = re.search(r"(\d+)\s*(?:%|percent)", text_lower)
    if m:
        entities["brightness_pct"] = int(m.group(1))

    m = re.search(r"(\d+)\s*(?:degrees?|°)", text_lower)
    if m:
        entities["temperature"] = int(m.group(1))

    return entities


class IntentRouter:
    """Classify transcribed text into one of three intent paths."""

    def __init__(self, config: RouterConfig) -> None:
        self._home_keywords = [k.lower() for k in config.home_keywords]
        self._openclaw_keywords = [k.lower() for k in config.openclaw_keywords]

    def route(self, transcript: str) -> RoutedIntent:
        """Determine intent from transcript text."""
        text = transcript.strip()
        if not text:
            return RoutedIntent(
                intent_type=IntentType.FALLBACK_CHAT,
                transcript=text,
                confidence=0.0,
            )

        lower = text.lower()

        # --- Check for home-automation intent ---
        home_score = sum(1 for kw in self._home_keywords if kw in lower)
        if home_score > 0:
            entities = _extract_home_entities(text)
            logger.info("Routed to FAST_HOME (score=%d): %r entities=%s", home_score, text, entities)
            return RoutedIntent(
                intent_type=IntentType.FAST_HOME,
                transcript=text,
                confidence=min(home_score / 3.0, 1.0),
                entities=entities,
            )

        # --- Check for OpenClaw / agentic intent ---
        oc_score = sum(1 for kw in self._openclaw_keywords if kw in lower)
        if oc_score > 0:
            logger.info("Routed to OPENCLAW (score=%d): %r", oc_score, text)
            return RoutedIntent(
                intent_type=IntentType.OPENCLAW,
                transcript=text,
                confidence=min(oc_score / 2.0, 1.0),
            )

        # --- Fallback: general chat ---
        logger.info("Routed to FALLBACK_CHAT: %r", text)
        return RoutedIntent(
            intent_type=IntentType.FALLBACK_CHAT,
            transcript=text,
            confidence=0.5,
        )
