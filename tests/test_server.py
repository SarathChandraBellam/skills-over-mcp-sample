"""End-to-end checks over the real streamable HTTP app (no network)."""

import hashlib

import pytest
from starlette.testclient import TestClient

from app import app

HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
PROTOCOL = "2025-11-25"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def rpc(client, method, params=None, id_=1):
    body = {"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}}
    r = client.post("/mcp", json=body, headers={**HEADERS, "MCP-Protocol-Version": PROTOCOL})
    assert r.status_code == 200, r.text
    data = r.json()
    assert "error" not in data, data
    return data["result"]


def test_initialize_points_at_skills(client):
    result = rpc(
        client,
        "initialize",
        {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
    )
    assert "resources" in result["capabilities"]
    assert "skill://recipe-scaling/SKILL.md" in result["instructions"]


def test_discover_declares_skills_extension(client):
    # Capability `extensions` (SEP-2133) is part of the 2026-07-28 wire, served by server/discover.
    version = "2026-07-28"
    meta = {
        "io.modelcontextprotocol/protocolVersion": version,
        "io.modelcontextprotocol/clientCapabilities": {},
        "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "0"},
    }
    r = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": meta}},
        headers={**HEADERS, "MCP-Protocol-Version": version, "Mcp-Method": "server/discover"},
    )
    assert r.status_code == 200, r.text
    assert "io.modelcontextprotocol/skills" in r.json()["result"]["capabilities"]["extensions"]


def test_five_tools(client):
    names = {t["name"] for t in rpc(client, "tools/list")["tools"]}
    assert names == {"text_stats", "slugify", "convert_units", "calculate", "world_time"}


def test_skills_list_and_digests(client):
    skills = rpc(client, "skills/list")["skills"]
    assert {s["frontmatter"]["name"] for s in skills} == {"blog-post-prep", "recipe-scaling", "meeting-planner"}
    recipe = next(s for s in skills if s["frontmatter"]["name"] == "recipe-scaling")
    for res in recipe["resources"]:
        contents = rpc(client, "resources/read", {"uri": res["uri"]})["contents"][0]
        raw = contents["text"].encode("utf-8")
        assert len(raw) == res["size"]
        assert "sha256:" + hashlib.sha256(raw).hexdigest() == res["digest"]


def test_skills_get(client):
    skill = rpc(client, "skills/get", {"uri": "skill://meeting-planner/SKILL.md"})["skill"]
    assert skill["frontmatter"]["allowed-tools"] == "world_time calculate"


def test_skills_results_carry_cache_fields(client):
    # The Skills extension requires resultType, ttlMs and cacheScope on list and get results.
    for method, params in (("skills/list", {}), ("skills/get", {"uri": "skill://blog-post-prep/SKILL.md"})):
        result = rpc(client, method, params)
        assert result["resultType"] == "complete"
        assert isinstance(result["ttlMs"], int) and result["ttlMs"] >= 0
        assert result["cacheScope"] in ("public", "private")


def test_skills_get_unknown_uri_is_invalid_params(client):
    body = {"jsonrpc": "2.0", "id": 9, "method": "skills/get", "params": {"uri": "skill://nope/SKILL.md"}}
    data = client.post("/mcp", json=body, headers={**HEADERS, "MCP-Protocol-Version": PROTOCOL}).json()
    assert data["error"]["code"] == -32602


def test_tools_compose(client):
    out = rpc(client, "tools/call", {"name": "calculate", "arguments": {"expression": "1.5 * 125"}})
    assert out["structuredContent"]["result"] == 187.5
    out = rpc(client, "tools/call", {"name": "convert_units", "arguments": {"value": 1, "from_unit": "cup", "to_unit": "ml"}})
    assert out["structuredContent"]["value"] == pytest.approx(236.588237)
    out = rpc(client, "tools/call", {"name": "slugify", "arguments": {"text": "Skills over MCP, explained!"}})
    assert out["structuredContent"]["result"] == "skills-over-mcp-explained"


def test_healthz(client):
    body = client.get("/healthz").json()
    assert body["ok"] is True
    assert len(body["tools"]) == 5 and len(body["skills"]) == 3
