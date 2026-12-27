# Product requirements (PRDs)

One file per epic. Each PRD says what the feature must do, how we know it works, and its status, so nobody has to
reverse-engineer the code. The overall structure is in [ARCHITECTURE.md](../ARCHITECTURE.md); verified hardware and
install facts are in [docs/findings.md](../docs/findings.md); ideas not yet planned are in [BACKLOG.md](../BACKLOG.md).

| Epic | PRD | Status |
|---|---|---|
| Car setup: OS, SSH, install, calibration, health check | [car-setup.md](car-setup.md) | done |
| Kid missions and `run.sh` | [kid-missions.md](kid-missions.md) | done |
| Remote control: website, phone app, safety, battery, mute | [remote-control.md](remote-control.md) | done |
| Driving modes: line, obstacle, voice, random, following, singing | [driving-modes.md](driving-modes.md) | done, some parts unverified |
| Vision and AI: "Was ist das?", "Schatzsuche", "Eigene KI" | [vision-ai.md](vision-ai.md) | done, first real use pending |
| Agent access: MCP server and agent guide | [agent-access.md](agent-access.md) | done |

## Rules

- **Every change updates its PRD in the same commit.** If code and PRD disagree, fix one of them right away.
- A new epic gets its PRD (status `planned`) before implementation starts.
- Each requirement carries its own status:
  - `planned`: agreed, not built.
  - `implemented`: built and deployed, not yet checked on the car.
  - `verified`: checked on the real car; the evidence says how and when.
- Requirement IDs are stable (`RC-7` stays `RC-7`); new ones get the next number, dropped ones are marked `dropped`.
- No `DEPLOYED.md`: this repo is public, and the car's address and setup stay private.

## Template

```markdown
# <Epic name>

Status: planned | in progress | done · Updated: YYYY-MM-DD

## Goal
Why this exists, for whom (kid, parent, agent).

## Scope
In: ... · Out (non-goals): ...

## Requirements
| ID | Requirement | Status | Evidence |
|---|---|---|---|
| XX-1 | The car must ... | verified | 2026-12-27: test on the car, result |

## Acceptance criteria
- Observable checks that prove the epic works.

## Design notes
Where the code is, key decisions and why.

## Open decisions
- Questions for the owner.
```
