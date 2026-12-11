"""Build the MCP server: five tools plus the skills that compose them."""

from __future__ import annotations

import inspect
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse

from skills_mcp.skills import Skills
from skills_mcp.tools import ALL_TOOLS

SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"

skills = Skills(SKILLS_DIR)

_skill_lines = "\n".join(f"- {s.uri}: {s.frontmatter['description']}" for s in skills.skills)

INSTRUCTIONS = f"""\
This server pairs five small tools with skills that show how to combine them.
Before a multi-step task, check whether a skill fits and read its SKILL.md
with resources/read, then follow it. Skills on this server:
{_skill_lines}
"""

mcp = MCPServer(
    name="skills-over-mcp-sample",
    title="Skills over MCP sample",
    version="0.1.0",
    instructions=INSTRUCTIONS,
    extensions=[skills],
)

for fn in ALL_TOOLS:
    # cleandoc keeps descriptions identical on every Python version (3.13 strips
    # docstring indentation at compile time, 3.12 doesn't).
    mcp.add_tool(fn, description=inspect.cleandoc(fn.__doc__ or ""))


@mcp.custom_route("/", methods=["GET"])
async def index(request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "name": "skills-over-mcp-sample",
            "mcp_endpoint": "/mcp",
            "transport": "streamable-http (stateless, JSON responses)",
            "tools": [fn.__name__ for fn in ALL_TOOLS],
            "skills": [s.uri for s in skills.skills],
            "source": "https://github.com/SarathChandraBellam/skills-over-mcp-sample",
        }
    )


@mcp.custom_route("/healthz", methods=["GET"])
async def healthz(request: Request) -> JSONResponse:
    """Deep health check: runs initialize, tools/list and skills/list through the real MCP app."""
    import httpx

    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-11-25",
    }
    calls = {
        "initialize": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "healthz", "version": "0"},
        },
        "tools/list": {},
        "skills/list": {},
    }
    results = {}
    transport = httpx.ASGITransport(app=request.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://healthz") as client:
        for i, (method, params) in enumerate(calls.items(), start=1):
            r = await client.post("/mcp", json={"jsonrpc": "2.0", "id": i, "method": method, "params": params}, headers=headers)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code != 200 or "result" not in body:
                return JSONResponse({"ok": False, "failed": method, "status": r.status_code}, status_code=503)
            results[method] = body["result"]
    return JSONResponse(
        {
            "ok": True,
            "server": results["initialize"]["serverInfo"]["name"],
            "protocol_version": results["initialize"]["protocolVersion"],
            "tools": [t["name"] for t in results["tools/list"]["tools"]],
            "skills": [s["uri"] for s in results["skills/list"]["skills"]],
        }
    )


def create_app():
    """The ASGI app. Stateless + JSON responses suit serverless hosts like Vercel."""
    return mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        # A public demo behind Vercel's own host routing: allow any Host header.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
