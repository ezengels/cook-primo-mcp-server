"""Primo MCP Server -- search Towson University's Albert S. Cook Library (OneSearch).

Adapted from Aaron Tay's SMU fork of geheharidas/primo-mcp-server (MIT).
"""

import argparse
import logging
import os

__version__ = "0.1.0"


def main() -> None:
    """Start the Primo MCP server."""
    from primo_mcp_server.http_settings import resolve_http_settings
    from primo_mcp_server.server import mcp

    parser = argparse.ArgumentParser(
        description="Towson Primo MCP Server"
    )

    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default=os.environ.get("MCP_TRANSPORT", "stdio"),
        help="MCP transport (default: stdio, or $MCP_TRANSPORT)",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="HTTP bind address (default: $MCP_HOST or 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="HTTP port (default: $PORT, $MCP_PORT or 8000)",
    )

    args = parser.parse_args()

    if args.transport == "streamable-http":
        logging.basicConfig(level=logging.INFO)
        http = resolve_http_settings(os.environ, host=args.host, port=args.port)
        mcp.settings.host = http.host
        mcp.settings.port = http.port
        mcp.settings.stateless_http = http.stateless
        security = http.transport_security()
        mcp.settings.transport_security = security
        if security is None:
            checked = "localhost only"
        elif security.enable_dns_rebinding_protection:
            checked = ", ".join(http.allowed_hosts)
        else:
            checked = "any (host check off)"
        logging.getLogger(__name__).info(
            "Streamable HTTP on %s:%s%s (stateless=%s, allowed hosts=%s)",
            http.host,
            http.port,
            mcp.settings.streamable_http_path,
            http.stateless,
            checked,
        )

    mcp.run(transport=args.transport)
