# The agent layer: how this repository is configured for Claude Code

**Emptied on 2026-12-23 to start fresh** (team lead; `docs/SYSTEM.md` §5.10). Every agent,
skill, workflow and the research loop was deleted; they are at tag `pre-fresh-start-20261223`:

```bash
git ls-tree -r --name-only pre-fresh-start-20261223 .claude     # what there was
git show pre-fresh-start-20261223:.claude/README.md             # the old map
```

```
.claude/
├── settings.json   permissions, hooks, status line
├── hooks/          advisory scripts; nothing blocks
└── rules/          path-scoped context, loads on demand
```

**Before anything else, run `python3 -m ops.orient`.** `CLAUDE.md` holds the rules;
`docs/SYSTEM.md` what the system is and has decided; `docs/INDEX.md` which file owns every
other question.

## Hooks (advisory)

| hook | event | what it does |
|---|---|---|
| `post_edit_check.py` | after an edit | flags the bug classes this repository has shipped, on the lines just added |
| `session_context.py` | session start | which machine is prod and whether it is armed, its tag, last verdict and equity |
| `statusline.py` | status line | model, git, context, prod and its arming |
| `book_state.py` | library | the reader behind the two above: no broker connection, no keys |

Nothing blocks. The order-path rules in `CLAUDE.md` are context, not enforcement.

## Rules (load when a matching file is opened)

| file | loads for |
|---|---|
| `research-harness.md` | `scripts/**`, `src/backtest/**` |
| `frozen-specs.md` | `ops/specs/**`, `ops/books/*.json`, `config/*.yaml`; the procedure for changing a spec key |
| `documents.md` | `docs/**`, `results/**`, `README.md` |
| `report.md` | the evidence log |

## Adding a new agent, skill or workflow

- An agent is `.claude/agents/<name>.md`; a skill is `.claude/skills/<name>/SKILL.md`; a
  workflow is `.claude/workflows/<name>.js`. A new agent becomes available in a new session.
- Name it in `CLAUDE.md`, "The desk", and give its folder a row in `docs/INDEX.md`, in the same
  commit: `python3 -m ops.doc_audit` checks both.
- **Build a release check first.** Releases to the VM need one (`CLAUDE.md`, order-path rule 1;
  `docs/STANDARD.md` A8.2), and none exists now.
- A number in any of these files is a dated observation, not an input (H14).
