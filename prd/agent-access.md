# Agent access: MCP and agent guide

## Goal

An AI agent (Claude Code, Claude Desktop or any MCP client) can use the car the way a person uses the website:
look through the camera, drive a little, switch modes, teach the own AI. Every safety rule of the website applies.
Modelled on the screenshotter project: an agent guide at `/llms.txt` linked from the page, plus (unlike
screenshotter, which has a CLI instead) a real MCP server, because the car has no CLI.

## Scope

In: MCP endpoint `POST /mcp` in the website, `/llms.txt`, a link on the page. Out: authentication (the car is
only reachable on the home Wi-Fi), WebMCP in the page (unstable browser API), streaming and sessions.

## Requirements

| ID | Requirement |
|---|---|
| AG-1 | `POST http://<car>:8080/mcp` speaks MCP Streamable HTTP (protocol 2025-06-18, also 2025-03-26 and 2024-11-05) with JSON responses: `initialize`, `ping`, `tools/list`, `tools/call`; notifications get 202 |
| AG-2 | Tools: `car_status`, `camera_snapshot` (JPEG), `drive`, `stop`, `set_mode`, `move_head`, `say`, `set_mute`, `confirm`, `own_ai` |
| AG-3 | `drive` is limited to speed 40 and 3 s per call, switches to manual mode, stops at the end, and reports when the car's safety stopped it early |
| AG-4 | `say` fails while muted and tells the agent to ask the user first |
| AG-5 | Requests with an `Origin` header from another site are refused (403), against DNS rebinding from web pages |
| AG-6 | `/llms.txt` describes the car, the MCP setup, the HTTP API and the safety rules; the page links it (`<link rel="alternate">` and "Für KI-Agenten") |
| AG-7 | Server instructions tell agents to drive gently (speed 10–30, short calls, look first) and not to unmute without asking |
| AG-8 | A failing tool never takes the car program down; errors come back as `isError` results |

## Acceptance criteria

- `claude mcp add --transport http picarx http://picarx.local:8080/mcp`, then "drive forward one second and tell
  me what you see": the car drives about one second, stops, and the agent describes the snapshot.

## Design notes

- Code: [tools/mcp_server.py](../tools/mcp_server.py), routed by [tools/web_control.py](../tools/web_control.py);
  guide: [tools/web/llms.txt](../tools/web/llms.txt).
- MCP tools write the same shared state as the website (`web_control._state`), so the main loop applies the same
  edge, obstacle, reversing and deadman rules.
- No dependency on an MCP SDK: the JSON-RPC handling is about 60 lines of standard library.

## Open decisions

- Add a token if the car ever becomes reachable from outside the home network.
