Plugin packages for the skills-over-MCP sample. Both point at the live MCP server, `https://skills-mcp.hanlak.com/mcp`, so there is nothing to run locally.

**`skills-over-mcp-claude-plugin-0.1.0.zip`** (Claude Code plugin)
- `.claude-plugin/plugin.json` with the remote MCP server (`type: http`), plus the three skills: blog-post-prep, recipe-scaling, meeting-planner.
- Unzip and run `claude --plugin-dir <folder>`, or install straight from the repo: `/plugin install skills-over-mcp-sample --marketplace SarathChandraBellam/skills-over-mcp-sample`.
- Passes `claude plugin validate`.

**`skills-over-mcp-m365-copilot-0.1.0.zip`** (Microsoft 365 Copilot app package)
- App manifest v1.24, declarative agent v1.6, and an MCP plugin (plugin manifest v2.4, `RemoteMCPServer` runtime, no auth) with the five tools pinned from the server's `tools/list`. The three skills are folded into the agent's instructions, because Copilot doesn't read MCP skills.
- Upload it in Teams (Apps, Manage your apps, Upload an app) or sideload it with the Microsoft 365 Agents Toolkit. Needs a Microsoft 365 Copilot licence and a tenant that allows custom apps.
