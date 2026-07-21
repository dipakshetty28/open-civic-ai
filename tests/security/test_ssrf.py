import socket

import pytest
from open_civic_connectors.http import UnsafeDestination, validate_url_destination


@pytest.mark.parametrize(
    "url", ["http://127.0.0.1/x", "http://169.254.169.254/latest/meta-data", "file:///etc/passwd"]
)
def test_blocks_private_and_non_http_destinations(url: str) -> None:
    with pytest.raises(UnsafeDestination):
        validate_url_destination(url)


def test_blocks_dns_rebinding_target(monkeypatch) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))],
    )
    with pytest.raises(UnsafeDestination):
        validate_url_destination("https://public.example")
