"""Checks for the two plugin packages.

The Microsoft schemas can't be fetched from CI here, so these tests encode the
rules that the published schemas and docs state for declarative agent v1.6,
plugin manifest v2.4 and app manifest v1.24. The Claude Code plugin is checked
for real with `claude plugin validate .`; this file only guards its basics.
"""

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "copilot" / "appPackage"
MCP_URL = "https://skills-mcp.hanlak.com/mcp"


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} is not a PNG"
    return struct.unpack(">II", data[16:24])


def test_copilot_package_is_up_to_date():
    r = subprocess.run([sys.executable, "copilot/build.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_app_manifest():
    m = load(PKG / "manifest.json")
    assert m["manifestVersion"] == "1.24"
    assert re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", m["id"])
    assert len(m["name"]["short"]) <= 30 and len(m["name"]["full"]) <= 100
    assert len(m["description"]["short"]) <= 80 and len(m["description"]["full"]) <= 4000
    for key in ("websiteUrl", "privacyUrl", "termsOfUseUrl"):
        assert m["developer"][key].startswith("https://")
    assert png_size(PKG / m["icons"]["color"]) == (192, 192)
    assert png_size(PKG / m["icons"]["outline"]) == (32, 32)
    agents = m["copilotAgents"]["declarativeAgents"]
    assert len(agents) == 1 and (PKG / agents[0]["file"]).exists()


def test_declarative_agent_v1_6():
    a = load(PKG / "declarativeAgent.json")
    allowed = {"$schema", "id", "version", "name", "description", "disclaimer", "sensitivity_label", "instructions",
               "capabilities", "behavior_overrides", "conversation_starters", "actions", "worker_agents", "user_overrides"}
    assert set(a) <= allowed
    assert a["version"] == "v1.6"
    assert 0 < len(a["name"].strip()) <= 100
    assert 0 < len(a["description"].strip()) <= 1000
    assert 0 < len(a["instructions"].strip()) <= 8000
    assert len(a["conversation_starters"]) <= 12
    for s in a["conversation_starters"]:
        assert set(s) <= {"text", "title"} and s["text"].strip()
    assert 1 <= len(a["actions"]) <= 10
    for action in a["actions"]:
        assert set(action) == {"id", "file"} and (PKG / action["file"]).exists()
    # Every skill made it into the instructions.
    for skill in ("blog-post-prep", "recipe-scaling", "meeting-planner"):
        assert f"## Skill: {skill}" in a["instructions"]


def test_mcp_plugin_v2_4():
    p = load(PKG / "ai-plugin.json")
    allowed = {"$schema", "schema_version", "name_for_human", "namespace", "description_for_model",
               "description_for_human", "logo_url", "contact_email", "legal_info_url", "privacy_policy_url",
               "functions", "runtimes", "capabilities"}
    assert set(p) <= allowed
    assert p["schema_version"] == "v2.4"
    assert 0 < len(p["name_for_human"].strip()) <= 20
    assert 0 < len(p["description_for_human"].strip()) <= 100
    assert len(p["description_for_model"]) <= 2048
    assert re.fullmatch(r"[A-Za-z0-9-]+", p["namespace"])

    (runtime,) = p["runtimes"]
    assert set(runtime) <= {"type", "auth", "run_for_functions", "spec", "output_template"}
    assert runtime["type"] == "RemoteMCPServer"
    assert runtime["auth"] == {"type": "None"}
    assert set(runtime["spec"]) <= {"url", "mcp_tool_description"}
    assert runtime["spec"]["url"] == MCP_URL

    tools = runtime["spec"]["mcp_tool_description"]["tools"]
    names = [t["name"] for t in tools]
    assert names == [f["name"] for f in p["functions"]] == runtime["run_for_functions"]
    assert sorted(names) == ["calculate", "convert_units", "slugify", "text_stats", "world_time"]
    for t in tools:
        assert set(t) == {"name", "description", "inputSchema"} and t["inputSchema"]["type"] == "object"


CLAUDE_PLUGIN = ROOT / "claude-plugin"


def test_claude_plugin_basics():
    plugin = load(CLAUDE_PLUGIN / ".claude-plugin" / "plugin.json")
    market = load(ROOT / ".claude-plugin" / "marketplace.json")
    assert plugin["name"] == market["plugins"][0]["name"]
    assert market["plugins"][0]["source"] == "./claude-plugin"
    assert plugin["mcpServers"] == {"skills-over-mcp": {"type": "http", "url": MCP_URL}}
    # The repo root is no longer a plugin, so its skills/ folder (the server's) isn't picked up.
    assert not (ROOT / ".claude-plugin" / "plugin.json").exists()


def test_claude_plugin_bundles_no_skills():
    """Skills come from the MCP server only; the plugin carries none of its own."""
    assert not any(k in load(CLAUDE_PLUGIN / ".claude-plugin" / "plugin.json") for k in ("skills", "commands", "agents"))
    files = {p.relative_to(CLAUDE_PLUGIN).as_posix() for p in CLAUDE_PLUGIN.rglob("*") if p.is_file()}
    assert files == {".claude-plugin/plugin.json", "README.md"}


def test_claude_zip_bundles_no_skills(tmp_path):
    import importlib.util
    import zipfile

    spec = importlib.util.spec_from_file_location("build_plugins", ROOT / "scripts" / "build_plugins.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    with zipfile.ZipFile(build.build_claude_zip(tmp_path)) as z:
        assert sorted(z.namelist()) == [".claude-plugin/plugin.json", "README.md"]
