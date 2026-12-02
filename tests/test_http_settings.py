"""Tests for Streamable HTTP hosting settings."""

import pytest
from starlette.testclient import TestClient

from primo_mcp_server.http_settings import resolve_http_settings


def test_defaults_are_local_and_stateless():
    s = resolve_http_settings({})
    assert (s.host, s.port, s.stateless, s.allowed_hosts) == (
        "127.0.0.1",
        8000,
        True,
        [],
    )
    # Localhost with nothing configured: defer to the SDK's localhost default.
    assert s.transport_security() is None


def test_platform_port_and_cli_override():
    assert resolve_http_settings({"PORT": "10000"}).port == 10000
    assert resolve_http_settings({"MCP_PORT": "9000"}).port == 9000
    assert resolve_http_settings({"PORT": "10000"}, port=8001).port == 8001
    assert resolve_http_settings({"MCP_HOST": "0.0.0.0"}, host="::1").host == "::1"


def test_allowed_hosts_include_render_hostname_and_strip_urls():
    s = resolve_http_settings(
        {
            "MCP_ALLOWED_HOSTS": "https://Primo.Example.edu/mcp, other.example.edu",
            "RENDER_EXTERNAL_HOSTNAME": "primo-mcp.onrender.com",
        }
    )
    assert s.allowed_hosts == [
        "primo.example.edu",
        "other.example.edu",
        "primo-mcp.onrender.com",
    ]
    security = s.transport_security()
    assert security.enable_dns_rebinding_protection
    assert "primo-mcp.onrender.com" in security.allowed_hosts
    assert "https://primo.example.edu" in security.allowed_origins


def test_public_bind_without_hosts_disables_host_check():
    security = resolve_http_settings({"MCP_HOST": "0.0.0.0"}).transport_security()
    assert security is not None
    assert not security.enable_dns_rebinding_protection


def test_stateless_flag_parsing():
    assert resolve_http_settings({"MCP_STATELESS": "false"}).stateless is False
    with pytest.raises(ValueError):
        resolve_http_settings({"MCP_STATELESS": "maybe"})


def test_health_route():
    from primo_mcp_server.server import mcp

    with TestClient(mcp.streamable_http_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
