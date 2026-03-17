"""Tests for adapters."""

import pytest

from server.adapters.homeassistant import HAServiceCall, HomeAssistantAdapter
from server.adapters.openclaw import OpenClawAdapter, OpenClawRequest
from shared.config import HAConfig, OpenClawConfig


class TestHAAdapter:
    def test_entity_allowlist_empty_allows_all(self):
        config = HAConfig(entity_allowlist=[])
        adapter = HomeAssistantAdapter(config)
        assert adapter._is_entity_allowed("light.kitchen") is True

    def test_entity_allowlist_blocks(self):
        config = HAConfig(entity_allowlist=["light.kitchen", "switch.bedroom"])
        adapter = HomeAssistantAdapter(config)
        assert adapter._is_entity_allowed("light.kitchen") is True
        assert adapter._is_entity_allowed("light.bathroom") is False

    def test_sensitive_domain_detection(self):
        config = HAConfig()
        adapter = HomeAssistantAdapter(config)
        assert adapter._requires_confirmation("lock") is True
        assert adapter._requires_confirmation("cover") is True
        assert adapter._requires_confirmation("light") is False


class TestOpenClawAdapter:
    @pytest.mark.asyncio
    async def test_disabled_returns_fallback(self):
        config = OpenClawConfig(enabled=False)
        adapter = OpenClawAdapter(config)
        await adapter.startup()
        resp = await adapter.process(OpenClawRequest(transcript="hello"))
        assert resp.success is True
        assert "not configured" in resp.text.lower() or "heard" in resp.text.lower()
        await adapter.shutdown()
