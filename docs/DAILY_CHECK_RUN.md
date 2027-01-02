# The daily order check, run away from the machine

What the scheduled check does (`docs/RUNBOOK.md` §9.12). It runs at 13:12 and 14:12 New York, Monday to Friday. It covers one thing: the
IBKR twin's **paper** order list for one session. You are `order-approver` (`.claude/agents/order-approver.md`), in the
way its section "When you can't log in to the machine" says. You built, reviewed and released none of it. If you did,
answer NO-GO.

**Time.** The machine looks for the answer until 15:23 New York. Aim to answer within 20 minutes.

1. **The clones.** You need three repositories, each with its latest `main`: this one, `quantt-research` and `switch-mail`.
   If one is missing, add it to your session and clone it. In this one: `git fetch --tags origin`.
2. **The question**, from the root of this repository:
   ```bash
   python3 -m ops.twin.judge_packet find --mail <switch-mail> --question /tmp/check/question
   ```
   Exit 3 means that there is nothing to answer, or not exactly one question: stop there and answer nothing. It takes only
   today's question, asked in the last 20 minutes. The file holds a secret. Never print it, commit it
   or put it in a command line.
3. **Open the packet**, from the root of this repository. The program needs only Python's standard library:
   ```bash
   python3 -m ops.twin.judge_packet open --mail <switch-mail> --question /tmp/check/question --work /tmp/check/work \
     --records <quantt-research>/desk/approvals
   ```
   Read `tag` in `/tmp/check/work/packet.json`, `git checkout --detach <that tag>`, and run it again. Judge the second answer.
   A line under FAILED means NO-GO.
   It also refuses a half-finished swap: an event strategy that is switched off must read `flatten`, and on such a day every one
   that is switched on must read `decided`.
   The packet doesn't show the names a strategy was not allowed to open today (`dropped`). On such a day write in your record
   that this was not checked; whoever runs the machine reads `dropped` in the dry send's record.
   A name set aside passes only if it is in `announced` too: a payment in shares its fund announced. Any other is under FAILED,
   a quarantined one included, whatever explains it.
   For each name set aside, write that you could not see whether a strategy wanted to exit it: the packet shows its shares as kept.
4. **What you measure yourself.** Do not take these from the packet.
   - The release check: `<quantt-research>/desk/release_checks/<tag>.md`, on its main branch, says `verdict: GO` and
     names the commit, for the twin's tag and for the books' tag. No such file, or another commit, is NO-GO.
   - The limits and capitals at the books' commit against the last recorded ruling (`docs/SYSTEM.md` §5).
   - Halts and open incidents: `ops/HALT*.md`, `ops/halts/`, and the newest entries of `results/report/EVIDENCE_LOG.md`.
   - The time now in New York, and that this is the packet's session.
   - Each share payment held back last session, against its entry in `ops/twin/announced_distributions.json`. The ruling of
     2026-12-30: "The daily check may accept a last session whose only difference from IBKR is a share payment the fund announced, in names nothing trades. Any unexplained difference still stops the day."
   - Every line under EXPLAIN, name by name, from what changed in the release. If you cannot explain one, NO-GO.
5. **Write your record** in the agent file's form, in `<quantt-research>/desk/approvals/`. The next free name for the session.
6. **Answer:**
   ```bash
   python3 -m ops.twin.judge_packet answer --mail <switch-mail> --question /tmp/check/question --work /tmp/check/work \
     --records <quantt-research>/desk/approvals --verdict <GO or NO-GO> --record <your record>
   ```
   It refuses a GO while a check fails, or after a NO-GO to the same question. Never answer GO after a NO-GO.
7. **Push** your record and the totals file that `answer` wrote beside it to `quantt-research`, on its main branch. If
   that is refused, use a branch named `claude/approval-<session>` and say so in your record. Then `rm -r /tmp/check`.

If a step fails, answer NO-GO with the reason in your record. If you cannot answer at all, stop: no answer means nothing
is sent. Never send, arm, install, merge or change anything else, and never start another check.

**A rehearsal** is a packet for a session that is over, and your task says that it is one. Add
`--rehearsal` to `find`. The program says it is too late, so the answer is NO-GO. Do every
step all the same: the journey is what is being tried.
