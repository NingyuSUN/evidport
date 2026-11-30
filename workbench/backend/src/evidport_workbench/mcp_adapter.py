"""Expose the workbench's source-grounded validator through the optional upstream MCP SDK."""

from .audit import evaluate
from .models import AuditCard, AuditRequest


def audit_evidence(request: AuditRequest) -> AuditCard:
    """Validate a structured claim against a supplied page snapshot and its quoted evidence."""
    return evaluate(request)


def main() -> None:
    try:
        from mcp.server import MCPServer
    except ImportError as exc:
        raise SystemExit("Install the evidport[mcp] optional dependencies to run this server.") from exc
    server = MCPServer("bioai-evidence-validator-workbench", version="0.1.0")
    server.tool()(audit_evidence)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
