# Kid missions

Status: done · Updated: 2026-12-28

## Goal

A child learns to program by changing small Python files that make the car do something visible. Each mission
teaches one idea. The child (or parent) runs a mission from the laptop with one command.

## Scope

In: missions 01–07 and a playground template in `missions/`, `tools/run.sh`, the kid-facing [README.md](../README.md).
Out: a block editor, a simulator, tests that run without the car.

## Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| KID-1 | Each mission teaches one idea, starts with a `# TRY THIS:` line, uses plain English comments, no classes, speed 30 or less | implemented | Code review; README table lists all missions |
| KID-2 | Every mission stops the motors on exit and on Ctrl+C (`try` / `finally: px.stop()`) | implemented | Code review |
| KID-3 | Mission 06 follows a black tape line, stops at a table edge, stops when the line is lost, 30 s limit | verified | 2026-12-27: runs 2–3 followed both curves, cliff stop worked |
| KID-4 | Mission 07 follows the line smoothly (proportional steering, slower in curves), with a `DEBUG` log | verified | 2026-12-27: run 5 followed both curves and stopped at the tape end |
| KID-5 | Missions 06 and 07 wait for an obstacle in front (< 15 cm) and say "Gestoppt, Hindernis erkannt" | verified | 2026-12-27: stopped for a hand and spoke |
| KID-6 | `tools/run.sh N` runs mission N on the car from the laptop without committing; it pauses the `picarx-app` service and restores it, also on Ctrl+C or a dropped connection | verified | 2026-12-27: tested including a deliberate cut |

## Acceptance criteria

- `tools/run.sh 7` with the car on the tape follows the line and stops at its end; afterwards `picarx-app` runs again.

## Design notes

- Missions use SunFounder's `picarx` API directly; the cheat sheet is in [AGENTS.md](../AGENTS.md).
- Sensor reads in the first ~0.5 s after `Picarx()` are junk; missions wait about 1 s.
- Curves must be wider than the car's turning circle (radius 35–40 cm or more), see findings.

## Open decisions

- None.
