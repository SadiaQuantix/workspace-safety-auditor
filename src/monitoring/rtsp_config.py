"""Safe parsing primitives for site-local RTSP camera configuration.

This module validates configuration only. It does not connect to cameras or make
RTSP credentials available to the hosted dashboard.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit
import re


_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class RTSPSource:
    """Validated RTSP endpoint; keep the raw URL local and out of logs."""

    url: str = field(repr=False)
    scheme: str
    host: str
    port: int
    path: str
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)

    @property
    def redacted_url(self) -> str:
        """Return a display-safe URL with credentials and query removed."""
        authority = f"[{self.host}]" if ":" in self.host and not self.host.startswith("[") else self.host
        default_port = 554
        port_part = "" if self.port == default_port else f":{self.port}"
        return f"{self.scheme}://{authority}{port_part}{self.path or '/'}"


def parse_rtsp_source(value: str) -> RTSPSource:
    """Validate an RTSP/RTSPS URL without exposing credentials in exceptions."""
    if not isinstance(value, str):
        raise ValueError("Camera stream URL must be text")
    if _CONTROL_CHARS.search(value):
        raise ValueError("Camera stream URL contains invalid characters")
    raw = value.strip()
    if not raw or len(raw) > 2048:
        raise ValueError("Camera stream URL is empty, too long, or contains invalid characters")

    try:
        parsed = urlsplit(raw)
        scheme = parsed.scheme.lower()
        if scheme not in {"rtsp", "rtsps"}:
            raise ValueError
        host = parsed.hostname
        port = parsed.port or 554
        if not host or not parsed.path or parsed.fragment:
            raise ValueError
        if not 1 <= port <= 65535:
            raise ValueError
        if any(char.isspace() for char in host):
            raise ValueError
        username = parsed.username or ""
        password = parsed.password or ""
        if len(username) > 256 or len(password) > 512:
            raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError(
            "Invalid camera URL. Use rtsp:// or rtsps:// with a valid host and stream path."
        ) from None

    return RTSPSource(
        url=raw,
        scheme=scheme,
        host=host,
        port=port,
        path=parsed.path,
        username=username,
        password=password,
    )
