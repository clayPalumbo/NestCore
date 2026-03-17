"""Home Assistant REST API adapter with entity allowlist and safety checks."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from shared.config import HAConfig

logger = logging.getLogger(__name__)


@dataclass
class HAServiceCall:
    domain: str
    service: str
    entity_id: str
    data: dict[str, Any] | None = None


@dataclass
class HAResult:
    success: bool
    message: str
    data: dict[str, Any] | None = None
    needs_confirmation: bool = False


class HomeAssistantAdapter:
    """Communicate with Home Assistant via its REST API."""

    def __init__(self, config: HAConfig) -> None:
        self._config = config
        self._client: httpx.AsyncClient | None = None

    async def startup(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=self._config.url,
            headers={
                "Authorization": f"Bearer {self._config.token}",
                "Content-Type": "application/json",
            },
            timeout=self._config.request_timeout,
        )
        # Verify connectivity
        try:
            resp = await self._client.get("/api/")
            resp.raise_for_status()
            logger.info("Connected to Home Assistant: %s", resp.json().get("message", "ok"))
        except Exception as exc:
            logger.warning("Could not connect to Home Assistant: %s", exc)

    async def shutdown(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    # ------------------------------------------------------------------
    # Safety checks
    # ------------------------------------------------------------------

    def _is_entity_allowed(self, entity_id: str) -> bool:
        """Check entity against allowlist. Empty allowlist = allow all."""
        if not self._config.entity_allowlist:
            return True
        return entity_id in self._config.entity_allowlist

    def _requires_confirmation(self, domain: str) -> bool:
        """Check if domain needs user confirmation before executing."""
        return domain in self._config.sensitive_domains

    # ------------------------------------------------------------------
    # State queries
    # ------------------------------------------------------------------

    async def get_state(self, entity_id: str) -> dict[str, Any] | None:
        """Get the current state of an entity."""
        if not self._client:
            raise RuntimeError("Adapter not started")

        try:
            resp = await self._client.get(f"/api/states/{entity_id}")
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as exc:
            logger.error("Failed to get state for %s: %s", entity_id, exc)
            return None

    async def get_states(self) -> list[dict[str, Any]]:
        """Get all entity states."""
        if not self._client:
            raise RuntimeError("Adapter not started")

        resp = await self._client.get("/api/states")
        resp.raise_for_status()
        return resp.json()

    async def find_entity(self, name: str) -> str | None:
        """Find an entity_id by friendly name (case-insensitive)."""
        states = await self.get_states()
        name_lower = name.lower()
        for state in states:
            friendly = state.get("attributes", {}).get("friendly_name", "")
            if friendly.lower() == name_lower:
                return state["entity_id"]
            if name_lower in state.get("entity_id", "").lower():
                return state["entity_id"]
        return None

    # ------------------------------------------------------------------
    # Service calls
    # ------------------------------------------------------------------

    async def call_service(self, call: HAServiceCall) -> HAResult:
        """Execute a Home Assistant service call with safety checks."""
        if not self._client:
            raise RuntimeError("Adapter not started")

        # Allowlist check
        if not self._is_entity_allowed(call.entity_id):
            msg = f"Entity {call.entity_id} is not in the allowlist"
            logger.warning(msg)
            return HAResult(success=False, message=msg)

        # Sensitive domain check
        if self._requires_confirmation(call.domain):
            logger.info(
                "Service call to sensitive domain %s.%s requires confirmation",
                call.domain,
                call.service,
            )
            return HAResult(
                success=False,
                message=f"Action on {call.domain} requires confirmation. "
                f"Are you sure you want to {call.service} {call.entity_id}?",
                needs_confirmation=True,
            )

        # Execute
        payload: dict[str, Any] = {"entity_id": call.entity_id}
        if call.data:
            payload.update(call.data)

        url = f"/api/services/{call.domain}/{call.service}"
        logger.info("HA service call: %s %s", url, payload)

        try:
            resp = await self._client.post(url, json=payload)
            resp.raise_for_status()
            return HAResult(
                success=True,
                message=f"Done. {call.service} {call.entity_id}.",
                data=resp.json() if resp.content else None,
            )
        except httpx.HTTPStatusError as exc:
            msg = f"HA service call failed: {exc.response.status_code}"
            logger.error(msg)
            return HAResult(success=False, message=msg)
        except httpx.RequestError as exc:
            msg = f"HA connection error: {exc}"
            logger.error(msg)
            return HAResult(success=False, message=msg)

    async def call_service_confirmed(self, call: HAServiceCall) -> HAResult:
        """Execute a service call, bypassing confirmation check."""
        if not self._client:
            raise RuntimeError("Adapter not started")

        if not self._is_entity_allowed(call.entity_id):
            return HAResult(success=False, message=f"Entity {call.entity_id} is not in the allowlist")

        payload: dict[str, Any] = {"entity_id": call.entity_id}
        if call.data:
            payload.update(call.data)

        url = f"/api/services/{call.domain}/{call.service}"
        logger.info("HA confirmed service call: %s %s", url, payload)

        try:
            resp = await self._client.post(url, json=payload)
            resp.raise_for_status()
            return HAResult(success=True, message=f"Done. {call.service} {call.entity_id}.")
        except Exception as exc:
            return HAResult(success=False, message=str(exc))
