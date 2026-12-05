# Working in this repository

The IOH MSP stack: open-source tools (Nautobot, Zabbix, GLPI, Semaphore, Forgejo, Keycloak, Grafana) tied together
by msp-glue and the MSP Console, for many customers at once. The owner, Adam, directs the work in plain language
and judges results; he does not read every line. These rules stand in for that reading. They apply to every
agent, not only Claude.

## How a change is made

1. **Plan first.** Copy `plans/TEMPLATE.md` to `plans/<yyyy-mm-dd>-<topic>.md` and fill in every section. Show
   the owner a short summary and stop. Build nothing until the owner approves in words ("yes", "approve",
   "go"); then set `status: approved`, `approved_by` and `approved_on`. Never approve a plan yourself. `/plan`
   does this in Claude Code.
2. **Build on a branch**, never on `main`, with the plan in the first commit and one commit per step.
3. **Run the checks the plan names** and put what you ran, and what came back, in the pull request description.
4. **Get a cold review before you open the pull request.** In Claude Code run `/review`: it hands the change to
   the `reviewer` agent, which never saw the build. In another tool, start a fresh session and give it
   `.claude/agents/reviewer.md`, the plan and the branch. The Review workflow reviews again on every push.
5. **Fix critical and high findings, at most two rounds**, then stop and list what is left for the owner.
   Medium and low findings go in the pull request description under "Left for later".
6. **The owner merges.** Merge only when the owner tells you to in the same conversation.

Each pull request brings its own plan: a plan that is already approved on `main` approves nothing new. A trivial
change (a typo, a version number, a one-line fix) needs no plan: label the pull request `trivial`. The plan check
allows that for 30 changed lines or fewer, no binary files, and none of the checks. It is still reviewed.

If you were asked to review a change, follow `.claude/agents/reviewer.md` instead of the steps above.

**Never edit a check to make it pass.** The checks are `.github/`, `.claude/`, `CLAUDE.md`, `AGENTS.md`,
`scripts/plan_gate.py`, `scripts/review_comment.py`, and any `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or
`.claude/` folder elsewhere. A plan that changes one names it by its full path under "What will change".

## What matters most here

- **Customer fences.** No customer may ever see another customer's data, devices, tickets, dashboards or
  credentials: GLPI entities, Zabbix host groups, Semaphore projects, Grafana organisations and their data sources.
- **Device targeting.** Playbooks act on real customer devices. A run must reach only the devices it names.
- **Secrets** live in `secrets/` and `.env` and never reach Git, logs, tickets, chat or error messages.
- **Every msp-glue step runs again**, in the repair pass every 10 minutes. A second run must change nothing.
- **Roles.** Each console action keeps its role check (`manager`, `engineer`, `automation`) and its audit entry.

## Traps found before (the November 2026 audit)

- The console never sent `device`, so Bounce interface failed on every run. Variables a playbook needs come
  from the chosen devices, and `changes.settable()` is the one rule for what a person may set.
- A key written once at onboarding never took a later password change. Secrets are rewritten on every sync.
- Work queued every interval piled up behind a slow run. Queue a job only when the last one has finished.
- Grafana organisations found by name split in two when a customer was renamed. Find things by id or by
  customer code, never by display name.

`docs/known-issues.md` lists the tools' own behaviours that the kit works around.

## Commands

```bash
cd glue && pip install -c constraints.txt -e '.[test]' && python -m pytest -q   # unit tests
python -m pytest -q scripts/tests                     # tests of the plan check and review scripts
cd glue/console-ui && npm ci && npm run typecheck     # the console's pages
./lab/run-lab.sh                                      # end-to-end lab with simulated devices (Docker)
```

Where things are: README, sections "Explore the code" and "Extend it". How changes are made, and the one-time
setup of the checks: `docs/changes.md`.
