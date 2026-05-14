# UB Air MCP Server

An [MCP](https://modelcontextprotocol.io/) server that exposes the UB Air
project's live data and forecast model as tools for Claude.

This is one of the project's two advanced Claude Code features (the other is the
`ub-air-quality` project Skill). It connects an external service — the Open-Meteo
air-quality API — to Claude through a clean tool interface.

## Tools

| Tool | What it does |
|---|---|
| `get_current_air_quality` | Latest UB pollutant readings + health category + dust check + advice |
| `forecast_pm25` | 24-hour-ahead PM2.5 forecast from the Random Forest model |
| `get_historical_stats` | 3.5-year trend stats: seasonal, monthly, and diurnal patterns |

## Setup

No dependencies — the server speaks the Model Context Protocol directly over
stdio (JSON-RPC 2.0) using only the Python standard library.

```bash
python3 mcp-server/server.py
```

## Register with Claude Code

Add to `.mcp.json` in the project root:

```json
{
  "mcpServers": {
    "ub-air": {
      "command": "python3",
      "args": ["mcp-server/server.py"]
    }
  }
}
```

Then Claude can call e.g. `forecast_pm25()` to get a live Ulaanbaatar air-quality
forecast during a conversation.

## Notes

The server reuses the project's `air/` package directly — the same data fetching,
feature engineering, and model code that powers the web app — so the MCP tools and
the website always agree.
