"""Tests for the intent router."""

import pytest

from server.routers.intent_router import IntentRouter, IntentType
from shared.config import RouterConfig


@pytest.fixture
def router():
    return IntentRouter(RouterConfig())


class TestIntentRouter:
    def test_home_turn_on_light(self, router):
        result = router.route("Turn on the kitchen light")
        assert result.intent_type == IntentType.FAST_HOME
        assert result.entities.get("action") == "turn_on"

    def test_home_turn_off(self, router):
        result = router.route("Turn off the bedroom lamp")
        assert result.intent_type == IntentType.FAST_HOME

    def test_home_set_temperature(self, router):
        result = router.route("Set the thermostat to 72 degrees")
        assert result.intent_type == IntentType.FAST_HOME
        assert result.entities.get("temperature") == 72

    def test_home_brightness(self, router):
        result = router.route("Dim the living room light to 50%")
        assert result.intent_type == IntentType.FAST_HOME
        assert result.entities.get("brightness_pct") == 50

    def test_home_query(self, router):
        result = router.route("What is the temperature in the bedroom?")
        assert result.intent_type == IntentType.FAST_HOME

    def test_openclaw_remind(self, router):
        result = router.route("Remind me to take out the trash at 9pm")
        assert result.intent_type == IntentType.OPENCLAW

    def test_openclaw_search(self, router):
        result = router.route("Search for the best pizza places nearby")
        assert result.intent_type == IntentType.OPENCLAW

    def test_openclaw_email(self, router):
        result = router.route("Draft an email to John about the meeting")
        assert result.intent_type == IntentType.OPENCLAW

    def test_fallback_general(self, router):
        result = router.route("Tell me a joke")
        assert result.intent_type == IntentType.FALLBACK_CHAT

    def test_fallback_empty(self, router):
        result = router.route("")
        assert result.intent_type == IntentType.FALLBACK_CHAT
        assert result.confidence == 0.0

    def test_fallback_gibberish(self, router):
        result = router.route("asdfghjkl")
        assert result.intent_type == IntentType.FALLBACK_CHAT

    def test_home_vacuum(self, router):
        result = router.route("Start the vacuum")
        assert result.intent_type == IntentType.FAST_HOME

    def test_home_garage(self, router):
        result = router.route("Open the garage door")
        assert result.intent_type == IntentType.FAST_HOME
        assert result.entities.get("domain") == "cover"

    def test_home_lock(self, router):
        result = router.route("Lock the front door")
        assert result.intent_type == IntentType.FAST_HOME
        assert result.entities.get("action") == "lock"
