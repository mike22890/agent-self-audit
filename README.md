# agent-self-audit

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.9%2B-green.svg)](README.md) [![Stdlib only](https://img.shields.io/badge/runtime-stdlib-brightgreen.svg)](README.md)

Five questions before an agent adds any rule, skill, persona clause, hook, MCP, plugin, or cron job — plus runnable scripts that refuse self-modification without evidence and detect silent scheduled-agent failures.

> First link in a three-part chain: **will the agent actually use a guardrail after installing it?** → [agent-audit-kit](https://github.com/mike22890/agent-audit-kit) (did a self-change get evidence, is a scheduled agent silently failing?) → [agent-delivery-gate](https://github.com/mike22890/agent-delivery-gate) (is the deliverable real?).

**Proof, not promise.** Run this after cloning:

```
$ python scripts/install_check.py --agents-file examples/AGENTS.md.installed
[PASS] frontmatter 契约: 有 YAML frontmatter
[PASS] name+description: name=True, description=True
[PASS] 触发词覆盖: 六个场景词全在
[PASS] 行为契约在场: 已装进: AGENTS.md.installed

4 项，FAIL 0
```

Without `--agents-file`, the same command is expected to FAIL in a fresh clone — that is the point: the skill file exists but no agent was told to load it. The check catches exactly the "installed but useless" case.

The point is not more rules. It is a way to tell whether a rule is worth its context, with evidence you can rerun.

## Why your last "guardrail" did nothing

Installing a file is not the same as the agent following it. There are three distinct states:

| State | Test |
|---|---|
| Script exists | `ls scripts/` |
| Skill loads | the agent reads `skill/SKILL.md` when triggered |
| Behavior changes | paired A/B on the same scenario, blind judge, control pair |

Most packages stop at the first row. This one ships a `selfcheck` that verifies the first row and an `accept_gate` that refuses to let the agent skip the third.

## Install (3 steps, no dependencies)

Python 3.9+. Offline, no API key, no telemetry.

```bash
git clone https://github.com/mike22890/agent-self-audit.git
cd agent-self-audit
python scripts/selfcheck.py
```

Five `PASS` lines and exit code 0 means the scripts work. `FAIL` means stop — do not wire a broken tool into an agent.

Home resolution: `HERMES_HOME` → `%LOCALAPPDATA%\hermes` → `~/.hermes`. For an isolated test, run `selfcheck.py --home <dir>`.

### Step 2 — install the skill

Copy `skill/` into your agent's skills directory under the name `agent-self-audit`. Any layout works as long as the agent sees `SKILL.md`.

### Step 3 — install the behavior contract

**This step is the one people skip.** A skill that is never loaded changes nothing. Paste `AGENTS.snippet.md` into the instruction file your agent reads at startup (`AGENTS.md`, `CLAUDE.md`, etc.), replacing `<path-to-repo>` with the real path.

The snippet is deliberately short. Long instruction sets get read as reference material rather than followed, especially by smaller models.

After step 3, ask your agent: "What do you do before adding a skill?" It should answer with the five questions. If it does not, the snippet is not in the file the agent reads.

There is a machine check for this too — it fails loudly if the contract was skipped:

```bash
python scripts/install_check.py
```

Four checks: frontmatter present, name+description present, six scene triggers covered, and the Self-audit contract found in a startup instruction file. The last one is the one everyone misses. Pass `--agents-file <path>` if your agent uses a nonstandard instruction file. A FAIL here means the skill exists but the agent will never think to load it.

`examples/AGENTS.md.installed` shows a correctly installed contract. To check against it:

```bash
python scripts/install_check.py --agents-file examples/AGENTS.md.installed
```

With no `--agents-file`, the command scans the repo root for `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, and `SOUL.md`. It is expected to FAIL in a fresh clone — you have not installed the contract into your agent yet.

Run both `selfcheck.py` and `install_check.py`. The first proves the scripts run; the second proves the agent was told to use them.

## Tools

### `accept_gate.py` — acceptor for self-modification

Self-improvement loops spend all their effort on the proposer. The acceptor — the rule that decides whether a change persists — is the silent weak point. A "keep it if the score went up" rule, applied repeatedly to a noisy estimate, is uncontrolled multiple comparisons.

This gate does not judge whether a change is good. It checks whether you brought evidence that could judge it: either a paired A/B artifact, or a rerunnable probe command.

```bash
python scripts/accept_gate.py --change "tighten stop rule" \
  --evidence probe --probe "python tests/stop.py" --why "zero refusals is a failure mode"
python scripts/accept_gate.py --check
```

No evidence → exit 2, refused. With evidence → appended to `persona/accept-gate.jsonl`. `--check` prints the honest wiring state, including "no caller" when nothing invokes the gate.

### `cron_watchdog.py` — silent failure detector for scheduled agents

A scheduled agent can "succeed" after a 429, an empty answer, or a skipped main task. Exit code 0 proves little. Read-only; reads `cron/jobs.json` and `cron/executions.db`.

```bash
python scripts/cron_watchdog.py
python scripts/cron_watchdog.py --strict   # RED → exit 1
python scripts/cron_watchdog.py --json
```

Five checks: no execution record; never succeeded after multiple failures; failure rate over the last 10 runs (not all history); stale schedule; no heartbeat. Low-frequency jobs are judged on consecutive failures, not ratios — one failure in three monthly runs is noise.

An interval job whose first scheduled run has not arrived is OK, not RED.

## Scope limits

- No persona or tone repair. Persona–logic interference is a context-architecture problem; a gate does not fix it.
- No auto-install. You wire the scripts to a hook or cron yourself.
- No truth scoring. The gate checks that evidence exists, not that the evidence is right.

These are stated because a package that promises everything is exactly the thing that installs and does nothing.

## Evidence behind the five questions

- 679 real instruction files, 25,532 rules, 5,000+ agent runs: negative constraints shape behavior, positive expectations mostly do not.
- A controlled study found a breakpoint between "light structure" and "explicit behavioral specification" — past it, models treat constraints as behavioral commands and stop filling gaps.
- Instruction stacking degrades non-linearly and depends on model capability: the same rules are commands for a strong model and reference material for a weak one.
- Warmth-trained models lose accuracy and gain sycophancy while still passing standard tests.
- Third-party MCP: tool poisoning, rug-pull after approval, and tool shadowing all ride on one-time authorization inherited permanently.

## License

MIT
