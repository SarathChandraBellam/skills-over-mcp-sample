Microsoft 365 Copilot package for the skills-over-MCP sample. It points at the live MCP server, `https://skills-mcp.hanlak.com/mcp`, so there is nothing to run locally.

**`skills-over-mcp-m365-copilot-<version>.zip`**
- App manifest v1.24, declarative agent v1.6, and an MCP plugin (plugin manifest v2.4, `RemoteMCPServer` runtime, no auth) using dynamic tool discovery, so Copilot reads the five tools from the server's `tools/list` each session. Copilot reads tools only, not MCP resources, so it doesn't load the server's skills, and none are copied into the agent.
- Upload it in Teams (Apps, Manage your apps, Upload an app) or sideload it with the Microsoft 365 Agents Toolkit. Needs a Microsoft 365 Copilot licence and a tenant that allows custom apps.
