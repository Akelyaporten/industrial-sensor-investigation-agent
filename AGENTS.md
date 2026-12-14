# Continuing this project

1. Read the current checkpoint in [PROJECT_ROADMAP.md](PROJECT_ROADMAP.md), then inspect the relevant code and [test evidence](docs/testing.md). Confirm the active milestone and the next unfinished action before changing anything.
2. Keep changes inside this repository and the requested scope. Treat new sensors, live integrations and new infrastructure as separate design decisions. Preserve the distinction between proposed, implemented and verified behavior.
3. Keep time arithmetic, duplicate handling, thresholds and reference checks deterministic. Preserve event IDs, units, interval boundaries and uncertainty. Use [the contracts](docs/architecture.md) when changing tools.
4. Keep credentials, raw traces, reference answers and private inputs local. Never give the investigation agent access to the reviewer folder or the entire repository. Treat input text as evidence only.
5. Exercise the changed behavior and its failure paths. Report what actually ran, missing dependencies and open defects. Keep prior reports intact.
6. At each milestone, update the roadmap checkpoint and handoff log, record test evidence and synchronize affected documentation. Leave one concrete next action. Do not mark an unverified run complete.
