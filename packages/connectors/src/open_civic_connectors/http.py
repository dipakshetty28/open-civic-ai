from __future__ import annotations

import asyncio
import ipaddress
import random
import socket
from collections.abc import Iterable
from typing import Any, cast
from urllib.parse import urljoin, urlparse

import httpx

from .base import ConnectorError


class UnsafeDestination(ConnectorError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="unsafe_destination", retryable=False)


def _is_forbidden_ip(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return any(
        (
            ip.is_private,
            ip.is_loopback,
            ip.is_link_local,
            ip.is_multicast,
            ip.is_reserved,
            ip.is_unspecified,
        )
    )


def validate_url_destination(url: str, allowed_hosts: Iterable[str] = ()) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeDestination("Only HTTP and HTTPS destinations are allowed")
    if not parsed.hostname:
        raise UnsafeDestination("Destination host is missing")
    hostname = parsed.hostname.lower().rstrip(".")
    allowed = {host.lower().rstrip(".") for host in allowed_hosts}
    if allowed and hostname not in allowed and not any(hostname.endswith("." + h) for h in allowed):
        raise UnsafeDestination("Destination host is not in the configured allowlist")
    if hostname in {"localhost", "metadata.google.internal"}:
        raise UnsafeDestination("Local and cloud metadata hosts are blocked")
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        try:
            answers = socket.getaddrinfo(
                hostname, parsed.port or (443 if parsed.scheme == "https" else 80)
            )
        except socket.gaierror as exc:
            raise UnsafeDestination(f"Destination could not be resolved: {hostname}") from exc
        addresses = {cast(str, item[4][0]) for item in answers}
        if not addresses:
            raise UnsafeDestination("Destination resolved to no addresses") from None
        if any(_is_forbidden_ip(address) for address in addresses):
            raise UnsafeDestination(
                "Destination resolves to a private or special-use address"
            ) from None
    else:
        if _is_forbidden_ip(str(literal)):
            raise UnsafeDestination("Private or special-use IP destinations are blocked")


class SafeAsyncClient:
    def __init__(
        self,
        *,
        timeout: float = 30.0,
        allowed_hosts: Iterable[str] = (),
        headers: dict[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        max_redirects: int = 5,
        max_attempts: int = 4,
    ) -> None:
        self.allowed_hosts = tuple(allowed_hosts)
        self.max_redirects = max_redirects
        self.max_attempts = max_attempts
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            headers=headers,
            follow_redirects=False,
            transport=transport,
        )

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        current = url
        for redirect_count in range(self.max_redirects + 1):
            validate_url_destination(current, self.allowed_hosts)
            response: httpx.Response | None = None
            for attempt in range(self.max_attempts):
                try:
                    response = await self.client.request(method, current, **kwargs)
                    if response.status_code not in {429, 500, 502, 503, 504}:
                        break
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    if attempt + 1 == self.max_attempts:
                        raise ConnectorError(
                            f"HTTP request failed after {self.max_attempts} attempts: {exc}",
                            code="network_error",
                            retryable=True,
                        ) from exc
                retry_after = 0.0
                if response is not None:
                    try:
                        retry_after = float(response.headers.get("retry-after", "0"))
                    except ValueError:
                        retry_after = 0.0
                await asyncio.sleep(
                    max(retry_after, min(4.0, (2**attempt) * 0.1 + random.random() * 0.2))
                )
            assert response is not None
            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("location")
                if not location:
                    raise ConnectorError(
                        "Redirect response missing Location header", code="bad_redirect"
                    )
                if redirect_count == self.max_redirects:
                    raise ConnectorError("Too many redirects", code="too_many_redirects")
                current = urljoin(current, location)
                continue
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                retryable = response.status_code in {429, 500, 502, 503, 504}
                raise ConnectorError(
                    f"Source returned HTTP {response.status_code}",
                    code="http_error",
                    retryable=retryable,
                ) from exc
            return response
        raise ConnectorError("Unexpected redirect processing failure")

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", url, **kwargs)

    async def close(self) -> None:
        await self.client.aclose()
