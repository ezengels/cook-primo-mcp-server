"""Primo MCP Server -- search Towson University's Albert S. Cook Library (OneSearch).

Adapted from Aaron Tay's SMU fork of geheharidas/primo-mcp-server (MIT).
"""

import argparse

__version__ = "0.1.0"


def main() -> None:
    """Start the Primo MCP server."""
    from primo_mcp_server.server import mcp

    parser = argparse.ArgumentParser(
        description="Towson Primo MCP Server"
    )

    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="MCP transport (default: stdio)",
    )

    args = parser.parse_args()

    mcp.run(transport=args.transport)