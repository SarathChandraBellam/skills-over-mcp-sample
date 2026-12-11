"""Build the Microsoft 365 Copilot app package for the skills-over-MCP sample.

The package is a declarative agent with one MCP action (plugin manifest v2.4,
runtime type RemoteMCPServer) that points at the hosted server.

Microsoft 365 Copilot reads tools from MCP but has no notion of MCP skills yet,
so this script folds the three SKILL.md files into the agent's instructions and
pins the five tool definitions from the server's own tools/list. Run it after
changing a tool or a skill:

    uv run python copilot/build.py          # regenerate appPackage/ and build the zip
    uv run python copilot/build.py --check  # fail if appPackage/ is out of date
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PACKAGE = ROOT / "copilot" / "appPackage"
BUILD = ROOT / "copilot" / "build"
MCP_URL = "https://skills-mcp.hanlak.com/mcp"
REPO = "https://github.com/SarathChandraBellam/skills-over-mcp-sample"

# Fixed so that re-uploading the package updates the same app instead of adding a new one.
APP_ID = "5b0f6d1e-8a3c-4c47-9e1d-2f6a7b9c3e51"

TEXT_FILES = ("manifest.json", "declarativeAgent.json", "ai-plugin.json")
ICON_FILES = ("color.png", "outline.png")


def server_tools() -> list[dict]:
    """Ask the real server for its tools, over the same HTTP app that Vercel runs."""
    from starlette.testclient import TestClient

    from app import app

    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-11-25",
    }
    with TestClient(app) as client:
        r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}, headers=headers)
        r.raise_for_status()
        return r.json()["result"]["tools"]


def skill_sections() -> str:
    from skills_mcp.server import skills

    parts = []
    for skill in skills.skills:
        body = next(f.text for f in skill.files if f.uri.endswith("/SKILL.md"))
        # Drop the YAML frontmatter; Copilot only needs the steps.
        if body.startswith("---"):
            body = body.split("---", 2)[2]
        parts.append(f"## Skill: {skill.frontmatter['name']}\nWhen: {skill.frontmatter['description']}\n{body.strip()}")
        for f in skill.files:
            if not f.uri.endswith("/SKILL.md"):
                parts.append(f"### Reference for {skill.frontmatter['name']} ({f.uri})\n{f.text.strip()}")
    return "\n\n".join(parts)


def ai_plugin(tools: list[dict]) -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/copilot/plugin/v2.4/schema.json",
        "schema_version": "v2.4",
        "name_for_human": "Skills over MCP",
        "namespace": "skillsovermcp",
        "description_for_human": "Text stats, slugs, unit conversion, safe arithmetic and world time from a hosted MCP server.",
        "description_for_model": (
            "Five small, deterministic tools: text_stats, slugify, convert_units, calculate and world_time. "
            "Use calculate for any arithmetic instead of doing it yourself."
        ),
        "functions": [{"name": t["name"], "description": t.get("description", "")} for t in tools],
        "runtimes": [
            {
                "type": "RemoteMCPServer",
                "auth": {"type": "None"},
                "spec": {
                    "url": MCP_URL,
                    "mcp_tool_description": {
                        "tools": [
                            {"name": t["name"], "description": t.get("description", ""), "inputSchema": t["inputSchema"]}
                            for t in tools
                        ]
                    },
                },
                "run_for_functions": [t["name"] for t in tools],
            }
        ],
    }


def declarative_agent() -> dict:
    instructions = (
        "You help with small writing, cooking and scheduling jobs by combining five tools from the "
        "Skills over MCP action. Never do arithmetic, unit conversion or time zone maths yourself: call the tools. "
        "When a request matches one of the skills below, follow its steps in order.\n\n" + skill_sections()
    )
    if len(instructions) > 8000:
        raise SystemExit(f"Declarative agent instructions are {len(instructions)} characters; the limit is 8000.")
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.6/schema.json",
        "version": "v1.6",
        "name": "Skills over MCP",
        "description": "Sample agent that uses five tools from a hosted MCP server and follows three skills that combine them.",
        "instructions": instructions,
        "conversation_starters": [
            {"title": "Scale a recipe", "text": "Scale a recipe for 4 that uses 1.5 cups of flour and 250 g of butter up to 10 people, in grams."},
            {"title": "Plan a meeting", "text": "Find a time next Tuesday that works for Hyderabad, London and New York."},
            {"title": "Prep a blog post", "text": "Give me the reading time and a URL slug for this draft: Skills over MCP, explained."},
        ],
        "actions": [{"id": "skillsOverMcp", "file": "ai-plugin.json"}],
    }


def app_manifest() -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/teams/v1.24/MicrosoftTeams.schema.json",
        "manifestVersion": "1.24",
        "version": "0.1.0",
        "id": APP_ID,
        "developer": {
            "name": "Sarath Chandra Bellam",
            "websiteUrl": REPO,
            "privacyUrl": f"{REPO}#privacy",
            "termsOfUseUrl": f"{REPO}#terms",
        },
        "icons": {"color": "color.png", "outline": "outline.png"},
        "name": {"short": "Skills over MCP", "full": "Skills over MCP sample"},
        "description": {
            "short": "Five MCP tools and three skills, as a Copilot agent.",
            "full": (
                "A declarative agent for Microsoft 365 Copilot that calls five tools on a hosted MCP server "
                "(text_stats, slugify, convert_units, calculate, world_time) and follows three skills that "
                "combine them: blog post prep, recipe scaling and meeting planning."
            ),
        },
        "accentColor": "#4F46E5",
        "copilotAgents": {"declarativeAgents": [{"id": "skillsOverMcpAgent", "file": "declarativeAgent.json"}]},
        "permissions": ["identity"],
        "validDomains": ["skills-mcp.hanlak.com"],
    }


def render() -> dict[str, str]:
    tools = server_tools()
    docs = {
        "manifest.json": app_manifest(),
        "declarativeAgent.json": declarative_agent(),
        "ai-plugin.json": ai_plugin(tools),
    }
    return {name: json.dumps(doc, indent=2, ensure_ascii=False) + "\n" for name, doc in docs.items()}


def make_icons() -> None:
    """Draw the two icons. Only needed once; they are committed. Needs Pillow."""
    from PIL import Image, ImageDraw

    color = Image.new("RGBA", (192, 192), (79, 70, 229, 255))
    d = ImageDraw.Draw(color)
    for i, x in enumerate((44, 84, 124)):
        d.rounded_rectangle((x, 60 + i * 12, x + 24, 132 - i * 12), radius=6, fill=(255, 255, 255, 255))
    color.save(PACKAGE / "color.png")

    outline = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(outline)
    for i, x in enumerate((6, 13, 20)):
        d.rectangle((x, 9 + i * 2, x + 5, 22 - i * 2), fill=(255, 255, 255, 255))
    outline.save(PACKAGE / "outline.png")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if appPackage/ differs from what the server would generate")
    args = parser.parse_args()

    files = render()
    if args.check:
        stale = [n for n, text in files.items() if not (PACKAGE / n).exists() or (PACKAGE / n).read_text() != text]
        stale += [n for n in ICON_FILES if not (PACKAGE / n).exists()]
        if stale:
            print("Out of date: " + ", ".join(stale) + ". Run: uv run python copilot/build.py")
            return 1
        print("appPackage is up to date.")
        return 0

    PACKAGE.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (PACKAGE / name).write_text(text)
    if not all((PACKAGE / n).exists() for n in ICON_FILES):
        make_icons()  # uv run --with pillow python copilot/build.py

    BUILD.mkdir(exist_ok=True)
    out = BUILD / "skills-over-mcp-copilot.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in TEXT_FILES + ICON_FILES:
            z.write(PACKAGE / name, arcname=name)
    print(f"Wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
