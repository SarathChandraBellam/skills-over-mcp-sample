"""Build the MCP server: five tools plus the skills that compose them."""

from __future__ import annotations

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
    mcp.add_tool(fn)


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


def create_app():
    """The ASGI app. Stateless + JSON responses suit serverless hosts like Vercel."""
    return mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        # A public demo behind Vercel's own host routing: allow any Host header.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
