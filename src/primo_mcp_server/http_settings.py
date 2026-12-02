"""Settings for running the server over Streamable HTTP (remote hosting).

stdio needs none of this. Over HTTP the server must listen on a public
interface, accept the public hostname it is served under, and ideally run
stateless so any worker or instance can answer any request. Everything is
read from environment variables so the same container runs unchanged on
Render, a Towson VM, or anywhere else; CLI flags override the environment.

Environment variables:
    MCP_TRANSPORT       "stdio" (default) or "streamable-http"
    MCP_HOST            interface to bind (default 127.0.0.1; use 0.0.0.0
                        in a container or behind a reverse proxy)
    PORT / MCP_PORT     port to listen on (default 8000). PORT is the name
                        Render, Cloud Run, Heroku and similar platforms set.
    MCP_STATELESS       "true" (default) or "false"
    MCP_ALLOWED_HOSTS   comma-separated public hostnames the server is
                        reached at, e.g. "primo-mcp.onrender.com".
                        RENDER_EXTERNAL_HOSTNAME is added automatically.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field

from mcp.server.transport_security import TransportSecuritySettings

logger = logging.getLogger(__name__)

LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


@dataclass
class HttpSettings:
    host: str = "127.0.0.1"
    port: int = 8000
    stateless: bool = True
    allowed_hosts: list[str] = field(default_factory=list)

    def transport_security(self) -> TransportSecuritySettings | None:
        """Host/Origin checks for the MCP endpoint.

        With public hostnames configured, only those (and localhost, for
        health checks and local testing) are accepted. Bound to localhost
        with none configured, None lets the SDK apply its localhost-only
        default. Bound publicly with none configured, the check is turned
        off -- otherwise every request through a proxy fails with
        "421 Invalid Host header" -- and a warning says how to turn it on.
        """
        if self.allowed_hosts:
            hosts: list[str] = []
            origins: list[str] = []
            for name in [*self.allowed_hosts, "localhost", "127.0.0.1"]:
                hosts += [name, f"{name}:*"]
                origins += [f"https://{name}", f"http://{name}:*", f"https://{name}:*"]
            return TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=hosts,
                allowed_origins=origins,
            )
        if self.host in LOCAL_HOSTS:
            return None
        logger.warning(
            "Listening on %s with no MCP_ALLOWED_HOSTS set: Host-header "
            "checking is off. Set MCP_ALLOWED_HOSTS to the public hostname "
            "to turn it on.",
            self.host,
        )
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None or not value.strip():
        return default
    lowered = value.strip().lower()
    if lowered in _TRUE:
        return True
    if lowered in _FALSE:
        return False
    raise ValueError(f"Expected true/false, got {value!r}")


def _split_hosts(value: str | None) -> list[str]:
    if not value:
        return []
    hosts = []
    for part in value.split(","):
        name = part.strip().lower()
        # Accept a pasted URL as well as a bare hostname.
        for prefix in ("https://", "http://"):
            if name.startswith(prefix):
                name = name[len(prefix):]
        name = name.split("/", 1)[0]
        if name:
            hosts.append(name)
    return hosts


def resolve_http_settings(
    env: Mapping[str, str],
    host: str | None = None,
    port: int | None = None,
) -> HttpSettings:
    """Build HTTP settings from the environment, with CLI values winning."""
    resolved_port = port
    if resolved_port is None:
        raw = env.get("PORT") or env.get("MCP_PORT")
        resolved_port = int(raw) if raw else 8000

    allowed = _split_hosts(env.get("MCP_ALLOWED_HOSTS"))
    for extra in _split_hosts(env.get("RENDER_EXTERNAL_HOSTNAME")):
        if extra not in allowed:
            allowed.append(extra)

    return HttpSettings(
        host=host or env.get("MCP_HOST") or "127.0.0.1",
        port=resolved_port,
        stateless=_parse_bool(env.get("MCP_STATELESS"), default=True),
        allowed_hosts=allowed,
    )
