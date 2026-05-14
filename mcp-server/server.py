"""UB Air MCP server (dependency-free).

Exposes Ulaanbaatar air-quality data and the 24h PM2.5 forecast as MCP tools, so
Claude (or any MCP client) can query live conditions and historical trends.
This is the "connect to external data/services" advanced feature for the project.

It speaks the Model Context Protocol directly over stdio (JSON-RPC 2.0) using only
the Python standard library, so it runs on any Python 3 with no extra installs.

Run:    python3 mcp-server/server.py

Register in an MCP client (.mcp.json in the project root):
  { "mcpServers": { "ub-air": {
      "command": "python3", "args": ["mcp-server/server.py"] } } }
"""
import json
import sys
from pathlib import Path

# Make the project's `air` package importable when run from mcp-server/.
sys.path.insert(0, str(Path(__file__).parent.parent))

from air import model, trends
from air.aqi import dust_storm_status, health_advice, pm25_category
from air.openmeteo import OpenMeteoError

PROTOCOL_VERSION = "2024-11-05"


# ---------------------------------------------------------------- tool logic

def _get_current_air_quality():
    try:
        snapshot, forecast = model.live_overview()
    except OpenMeteoError as exc:
        return {"error": str(exc)}
    pm = snapshot.get("pm2_5")
    return {
        "time": snapshot["time"],
        "pollutants": {k: snapshot[k] for k in (
            "pm2_5", "pm10", "sulphur_dioxide", "nitrogen_dioxide",
            "carbon_monoxide", "ozone", "dust", "us_aqi")},
        "weather": {k: snapshot[k] for k in (
            "temperature_2m", "relative_humidity_2m", "wind_speed_10m")},
        "category": pm25_category(pm),
        "dust": dust_storm_status(snapshot.get("pm10"), pm, snapshot.get("dust")),
        "advice": health_advice(pm, forecast["predicted_pm25"] if forecast else None),
    }


def _forecast_pm25():
    try:
        fc = model.predict_24h()
    except (OpenMeteoError, FileNotFoundError) as exc:
        return {"error": str(exc)}
    return {
        "predicted_pm25": fc["predicted_pm25"],
        "pm25_now": fc["pm25_now"],
        "based_on_time": fc["based_on_time"],
        "target_time": fc["target_time"],
        "predicted_category": pm25_category(fc["predicted_pm25"]),
    }


def _get_historical_stats():
    data = trends.get_trends()
    return {
        "date_range": data["date_range"],
        "total_hours": data["total_hours"],
        "seasons": data["seasons"],
        "monthly_average": data["monthly"],
        "diurnal_heating_season": data["diurnal"],
    }


TOOLS = {
    "get_current_air_quality": {
        "description": "Get the latest air-quality reading for Ulaanbaatar: PM2.5, "
                       "PM10, SO2, NO2, CO, ozone, dust and US AQI, plus a health "
                       "category, a dust-storm assessment, and plain-language advice.",
        "handler": _get_current_air_quality,
    },
    "forecast_pm25": {
        "description": "Forecast Ulaanbaatar's PM2.5 concentration 24 hours ahead "
                       "using a Random Forest model trained on 3.5 years of local data.",
        "handler": _forecast_pm25,
    },
    "get_historical_stats": {
        "description": "Get historical PM2.5 trend statistics for Ulaanbaatar: "
                       "seasonal averages, the monthly cycle, and the daily pattern "
                       "during the heating season.",
        "handler": _get_historical_stats,
    },
}


# ---------------------------------------------------------------- MCP plumbing

def _result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle(message):
    """Handle one JSON-RPC request; return a response dict or None for notifications."""
    method = message.get("method")
    req_id = message.get("id")

    if method == "initialize":
        return _result(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "ub-air", "version": "1.0.0"},
        })

    if method == "notifications/initialized":
        return None

    if method == "tools/list":
        return _result(req_id, {
            "tools": [
                {
                    "name": name,
                    "description": spec["description"],
                    "inputSchema": {"type": "object", "properties": {}},
                }
                for name, spec in TOOLS.items()
            ]
        })

    if method == "tools/call":
        params = message.get("params", {})
        name = params.get("name")
        if name not in TOOLS:
            return _error(req_id, -32602, f"Unknown tool: {name}")
        try:
            output = TOOLS[name]["handler"]()
        except Exception as exc:  # never crash the server on a tool error
            return _result(req_id, {
                "content": [{"type": "text", "text": f"Tool error: {exc}"}],
                "isError": True,
            })
        return _result(req_id, {
            "content": [{"type": "text", "text": json.dumps(output, indent=2)}]
        })

    return _error(req_id, -32601, f"Method not found: {method}")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(message)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
