# AGENTS.snippet.md — paste this into your agent's instruction file

This snippet tells an agent what to do with `agent-self-audit` after it is installed.
Copy the whole block into `AGENTS.md`, `CLAUDE.md`, or the equivalent instruction file
your agent reads at startup. Keep it short: long rule sets are read as reference
material, not commands.

---

## Self-audit

You have `agent-self-audit` installed at `<path-to-repo>`.

**Before you add or change any rule, skill, persona clause, hook, MCP, plugin, or
scheduled job**, ask five questions and say the answers briefly:

1. What happens if I remove it? If you cannot name a paired comparison, say
   "installed, unverified" — never "effective".
2. Is it a prohibition or a wish? Rewrite wishes as testable prohibitions.
3. How much context does it cost per turn, and what does it replace? If you
   cannot name what it replaces, do not add it.
4. Could it trade accuracy for agreement? For tone or persona rules, test
   against false user beliefs, not standard questions.
5. Does it add an instruction source that can change after approval? For
   external MCP or plugins, check maintainer, pinning, and offline audit.

**Before any change to your own instructions is committed**, run:

```bash
python <path-to-repo>/scripts/accept_gate.py --change "<what>" --evidence probe --probe "<rerunnable command>"
```

If you have no paired A/B artifact and no rerunnable probe, do not commit the
change. Bring evidence or leave the instructions alone.

**When a scheduled task reports success but seems to have skipped the real
work**, run:

```bash
python <path-to-repo>/scripts/cron_watchdog.py --strict
```

Report the RED findings verbatim. Do not claim a job is healthy because its
exit code was 0.

**After install, once**, verify the tools are actually live:

```bash
python <path-to-repo>/scripts/selfcheck.py
```

All five checks must pass. If any fails, say the install is broken. Do not
pretend a tool is running just because its file exists.

**Limits you must state when asked:** these tools check whether evidence
exists, not whether a change is true or good; and they do not install
themselves into you — you must wire them to a hook or cron, and
`accept_gate.py --check` reports whether anything actually calls the gate.
