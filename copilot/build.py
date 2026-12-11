"""Build the Microsoft 365 Copilot app package for the skills-over-MCP sample.

The package is a declarative agent with one MCP action (plugin manifest v2.4,
runtime type RemoteMCPServer) that points at the hosted server.

The MCP action uses dynamic tool discovery: Copilot reads the server's
tools/list itself at the start of each session, so no tool is pinned here and a
new or changed tool reaches Copilot without a new package. Copilot reads tools
only, not resources, so it doesn't load the server's skills; following the Skills
extension, the server adds no tools for them and the instructions carry no copy.
Run this after changing the package metadata:

    uv run python copilot/build.py          # regenerate appPackage/ and build the zip
    uv run python copilot/build.py --check  # fail if appPackage/ is out of date
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PACKAGE = ROOT / "copilot" / "appPackage"
BUILD = ROOT / "copilot" / "build"
MCP_URL = "https://skills-mcp.hanlak.com/mcp"
REPO = "https://github.com/SarathChandraBellam/skills-over-mcp-sample"

# Fixed so that re-uploading the package updates the same app instead of adding a new one.
APP_ID = "5b0f6d1e-8a3c-4c47-9e1d-2f6a7b9c3e51"

TEXT_FILES = ("manifest.json", "declarativeAgent.json", "ai-plugin.json")
ICON_FILES = ("color.png", "outline.png")


def ai_plugin() -> dict:
    # Dynamic tool discovery: no pinned tools, run_for_functions "*", spec holds only the URL.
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
        "functions": [],
        "runtimes": [
            {
                "type": "RemoteMCPServer",
                "auth": {"type": "None"},
                "spec": {"url": MCP_URL},
                "run_for_functions": ["*"],
            }
        ],
    }


def declarative_agent() -> dict:
    instructions = (
        "You help with small writing, cooking and scheduling jobs using five tools from the Skills over MCP action: "
        "text_stats (word count and reading time), slugify (URL slugs), convert_units (metric and US units), "
        "calculate (arithmetic) and world_time (time in another time zone). Never do arithmetic, unit conversion "
        "or time zone maths yourself: call the tools."
    )
    if len(instructions) > 8000:
        raise SystemExit(f"Declarative agent instructions are {len(instructions)} characters; the limit is 8000.")
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.6/schema.json",
        "version": "v1.6",
        "name": "Skills over MCP",
        "description": "Sample agent that uses five tools from a hosted MCP server.",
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
            "short": "Five tools from a hosted MCP server, as a Copilot agent.",
            "full": (
                "A declarative agent for Microsoft 365 Copilot that calls five tools on a hosted MCP server "
                "(text_stats, slugify, convert_units, calculate, world_time). The server also serves skills, "
                "which Copilot doesn't read, so this agent uses the tools only."
            ),
        },
        "accentColor": "#4F46E5",
        "copilotAgents": {"declarativeAgents": [{"id": "skillsOverMcpAgent", "file": "declarativeAgent.json"}]},
        "permissions": ["identity"],
        "validDomains": ["skills-mcp.hanlak.com"],
    }


def render() -> dict[str, str]:
    docs = {
        "manifest.json": app_manifest(),
        "declarativeAgent.json": declarative_agent(),
        "ai-plugin.json": ai_plugin(),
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
    parser.add_argument("--check", action="store_true", help="fail if appPackage/ differs from what this script would write")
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
