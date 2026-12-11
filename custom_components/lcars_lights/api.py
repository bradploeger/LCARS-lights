"""Small async client for the LCARS Lights firmware HTTP API."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp


class LcarsConnectionError(Exception):
    """The Pico could not be reached or returned something unexpected."""


def normalize_host(host: str) -> str:
    """Accept '192.168.1.5', 'http://192.168.1.5/', 'lcars-lights.local:80'."""
    host = host.strip()
    for prefix in ("http://", "https://"):
        if host.lower().startswith(prefix):
            host = host[len(prefix):]
    return host.strip("/")


class LcarsApi:
    """Talks to one LCARS Lights controller."""

    def __init__(self, session: aiohttp.ClientSession, host: str) -> None:
        self._session = session
        self.host = normalize_host(host)

    @property
    def base_url(self) -> str:
        return f"http://{self.host}"

    async def _request(self, method: str, path: str, payload: dict | None = None) -> Any:
        try:
            async with asyncio.timeout(10):
                async with self._session.request(
                    method, self.base_url + path, json=payload
                ) as resp:
                    resp.raise_for_status()
                    return await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise LcarsConnectionError(str(err) or type(err).__name__) from err

    async def get_state(self) -> dict[str, Any]:
        """Current settings plus an 'info' block (ip, mac, version...)."""
        data = await self._request("GET", "/api/state")
        if not isinstance(data, dict) or "info" not in data:
            raise LcarsConnectionError("unexpected response from device")
        return data

    async def set_state(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Apply changes; returns the full new state."""
        return await self._request("POST", "/api/state", changes)

    async def get_patterns(self) -> list[dict[str, Any]]:
        """[{id, name, cat, uses}, ...]"""
        data = await self._request("GET", "/api/patterns")
        if not isinstance(data, list):
            raise LcarsConnectionError("unexpected pattern list")
        return data
