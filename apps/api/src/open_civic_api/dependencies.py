from __future__ import annotations

from typing import cast

from fastapi import Request

from .services import Services


def services(request: Request) -> Services:
    return cast(Services, request.app.state.services)
