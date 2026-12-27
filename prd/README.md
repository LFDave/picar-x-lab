# Product requirements (PRDs)

One file per epic. Each PRD says what the feature must do and how we know it works, so nobody has to
reverse-engineer the code. The overall structure is in [ARCHITECTURE.md](../ARCHITECTURE.md); verified hardware and
install facts are in [docs/findings.md](../docs/findings.md); ideas not yet planned are in [BACKLOG.md](../BACKLOG.md).

| Epic | PRD |
|---|---|
| Car setup: OS, SSH, install, calibration, health check | [car-setup.md](car-setup.md) |
| Kid missions and `run.sh` | [kid-missions.md](kid-missions.md) |
| Remote control: website, phone app, safety, battery, mute | [remote-control.md](remote-control.md) |
| Driving modes: line, obstacle, voice, random, following, singing | [driving-modes.md](driving-modes.md) |
| Vision and AI: "Was ist das?", "Schatzsuche", "Eigene KI" | [vision-ai.md](vision-ai.md) |
| Agent access: MCP server and agent guide | [agent-access.md](agent-access.md) |

## Rules

- **Every change updates its PRD in the same commit.** If code and PRD disagree, fix one of them right away.
- A PRD describes what the code does now. Ideas that aren't built go to [BACKLOG.md](../BACKLOG.md); a new epic
  gets its PRD when its implementation starts.
- **No status in the PRDs** (no planned/implemented/verified, no test evidence, no dates; git history has those): this repo is public.
  Lasting hardware and install facts with their sources go to [docs/findings.md](../docs/findings.md).
- Requirement IDs are stable (`RC-7` stays `RC-7`); new ones get the next number; removed ones are deleted, not reused.
- No `DEPLOYED.md`: this repo is public, and the car's address and setup stay private.

## Template

```markdown
# <Epic name>

Updated: YYYY-MM-DD

## Goal
Why this exists, for whom (kid, parent, agent).

## Scope
In: ... · Out (non-goals): ...

## Requirements
| ID | Requirement |
|---|---|
| XX-1 | The car must ... |

## Acceptance criteria
- Observable checks that prove the epic works.

## Design notes
Where the code is, key decisions and why.

## Open decisions
- Questions for the owner.
```
