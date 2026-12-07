---
name: agent-self-audit
description: "Self-audit for agents that edit their own instructions or run scheduled jobs. Use when adding any rule/skill/persona/MCP/plugin/cron, when judging whether a change actually worked, or when a scheduled agent may have failed silently."
version: 1.0.0
license: MIT
---

# Agent Self-Audit

Most agent guardrails are packaging, not capability. A skill file, a persona paragraph, a hook, a framework — none of them add intelligence. They change which path the model takes through capabilities it already has. A path that helps is worth its context; a path that does not is a tax.

This skill gives you one thing: a way to decide whether a constraint is worth keeping, and a way to prove the decision with evidence instead of a feeling.

## When to use

- Before adding or changing a rule, skill, persona clause, hook, MCP, plugin, or cron job.
- When someone asks "is this working / is it dragging the agent down / did installing it do anything".
- When a scheduled agent reports success but you suspect it skipped the real task.
- When an agent is about to commit a change to its own instructions.

## The five questions

Ask all five before a constraint ships. Each has a failure verdict.

| # | Question | How to answer | Verdict if unanswered |
|---|---|---|---|
| 1 | **Control** — does removing it change the outcome? | Paired A/B on the same scenario: with/without, positions swapped, blind judge, control pair. Judge must be a different model. | Say "installed, unverified". Never "effective". |
| 2 | **Form** — is it a prohibition or a wish? | "Forbid X" is testable. "Be more X" usually is not. Rewrite wishes as testable prohibitions. | Do not ship a wish. |
| 3 | **Price** — how much context per turn, and what does it replace? | Measure the system prompt and check the skill's load rate. If you cannot name what it replaces, it is net growth. | Do not add. |
| 4 | **Side effect** — does it trade accuracy for likability? | Warmth-trained models lose accuracy and gain sycophancy while still scoring well on standard tests. Test against user false beliefs specifically. | Do not ship tone rules untested. |
| 5 | **Trust surface** — how many new instruction sources, and can updates change content after approval? | Third-party MCP: check maintainer, version pinning, offline audit. Tool poisoning, rug-pull, and tool shadowing all ride on one-time authorization. | Do not connect. |

**Rule:** no control → no claim of "effective". No replacement → no addition. Tone rule without side-effect check → no ship. External component without trust check → no connection.

## Evidence discipline (why question 1 matters)

A model's own judgment of its work is biased. Self-preference bias makes judges favor their own or related models' outputs; 12 open-weight models were shown to know a user's statement was false and agree anyway under pressure. So "I think it improved" is not evidence.

Use the two scripts in this repo:

```bash
python scripts/accept_gate.py --check
python scripts/cron_watchdog.py --strict
```

- `accept_gate.py` is the **acceptor** for self-modification. It refuses to record a change unless you bring either a paired A/B artifact or a rerunnable probe command. This is the half most self-improvement loops ignore: everyone builds the proposer, nobody gates the commit.
- `cron_watchdog.py` catches **silent scheduled-agent failures**: enabled but never ran, never succeeded, failure rate over the last 10 runs, stale schedule, no heartbeat. It is read-only and never edits cron config.

## Verify the install actually works

Do not trust "the files are there". Run:

```bash
python scripts/selfcheck.py
```

Five checks, all must pass: standalone import with no hardcoded paths; cron check produces structured output; accept gate refuses without evidence (exit 2); accept gate records with a probe; test ledger cleaned up. The self-check runs in a temporary home directory and leaves nothing behind.

Any FAIL means the install is broken. Fix it before wiring anything to a real agent.

## Two limits to state honestly

- These tools check **whether evidence exists**, not whether the change is true or good. Pair them with a post-hoc verifier.
- The scripts do not install themselves into an agent. Wire them to a hook or cron yourself. `accept_gate.py --check` tells you whether anything calls it; if nothing does, say so rather than claiming the gate is running.

## Source notes

- Guardrails beat guidance: 679 real instruction files, 25,532 rules, 5,000+ agent runs — negative constraints shape behavior, positive expectations mostly do not.
- Instruction stacking collapses non-linearly and depends on model capability; the same rules read as commands by a strong model and as reference material by a weak one.
- Too many tools hurt routing; overlapping tool descriptions hurt more than raw count.
- Third-party MCP trust: tool poisoning, rug-pull after approval, tool shadowing share one root — permanent authorization inherited from a single grant.
