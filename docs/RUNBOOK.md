# Runbook: the Alpaca prod on this laptop

**What this covers:** how to release, install, arm, disarm, read a day's verdict,
and respond to a FAIL, for the CEF book on Alpaca paper. It also covers keeping
the laptop awake and moving to a VM later. The design is `docs/RUNNER.md`; the plan
is `docs/ROADMAP.md` phases 4 to 6. This file holds no figures about the book:
`python3 -m ops.orient` measures those.

**Who does what.** **TL** = the team lead. **A** = an agent. Anything that
needs `sudo`, a credential or a broker order is a TL action. An agent in a chat
transmits nothing without the TL's go on a concrete order list (`CLAUDE.md`
order-path rule 1). After the first go, the scheduled runner trades on its own,
behind the gates (`docs/RUNNER.md`).

## What prod is

Prod runs on this laptop until a VM exists (TL, 2026-09-28). It holds this
repository at a release tag and nothing else (`docs/ROADMAP.md` phase 6).

| thing | where | made by |
|---|---|---|
| code | `~/prod/quantt-alpaca`: a `git clone` of `origin`, **detached at the tag** | `install_prod` |
| price/NAV panels | `~/prod/quantt-alpaca/data/cef/cef_prices.parquet`, `cef_nav.parquet`. Copied once from the dev tree, then prod's own. | `install_prod` seeds them; `fetch_daily` appends to them |
| runtime records (`QUANTT_STATE_DIR`) | `~/quantt_state/cef/`: `<date>/STARTED`, `verify.log`, `AUTO_ARMED` | `quantt.session` (and the TL for `AUTO_ARMED`) |
| job logs | `~/quantt_state/cef/logs/{session,verify,collect}.{out,err}.log` | launchd |
| schedule | `~/Library/LaunchAgents/com.quantt.alpaca.cef.session.plist` (every 30 min at :00/:30, every day, `--scheduled`: the runner tries only 22:00–01:00 ET after the as-of close and 06:00–15:15 ET on the session date), `...cef.verify.plist` (17:30 ET, Mon–Fri) and `...cef.collect.plist` (every 30 min at :10/:40, every day) | `install_prod`, rendered from the tag's templates |
| Alpaca keys (`QUANTT_ENV_FILE`) | a file **outside** the prod clone, mode 600 | TL only. `install_prod` checks it exists and is private, and never reads it. |

**Never touch** the retired IBKR prod: `~/prod/QUANTT` and the old
`~/Library/LaunchAgents/com.quantt.*.plist` files that do not contain `alpaca`.
Retiring them is `docs/ROADMAP.md` 6.6 (TL decides, A runs). The installer
refuses a layout that overlaps `~/prod/QUANTT`, and it writes only the two
`com.quantt.alpaca.*` files.

## 0. One-time preconditions (TL)

1. **Timezone.** launchd schedules run on local wall-clock time, and the plists
   are written in US/Eastern. **Measured 2026-09-28:** this Mac is set to
   `America/Toronto`, not `America/New_York`. The installer refuses that unless
   you choose one of these:
   - set the system zone: `sudo systemsetup -settimezone America/New_York`
     (then `readlink /etc/localtime` should end in `America/New_York`), **or**
   - pass `--accept-timezone America/Toronto` to the installer. It is honoured
     only if Toronto's UTC offset equals New York's at every hour of the next
     two years, checked against this machine's tz database at install time.
2. **Key file.** Put the Alpaca paper keys (`ALPACA_CEF_KEY_ID`,
   `ALPACA_CEF_SECRET_KEY`) in a file outside the prod clone and outside
   `~/Desktop`, `~/Documents` and `~/Downloads`, then run `chmod 600 <file>`.
   Those three folders are macOS privacy-protected. The 2026-07-31 IBKR job
   died under launchd with `getcwd: Operation not permitted` (exit 126) when it
   touched one (`ops/halt.py` docstring). This dev repo is under `~/Downloads`,
   so its `config/.env` is at risk. Whether this interpreter can read there
   under launchd **has not been measured**. The installer warns rather than
   refuses, and step 3.2 below proves it either way. A suggested location is
   `~/.config/quantt/alpaca.env`. Agents never read, copy or move this file.
3. **Python.** The jobs run the interpreter the installer ran under (on
   2026-09-28 that was `/opt/anaconda3/bin/python3`, Python 3.13.5), with
   `requirements.txt` installed in it. Step 2.3 (the test suite in the prod
   clone) proves the dependencies are there.
4. **Awake in the evening (22:00–01:00 ET) or the morning (06:00–15:15 ET).** See section 7.

## 1. Release (A, with TL approval to push)

A release is an annotated tag on a commit whose suite is green. The repo's tag
names follow `release-YYYYMMDD-N`, for example `release-20261007-2`.
(Corrected 2026-10-08: this section said `vYYYY.MM.DD.N`, but every release
tag actually cut, `git tag -l 'release-*'`, uses `release-YYYYMMDD-N`.)

```bash
cd "<dev repo>"
python3 -m pytest                    # green; never quote a count
python3 -m ops.doc_audit --check
git tag -a release-20261007-2 -m "Alpaca runner: <one line>"
git push origin release-20261007-2   # the installer refuses a tag that is not on origin
```

Which branch the tag sits on (`alpaca-runner` or `main` after a merge) is the
TL's call. A tag is never moved after release. The installer refuses when
the dev repo's tag and origin's tag name different commits.

## 2. Install or update (A runs, TL approves `--load`)

```bash
cd "<dev repo>"
# 2.1 dry run: every check, then the exact steps and both rendered plists. Writes nothing.
python3 -m quantt.deploy.install_prod --tag release-20261007-2 --env-file ~/.config/quantt/alpaca.env
#       (add --accept-timezone America/Toronto if section 0.1 chose that)

# 2.2 apply: clone/fetch, checkout the tag detached, seed panels if absent,
#     make the state dir, write the plists with DRY_RUN=1. Does NOT load them.
python3 -m quantt.deploy.install_prod --tag release-20261007-2 --env-file ~/.config/quantt/alpaca.env --apply
```

2.3 **Prove the prod clone before scheduling it** (`docs/ROADMAP.md` 6.3). Use
the same interpreter:

```bash
cd ~/prod/quantt-alpaca
python3 -m pytest
python3 -m ops.doc_audit --check
python3 -m ops.orient
```

All three must be clean before 2.4.

2.4 **Load the jobs** (TL approves): re-run with `--apply --load`. This runs
`launchctl bootstrap gui/<uid>` for both plists, and boots out first any job
that is already loaded. Check both are loaded:

```bash
launchctl print gui/$(id -u)/com.quantt.alpaca.cef.session | grep -E 'state|path'
launchctl print gui/$(id -u)/com.quantt.alpaca.cef.verify  | grep -E 'state|path'
```

**The installer refuses on any of these:**
- a timezone other than New York (section 0.1)
- a missing, relative or in-prod key file
- a tag that is not on origin, that moved, or that lacks `quantt/session/__main__.py`, the templates or the sleeve
- a template at the tag whose schedule, command or environment differs from the contract
- a prod clone with any local modification or untracked file
- a job that is loaded in launchd when its plist would change but `--load` was not given (launchd would keep running the old definition)

Each refusal names the problem. Fix the cause. Do not work around it.

**Updating** to a new release is the same: tag, dry run, `--apply --load`.
Prod's panels are never overwritten, because they hold rows the dev tree may
not have. **Rolling back** is an install of the previous tag.

## 3. First sessions: shadow, then arm

3.1 **Shadow (DRY_RUN=1).** After 2.4 the jobs run on schedule and send
nothing. `DRY_RUN` is `1` in both plists, and the runner transmits only when it
is exactly `0` (`docs/RUNNER.md` gate 1).

3.2 **Prove the launchd environment now, not at 08:30.** With DRY_RUN=1 still in
the plist:

```bash
launchctl kickstart gui/$(id -u)/com.quantt.alpaca.cef.session
tail -n 50 ~/quantt_state/cef/logs/session.err.log ~/quantt_state/cef/logs/session.out.log
```

This runs one dry session immediately: the data refresh, the decision and the
gates. Nothing is sent. If the key file cannot be read (section 0.2), a module
is missing, or the working directory is refused, it shows here.

3.3 **The first armed session (Tue 2026-09-29, `docs/RUNNER.md`).** This session
is interactive. The TL runs it by hand from the prod clone, with the same
environment the plist sets:

```bash
cd ~/prod/quantt-alpaca
export QUANTT_STATE_DIR=~/quantt_state/cef QUANTT_ENV_FILE=~/.config/quantt/alpaca.env
DRY_RUN=1 python3 -m quantt.session run --book cef     # shows the order list and its plan_sha
#   the TL reads the order list and says go, or does not
DRY_RUN=0 python3 -m quantt.session run --book cef --approve <plan_sha>
```

`--approve` sends only if the freshly recomputed order list hashes to the
approved `plan_sha` (gate 2). The exact flags and output belong to
`quantt/session`. Confirm them against its `--help` at the release tag before
the session.

3.4 **Arm the schedule** after the TL's first go:

```bash
touch ~/quantt_state/cef/AUTO_ARMED                    # TL: docs/RUNNER.md gate 2
cd "<dev repo>"
python3 -m quantt.deploy.install_prod --tag <same tag> --env-file ~/.config/quantt/alpaca.env --armed --apply --load
```

A scheduled transmit needs **both** `DRY_RUN=0` in the plist **and**
`AUTO_ARMED`. It also still needs every other gate to pass: halt, clock, data,
no set already headed for the auction, shortability, exposure and sanity.

## 4. Disarm or halt

Fastest first. Each step stops the next scheduled session. **None of them
cancels an order already at Alpaca.**

1. **Halt file** (seconds; survives reboots). The runner reads
   `ops.halt.read_halt("cef")` **from the prod clone**, so write the halt there.
   A halt written in the dev tree does not stop prod.
   ```bash
   cd ~/prod/quantt-alpaca
   python3 -c "from ops.halt import write_halt; write_halt('why', source='runbook', book='cef')"   # this book
   python3 -c "from ops.halt import write_halt; write_halt('why', source='runbook')"              # every book
   ```
   `write_halt` also tries a macOS banner, speech and email, but only the file
   stops trading. Clear the halt once the cause is fixed:
   `python3 -c "from ops.halt import clear_halt; clear_halt('what was fixed', book='cef')"`.
2. **Remove `AUTO_ARMED`**: `rm ~/quantt_state/cef/AUTO_ARMED`. Scheduled runs
   then fail gate 2.
3. **DRY_RUN=1**: re-install without `--armed`, with `--apply --load`. The
   installer refuses to change a loaded job's plist without `--load`, so the
   file and launchd cannot disagree.
4. **Unload the jobs**: `launchctl bootout gui/$(id -u)/com.quantt.alpaca.cef.session`
   (and `.verify`). Nothing runs at all, including verification.

**Cancelling an order already sent** is an order-path action: the TL only.
NYSE accepts no MOC cancel after 15:50 ET (`CLAUDE.md` order-path rule 3).

Note (corrected 2026-10-07): this note used to say that halt files are not
gitignored, so the installer sees them as local modifications and refuses to
update while they exist. That is no longer true. `.gitignore` now ignores
`/ops/HALT*.md`, `/ops/halts/` and `/ops/heartbeat.json`, and gives its reason
beside them, so a halt, standing or cleared, no longer makes the installer
refuse. What follows is the consequence open question 2 named: an update can
proceed while a halt stands. The halt still stops trading, because the runner
reads it at run time.

## 5. Check a day's verdict

```bash
tail -n 5 ~/quantt_state/cef/verify.log        # one line per trading day: PASS or FAIL + reason
ls ~/quantt_state/cef/$(date +%Y-%m-%d)/       # STARTED exists only if orders were sent
tail -n 50 ~/quantt_state/cef/logs/session.err.log ~/quantt_state/cef/logs/verify.err.log
launchctl print gui/$(id -u)/com.quantt.alpaca.cef.session | grep -E 'last exit|runs'
python3 -m quantt.broker.alpaca_probe --book cef   # read-only account snapshot (run from the dev repo)
```

**No line for a trading day counts as a FAIL.** Silence never counts as success
(`docs/ROADMAP.md` 4.7).

**A FAIL line beginning `MISSED:` is a day the book should have traded and did
not** (since 2026-10-09). A refusal explains a no-trade day only when a human
chose it: `DRY_RUN`, no arming, or a halt. Any other refusal is a miss, and the
line names the gate. Until 2026-10-09 such a day read `PASS ... no trade: refused`,
and that is how 2026-10-09 went unseen (`docs/RUNNER.md` "As built (2026-10-09)").

## 6. On FAIL

1. **If orders may be at risk, or the cause is unknown, halt first** (section
   4.1). A halt costs one session. An unexplained second set in the auction
   doubles the book (`CLAUDE.md` order-path rule 2).
2. Read the verdict line and the four logs (section 5). Take the account's truth from
   the broker, never a local file: run the read-only probe and compare it with
   the day's `STARTED` record.
3. **Never re-run `run` armed on the same day** to "retry". Never delete a
   `STARTED` file. Gate 6 exists because Alpaca does not dedupe
   `client_order_id` after an order closes.
4. Fix the cause in the dev repo, with a test that fails against the old
   behaviour. Then release a new tag and install it (sections 1–2). Never
   hand-edit prod.
5. Clear the halt with a note of what was fixed.

### 6.1 Corporate-action halt: a split or merger on a held name

**How it shows.** The verify line reads `MISSED: ... [data] corporate-action gate
(halt): <SYMBOL> (held) is the <role> in <type> <id> (...; long window ...)`.
The day's `plan.json` (or `send.json`, when the send refused) carries
`corporate_actions.blocking`, one row per event and name. A row holds the
event's id, type, market and process dates, its parties, the rule and the window
(`docs/RUNNER.md`, "As built (2026-10-28)").

**What clears each kind of halt** (the same table as `docs/RUNNER.md`):

| halt | what clears it |
|---|---|
| short-window match: a merger acquirer, a reorganization's allocated leg, any match through the process date alone | itself, at the next session |
| long-window match on a target-only name | itself, once the as-of date passes the event's date |
| long-window match on a held name | a filled order in the name submitted on the second trading day after the event or later, through the team lead (§6.1 step 3); or `ca-ack` of its id (step 7) |
| unresolved row (a party symbol missing), short role: acquirer, allocated leg | itself, at the next session |
| unresolved row, any other role, in a name's window | `ca-ack` of the id its refusal names (`row-sha256:...` when its own id is null); or Alpaca completing the row, which is then judged afresh |
| UNDATED unresolved row (a party missing and a date unreadable): blocks in every window | `ca-ack` of its `row-sha256:...` key; or Alpaca completing the row, which is then a new row, judged afresh |
| an acknowledged row, revised or listed under another type (`ack_mismatch`) | `ca-ack` again, which replaces the entry |
| UNMEASURED: the read or the order history failed | itself, when a later slot reads cleanly |
| a row naming ours with a null, empty or non-string id, or an id listed with different content: keyed by its content (`row-sha256:...`) and judged like any row naming ours | as for its window above; `ca-ack` of its `row-sha256:` key |
| UNMEASURED that persists: a transport or response-SHAPE fault only (a failed GET, a body that is not JSON or not an object, a type's list that is not a list, an unknown response key, a bad page token). No value in any field of any row can cause it (2026-11-02, `test_ca_read_property.py`) | Alpaca correcting the feed; otherwise a release (code or `report` mode) |
| `ca_acks.json` unreadable | restoring or removing the file, then acknowledging again |
| any of these, on the team lead's decision | `corporate_actions.mode` set to `report`, through a release |

A **short-window** row clears by itself after one session: a merger acquirer
or a reorganization's allocated leg (both judged on the market date only), or
any other match through the process date alone. Confirm the event (step 1) and let it
pass. A **long-window** row on a held name repeats every session until the steps
below are done. Alpaca paper processes no corporate actions, so the account still
holds the old count, or the old symbol (`docs/REFERENCES.md` §12pc).

1. **Confirm the event and its terms from a primary source.** Do not rely on the
   feed alone. Use the fund's press release, 8-K, N-14 or proxy on EDGAR, or the
   exchange's notice. Record:
   - the effective or ex-date;
   - the ratio: a split's old and new rates, or a merger's exchange ratio and any
     cash per share;
   - how fractional shares are settled (cash in lieu or rounding).

   When the filing and the feed disagree, report both and say which you used.
   Never average them (`CLAUDE.md`, data rules).
2. **Work out the true post-event count**, the count a broker that processes
   corporate actions would hold:
   - a split: paper qty × new_rate ÷ old_rate, then the issuer's rule for
     fractions. A 1:4 reverse split has old_rate 4 and new_rate 1, so the count
     falls to a quarter;
   - a stock dividend: the count × (1 + rate);
   - an acquiree in a stock merger: 0 shares of the old symbol, plus the count ×
     the exchange ratio in the acquirer, plus any cash;
   - an acquiree in a cash merger: 0 shares, plus cash;
   - a name change: the same count under the new symbol;
   - a spin-off: the same count of the source, plus the count × the distribution
     ratio in the new symbol.
3. **Orders go only through the team lead** (`CLAUDE.md` hard rule 1). A closing
   or rebalancing order to bring paper to the true count is an order-path action.
   Show the concrete order list, get an explicit go, and only then transmit:
   - whole shares only (landmine 3);
   - one netted order per symbol (landmine 2).

   The gate clears once the name's shares are set again after the event. That
   means a filled order in the name, submitted on the SECOND trading day after the
   event's latest date or later. An order submitted on the first trading day
   after is sized on the event's own close and does not clear it. The window
   starts at the trading day before the last fill's submission, the close it was
   sized on. Example (third review, 2026-10-29): a reverse split ex Wednesday
   10-07 and a corrective order submitted Thursday 10-08 leave the halt on; one
   submitted Friday 10-09 clears it.

   The start stays inclusive on purpose. An exclusive start would let a
   late-listed action, dated on the sizing close of an ordinary filled order,
   go unflagged, and its phantom P&L would enter without a word.
4. **Measure the phantom amount**: (paper qty − true qty) × the post-event price
   at the close used. Name the close, either the as-of close in that day's
   `plan.json` `closes` or the official closing print of the day measured, and
   label its provenance.

   Positive means paper overstates the book. For a merger, do the same for each
   leg. The old symbol is still held on paper, marked at whatever Alpaca last
   prices it at. The acquirer shares and the cash are missing from paper.
5. **Record it, dated, beside the official P&L.** Write a results note,
   `results/ops/CORP_ACTION_<SYMBOL>_<YYYY-MM-DD>.md`, holding:
   - the event id;
   - the primary source;
   - both counts;
   - the close used;
   - the phantom amount and the date it was measured.

   The official P&L is Alpaca's end-of-day history (`docs/SYSTEM.md` §5,
   2026-10-19, P&L of record).

   Say in the note what follows. **Alpaca's equity carries the phantom amount,
   and so does everything read from it, until the account is recreated.** That
   includes the end-of-day history, the drawdown check, and the runner's sizing,
   since the sleeve is sized on account equity. A rebalance corrects the count.
   It does not take the phantom amount out: paper books the trade at the
   inflated (or deflated) mark. Alpaca staff's only stated fix is "deleting the
   account and recreating it" (staff reply, 2026-07-15, §12pc).
6. **To trade on regardless** before the count is fixed, the team lead may set
   `corporate_actions.mode` to `report`. The gate then records and sends. Do it in
   the dev repo through a release (sections 1–2), never by hand-editing prod.
   Set it back to `halt` the same way.
7. **A long-window row no trade can clear: acknowledge that action** (team lead,
   2026-10-29). The case it is for: a name change, redemption, worthless removal
   or partial call carries only a process date, so a BACKFILLED one (processed
   long after it happened) is judged as if it had just happened, and repeats
   every session. A corrective order may be impossible (a redeemed or removed
   security) or pointless (the action predates the holding). Do step 1 first:
   the primary source must show what the action was and when. Then the team
   lead, and only the team lead, runs ONE command per action id:

   ```bash
   # laptop prod clone
   cd ~/prod/quantt-alpaca
   QUANTT_STATE_DIR=~/quantt_state/cef QUANTT_ENV_FILE=~/.config/quantt/alpaca.env \
     python3 -m quantt.session ca-ack --book cef --id <action id> --reason "<one line>"

   # the VM
   sudo -u quantt env HOME=/home/quantt QUANTT_STATE_DIR=/home/quantt/quantt_state/cef \
     QUANTT_ENV_FILE=/run/quantt/alpaca.env \
     bash -c 'cd /home/quantt/prod/quantt-alpaca &&
       /home/quantt/venv/bin/python -m quantt.session ca-ack --book cef --id <action id> --reason "<one line>"'
   ```

   The `<action id>` is the `id` in `corporate_actions.blocking`. The command
   reads the feed, read-only, for the names and window of the gate's latest
   record, and refuses an id the feed does not list, an id already
   acknowledged whose row and type are unchanged, a reason that is not one line, and a
   `ca_acks.json` it cannot read. Otherwise it writes the entry (id, reason, UTC time, the event as
   listed) to `<state>/ca_acks.json` atomically and prints what it
   acknowledged. The entry keeps the feed row exactly as listed, and its type.
   The gate then clears THAT ID ONLY, and only while the feed's row for it is
   unchanged in every field (dates, parties, ratio and the rest) and its type
   is unchanged. An unresolved row is acknowledged by the id its refusal
   names, a `row-sha256:...` key when its own id is null. Any other action, a
   new one on the same fund included, still halts. If Alpaca revises the row,
   or lists it under another type, the gate halts again, and the refusal names each changed field
   (`acknowledged at ..., but the feed row has changed since (...)`). Do step 1
   again for the revised action, and if it still stands run the same command
   again. For a revised row or type it replaces the old entry, which it keeps as
   `supersedes`; for an unchanged one it refuses. Never edit the file by hand. The cleared rows stay in the record
   under `corporate_actions.acknowledged`. Nothing else may write the file. A
   `ca_acks.json` the gate cannot read refuses every session (UNMEASURED) until
   it is fixed: restore it, or remove it and acknowledge again. An
   acknowledgement for a split, a stock dividend, a spin-off or a merger clears
   the halt but fixes no count: steps 2–5 still apply, and the command prints a
   NOTE saying so.

**An unresolved row** (docs/SYSTEM.md §5, team lead 2026-11-02 (unresolved corporate-action rows)). A row with a party symbol null or empty
(an acquirer, an acquiree, an old, new or source symbol, a split's own symbol,
or a reorganization leg with no ticker and no CUSIP) is not a read failure. The
gate treats the missing party as each held and targeted fund in turn, on the
usual windows.
- If it would block one of them, the session refuses with `an UNRESOLVED <type>
  <id> ... its <field> is missing ...; the team lead clears it with ca-ack --id
  <id>`.
- Otherwise the row is listed under `corporate_actions.unresolved` with an
  `UNRESOLVED, recorded only` log line, and the session sends.

A party that is a bond by its ISIN is not unresolved at all: the row is listed under
`corporate_actions.bond_rows` and blocks nothing (`docs/RUNNER.md`, "A bond by its
ISIN"). A CUSIP-format party is unresolved only when the CUSIP table cannot prove it
names none of ours (`docs/RUNNER.md`, "A CUSIP-format party"): it is then listed under
`corporate_actions.foreign_cusip_rows` and blocks nothing. When such a row does refuse,
`saw` names the value, the fund and the reason, and `corporate_actions.cusip_table` says
whether the table itself failed. Look the value up (step 1) before acknowledging. It can
be a right, an escrow or a share class of any issuer, and a matched fund means it is ours
(`results/ops/CA_UNRESOLVED_ROWS_2026-11-08.md`).

A missing acquirer or allocated leg halts one session and then clears by
itself. Any other missing party in a held name's window halts until it is
acknowledged. Do step 1 for it; if it is not one of our funds, run the step 7
command with the id the refusal names. That id is a `row-sha256:...` key when
the row's own id is null. A revised row, or the same row under another type,
halts again.

**A skipped malformed row** (team lead 2026-10-29, `docs/SYSTEM.md` §5: "skip
it, and record it, unless it could concern one of our funds"). A row whose
every party symbol is present and none ours, but whose id or a date is
malformed, is listed under `corporate_actions.skipped_malformed` with a
`SKIPPED a malformed row` log line, and the session sends on. The same fault
on a row naming one of our funds refuses, naming the row.

## 7. Keeping the laptop awake

launchd runs a missed calendar job **once on wake**, and coalesces several
missed runs into one (`man launchd.plist`, StartCalendarInterval). Since
2026-09-29 the session job fires every 30 minutes and the runner picks its own
slots (evening 22:00–01:00 ET, morning 06:00–15:15 ET), so the laptop needs to
be awake and online for **one** slot, not at one minute. The 2026-09-29 08:30
run failed on DNS as the machine woke; under the new schedule the next slot
simply tries again. The runner's clock gate (19:15 ET on the as-of date to
15:45 ET on the session date) stops a late wake from trading. A laptop that
misses both windows trades nothing, and its verify line is a FAIL.

**Measured 2026-09-28 (`pmset -g`, `pmset -g sched`):** `SleepDisabled 1`;
`sleep 0 (sleep prevented by caffeinate, powerd)`; no scheduled or repeating
power events. Where the `caffeinate` assertion comes from was not traced. It may
be one of the retired `com.quantt.*` jobs, whose names include `awake` (name
listed, contents not read). If so, retiring them (6.6) removes it. `SleepDisabled`
is a separate setting.

A backstop wake before the morning session is a TL command that needs sudo.
It was **not run** by any agent:

```bash
sudo pmset repeat wakeorpoweron MTWRF 08:25:00
pmset -g sched                                   # verify
```

`pmset` allows **one** repeating power-on/wake event and one power-off/sleep
event (`man pmset`), so this replaces any existing repeating wake. Undo with
`sudo pmset repeat cancel`. The times are local time, so section 0.1 applies.

Unmeasured, and the TL's call: behaviour with the lid closed, on battery or
without network. Keep the laptop on power and online on trading days.

## 8. The prod VM (Azure)

**Decided by the TL on 2026-10-07:** prod moves from this laptop to an Azure
VM, on the Azure for Students subscription. The reason is the laptop's record:
from 2026-09-30 to 10-07 no order went out on 10-02, 10-05 or 10-06, because
the laptop was asleep or offline (`~/quantt_state/cef/verify.log`).
`docs/ROADMAP.md` phase 6 is the plan. This section is the procedure. The prod
rule is unchanged: the VM holds this repository at a tag and nothing else.

**This repository is public.** Never write the VM's IP address, the vault's
name, the subscription ID or the TL's IP address into a tracked file. They
appear below only as `<placeholders>`. The vault name is an installer argument.

| thing | where on the VM | made by |
|---|---|---|
| the VM | `quantt-prod` in resource group `quantt-prod`: Standard_B2pts_v2 (aarch64, 2 vCPU, 1 GiB), Ubuntu 24.04 LTS, Standard SSD 32 GB, region chosen within the subscription's allowed-locations policy | TL, 8.1 |
| admin login | `azureuser`, SSH key only, port 22 open to the TL's IP address only | TL, 8.1 |
| service user | `quantt` (no login shell); owns everything below except the units | `quantt/deploy/vm/bootstrap.sh` |
| code | `/home/quantt/prod/quantt-alpaca`: a clone of `origin`, **detached at the tag** | bootstrap, then `quantt.deploy.install_vm` |
| Python | `/home/quantt/venv`: Python 3.13.5 from uv, with `requirements.txt` installed | bootstrap |
| price/NAV panels | `<code>/data/cef/`, copied once from the laptop **prod** panels (`--seed-from`), and prod's own after that. Provenance goes in `<state>/seed.log` | `install_vm`, then the collector |
| state (`QUANTT_STATE_DIR`) | `/home/quantt/quantt_state/cef/` | `install_vm`, the runner |
| job logs | `/var/log/quantt/<book>/{session,verify,collect,secret}.{out,err}.log`, in a directory root:quantt 0750 (since the release of 2026-11-29; see below). Read them with `sudo`. `<state>/logs/` holds the same files up to that release: history, left in place | systemd (`StandardOutput=append:`); the directory by `install_vm` |
| schedule | `/etc/systemd/system/quantt-cef-{session,verify,collect}.{service,timer}`, rendered from `quantt/deploy/templates/systemd/` **at the tag**. Same commands, environment and times as the launchd jobs (a test expands both over a week) | `install_vm` |
| Alpaca keys | Key Vault secrets `alpaca-cef-key-id` and `alpaca-cef-secret-key` (vault in RBAC mode). At boot `quantt-secret.service` writes `/run/quantt/alpaca.env` (tmpfs, dir 0700, file 0600), which becomes `QUANTT_ENV_FILE`. That is once per boot when the fetch succeeds; a failed fetch is retried at every job start (see 8.3 d). Our code never writes the keys to disk, only to tmpfs. But the kernel can page process memory (tmpfs included) to the unencrypted `/swapfile` that bootstrap creates; Azure managed disks are encrypted at rest by default [S: Azure docs, not re-read] | TL puts the values in the vault; `quantt.deploy.boot_secrets` writes the file |

Everything specific to Azure is in `quantt/deploy/azure_keyvault.py`, the
provider module behind `boot_secrets --provider azure-keyvault`. The units, the
bootstrap and the installer are plain Ubuntu/systemd.

**The units' logs are root's (team lead 2026-11-26, "Yes, in Sunday's release"; N8 in
`results/ops/IBKR_PAPER_MOVE_2026-11-25.md`).** systemd opens a unit's `StandardOutput=append:`
file as root, following a symlink. Until the release of 2026-11-29 every book and report unit
appended into `<state>/<book>/logs`, which `quantt` owns, so a process running as `quantt`
could have had root append to any file. The logs are now in `/var/log/quantt/<book>`
(`cef`, `c4`, `events`), root:quantt 0750 at both levels, as the IBKR twin's
`/var/log/quantt-twin` is: `quantt` can read them and cannot plant anything there. The
installers (`install_vm`, `install_events_vm.sh`) make the directories and **refuse** one that
is a symlink or has another owner, group or mode; they never re-own it, so find out what
changed it before fixing it by hand. **The old `<state>/<book>/logs` is history**: its files
stop growing at that release's install, nothing reads or copies them, and they stay where
they are. To read a day's output from before the release, read the old file; from after it,
the new one.

**A known gap, accepted (review 2026-10-07):** the installer runs as root, but
it executes code from the venv and the clone, and both are writable by
`quantt`. So `quantt`, or anything running as `quantt`, can make root run code
at the next install. The impact is low, because `quantt` already holds the
Alpaca keys and runs the book. Closing it would need a root-owned copy of the
installer and its interpreter.

### 8.1 Account, VM and vault (TL; an agent may run `az` with the TL's go)

These are the commands run on 2026-10-07, with placeholders:

```bash
brew install azure-cli
az login
# A new student subscription starts with these providers NotRegistered.
az provider register --namespace Microsoft.Compute
az provider register --namespace Microsoft.Network
az provider register --namespace Microsoft.KeyVault
# Where may this subscription deploy? Read the policy; never assume a region.
az policy assignment list --query "[].parameters.listOfAllowedLocations.value"
# Is the size offered in that region? (2026-10-07: Standard_B2ats_v2 was not
# offered in canadacentral; Standard_B2pts_v2 was.)
az vm list-skus -l <region> --size Standard_B2pts_v2 --output table
az group create -n quantt-prod -l <region>
az vm create -g quantt-prod -n quantt-prod \
  --image Canonical:ubuntu-24_04-lts:server-arm64:latest --size Standard_B2pts_v2 \
  --admin-username azureuser --ssh-key-values ~/.ssh/quantt_azure.pub \
  --assign-identity --nsg-rule NONE \
  --storage-sku StandardSSD_LRS --os-disk-size-gb 32 --public-ip-sku Standard
az network nsg rule create -g quantt-prod --nsg-name quantt-prodNSG -n ssh-from-team-lead \
  --priority 1000 --direction Inbound --access Allow --protocol Tcp \
  --destination-port-ranges 22 --source-address-prefixes <TL's IP>/32
az keyvault create -g quantt-prod -n <vault-name> -l <region> --enable-rbac-authorization true
# The VM's identity may READ secrets. The TL may also WRITE them.
az role assignment create --role "Key Vault Secrets User" --scope <vault resource id> \
  --assignee-object-id <VM identity principalId> --assignee-principal-type ServicePrincipal
az role assignment create --role "Key Vault Secrets Officer" --scope <vault resource id> \
  --assignee-object-id <TL's object id> --assignee-principal-type User
```

Then the **TL** creates the two secrets in the portal (Key Vault, Secrets,
Generate/Import):

- `alpaca-cef-key-id` holds the key ID;
- `alpaca-cef-secret-key` holds the secret.

Each value is one line with no surrounding spaces; `boot_secrets` refuses
anything else and names the variable. Two secrets are needed, not one dotenv
blob, because a secret name allows only `0-9 a-z A-Z -` and the portal's value
box is a single line. The keys never go into a chat or into a file in the repo.

**Measured from the VM on 2026-10-07:**
- An IMDS token (`api-version=2018-02-01`, `resource=https://vault.azure.net`,
  header `Metadata: true`) plus
  `GET https://<vault-name>.vault.azure.net/secrets/<name>?api-version=7.4`
  returned both secret values.
- Those keys authenticated to Alpaca paper (HTTP 200, account ACTIVE).

`azure_keyvault.py` sends exactly these requests. Its docstring cites the
Microsoft Learn pages.

If the TL's IP address changes, SSH is refused. Update the rule (`az network
nsg rule update ... --source-address-prefixes <new IP>/32`). Log in with
`ssh -i ~/.ssh/quantt_azure azureuser@<vm-ip>`.

### 8.2 Bootstrap the VM (TL runs it, because it needs sudo)

The tag must contain `quantt/deploy/vm/bootstrap.sh` and
`quantt/deploy/install_vm.py`. **No tag does yet:** the first one is cut after
that code is reviewed and merged.

```bash
curl -fsSLo bootstrap.sh \
  https://raw.githubusercontent.com/quanttqueensu/CreditTrading/<tag>/quantt/deploy/vm/bootstrap.sh
less bootstrap.sh                       # read it before running it as root
sudo bash bootstrap.sh <tag>
```

What it does, and why each step is there, is in the script's header:
- timezone America/New_York;
- unattended security upgrades, with **no automatic reboot**, moved to 02:00–02:30 ET;
- needrestart set to list only;
- 2 GB swap;
- the `quantt` user;
- uv (pinned) and Python 3.13.5;
- the clone at `<tag>`, with `requirements.txt` installed.

**Re-running.** The system steps (zone, apt settings, swap, user, uv,
Python) are safe to repeat. The clone step is not an update path. On an
existing clone it refuses unless HEAD is already the tag's commit, because
moving prod between tags is the installer's job (8.6).

**Nothing compiles.** `requirements.txt` is installed with `--no-build`, and uv
itself with `--only-binary=:all:`. Every compiled dependency has an aarch64
wheel (measured 2026-10-07, the script's header), so a missing wheel fails the
install loudly instead of starting a compile the 1 GiB VM cannot finish.

**Reboots.** A kernel update still needs one. The TL does it by hand, on a
weekend. `Persistent=false` means a firing missed while the VM was **down** is
not replayed at boot [V: measured on the VM, 2026-10-08. Powered off across
the slots 04:46–04:54; after booting at 04:55:07 the next run was the regular
04:56:00]. A stop and restart **within** one boot is different: it does replay
(8.3).

**A firing that passes while its job is still running is not dropped.**
Measured on the VM, 2026-10-07 (systemd 255.4-1ubuntu8.17): it starts the job
again the moment the running one exits, even with `Persistent=false`. A
one-minute calendar timer on a 90-second job ran its 23:14:00 firing at
23:14:30. For this book: the 15:52 send polls its orders until each is final.
That usually takes seconds, and **in the worst case runs to 15:59:30**. So the
15:55 firing usually starts a session inside the window, where it idles on
STARTED. In the worst case it starts just after the window, where the date
roll idles it. That session idles only because of the runner's gates:
STARTED, and the Alpaca-clock send window. **Those
gates are the only guard on that path**, and
`quantt/session/tests/test_run.py::test_late_scheduled_decides_once_then_sends_once`
covers it. `DeferReactivation=` would remove the late start, but it needs
systemd 256 or later, and Ubuntu 24.04 ships 255.

### 8.3 Install, dry (an agent runs it; the TL approves `--enable`)

`/home/quantt` is mode 750, so `azureuser` cannot `cd` into the clone. Run the
installer through this helper instead. It runs as root, with `-B` (no root-owned
`__pycache__` in quantt's tree), `-P` (the caller's working directory is not
on `sys.path`), and the clone on `PYTHONPATH`:

```bash
qi() { sudo env PYTHONPATH=/home/quantt/prod/quantt-alpaca \
         /home/quantt/venv/bin/python -B -P -m quantt.deploy.install_vm "$@"; }
```

**a. Seed the panels** from the laptop **prod** panels, which are the newest
and the ones prod trades on. These are the files `install_prod` seeds:

```bash
# on the laptop
ssh -i ~/.ssh/quantt_azure azureuser@<vm-ip> mkdir -p /tmp/quantt-seed
scp -i ~/.ssh/quantt_azure ~/prod/quantt-alpaca/data/cef/{cef_prices.parquet,cef_nav.parquet,cef_universe.csv,cef_distributions.parquet,cef_splits.parquet} \
    azureuser@<vm-ip>:/tmp/quantt-seed/
```

**b. Dry run, then apply.** The dry run prints every check, the steps and all
seven rendered units, and writes nothing except fetched tags. Apply writes the
units with DRY_RUN=1, runs `systemctl daemon-reload`, and **enables nothing**:

```bash
qi --tag <tag> --vault <vault-name> --seed-from /tmp/quantt-seed
qi --tag <tag> --vault <vault-name> --seed-from /tmp/quantt-seed --apply
```

**c. Prove the clone** (`docs/ROADMAP.md` 6.3), as `quantt`, before anything
is scheduled:

```bash
sudo -u quantt env HOME=/home/quantt bash -c 'cd /home/quantt/prod/quantt-alpaca &&
  /home/quantt/venv/bin/python -m pytest &&
  /home/quantt/venv/bin/python -m ops.doc_audit --check &&
  /home/quantt/venv/bin/python -m ops.orient'
```

**d. Enable, still dry** (TL approves). This starts the key service and the
three timers:

```bash
qi --tag <tag> --vault <vault-name> --apply --enable
systemctl list-timers 'quantt-*'                 # next firings, shown in EDT/EST
systemctl status quantt-secret.service           # "active (exited)"
sudo ls -l /run/quantt/                          # alpaca.env -rw------- quantt; never cat it
sudo tail -n 20 /var/log/quantt/cef/secret.err.log
sudo systemctl start quantt-cef-session.service  # one DRY session now; it idles outside a slot.
                                                 # Only while DRY_RUN=1, and never inside 15:40-16:00 / 12:40-13:00 ET
sudo tail -n 50 /var/log/quantt/cef/session.out.log /var/log/quantt/cef/session.err.log
```

**If the key fetch fails**, `quantt-secret.service` is left inactive, and
every job start retries it (`Wants=`). That is self-healing: a role assignment
fixed later works at the next firing. Each job waits for the retry, though, up
to about 4 minutes when every request times out (IMDS about 142 s, then about
47 s per secret). A 4xx answer ends the fetch at once. The log carries only
the HTTP status, Azure's error codes and a hint, never the message body,
because an RBAC refusal's message names the tenant, object ids and the
`/subscriptions/...` resource id.

**The installer refuses on any of these:**
- not root;
- no `-B`;
- no `quantt` user;
- a system zone other than America/New_York;
- a vault name that is not a Key Vault name;
- a tag that is not on origin, has moved, or lacks the files the units need;
- a clone with local modifications or untracked files;
- a template at the tag whose command, environment, schedule, dependencies or
  options differ from the contract;
- a calendar line `systemd-analyze` rejects;
- missing panels and no `--seed-from`;
- **a drop-in on any quantt unit**, found two ways: by asking systemd
  (`systemctl show`), and by **scanning the disk**. Scanning is needed because
  a drop-in written without `daemon-reload` is invisible to `systemctl show`,
  and would go live at the installer's own reload (measured on the VM,
  2026-10-07). The scan covers every directory in `systemd-analyze
  unit-paths`, plus `system.control` and `transient`. It looks for:
  - `<unit>.d/`;
  - every dash prefix (`quantt-.service.d/`, `quantt-cef-.service.d/`, …);
  - the type-wide `service.d/` and `timer.d/` [S: since systemd 253].
  It also refuses a same-named unit file that outranks the installer's, or a
  unit systemd loads from any other file. Read the drop-in, remove it
  (`systemctl revert <unit>`, or delete the file), and re-run;
- **any quantt job running or queued**:
  - a `quantt-cef-*.service` that is active, activating or deactivating;
  - one with a queued `Job`. A start queued behind its dependency reads
    `is-active` inactive, so `is-active` alone misses it [V: measured on the
    VM, 2026-10-08];
  - the key service `activating`, because jobs may be queued behind it.

**One install at a time.** The installer, including a dry run, takes an
exclusive lock (`/run/lock/quantt-install.lock`) before any planning, and
`bootstrap.sh` takes the same lock. A second run refuses, naming the holder's
pid. Without the lock, a disarm could confirm DRY_RUN=1 and exit 0 while an
armed update already in flight went on to write DRY_RUN=0 and restart the
timers. The lock lives on tmpfs, so a reboot clears it.

**On `--apply` the timers are stopped for the run.** The installer stops every
running quantt-cef timer first, so no firing can start a job mid-install. It
then checks for a running or queued job, does the checkout, writes and
reloads, and checks again. Then, still with no timer running, it:
- **restarts `quantt-secret.service`**, so `/run/quantt/alpaca.env` matches
  the unit just loaded: a changed `--vault`, or keys rotated in the vault. It
  confirms the service is active and the file is 0600 and owned by quantt,
  using stat only;
- **starts every enabled timer**, plus any that was running, or enables them
  all with `--enable`;
- **reads back** from systemd that each is active, and refuses if one is not.

The end state is set by enablement, so a re-run after a refusal does leave the
timers running. To keep one timer off, disable it.

**A restart replays a slot missed during the run** [V: measured on the VM,
2026-10-08]. An enabled `Persistent=false` timer, stopped and restarted within
one boot across a missed slot, fires at once on the restart. (This corrects an
earlier line here that said it did not.) So an install that spans 15:52/15:55,
or 12:52/12:55 on an early close, would replay the send slot into a late,
partial send. **That is why the installer has two weekday windows** (narrowed
2026-10-08, release-check #5):
- **it will not start an install inside 15:30–16:00 or 12:30–13:00 ET**. That
  is a superset of the runner's late ranges, and leaves room for a run of
  about 4 minutes;
- **it will not restart the timers inside 15:52–16:00 or 12:52–13:00 ET**, the
  book's send window to the close. It checks the clock again just before the
  restart. If that check falls inside the window, it leaves the timers
  **stopped** and says so; re-run after 16:00, or 13:00.

A restart between 15:30 and 15:52 can only replay a :00/:30 session or a :40
collect, never a send. Other replays are harmless:
- a replayed :00/:30 session idles outside its slots;
- a replayed collect is just a collect;
- a replayed 17:30 verify writes the day's line;
- a replayed 22:00 decide decides once.

- **If it fails after stopping them**, whether by a refusal, a failed key
  fetch or an unexpected error, it reads the timers back and prints `timers
  left STOPPED: …` for each one that is not running. Nothing trades and no
  verify line is written until they are started again. **Prefer to re-run the
  installer**, which enforces the late-window guard. If you start them by hand
  (`sudo systemctl start …`), do it **not on a weekday inside 15:40–16:00 or
  12:40–13:00 ET**: wait until after 16:00, or 13:00 on an early close. (This
  is deliberately wider than the installer's 15:52 restart window, because a
  person is slower than a clock check.) A start
  inside 15:52–15:58 replays the missed send slot, which is a late and possibly
  partial send. Check first which DRY_RUN systemd has **loaded**, because that
  is what a start runs. The notice prints it, or `UNKNOWN` if it could not be
  read; read it yourself with
  `systemctl show -p Environment quantt-cef-session.service`.
- **A venv built from another `requirements.txt`** is refused at planning. The
  venv records the sha256 of the file it was built from
  (`/home/quantt/venv/.quantt-requirements.sha256`, written by bootstrap and
  by the 8.6 dependency step). The message gives the exact command.
- **Exit 3** (`ALERT at step …`) means a job ran or was queued after the reload,
  which should be impossible with the timers stopped. The message names the
  job, its MainPID and the DRY_RUN it started with, or says that is unknown.
  Halt with 8.6 step 1 or 2, and check Alpaca for any order it sent.

After `daemon-reload` the installer asks systemd (`systemctl show`) for every
unit's FragmentPath, DropInPaths, Environment and ExecStart (and
TimersCalendar for timers), and refuses unless they match what it wrote. A
disarm is therefore confirmed from what systemd loaded, not from the file.

Each refusal names the problem.

### 8.4 Shadow (DRY_RUN=1) beside the armed laptop

Both machines decide on their own panels. The VM sends nothing (gate 1), and
its collector and verify are read-only at Alpaca. Each evening after the
decision window, compare the VM's `<state>/<date>/plan.json` order list with
the laptop's. With the same inputs they should match. A difference names a
data or environment difference, to be explained before arming.

**The VM's verify FAILs on every shadow day the laptop trades, by design.**
Both machines share one Alpaca account. On such a day Alpaca holds orders with
the day's `client_order_id` prefix that the VM did not record, so the VM's
verify fails rules 2 to 4 (`quantt/session/verify.py`): orders not in its
`orders.jsonl`, no STARTED but orders with the day's prefix, fills that belong
to none of its orders. A shadow FAIL of exactly that form is expected. **Any
other FAIL reason is not**, and must be explained before arming.

**Watch especially** the collector logs for Yahoo rate limiting from an Azure
address. It is unmeasured [U], and a block means a stale panel, which means
no trade. How long to shadow is the TL's call; record it in `docs/ROADMAP.md`.

### 8.5 Cut-over: never two armed schedulers

Two machines armed for one account would each pass gate 6 on their own state
dir. Only the Alpaca-side check (the day's `client_order_id` prefix) would
stand between them and a doubled book (`CLAUDE.md` order-path rule 2). Do it
in this order, **after a 17:30 verify and before 22:00 ET**, which is before
the evening decide:

1. **Laptop off, for good.** `launchctl bootout` alone is not enough: the
   plists stay in `~/Library/LaunchAgents` with DRY_RUN=0, and launchd loads
   them again at the next login. So:
   ```bash
   cd "<dev repo>"
   # a. disarm the plists themselves (add --accept-timezone if section 0.1 chose it)
   python3 -m quantt.deploy.install_prod --tag <laptop's current tag> --env-file <key file> --apply --load
   # b. unload AND disable all three jobs, so no login or reboot loads them again
   for j in session verify collect; do
     launchctl bootout gui/$(id -u)/com.quantt.alpaca.cef.$j
     launchctl disable gui/$(id -u)/com.quantt.alpaca.cef.$j
   done
   launchctl print-disabled gui/$(id -u) | grep com.quantt.alpaca     # all three "disabled"
   # c. and the second key: no AUTO_ARMED
   rm ~/quantt_state/cef/AUTO_ARMED
   ```
   Then confirm with the read-only probe that no order is open at Alpaca.
2. **Stop the VM's timers:**
   `sudo systemctl stop quantt-cef-session.timer quantt-cef-verify.timer quantt-cef-collect.timer`.
3. **Carry the laptop's records across.** The opening session is decided from
   the broker (`is_opening_session`), so a fresh state dir would not re-open
   the book. But the shadow benchmark (`shadow_book.json`, `shadow.csv`),
   `scores.csv`, `equity.csv`, `verify.log` and each day's `plan.json` live in
   the state dir, and a fresh one would restart them. Move the VM's shadow
   records aside and copy the laptop's in:
   ```bash
   # laptop
   tar -C ~/quantt_state -czf /tmp/cef-state.tgz --exclude cef/AUTO_ARMED --exclude cef/logs cef
   scp -i ~/.ssh/quantt_azure /tmp/cef-state.tgz azureuser@<vm-ip>:/tmp/
   # VM
   sudo mv /home/quantt/quantt_state/cef /home/quantt/quantt_state/cef.shadow-<date>
   sudo tar -C /home/quantt/quantt_state -xzf /tmp/cef-state.tgz
   sudo chown -R quantt:quantt /home/quantt/quantt_state/cef
   ```
   The panels' provenance (`seed.log`) stays in `cef.shadow-<date>`.
4. **Arm the VM, without AUTO_ARMED** (TL). Do it before 15:30 or after 16:00
   ET on a weekday (12:30/13:00 on an early close); the installer refuses
   inside those windows (8.3):
   `qi --tag <tag> --vault <vault-name> --armed --apply --enable`.
   Do **not** create AUTO_ARMED yet. The VM's first armed send is planned from
   its own panels and its unmeasured Azure collector, so its order list is
   shown to the TL first (`CLAUDE.md` order-path rule 1, `docs/ROADMAP.md`
   6.5). With DRY_RUN=0 and no AUTO_ARMED, a scheduled send transmits only a
   plan that carries a recorded approval (gate 2).
5. **Show the first decided plan to the TL.** After the 22:00 decide (or the
   morning backstop), the plan for session date D is in
   `/home/quantt/quantt_state/cef/<D>/plan.json`, with its order list and
   `plan_sha`. Show it with `sudo cat /home/quantt/quantt_state/cef/<D>/plan.json`.
6. **On the TL's go, and only then**, record the approval for that plan:
   ```bash
   sudo -u quantt env HOME=/home/quantt QUANTT_STATE_DIR=/home/quantt/quantt_state/cef \
     bash -c 'cd /home/quantt/prod/quantt-alpaca &&
       /home/quantt/venv/bin/python -m quantt.session approve --book cef --date <D> --sha <plan_sha>'
   ```
   It refuses unless the plan for D is decided and hashes to that sha, and it
   refuses once a set has STARTED (`quantt/session/run.py`, `approve_main`). The
   scheduled 15:52 send then transmits that plan and nothing else.
7. **Watch** the 15:52 send and the 17:30 verify. **Create AUTO_ARMED only after
   that verify line PASSes** (TL):
   `sudo -u quantt touch /home/quantt/quantt_state/cef/AUTO_ARMED`. From then on
   each decided plan is sent without a per-day approval (`docs/RUNNER.md` gate 2).

**Rolling back to the laptop** after step 1 runs it in reverse. First halt the
VM (8.6) and disarm it; never have two armed schedulers. Step 1b disabled the
launchd jobs, so `install_prod --load` alone does not bring them back. Enable
them first:
`for j in session verify collect; do launchctl enable gui/$(id -u)/com.quantt.alpaca.cef.$j; done`.
Then run `install_prod --tag <tag> --env-file <key file> --apply --load`, adding
`--armed` and `AUTO_ARMED` only on the TL's go (section 3.4).

### 8.6 Daily reading, halting and updating on the VM

**The verdict:**

```bash
ssh -i ~/.ssh/quantt_azure azureuser@<vm-ip> sudo tail -n 5 /home/quantt/quantt_state/cef/verify.log
systemctl list-timers 'quantt-*'; systemctl --failed     # on the VM
```

No line for a trading day counts as a FAIL, and a `MISSED:` FAIL is a day that
should have traded (section 5). The session unit counts IDLE,
NOTHING_TO_SEND, PREVIEW, PLANNED and DRY as success (`SuccessExitStatus`), so
`systemctl --failed` shows REFUSED and FAIL. Verify exits 1 on a FAIL line, so a
missed day shows there too.

**Every account on one page:** `python3 -m ops.daily_page` (read-only, one ssh call, about a
second). For each paper account: the official P&L of record, its drawdown from the high-water
mark, and the headline lines of its own nightly risk report (severity, drawdown against its
HALVE and KILL lines, gross and net, the plan and fills), with the blocks that report could
not measure named. Above them the accounts summed over the sessions both have an official row
for, and below them the shadow scoreboard's table (SIMULATED). A file it cannot read is
UNMEASURED for that book only; an account a session behind is named and the combined line
stops there. It holds no limit of its own and there is no combined risk budget (team lead,
2026-11-18), so the combined drawdown is for information. Added 2026-11-19 (team lead: "P&L
and risk by book, one page"). From the release after 2026-11-25 the events account is the
third account: its official history only (no risk report is built for it, ROADMAP 7.4), the
combined line over the sessions all the accounts have, and the events account named as left
out of it until its collector has written `eod_equity.csv` (docs/RUNNER.md "As built
(2026-11-25)").

**The morning health board, first (team lead, 2026-12-01):** `python3 -m ops.health_board`
(read-only, one ssh call). One line per book for the last session (plan decided, the set sent,
the verify booked with a P&L for every one of the book's slugs, the EOD row written), the next
session's plan, the arming of every send unit, the IBKR Gateway, and every job's last run. A job
systemd calls failed is ROUTINE only when a rule in `ops/health_board.py` explains it from the
records (the stale-NAV wait before 06:00, a collector's DATA INCOMPLETE while the book's EOD
step is not failing, the events backup slot refusing a second set after a SENT one); KNOWN is
a fault with a dated open item in its `KNOWN` list, printed and counted; anything else is FAIL.
It exits 0 on CLEAR, 1 on ATTENTION, 2 when the VM cannot be read. Read it before
`systemctl --failed`, whose list is mostly normal outcomes.

It also judges every timer: **MISSED** is a firing that was due and whose job has not run since;
FAIL a timer that is disabled, stopped or gone; UNMEASURED one nobody can judge, which after a
reboot is every job until its next firing. `TWIN ARMED BUT DRY`, at the top, means AUTO_ARMED is
there and the loaded send unit has DRY_RUN other than 0: no book's orders go, though verify passes.
A timer turned off with a book that is disarmed (halting step 4) is WATCH. A unit removed for good
goes in the board's `RETIRED` list, or it reads FAIL.

**The operator page:** `python3 -m ops.operator_page` (read-only, two ssh calls) writes one private
HTML page to `~/quantt_state_view/operator.html` and prints its path: today's sends per book,
judged from the last send slot (12:40 on a 13:00 close), open breaks, reconciliation, P&L, every
job's last and next run, releases and arming. It exits 0 only when the verdict is OK. It does not
refresh itself, so read its "Measured" time. It refuses to write inside a git worktree, under
`/srv`, or into a directory other users can open. Never copy it to the site.

**Tonight's plan:** `python3 -m ops.orient` PROD prints the VM's `newest plan`:
its date, status, order count, whether it was sent, and its evening pre-flight.
`PRE-FLIGHT WARNING` means a day as bad as the worst of the last year would get
tomorrow's send refused or scaled. The detail is in that day's `plan.json`
(`preflight`) and the session log (`docs/RUNNER.md` "As built (2026-10-09)"). The collector's INCOMPLETE (exit
5) also shows as failed, on purpose: one that never clears is worth seeing.

**The evidence log, each evening** (after verify's 17:30 ET line; `results/report/README.md`).
Every live day gets an entry in `results/report/EVIDENCE_LOG.md`, in the same commit as its data:

```bash
! sh vmpnl.sh        # the team lead's local, read-only wrapper; it copies the VM's P&L records to the scratchpad
python3 -m scripts.report.snapshot_live --src "$(sed -n 's/^OUT="\(.*\)"$/\1/p' vmpnl.sh)" --book cef
git add results/report/data results/report/EVIDENCE_LOG.md && git commit -m "Evidence pack: live day <date>"   # aggregates only; the cache is ignored
python3 -m scripts.report.build_pack && git add results/report && git commit -m "Evidence pack: rebuild for <date>"
```

`snapshot_live` sanitises (it refuses, naming the field, anything it cannot drop) and is
idempotent: a pull it has already ingested adds nothing. **Aggregates go to the repository,
rows to the gitignored `results/report/_cache_live/`** (team lead, 2026-11-03: "Aggregates in
repo, rows private"); it refuses to write a row file where git can see it. `vmpnl.sh` copies
`eod_equity.csv` (since 2026-11-03), so the official EOD line is built from the pull. The
cache's R2 backup is the team lead's step (`results/report/README.md`). **From the release of
2026-11-29 the verify logs are in `/var/log/quantt/<book>/`**, not `<state>/logs/` (8, the
units' logs are root's): `vmpnl.sh` must read them there, still writing them into the pull as
`logs/verify.{out,err}.log`, the names `snapshot_live` reads. Until it does, it copies the old
files, which stop at that release.

**Halting**, the VM equivalents of section 4, fastest first. None of them
cancels an order already at Alpaca.

1. **Halt file** in the prod clone, as `quantt`:
   ```bash
   sudo -u quantt env HOME=/home/quantt bash -c 'cd /home/quantt/prod/quantt-alpaca &&
     /home/quantt/venv/bin/python -c "from ops.halt import write_halt; write_halt(\"why\", source=\"runbook\", book=\"cef\")"'
   ```
   The file is written before any alert channel is tried, and the alert
   channels are wrapped, so a missing macOS banner or speech engine does not
   stop it. Halt files are gitignored, so a standing halt does not block the
   installer.
2. **Remove AUTO_ARMED and any unsent day's APPROVED.** A per-day approval
   (`<state>/<D>/APPROVED`, written by `quantt.session approve`) arms that day's
   send on its own, without AUTO_ARMED. That is how the cut-over day (8.5) sends,
   so removing AUTO_ARMED alone would not stop it (corrected 2026-10-08,
   release-check #8). Only the runner reads APPROVED, so removing it for a day
   that has not sent is safe:
   ```bash
   sudo bash -c 'rm -f /home/quantt/quantt_state/cef/AUTO_ARMED
     for d in /home/quantt/quantt_state/cef/20*/; do
       [ -e "$d/APPROVED" ] && [ ! -e "$d/STARTED" ] && rm -v "$d/APPROVED"; done; true'
   ```
   When in doubt, step 1 (the halt file) stops every send, however it is armed.
3. **DRY_RUN=1:** re-install without `--armed` (`qi ... --apply`). **Not inside
   15:30–16:00 or 12:30–13:00 ET on a weekday**: the installer refuses there,
   because its timer restart could replay a send slot (8.3). Inside those
   windows, halt with step 1 or 2. It takes
   effect at the installer's `daemon-reload`, and the installer then confirms
   from systemd that DRY_RUN=1 is what is loaded.
   - **This step is not fast.** The installer refuses while any job runs or is
     queued (an evening decide can take minutes), and it refuses any drop-in
     on disk, because a drop-in could keep DRY_RUN=0 in force. When the halt
     is needed **now**, use step 1 or 2 first.
   - It stops the running timers for the length of the run, so no firing can
     start the old, armed unit mid-disarm. At the end it starts every enabled
     timer and reads back that each is running. If it fails part-way, it reads
     them back and names any left stopped.
   - **If it refuses after the reload**, systemd is **now** running the
     configuration shown in the refusal. Halt at once with step 1 or 2
     (`ops/HALT.md`, or remove AUTO_ARMED and any unsent day's APPROVED), then
     find the cause.
4. **Nothing runs at all, verify included:**
   `sudo systemctl disable --now quantt-cef-session.timer quantt-cef-verify.timer quantt-cef-collect.timer`.

**Updating** to a new release. Never change code under a running job.

**Who runs these steps (team lead, 2026-11-23, `docs/SYSTEM.md` §5):** an agent in the team lead's session may run the merge, the tag and the install; arming a paper book needs `order-approver`'s recorded GO on the order list (team lead, 2026-12-24, `docs/SYSTEM.md` §5), and arming real money needs the team lead's go in the session, after the order list is shown. Where a step in this file asks for the team lead's go on a paper book, the approver's GO is that go. (Corrected 2026-11-23: this paragraph said "Since 2026-11-02 an agent may run every step below itself, arming included", under a standing authority withdrawn on 2026-11-09.) The agent does so only through the laptop's wrapper, and only when each gate passes: a release-check GO on the exact commit, CI passed on the PR's exact head (the merge then uses the team lead's `--admin` bypass, which main's ruleset requires for every merge, with `--match-head-commit`), a replay with no run refused now, outside the send windows, and the read-back. It stops at the first failure and records the outcome in `docs/JOURNAL.md` the same day.
**Start any `--apply` before 15:30 ET, or after 16:00.** The installer
refuses to start inside 15:30–16:00. It also refuses to restart the timers
from 15:52, which would leave them stopped, and the key fetch can take about 4
minutes. On an early close, the same applies before 12:30 or after 13:00.

1. **Stop the timers** at a quiet moment: not 15:30–16:00 ET, not 12:30–13:00 ET
   (an early close's send window), not 17:30. The installer refuses inside the
   two late windows anyway.
   The installer also stops them for its own run, but a manual `git checkout`
   (step 3) happens outside that run, so stop them here first:
   `sudo systemctl stop quantt-cef-session.timer quantt-cef-verify.timer quantt-cef-collect.timer`,
   then check that `systemctl list-jobs 'quantt-*'` lists no job and
   `systemctl show -p ActiveState quantt-cef-session.service
   quantt-cef-verify.service quantt-cef-collect.service` shows no `active` or
   `activating`. `is-active` alone misses a queued start [V, 2026-10-08]. The
   installer refuses while a job runs or is queued anyway, but a manual
   `git checkout` has no such guard.
2. **Dry run:** `qi --tag <new> --vault <vault-name>`.
   If the release changes `quantt/session/gate.py` or the send path
   (`quantt/session/run.py`), first replay the book's history through it. Copy
   the VM's day records to a scratch directory **outside the repo** (they hold
   the account's positions), then run, from the dev tree at the new tag:
   ```bash
   mkdir -p /tmp/qstate && ssh quantt-vm 'sudo tar czf - -C /home/quantt/quantt_state/cef \
       --exclude="*/data" $(sudo ls /home/quantt/quantt_state/cef | grep -E "^20")' | tar xzf - -C /tmp/qstate
   python3 -m ops.replay_exposure /tmp/qstate
   ```
   Every run the new code refuses ("now") must be one that should be refused.
   2026-10-09's refusal was this check's reason to exist.
3. **Only if** the old installer refuses because the release changed the units
   or the installer: with the timers still stopped, check out the tag as
   `quantt`:
   `sudo -u quantt git -C /home/quantt/prod/quantt-alpaca checkout --detach <new>`.
   If `requirements.txt` changed (the dry run refuses and says so), also run
   the following, which installs wheels only and records which file the venv
   was built from:
   ```bash
   sudo -u quantt env HOME=/home/quantt bash -c 'set -euo pipefail; cd /home/quantt
     /home/quantt/.uv/bin/uv pip install --no-build --python /home/quantt/venv/bin/python \
       -r /home/quantt/prod/quantt-alpaca/requirements.txt
     h=$(sha256sum /home/quantt/prod/quantt-alpaca/requirements.txt | cut -d" " -f1)
     [ -n "$h" ]
     printf "%s\n" "$h" > /home/quantt/venv/.quantt-requirements.sha256.tmp
     mv /home/quantt/venv/.quantt-requirements.sha256.tmp /home/quantt/venv/.quantt-requirements.sha256'
   ```
   It changes into `/home/quantt` first: uv reads `uv.toml` from the working
   directory, and from the admin's home it failed with "Permission denied"
   (measured on the VM, 2026-10-08). All of it runs as `quantt`. The admin user cannot read `/home/quantt`
   (mode 750). An earlier form here hashed the file as the admin user and
   piped it to `tee`, so a failed hash truncated the record (corrected
   2026-10-08). Now the record is written only after a successful hash. The
   installer prints this same command (`deps_command`) when it refuses. The
   installer does not install dependencies, and it refuses a venv whose record
   does not match the tag's `requirements.txt`.
4. **Apply and re-enable, only through the installer:**
   `qi --tag <new> --vault <vault-name> --apply --enable`, adding `--armed` if
   the VM is armed. **A re-install without `--armed` disarms.** The restart at
   the end replays any slot missed while the timers were stopped (8.3). That is
   harmless outside the late windows, and the installer refuses inside them.

**If you abandon an update after step 1**, the timers must run again, or
nothing trades and no verify line is written. **Prefer to re-run the
installer** at the current tag (`qi --tag <current> --vault <vault-name>
--apply`, with `--armed` if armed). It enforces the late-window guard and
reads back the result. If you start them by hand, check first which DRY_RUN
systemd has loaded (`systemctl show -p Environment
quantt-cef-session.service`; that is what will run). Then, **not on a weekday
inside 15:40–16:00 or 12:40–13:00 ET** (wait until after 16:00, or 13:00), run
`sudo systemctl start quantt-cef-session.timer quantt-cef-verify.timer quantt-cef-collect.timer`.
A start inside 15:52–15:58 replays the missed send slot: a late, possibly
partial send.

**Rolling back** is the same procedure with the previous tag. **Except the events book, once a session
has traded on a sleeve the previous tag does not list** (corrected 2026-12-24): its plan then refuses
(`quantt/sleeves/net.py`), so go back with a new release that swaps the `enabled` values instead. The
twin's own clone can go back to the previous tag in one step.

**The events book at a release** (`quantt/sleeves/deploy/README.md`). Its units are written by
its own installer, not by `qi`, so a release that changes them re-runs it after the core's
install has moved the clone, and after the shadow installer if that runs too (its `chmod 700`
masks the events ACL). The installer rewrites every events unit with `DRY_RUN=1`, which disarms
the send; the team lead re-arms on a go, after the order list is shown, with the `sed` it prints.
From the release after 2026-11-25 (the events P&L of record, docs/RUNNER.md "As built
(2026-11-25)") it needs `--eod-from`:

```bash
sudo sh /home/quantt/prod/quantt-alpaca/quantt/sleeves/deploy/install_events_vm.sh \
    --vault <vault-name> --eod-from 2026-11-20 --keep-state
```

`2026-11-20` is the team lead's (2026-11-25): the events account's first plan, on 2026-11-20,
read $100,000 (E-2026-11-20-10), and nothing traded before it. The first collect slot is 17:20
New York; `sudo systemctl start quantt-events-collect.service` reads it at once (GETs only),
then `python3 -m ops.orient` PNL shows the events record.

**Rolling back past that release** (release check of 573a1a4). A tag before it does not know
`quantt-events-collect.service` and `.timer`: `qi --book c4` and `qi --reports` at the old tag
refuse on them as units no book installs, and the old events installer neither stops nor removes
them. Before installing the old tag, stop and remove them by hand (they only read the account):

```bash
sudo systemctl disable --now quantt-events-collect.timer
sudo systemctl stop quantt-events-collect.service
sudo rm -f /etc/systemd/system/quantt-events-collect.service /etc/systemd/system/quantt-events-collect.timer
sudo systemctl daemon-reload
```

`<events state>/eod_equity.csv` stays where it is and stops advancing. The public site's
exporter, at whatever tag the site clone holds, still reads it as the Event Book's official
record, so the book stops at the file's last session and the site names the newer reading as
one that "does not follow its last official close" (`dashboard/build.py` `pending_reading`).
Move the file aside, as `quantt`, if the book should go back to its after-close readings.

**Re-running `bootstrap.sh` is not an update path.** It refuses while any quantt
timer runs or a quantt job runs or is queued, because it reinstalls packages
into the venv. It refuses while an install holds the lock, and on an existing
clone not already at the tag (8.2).

**Rotating the keys:** the TL adds a new version of both secrets in the portal,
and the latest version is what gets fetched. Then, **not inside 15:30–16:00 or
12:30–13:00 ET on a weekday** (the installer refuses there), re-run the installer
(`qi --tag <current> --vault <vault-name> --apply`, adding `--armed` if the
VM is armed). That is the safe way: it restarts `quantt-secret.service` while
the timers are stopped and no job is running, and confirms the key file. A bare
`sudo systemctl restart quantt-secret.service` also works, but only outside
every job window. Restarting removes and re-creates `/run/quantt`, so a job
starting at that instant would find no key file and fail loudly. Because the
job units use `Wants=` and not `Requires=`, a running job is never stopped by
the restart.

**Hazards of the same class, accepted (own review, 2026-10-08).** Each one
was weighed and left, with the reason:
- **Reboot mid-install.** Each unit file is written atomically, but a crash
  between two unit writes leaves a mix, and at boot systemd loads whatever is
  on disk. Enabled timers then start at boot. A missed slot is not replayed
  at boot (M2). **Until an install exits 0, assume the previous state,
  possibly armed.** If it must be halted now, use halting step 1 or 2. The
  lock is on tmpfs, so a reboot never leaves it stale.
- **Operator `systemctl` commands during an install.**
  - A drop-in written mid-run is caught by the last disk scan, or after the
    reload by `confirm_loaded` ("systemd is NOW running…").
  - A job started by hand is caught by the post-reload job check (exit 3).
  - A timer disabled mid-run (halting step 4) makes the install refuse rather
    than restart or re-enable it.
  - What is NOT caught: a job started by hand that has already finished by the
    post-reload check. The planning window rules out a send slot during an
    install, so such a job could only be a decide, an idle or a collect.
- **A halt file during an install.** The runner reads `ops/HALT.md` at run
  time, and the installer never touches it, so the halt holds.
- **Clock and DST.** The installer's windows use America/New_York via zoneinfo,
  so DST is handled. The system clock is chrony-synced. If it were wrong, the
  runner's own gates use Alpaca's clock as the second guard.
- **Holidays and early closes.** Both windows are guarded on every weekday. On
  a holiday the installer refuses for nothing, which is harmless. It needs no
  calendar to stay out of the way.
- **`--python` skips the venv check in effect.** The requirements record that
  is checked is always `/home/quantt/venv`'s, so a custom `--python` runs an
  interpreter whose packages are not checked. Use the default.

### 8.7 Cost, and the credit that keeps the book alive

Azure for Students gives $100 of credit and a limited quantity of free
services for 12 months. "Once your credit runs out, Azure disables your
services and subscription", and the same happens when the 12 months end.
**A disabled subscription stops the VM, and with it the book.** Reactivation
means upgrading to pay-as-you-go through Azure support [V: Microsoft Learn,
"Reactivate disabled Azure for Students subscription", fetched 2026-10-07].

Check the remaining credit and its expiry date at
`https://www.microsoftazuresponsorships.com/balance`. Sign in with the student
account. The expiry date is under the credit chart, and *Usage* shows the
spend per service. Measure it there; do not project from the prices below. If
the credit will not last to the end of the paper period, the TL decides
between pay-as-you-go and another host before it runs out.

Prices [V: Azure Retail Prices API, canadacentral, 2026-10-07]:

| item | price |
|---|---|
| Standard static public IPv4 | $0.005/hour |
| Standard SSD E4 (the 32 GB OS disk) | $2.64/month |
| Key Vault | $0.03 per 10,000 operations (one fetch per boot) |

The VM's compute price was not measured here, so this table is not a total.

### 8.8 Open items for the VM

- **Yahoo from an Azure address** is unmeasured [U]. See 8.4.
- **Dependencies are pinned only at the top level** (`requirements.txt`), so
  transitive versions on the VM can differ from the laptop's. A lockfile would
  fix that. It is a TL decision, not made here.
- **Burstable CPU:** B-series sizes are burstable [S]: they run below full
  speed once their burst credit is spent. Whether that slows the evening decide or a pytest run on
  the VM is unmeasured.
### 8.9 A second book on the VM: C4 (dark, 2026-10-29)

`install_vm --book c4` installs C4's own units beside the core's: seven
`quantt-c4-*` units, the core's jobs with `--book c4` at the same times. They
touch none of the core's units. The default book is still the core, whose
install is byte-identical to release-20261029-3's
(`quantt/deploy/tests/test_install_vm_books.py`).

| what | the core | C4 |
|---|---|---|
| state | `quantt_state/cef` | `quantt_state/c4` (the runner, verify and collector refuse any other) |
| keys | `/run/quantt/alpaca.env` from `alpaca-cef-*` | `/run/quantt-c4/alpaca.env` from `alpaca-c4-*`, through `quantt-c4-secret.service` |
| panels and lock | `data/cef/`, `.fetch.lock` there | `data/cef_c4/`, its own `.fetch.lock` |
| account start | in the collector | `--eod-from`, required with no default, rendered as `QUANTT_EOD_FROM` |
| seed | `--seed-from` the laptop's `data/cef` files | `--seed-from` a `data_books.py seed-c4` directory whose manifest names the tag's IGR ruling |

**One clone, one tag.**
- `--book c4` never checks the clone out. It refuses unless the clone is
  already at the tag, so install the core first.
- The core's install refuses to move the clone while a C4 timer is enabled or
  running, or a C4 job is busy. To release: disable C4's timers, install the
  core, then re-install C4 at the same tag.

Every guard in this section applies to C4 too. The team lead's steps, from the
vault secrets to the arming go, are in
`results/ops/C4_DRY_RUN_CHECKLIST_2026-10-29.md`.

### 8.10 The shadow-book runner on the VM (2026-11-09)

A second, separate thing on the VM: simulated books on live data, which send no order
(`results/mission/SHADOW_RUNNER_DESIGN_2026-11-09.md`; `docs/SYSTEM.md` §5, 2026-11-09). It
is **not prod and not a release**. It is a clone under its own unix user, `quantt-shadow` (not `shadow`: Ubuntu has a system group of that name, which guards the password file), that
follows the branch `shadow`, so a new book is a commit to that branch.

| what | prod | the shadow runner |
|---|---|---|
| user and home | `quantt`, `/home/quantt` | `quantt-shadow`, `/home/quantt-shadow` |
| code | a clone at a release tag | `/home/quantt-shadow/quantt-shadow`, following the branch `shadow` |
| state | `quantt_state/<book>` | `/home/quantt-shadow/shadow_state` |
| key file | `/run/quantt/alpaca.env` | `/run/quantt-shadow/alpaca.env`: a copy of the core account's key, for reading prices |
| units | `quantt-cef-*`, `quantt-c4-*` | `quantt-shadow-secret.service`, `quantt-shadow.service`, `quantt-shadow.timer` |
| schedule (New York) | section 8.3 | 18:50 and 20:50 Monday to Friday, 07:20 Monday to Saturday (Tuesday to Saturday until 2026-11-25; the Monday run reads a plan C4 decides at 06:00, section 8.15) |

**Install (the team lead, once; it needs sudo).** Outside prod's windows (not 15:45–16:00,
17:25–17:40 or 22:00–01:00, and not at :10 or :40 past an hour); the script refuses while a
prod job runs. The branch `shadow` must exist on GitHub first.

```bash
curl -fsSLo install_shadow_vm.sh \
  https://raw.githubusercontent.com/quanttqueensu/CreditTrading/shadow/shadow/deploy/install_shadow_vm.sh
less install_shadow_vm.sh            # read it before running it as root
sudo bash install_shadow_vm.sh --vault <vault-name> --enable
```

**Check it once by hand:**

```bash
sudo systemctl start quantt-shadow-secret.service && sudo systemctl start quantt-shadow.service
sudo tail -n 20 /var/log/quantt-shadow/nightly.out.log /var/log/quantt-shadow/nightly.err.log
systemctl list-timers 'quantt-shadow*'
```

With no book file on the branch the run prints "no enabled book" and exits 0. The page for
every book is `/home/quantt-shadow/shadow_state/SCOREBOARD_ALL.md`. `SCOREBOARD.md` beside it,
which the public site copies (8.13), leaves out every book whose file says `"public": false`
(team lead, 2026-11-25: "Keep them off the site"); `ops/daily_page.py` reads
`SCOREBOARD_ALL.md` when it exists.

**The timer changed on 2026-11-25** (Monday added to the 07:20 run). Re-running this installer
from the branch rewrites it. Re-running it also resets the events runner's ACL mask on the
shadow state (`quantt/sleeves/deploy/install_events_vm.sh`, ONE TRAP), so re-run that installer
straight after.

**Stop it:** `sudo systemctl disable --now quantt-shadow.timer`. Nothing else depends on it.

**Beside a C4 or `--reports` install.** Those installs refuse any `quantt-` unit file that no
book installs. On 2026-11-18 (release-20261116-1) they refused on the shadow runner's three,
with C4's timers already disabled, and the files had to be moved out of
`/etc/systemd/system` and back by hand. From the release after that one the installer knows
the three names (`install_vm.SHADOW_UNIT_FILES`, pinned to the shell installer by a test).
**On release-20261116-1 or older, park them first:** stop `quantt-shadow.timer`, move the
three files to a directory outside systemd's search path, run the install, move them back,
`sudo systemctl daemon-reload`, `sudo systemctl enable --now quantt-shadow.timer`. A new
installer that writes `quantt-` units must add its names to the scan in the same PR.

**What the separate user does not protect against.** The vault is read through the VM's own
identity, which every local user can reach. File permissions keep shadow code out of prod's
state and key file, and they cover accidents; they do not stop code on the `shadow` branch
from asking the vault for a secret. Control who can push to that branch.

**Installed 2026-11-10, 11:12 New York**, by an agent at the team lead's request ("can u run
it"), in the gap between prod's jobs; it took 22 seconds [V: the run's own output]. The first
attempt, at 10:12, stopped at its first step and created nothing, because the user was then
named `shadow`. **Still not measured:** the job's memory peak (systemd reported none for the
first run), so the unit's `MemoryMax` remains a guess to read against later runs. **If `requirements.txt` changes on the branch, the nightly run refuses** until
this script is re-run.

### 8.11 The nightly report-only checks (data QA and risk)

Team lead, 2026-11-08: the nightly check is owned by a VM timer, and pushes a
notification only when a stop fires. Everything else stays in the journal
(`results/ops/AGENT_DESK_DESIGN_2026-11-03.md`, PR #46; the scripts'
docstrings give the reasons).

| job | unit | when (Mon-Fri, local) | writes |
|---|---|---|---|
| data QA per book | `quantt-{cef,c4}-dataqa` | 21:45 cef, 21:50 c4 (after the :40 collect, before the 22:00 decide) | `<state>/reports/data_qa/<date>.{md,json}` |
| risk per account | `quantt-{cef,c4}-risk` | **05:45 cef, 05:50 c4, Tue-Sat, for the session before** (after the pnl job, before the 06:00 session slot; until release-20261116-1: 22:15 and 22:20 the same evening) | `<state>/reports/risk/<date>.{md,json}` |

These times are clear of every runner slot (session :00/:30, collect :10/:40,
send, verify 17:30), and the units cannot overrun into the next one:
`TimeoutStartSec=480`. The units carry no broker key file, no DRY_RUN and no
lock: they read the panels and the runner's files, and `ReadOnlyPaths=` the
clone. `MemoryMax=450M` (peak measured 2026-11-08 on the laptop's panels,
data_qa 220 MB for C4, risk 102 MB; read the real figure with `systemctl show
quantt-c4-dataqa -p MemoryPeak` after a first run). A failed report job is its own failed
unit: a session never depends on one.

**Install** (after the core at the tag; it never moves the clone):

```bash
qi --tag <tag> --vault <vault-name> --reports                     # dry run: every check, every unit
qi --tag <tag> --vault <vault-name> --reports --apply --enable    # writes the units, starts the timers
```

It touches no session, verify, collect or key unit. A book install's existing checks
refuse only at planning while a report job is running; it never re-asks that after it
has stopped the timers, and it never stops or starts a report timer.

**Reading.** `sudo tail -n 60 /var/log/quantt/cef/{dataqa,risk}.out.log`
and the dated reports under `<state>/reports/`. A report that cannot measure a block
says UNMEASURED and names what is missing (on the VM today: `stops.py`'s fit series;
the attribution and factor blocks read the daily P&L job's report (8.12) and are
UNMEASURED until it has run; the drawdown reader's freshest-row rule waits on PR #55).

**Severity.** INFO stays in the file; WATCH is a line near a limit or a data-QA flag on a held name; ACT is a
pre-registered stop that has fired. Only ACT pushes (risk jobs only). **The team lead's steps
for the push to work:**

1. Create a Gmail App Password (16 characters; 2-step verification on) for the sending account.
2. In the vault the units already use, create two secrets, single-line values:
   `alert-smtp-user` (the sending address) and `alert-smtp-pass` (the app password).
3. After a release with this section's code is installed with `--reports`:
   `sudo systemctl restart quantt-reports-secret.service`, then send a test through the channel:

   ```bash
   sudo systemd-run --wait --pipe --uid=quantt --gid=quantt \
     -p EnvironmentFile=/run/quantt-reports/alert.env \
     --working-directory=/home/quantt/prod/quantt-alpaca \
     /home/quantt/venv/bin/python -B -m scripts.ops.risk_daily --book cef \
     --state-dir /home/quantt/quantt_state/cef --notify-test
   ```

Until that is done, a fired stop records `ACT: notification NOT delivered: <reason>` in
the report and the service exits 3, failed: it is never silent. Authenticated SMTP on
port 587 is allowed from Azure VMs regardless of subscription (docs/REFERENCES.md);
this code has never sent from the VM, so the test above is the first proof.

**Rollback.** On a rollback to a tag older than this section, first
`sudo systemctl disable --now quantt-{cef,c4}-{dataqa,risk}.timer` and delete the
report unit files: an older installer's C4 scan names any other `quantt-` unit file as
"no unit any book installs" and refuses.

### 8.12 The daily P&L attribution and factor readout (report only)

Team lead, 2026-11-09: a daily VM report for BOTH paper books, the P&L attribution and
the exposure readout. It is a third report kind under `--reports` (beside dataqa and
risk), one job per book:

| job | unit | when (Mon-Fri, local) | writes |
|---|---|---|---|
| P&L attribution and factor readout | `quantt-{cef,c4}-pnl` | **05:15 cef, 05:20 c4, Tue-Sat, for the session before** (team lead, 2026-11-19: Alpaca published the EOD point between 03:10 and 03:40 ET on each night measured, so the 20:30/20:35 runs of release-20261116-1 reported the day before) | `<state>/reports/pnl/<date>.{md,json}` (and its fetch cache `<state>/reports/pnl/_cache/`, the account's fills and equity, and yfinance's own SQLite caches `<state>/reports/pnl/_yf_cache/`; all outside git) |

What it reports, per book, for the session just closed and cumulative from the book's
first trade (read from the account's own fills, never written anywhere): official P&L
(Alpaca EOD history), hold split into NAV part and discount part, fill cost, fees,
distributions, then factor exposure at the last close against the review line
(REVIEW_FRACTION x vol_target_annual x sizing_multiplier, each read from the book's own
spec, the multiplier since the team lead's ruling of 2026-11-10 because the account holds m
x the unit book; the report prints the three inputs beside the line), headline first, by
muni/taxable (core) or by family (C4), with the cumulative factor P&L, E(t-1) x f(t) summed
per factor over every session from the first trade to the as-of close whose previous close
held a position, labelled with its count, first and last session. The session on which the
book closes flat is in it (team lead, 2026-11-11/12, on the second review of PR #82: until
this follow-up it was left out); a flat book whose
as-of term lacks a factor ETF's return at the as-of names that term UNMEASURED and sums the
sessions before it. The rebuild must reconcile to official to the
cent, or the report says so at its top (overall status UNRECONCILED, not OK). **A breach of a review line is report-only: it
appears in the report and sends NOTHING** (no push, no ACT, no halt, no trade; team lead,
2026-11-09). `risk_daily`'s attribution and factor blocks read this job's JSON and stay
UNMEASURED, named, when the job has not run.

**Exit codes** (team lead, 2026-11-10; `scripts/ops/pnl_report.py`, EXIT CODES). The report
files are written before the job exits, whatever the code, and `risk_daily` reads them the
same way after any code (its own timer; nothing ties it to this unit's result: an
unreconciled report is its WATCH).

| code | meaning | the report says |
|---|---|---|
| 0 | the attribution ran and reconciled to the cent on every session (the factor block may still be PARTIAL or UNMEASURED) | OK or PARTIAL |
| 2 | refused before reading or writing anything: no state directory, or one under data/ or visible to git | (no report) |
| 4 | incomplete: no broker read (no key, a failed read) or the attribution refused | UNMEASURED, naming why |
| 5 | unreconciled: on some session the rebuild does not equal Alpaca's official EOD change to the cent | UNRECONCILED, naming the session and the residual |
| 1 | an uncaught exception (a bug); the report may not have been written | - |

A run that is both incomplete and unreconciled exits 4: nothing could be reconciled. The
pnl unit carries no `SuccessExitStatus` (the installer refuses a rendered unit that has
one), so 4 and 5 both show as a failed `quantt-<book>-pnl.service`; read the report before
the unit's log.

**Keys (the only secrets these units touch).** The pnl jobs read the account, so they
need the account's Alpaca key, and read it from the vault at run time, never from a file
in the repo or on disk: each book has its own secret service
(`quantt-reports-{cef,c4}-pnl-keys.service`), writing that book's key to a tmpfs env file
of its own, `/run/quantt-reports-{cef,c4}-pnl/broker.env`, mode 0600, loaded only by that
book's `quantt-<book>-pnl.service` through `EnvironmentFile=`. **No new vault secret is
needed**: they use the same secrets the books' own key services already use (`alpaca-cef-key-id`,
`alpaca-cef-secret-key`, `alpaca-c4-key-id`, `alpaca-c4-secret-key`). The dataqa and
risk units stay key-free and the SMTP `alert.env` stays separate (both tested). The job's
reader is `scripts/ops/alpaca_read.py`: HTTP GET only, the paper and data hosts only, no
order code; a closure test (`scripts/ops/tests/test_report_no_order_path.py`) pins that
no import path from the job reaches order-sending code. The job takes no lock, and
`ReadOnlyPaths=` the clone. A failed key fetch or broker read marks its own unit failed and
touches nothing else.

**Install** (the team lead's step, after the release is installed; the same command as
8.11, which also installs and updates the dataqa and risk units):

```bash
qi --tag <tag> --vault <vault-name> --reports                     # dry run: every check, every unit
qi --tag <tag> --vault <vault-name> --reports --apply --enable    # writes the units, starts the timers
```

Its output names the two key services and the two env files. Then start one by hand once
the day's EOD point exists (after 20:00 ET on a trading day), and read what it wrote:

```bash
sudo systemctl start quantt-reports-cef-pnl-keys.service
sudo systemctl start quantt-cef-pnl.service
sudo tail -n 60 /var/log/quantt/cef/pnl.out.log /var/log/quantt/cef/pnl.err.log
sudo sed -n 1,40p /home/quantt/quantt_state/cef/reports/pnl/<date>.md
systemctl show quantt-cef-pnl -p MemoryPeak    # MemoryMax=900M is a guess, not a measurement
```

`MemoryMax=900M` (a generous first setting: the job has not been measured on the VM; the
report units' measured peaks are in 8.11) should be cut to the measured peak with margin
after the first week. The job calls yfinance for NAVs, dividends and prices (keyless); the
VM must be able to reach Yahoo. A missing NAV (a fund not published by 20:30) makes the NAV
and discount parts UNMEASURED for that name-day, named, and leaves hold, fill, fees and
the reconciliation complete. A held name yfinance has not served by the job's run (a late
same-day close; HYT lags, CLAUDE.md landmine 6), or cannot serve at all, makes the factor
block PARTIAL, not UNMEASURED (team lead, 2026-11-10): the other held names are read, the
names left out are listed with the reason and their share of the book's gross, and every
reading and REVIEW flag on the partial book says PARTIAL; `risk_daily` shows that block as a
WATCH naming the share. PARTIAL is about the as-of close only (independent review of PR #82,
2026-11-11): a name left out only on an earlier date (a fund once held that yfinance no
longer serves) is a named history note in an OK block, and `risk_daily` shows it as INFO. A
split record in a fund the book has held leaves that fund out, named with its ex-date and
yfinance's ratio, only on the dates the split can touch (team lead, 2026-11-14, option A of the
third review of PR #82): the dates it was held before the ex-date (its close may be on the
post-split basis) and, for the core, the dates whose beta window (the spec's z_window sessions)
holds the ex-date; at the as-of close that is PARTIAL, only earlier a history note, and every
other reading is unchanged. Before that ruling one split made the block UNMEASURED every night
after. A corporate action no longer stops the attribution by being in the window (team lead,
2026-11-14: "narrow and handle it"; `scripts/cef/live_attribution.py`, CORPORATE ACTIONS). Only
a fund held into the event's session, in a role whose count or symbol the event changes, is
touched: an acquirer's merger (the core's MHD and MQY, 2026-02) and a flat name are not.
Positions come from FILLs alone, never from the market feed and never from the account's own
corporate-action activity rows (team lead, 2026-11-15: "simplify"). Paper has never written such
a row and its REST format is undocumented, so the job still reads them strictly, and any row on
or before the job's as-of (also on a night whose EOD point is not out yet), for any symbol, stops
the attribution, naming every row's symbol, type, date and share count (exit 4): "the report
stops until one has been seen and the handling is built
against it". A row the parser cannot read stops it too. One split listed under two ids by the
feed is one event; two records that disagree on its rates refuse, named, and a second record of
a split already handled, within `live_attribution.CA_MATCH_SESSIONS` sessions with the same
rates, refuses naming both ids. A forward or reverse split paper did not process reconciles as
the account shows it; the report prints a labelled phantom line per event, (q_prev - q_prev x k)
x close, then the phantom's accrual while it stays open (paper's extra shares move with the
price) until the account first trades the name, its crystallisation at that trade (the extra
shares at the fill price, plus the session's fee term), and the cumulative phantom line beside
the official P&L, which stays the P&L of record: an estimate of what paper's missing split put
into it. Every crystallised phantom is labelled "approximate: <reason>" (team lead, 2026-11-15):
the live sleeve trades a name only outside its no-trade band, to the band's edge, so an account
that had processed the split need not have traded to the same position (src/deploy/sleeves/
cef_discount.py, NO-TRADE BAND; it sizes on equity that carries the phantom, section 6.1 step 5).
The label also names fills on both sides of the name on the crystallising session, a q_prev x k
that is not a whole number, and a fee term shared with such a session, where they apply; an
open phantom (no trade in the name yet) is labelled only for a fractional q_prev x k. The label
is in the report, its JSON (`approximate` on the event, `phantom_approximate`) and the
attribution's gaps. That name-day's
NAV/discount split is UNMEASURED, named. A session that does not reconcile (paper froze the
position, or support pushed the split with no account row) is UNRECONCILED, exit 5, naming the
session and the event (independent review of the follow-up, 2026-11-14). Any other
count-changing type held into its date stops the attribution, named (exit 4). A
book that holds nothing at the as-of close has a FLAT factor block (the same review): it
says the book is flat and reads no exposure, flag or PARTIAL for that close, never the
previous close's reading; its history since the first trade is labelled with its dates;
the report's overall status is OK. A bug, the
no-lookahead assertion or a failed price fetch (yfinance down) while reading that history
makes the block UNMEASURED, as on a held night (second review of PR #82, 2026-11-11). Every
factor block, FLAT or held, is read from the fill rebuild's positions, never the account's, so
checks guard it (team lead, 2026-11-11 for FLAT, 2026-11-11/12 for every status after the
third review of PR #82, whose phantom sale of 2,000 AAA at the close left a held block OK at
half the true MUNI exposure). The job never says FLAT when the rebuild does not reconcile (the
block is UNMEASURED, saying whether the book is flat cannot be read from it), and never OK on a
held night whose rebuild does not reconcile (the block is read for diagnosis under status
UNRECONCILED, every flag labelled; `risk_daily` shows it as at least a WATCH). The JSON carries
the rebuild's signed shares per name at the block's close (`factor.rebuild_positions`), and
`risk_daily` compares them, share for share, with the collector's account record for that
same close, `<state>/data/<D>/account.json` (written by the collector's `account_snapshot`
step after D's close and before the next open), for every factor status. The cross-check is
INFO when the record holds the same positions, a WATCH naming the counts and the symbols that
differ when it holds others, and UNMEASURED when the record is missing, unreadable, for another
session or not whole shares, so a reading the account record cannot confirm is never INFO.
When Alpaca's EOD history has no point for the as-of D when the job runs, it reads the latest
session it has, D-1, and writes it under D's name. Its markdown then says so in its title and
under its status ("READ AT THE CLOSE OF D-1, NOT D"), its JSON names the session read
(`session_read`), and `risk_daily`'s D report shows the attribution and factor blocks as
UNMEASURED for D, never INFO, each first line saying the reading is D-1's and D-1's lines below
it as history; a WATCH in D-1's reading stays a WATCH (team lead, 2026-11-11/12, on the third
review of PR #82; UNMEASURED because a block that cannot measure D says so, 8.11).
A factor ETF
without its price, or no held name with its inputs, makes the block UNMEASURED, naming it;
the attribution above it stays either way. A book whose lag rule has produced no Dimson lag
has a factor block UNMEASURED, naming the rule. Neither does today: the core's rule gives
L = 0, and C4's gave L = 2 on 2026-11-09 (`scripts/cef/exposure_readout.py`, THE C4 RULE'S
RESULT).

**Rollback.** As 8.11: on a rollback to a tag older than this section, first
`sudo systemctl disable --now quantt-{cef,c4}-pnl.timer`, then
`sudo systemctl stop quantt-reports-{cef,c4}-pnl-keys.service` (its key material goes
with its runtime directory), and delete the two pnl service files, the two pnl timer files
and the two key-service unit files.

### 8.13 The public site (event-driven.quantt.ca)

Team lead, 2026-11-23 (`docs/SYSTEM.md` §5, "the public site"): a public website served from
the VM, with the live paper results of every book. What it reads and why it cannot touch a
book: `dashboard/README.md`. It runs beside the books and is installed on its own:

```bash
# on the VM. The site runs from its OWN clone, so releasing it never moves the trading clone.
# First time only (a local clone of the prod clone, then GitHub as its origin):
sudo -u quantt git clone -q /home/quantt/prod/quantt-alpaca /home/quantt/site/quantt-alpaca
sudo -u quantt git -C /home/quantt/site/quantt-alpaca remote set-url origin https://github.com/quanttqueensu/CreditTrading.git
# Each site release (T = a release tag that carries dashboard/):
sudo -u quantt git -C /home/quantt/site/quantt-alpaca fetch -q --tags origin
sudo -u quantt git -C /home/quantt/site/quantt-alpaca checkout -q --detach T
sudo sh /home/quantt/site/quantt-alpaca/dashboard/deploy/install_site_vm.sh --hosts "<names>"
# Remove:
sudo sh /home/quantt/site/quantt-alpaca/dashboard/deploy/install_site_vm.sh uninstall
```

`<names>`: the VM's own DNS name (its Azure DNS label), never written in a tracked file.
Before the first install, from the laptop: the network security group allows TCP 80 and 443
from the internet (rule `site-http-https`). Caddy fetches the certificate itself.

**The public address, `event-driven.quantt.ca`, is Cloudflare's**, not the VM's: the Worker
`quantt-event-driven` (`dashboard/worker/index.js`, `dashboard/wrangler.jsonc`; the build's Root directory is `dashboard`, because at the repository root the build image pip-installs `requirements.txt` and fails) is deployed by Cloudflare
Workers Builds from `main`. It is a read-only caching proxy: every path, pages and `/static/*`
alike, is fetched from the VM, pages cached at the edge for 60 seconds and static files for an
hour, so a page and its styles always come from the same site release. Its variable `ORIGIN`
(`https://` + the VM's DNS name) is set once in the Cloudflare dashboard (Worker, Settings,
Variables and Secrets) and kept across deploys (`keep_vars`). If the VM cannot be reached,
the Worker answers 503 with a page saying so.

What it installs: Caddy (Ubuntu's package, user `caddy`, static files only),
`/srv/quantt-site` (builds and the `current` link, owned by quantt), and
`quantt-site.service` + `quantt-site.timer` (every 30 minutes at :20 and :50; no network,
state read-only). The unit names are registered in `quantt/deploy/install_vm.py`
`SITE_UNIT_FILES`, so a C4 or `--reports` install does not refuse beside them.

Checks:

```bash
systemctl status quantt-site.timer caddy --no-pager
journalctl -u quantt-site.service -n 20 --no-pager      # "published .../builds/<stamp>"
readlink /srv/quantt-site/current
```

**The status page, `/status/` (team lead, 2026-12-24, "Yes, build the page").** The same unit first runs
`python3 -m ops.public_status write`, which runs the morning health board on the VM itself and
publishes its verdicts as a page and as `/status/status.json`. It is public, so it holds only a
closed list of words, dates and release tags: never a position, an order count, an amount, an account
or an error text (`ops/public_status.py`; a record with anything else is refused). It is the way to
read the machine without the laptop, from anywhere:

```bash
python3 -m ops.public_status check --url https://event-driven.quantt.ca/status/status.json
# exit 0 well; 1 needs attention, naming what; 2 older than 45 minutes, unreachable or not in the agreed form
```

An old page means the machine, the unit or this step stopped: `journalctl -u quantt-site.service`
names which. The page needs the Caddyfile this installer renders, so re-run the installer (above) on
the release that carries it; moving the clone alone is not enough.

A failed build leaves the last good site in place and marks only `quantt-site.service`
failed. The usual causes are a record format change in a runner (the exporter names the file
and field as UNMEASURED, which still builds) or a privacy refusal (`snapshot refused`: a
record carried something §2 of `dashboard/README.md` forbids; read it before anything else).

### 8.14 A private repository: the VM reads it with deploy keys (2026-11-24)

**Prepared, not in use.** The team lead kept the repository public later the same day
("we are gonna keep it public for now"; `docs/SYSTEM.md` §5). Every VM clone stays on
anonymous https, and `bootstrap.sh` clones over https again. What remains from the
preparation: the installer accepts both spellings (`release-20261124-17`), and each VM user
has a key at `~/.ssh/github_deploy` that is not registered on GitHub, so it can read nothing.
The organisation also has deploy keys disabled, so an owner must allow them before step 3.
The steps below are the route if the repository goes private.

**Why.** The team lead decided on 2026-11-24 to make `quanttqueensu/CreditTrading` private:
"make github private for everyone except ethan solnik, me and my team ... i just dont want
people copying our stratgey". An anonymous https fetch of a private repository fails. Three
clones on the VM fetch from GitHub:

| clone | user | fetches when | if the fetch fails |
|---|---|---|---|
| `/home/quantt/prod/quantt-alpaca` | `quantt` | each install (`install_vm` ls-remote, then fetch of tags) | the install refuses; trading stays on the installed tag |
| `/home/quantt/site/quantt-alpaca` | `quantt` | each site release (8.13) | no site release; the 30-minute rebuild does not fetch and keeps going |
| `/home/quantt-shadow/quantt-shadow` | `quantt-shadow` | every night (`shadow/deploy/nightly.sh`) | the books run on the code already there, with a WARNING; new `shadow` commits stop arriving |

Core, C4 and the events book never fetch at run time (measured by the trading-ops session,
2026-11-24). Cloudflare Workers Builds reads `main` through Cloudflare's GitHub app. An app
installed on the organisation keeps its access to a repository that goes private. Only an
org owner can see the app's repository list (org Settings, GitHub Apps).

**How.** Each user gets its own read-only deploy key: one for `quantt`, used by the prod and
site clones, and one for `quantt-shadow`. Each key is created on the VM, and its private half
never leaves the VM and is never printed. The installer accepts the https spelling and the
ssh one (`install_vm.ORIGIN_URLS`), and reads the tag from whichever spelling the clone uses.
So the change ships in a release installed while the repository is still public. The order
matters, and each step is checked before the next:

1. Install a release that carries `install_vm.ORIGIN_URLS`. It runs over https: the old
   installer fetches the tag, and 8.6's checkout step moves to the new installer.
2. For each of `quantt` and `quantt-shadow`, on the VM: create `~/.ssh/github_deploy`
   (ed25519, no passphrase, mode 600). Point `~/.ssh/config` at it for `Host github.com`
   with `IdentitiesOnly yes`. Write GitHub's host keys into `~/.ssh/known_hosts` from
   `gh api meta --jq '.ssh_keys[]'`, read on a trusted machine, never from a first
   connection.
3. Add each public half to the repository as a deploy key with write access OFF
   (`gh api repos/quanttqueensu/CreditTrading/keys -f title=... -f key=... -F read_only=true`).
4. As each user: `git ls-remote git@github.com:quanttqueensu/CreditTrading.git HEAD` must
   print a commit. Then `git remote set-url origin git@github.com:quanttqueensu/CreditTrading.git`
   in each of the three clones, and `git fetch --dry-run origin` in each must succeed.
5. Only then make the repository private. Re-run step 4's ls-remote as each user, and an
   install dry run (`install_vm --tag <installed tag>` without `--apply`), which must not
   refuse on the origin.

**A fresh VM, if the repository goes private** (corrected the same day, from the release check
of `428d588`: the first version said to make the `quantt` key before bootstrap, but bootstrap
creates the `quantt` user). The raw.githubusercontent.com downloads in 8.2 and 8.10 need a login
once the repository is private, so copy each script over `scp` from a clone at the tag
instead. Move bootstrap's `ORIGIN` to the ssh spelling (`install_vm.ORIGIN_URL_SSH`) and run it
once: it stops at the clone with "Permission denied (publickey)". Then do step 2 and step 3 for `quantt`, and run it again (re-running is
safe; every step checks before it acts). `shadow/deploy/install_shadow_vm.sh`, on `main` and on
`shadow`, clones over https (`ORIGIN`, line 42). A fresh shadow install needs the
`quantt-shadow` key and that line moved to the ssh URL first (`docs/ROADMAP.md` 7.41).

**Undo.** A deploy key is removed in the repository's Settings, Deploy keys, or with
`gh api -X DELETE repos/quanttqueensu/CreditTrading/keys/<id>`. While the repository is
public, `git remote set-url origin https://github.com/quanttqueensu/CreditTrading.git` in
each clone restores the old path.

### 8.15 The C4 plan feed for the C4 shadow books (2026-11-24)

Team lead, 2026-11-24: shadow C4 with a SPY hedge, in the shadow runner. The books
`c4_mirror` and `c4_spy_hedge` (8.10) need C4's decided plan, which sits in C4's state
(0700, `quantt`). `scripts/ops/c4_shadow_feed.py`, run as `quantt` by
`quantt-c4-shadow-feed.timer`, copies only the session date, as-of, `plan_sha`, equity and
each symbol's target shares and close of every decided plan into
`/srv/quantt-shadow-feed/c4/<session>.json` (`quantt:quantt-shadow`, 2750; files 0640). The
unit has no network, sees only C4's state and the script under `/home`, both read-only, and no
book's key directory; the script refuses to run outside that sandbox. Times: 22:15 to 01:15
every 30 minutes, then 06:15, 06:45 and 07:15; the shadow runner reads the feed at 07:20.

**Install, and again at every release**, after the core's install has moved the prod clone to
the tag (the script refuses a clone that is not at a release tag holding it):

```bash
sudo sh /home/quantt/prod/quantt-alpaca/scripts/ops/deploy/install_c4_shadow_feed_vm.sh --dry-run
sudo sh /home/quantt/prod/quantt-alpaca/scripts/ops/deploy/install_c4_shadow_feed_vm.sh
sudo ls -l /srv/quantt-shadow-feed/c4
journalctl -u quantt-c4-shadow-feed.service -n 20 --no-pager
```

It refuses in the weekday send windows, while a `quantt-` job runs, and with a drop-in or a
changed unit file on disk; it runs the export once and checks the access both ways before it
enables the timer. The unit names are registered in `quantt/deploy/install_vm.py`
`C4_FEED_UNIT_FILES`.

**Rollback below this release: uninstall the feed first.** An older `install_vm.py` does not
know the feed's two units and refuses a C4 install beside them (8.10, "Beside a C4 or
`--reports` install"). `sudo sh .../install_c4_shadow_feed_vm.sh uninstall` removes the units
and leaves `/srv/quantt-shadow-feed/c4`.

### 8.16 Switching a book to IBKR, and switching it back (contract B9; IN FORCE for every book from 2026-12-02)

The runner side of the cut-over (results/ops/IBKR_PAPER_MOVE_2026-11-25.md §7 step 11, on branch
`ibkr-paper-plan-20261125`; docs/RUNNER.md "The switch to IBKR"). It shipped with no book switched; the
team lead switched all three (the core, C4, events) from the session of 2026-12-02, the events book at
170,500 USD (docs/SYSTEM.md §5; E-2026-12-01-60), installed armed ("Yes, keep all armed").
**Each switch, and each revert, is the team lead's ruling**, lands as a release (the settings
files are tracked and prod runs at a tag), and every order it implies at Alpaca goes only on the
team lead's go after the order list is shown (CLAUDE.md order-path rule 1).

**Before any switch** (each is a stop, not a warning):

1. The twin build is released and armed, and the book has had at least one clean side-by-side
   session on which the team lead has ruled (§2 of that note).
2. The twin's state directory exists: `/home/quantt/quantt_state/twin`, made by the twin's own
   installer. The book's installer refuses a switched book without it (step 3 below).
3. The twin's verify writes `slug_pnl` on every session, traded or not (docs/RUNNER.md, "Required
   of the twin build"); otherwise a session the twin did not trade is a gap in the P&L of record.

**Switch a book:**

1. Choose `from`, the first session at IBKR: a session after the newest row in the book's
   `eod_equity.csv` (the collector refuses a `from` on or before a row Alpaca has already
   written). A Monday, with the release at the weekend, keeps every decide, send and EOD row of
   one session on one broker.
2. Commit the key in the book's settings file, through `/spec-change` (a new key; its absence is
   proved a no-op by `quantt/session/tests/test_broker_switch_noop.py`), with its evidence entry:
   ```json
   "broker": {"name": "ibkr", "from": "YYYY-MM-DD",
              "_note": "Team lead YYYY-MM-DD: ... REVERT: delete this key (RUNBOOK 8.16)."}
   ```
   `from` must be an NYSE trading session (`ops/schedule/nyse_calendar.py`); the runner and both
   installers refuse any other date. For `ops/sleeves/events_sleeves.json` add `"capital_usd"`, the
   figure the team lead states (no default; the core's and C4's come from their frozen spec, and
   the key refuses one there).
3. Release check, then the release (merge, tag) and the install from that tag, on the team lead's
   go (CLAUDE.md order-path rule 1). The core and C4: `quantt/deploy/install_vm.py` as §8.3 and
   §8.9 (the core first, then `--book c4` at the same tag). The events book:
   `quantt/sleeves/deploy/install_events_vm.sh`. Each installer reads the book's settings file AT
   THE TAG and, only for a book that sets `broker`, writes
   `Environment=QUANTT_TWIN_STATE_DIR=/home/quantt/quantt_state/twin` into that book's decide
   (core and C4 `session`; events `plan`), `verify` and `collect` units, after their last
   Environment= line; the events send, the timers and the key services never get it, and every
   other book's units stay byte for byte as they were. The send unit (core and C4 `session`,
   events `send`) also lists exit 7, `AT_IBKR`, in its `SuccessExitStatus`: its Alpaca send stands
   down every session. The dry run's notes say so ("<book> trades at IBKR from <from>"); check
   them before `--apply`. Drop-ins stay refused. Units are installed `DRY_RUN=1`; arming is a
   separate go, and it is the same as before: the twin sends the book's set only while the book's
   own send unit has `DRY_RUN=0` and its state directory holds `AUTO_ARMED` (or the day's
   `APPROVED`), and no halt names it. Read back
   `systemctl show -p Environment quantt-<book>-session.service` (events: `-plan`).
4. After the first switched decide, read `<state>/<from>/plan.json`: `broker` names the book's
   slug(s), the capital, the ledger P&L, and `ledger_booked_through` the twin's record for the
   as-of; `targets[*].current` are the ledger's shares. The twin then sends the book's targets.
5. At the Alpaca send window, `<state>/<from>/send.json` reads `REFUSED` with gate `broker` and no
   STARTED exists; at 17:30 (core, C4) or 17:35 (events) verify's line reads
   `<from> PASS <book> AT IBKR: ...` with the twin's record's path.
6. After the twin's 17:45 verify, the collector's next slot writes the `<from>` row of
   `eod_equity.csv` (capital plus ledger P&L at the official close), writes
   `eod_equity_sources.json` and logs `DATA SOURCE_CHANGE` in data.log. orient names `<from>` as a
   change_usd/equity disagreement: the equity level changes there, the daily P&L does not.
7. Do NOT disarm the book's send unit to stop the Alpaca send: it stands down by itself, and its
   `DRY_RUN` and `AUTO_ARMED` are what arm the book at IBKR (the twin reads them). Disarming or
   halting the book is done exactly as before and stops it at IBKR. Flatten the book's Alpaca
   account on the team lead's go, with the order list shown first, by the procedure the team lead
   approves for that account. Not before `from`: until then the Alpaca account is still the
   record.

**Switch it back (the revert):**

1. Stop the twin trading the book first and flatten its slugs at IBKR (the twin's own
   procedure), or the book trades at both brokers from the first session back.
2. Choose the last IBKR session and the first session back on Alpaca; land the release before
   the first one's decide and after the last IBKR session's row is in `eod_equity.csv` (a weekend
   is simplest).
3. THE REVERT RECORD, the team lead's (the final check, 2026-11-26). Nothing goes back to Alpaca
   without it: while the book's state shows an open IBKR segment in `eod_equity_sources.json`,
   every Alpaca send refuses (gate `broker`), whatever key the code carries, and a collector run
   without the key FAILS naming the missing record and writes nothing. Write it with the
   human-run helper, which reads the twin's files and sends nothing:
   ```bash
   python3 -m quantt.session.switch revert --book <book> --state <the book's state dir> \
       --twin <the twin's state dir> --last <the last IBKR session> --reason "<why>"
   ```
   It writes `<state>/REVERT_FROM_IBKR.json`, once, and refuses while the twin's ledger still
   holds a share of the book's slugs, while the twin has a STARTED for a session after `--last`,
   when `--last` is not a trading session or is before the switch, and with no reason. From the
   session after `--last` the Alpaca sends are allowed again; the collector closes the ledger
   segment at `--last` on its next data day.
4. Delete the `broker` key, release, and re-install the book from that tag on the team lead's go:
   its units are then written without `QUANTT_TWIN_STATE_DIR`, as before the switch. A plan.json
   decided for IBKR is never sent from Alpaca (the send refuses it with gate `broker`), so a
   release that lands between a switched decide and its send costs that session at Alpaca, never
   a double. A release that drops the key WITHOUT step 3 (a mistake) trades nothing at Alpaca, and
   its collector fails every slot until a person looks.
5. The core and C4 decide on the Alpaca account as it is: flat after step 7 above, so the first
   session back trades from flat at the band edge (a flat book is never an opening session).
   The events runner's own `ledger.json` is booked only to the session before `from`, and the
   switched sessions' plans are not booked in it, so its PLAN refuses ("VERIFY has not booked ...")
   until a person writes a ledger that matches the Alpaca account and is booked to the last IBKR
   session (for a flat account: `{"version": 1, "session": "<last IBKR session>", "sleeves": {}}`),
   after checking the account is flat.
6. The collector closes the ledger segment of `eod_equity_sources.json` at the record's last IBKR
   session (it refuses if a ledger row is dated after it), opens an Alpaca segment the session
   after it (data.log `SOURCE_CHANGE`), and never replaces a ledger row with Alpaca's. Its first Alpaca row's change is against Alpaca's own point for the session
   before, never the ledger row.

## 9. The IBKR twin and its Gateway on the VM (DRAFT, 2026-11-25)

The design is `docs/RUNNER.md` "The IBKR twin (as built 2026-11-25)". PAPER ONLY. An agent in the
team lead's session runs the release install and the move to a new tag (§9.3), with the `sudo` that
those commands show and no other, after the release check (team lead, 2026-11-23, `docs/SYSTEM.md` §5;
§8.6 "Who runs these steps"). The other steps marked TL are the team lead's (`!`). Nothing here arms:
arming the paper twin needs `order-approver`'s recorded GO on the exact order list (team lead,
2026-12-24, `docs/SYSTEM.md` §5), and a real-money account the team lead's go in the session (CLAUDE.md
rule 1). (Corrected 2026-12-25: this said that agents never run sudo and that the team lead gives the
go for the first armed session; both are older than those rulings, and so is "TL" in §9.3's title.)

### 9.1 Secrets (TL, once)

In Client Portal set a **paper-only** password for the paper username (no backslash, no
leading or trailing space). Store three Key Vault secrets; the values never go in a chat or a file:
`ibkr-paper-username`, `ibkr-paper-password`, `ibkr-paper-account-id` (the paper account id,
for the run-time identity check). `quantt-ibgw-secret.service` writes the first two to
`/run/quantt-ibgw/login.env`, `quantt-twin-secret.service` the third to
`/run/quantt-twin/ibkr.env` (tmpfs, 0700 directories, 0600 files, `quantt.deploy.boot_secrets`).

### 9.2 Packages (TL, sudo)

`sudo sh <tree>/quantt/deploy/vm/bootstrap_ibgw.sh --tree <tree> --admin-user azureuser`: pinned
`xvfb` and `x11vnc`, `unzip`, `nftables` and the X libraries, and the ONE port filter
(`quantt-ibgw-firewall.service`, table `inet quantt_ibgw`, which B10's guard was merged into: only
uid `quantt` connects to the API ports 4001, 4002, 7496 and 7497 on any address; `quantt` or the admin
user to 5947; and `quantt-shadow` to no loopback TCP port but DNS). The Gateway's unit checks it
before every start; the installer checks it, and proves it with a refused connection as
`quantt-shadow` whose counter must move. No Java: the Gateway installer
bundles its JRE. It checks that swap is on (the 2 GB `/swapfile` from §8.2) and never makes a
second one.

### 9.3 Install: staging first, then the release (TL, sudo)

Staging (Thursday 2026-11-26, Thanksgiving): copy the local tree to
`/home/quantt/twin-staging/tree` (root-owned, not writable by `quantt`), build a venv from its
`requirements.txt` at `/home/quantt/twin-staging/venv`, then
`sudo sh /home/quantt/twin-staging/tree/quantt/deploy/install_twin_vm.sh --vault <vault>
--order-precautions bypass --staging --tree /home/quantt/twin-staging/tree --python
/home/quantt/twin-staging/venv/bin/python`. Staging forces `DRY_RUN=1` and
`QUANTT_TWIN_STAGING=1` on every command line: it can never send. The release install runs from
the twin's OWN clone and venv, never the Alpaca books' clone: clone the repository to
`/home/quantt/prod/quantt-twin`, check out the release tag, build `/home/quantt/venv-twin` from
its `requirements.txt`, then `sudo sh /home/quantt/prod/quantt-twin/quantt/deploy/install_twin_vm.sh
--vault <vault> --order-precautions bypass --tree /home/quantt/prod/quantt-twin --python
/home/quantt/venv-twin/bin/python`. `--order-precautions bypass` is the decided value for this
paper account (coordinator, 2026-11-25: the twin's own size and buying-power checks apply); the
flag stays required. Memory: `--heap-mb`, `--memory-high`, `--memory-max` (320, 520M, 600M as
first settings; the probe writes `MemoryPeak` and `MemAvailable` into `status.json`). The installer downloads the Gateway and IBC, refuses on any sha256 other
than its pins (naming both), installs the Gateway as `quantt` with `-Xmx320m`, writes the units
with `DRY_RUN=1`, starts the Gateway, and checks the Gateway and VNC listeners. It refuses inside
12:20-13:00, 15:20-16:00 and 17:30-18:00 on weekdays, and inside the Gateway's own restart, 02:55-03:15,
on any day.

**Moving the installed twin to a new tag (2026-12-24).** For a release that changes only what the twin reads
or runs from its clone: a line in `ops/twin/*.json`, or code under `quantt/twin/`. It is how
release-20261223-2 went in. It leaves the units, the Gateway and `AUTO_ARMED` as they are, and **the send as it
was, on or off**: at `DRY_RUN=0` an armed twin sends from the new code at its next slot; at `DRY_RUN=1` it
still sends nothing, at any slot, until it is armed as "To go back" below says: the move does not arm it.
Read `DRY_RUN` as systemd has it loaded, before and after
(step 2): the two must be the same. An agent in the team lead's session runs it, after the release check. **Not from 12:20 to 13:00, 15:20 to 16:00 or 17:30 to 18:00 on a weekday,
nor from 02:55 to 03:15 on any day or 18:00 to 18:30 on a Sunday (the Gateway restarts at 03:03 and, on
Sunday, at 18:03 too, and the probe needs it), and never while a twin job runs: here nothing refuses it for you.**
1. On the laptop, once the pull request is merged and its checks have passed: cut the tag and push it, as in
   §1's "git tag -a" lines (`git tag -a release-YYYYMMDD-N -m "<one line>" origin/main`, then
   `git push origin release-YYYYMMDD-N`).
2. On the VM. Run the lines one at a time and read each answer before the next:
   ```bash
   TW=/home/quantt/prod/quantt-twin; PY=/home/quantt/venv-twin/bin/python; T=release-YYYYMMDD-N
   sudo -u quantt git -C $TW describe --tags            # the tag it is on now: write it down, it is the way back
   systemctl show -p Environment quantt-twin-send.service | grep -o 'DRY_RUN=[01]'   # write it down: 0 is on, 1 is off
   sudo -u quantt git -C $TW status --porcelain         # must print nothing
   sudo -u quantt git -C $TW fetch -q --tags origin
   sudo -u quantt git -C $TW diff --name-only HEAD $T   # what will change
   systemctl list-units --type=service --state=activating,running --no-legend 'quantt-twin-*'   # must print nothing
   sudo -u quantt git -C $TW checkout -q --detach $T
   sudo -u quantt git -C $TW describe --tags            # must print the new tag
   sudo -u quantt env HOME=/home/quantt sh -c "cd $TW && $PY -B -m quantt.twin check-books-clone --clone /home/quantt/prod/quantt-alpaca"
   sudo sh $TW/quantt/deploy/vm/run_twin.sh --tree $TW --python $PY probe
   sudo sh $TW/quantt/deploy/vm/run_twin.sh --tree $TW --python $PY send --dry   # no trading today: see below
   systemctl show -p Environment quantt-twin-send.service | grep -o 'DRY_RUN=[01]'   # the same as before
   ```
   On a weekend or a holiday, give the dry send the next session, `send --dry --session YYYY-MM-DD`: without it,
   it answers "is not a trading day; nothing to send" and has checked nothing. A book that has not decided that
   session yet has no order in the list, so an empty list then says nothing about the orders to come.
   If the list of changes names `requirements.txt`, stop before the checkout: the venv has to be rebuilt.
   What it changes in the units, the Gateway or the watchdog (`quantt/deploy/`) is on disk after the move but
   not in force: that takes the release install above, which writes `DRY_RUN=1`, and then the twin has to be
   armed again, on `order-approver`'s recorded GO for the order list (§8.6), as "To go back" below says:
   `DRY_RUN=0` and `daemon-reload`, and no `approve`. `install_twin_vm.sh` in the list does not by itself mean an
   install: read its difference. For release-20261228-2 it was three more file names in the installer's own
   check that the clone is complete, and the move was enough.
3. If a check fails, go back: `sudo -u quantt git -C $TW checkout -q --detach <the tag written down>`, and
   probe again.

**The Gateway listens on every interface (`*:4002`; staging, 2026-11-26).** IBC 3.24.2 has no key
for the API's "allow connections from localhost only", and `jts.ini`'s `TrustedIPs=127.0.0.1`
decides only whom the Gateway accepts once a connection is open. Azure's network security group
blocks 4002 and 5947 from outside today, but that is a setting elsewhere. Loopback-only is enforced
by OUR table instead: `inet quantt_ibgw` has an `input` chain that drops, counted, every packet to
4001, 4002, 7496, 7497 and 5947 not arriving on `lo`. The installer accepts a listener beyond
loopback only while `ibgw_check_firewall.sh` proves that rule in force, and refuses otherwise; the
Gateway's unit and every probe run the same check. A table from before 2026-11-26 has no input
chain, so **re-run `bootstrap_ibgw.sh` (outside the windows above) before `install_twin_vm.sh`**:
it replaces only its own table (`delete table inet quantt_ibgw`), never `flush ruleset`, so
Azure's `table ip security` stays.

Gateway API settings to confirm once through VNC (§9.5) and screenshot for the record: socket
port 4002 on 127.0.0.1; trusted IPs 127.0.0.1 only; **Master Client ID** = the send's client id
(31; staging 41), so `reqAllOpenOrders` sees every client; **"Maintain and resubmit orders when
connection is restored" OFF**; Auto logoff 03:05 AM, not Auto restart (IBC sets it); "Never lock". IBC
sets the port, trading mode, read-only flags, precautions and the logoff at every start.

**The night (from the release that carries `ibgw_login_check.py`, 2026-12-24).** IBC closes the Gateway at
03:03 New York and systemd starts it at 03:08 with a full login (Sunday also at 18:03); why, and why the
Gateway's own logoff is set to 03:05: `quantt/deploy/ibc_config.py`, THE NIGHT. A good night in
`ibgw.out.log`: "Gateway will be shut down at <date> 03:03", "Auto logoff time set to 03:05 AM" (or
"already set to"), "exiting via [File, Close] menu"; then, after 03:08, "autorestart file not found: full
authentication will be required" and "Login has completed". And one line `OK logged in` at 03:23 in the
watchdog's record.

**The watchdog (2026-12-21, extended 2026-12-24).** `quantt-ibgw-watchdog.service` and `.timer` (root;
03:23, 04:23, 08:43, 11:41, 14:53 Mon-Fri and 18:23 Sunday) restart the Gateway when nothing listens on its
API port at three looks a minute apart, when the port is open but no API session opens at six looks over
five minutes, or when the night's restart did not happen (`quantt/deploy/vm/ibgw_watchdog.sh` says every
condition; RUNNER.md "The Gateway's night, and its watchdog"). What it did: `sudo tail
/var/log/quantt-twin/ibgw-watchdog.record` (one line a verdict: OK, RESTART, UP, STILL-DOWN, NOT-UP, CAP,
...). Each slot has one restart of its own, so a night of failed logins leaves the later slots theirs. After
a CAP or STILL-DOWN the login needs a person: read `ibgw.out.log`, then §9.5 (VNC). NOT-UP: the Gateway did
not start at 03:08 or did not stay up; read `ibgw.err.log`.

*To rehearse it on the VM without touching the Gateway* (outside the windows; all three end without a
restart, because of `--dry`), with `W="/opt/quantt-ibgw/bin/ibgw_watchdog.sh --lock
/home/quantt/quantt_state/twin/.gateway.lock --record /tmp/wd.record --dry"`: `sudo sh $W --port 4002`
asks the real Gateway, read only, and records `OK logged in`; `sudo sh $W --port 4999` walks the closed path
(two minutes, WOULD-RESTART); and with `python3 -c 'import socket,time; s=socket.create_server(("127.0.0.1",4999));
time.sleep(900)' &` running first, the same command walks the open-but-not-logged-in path (about eight
minutes, WOULD-RESTART).

*To go back* (from the release for 2026-12-28): check out **release-20261223-2** in the twin's clone, never
`-1`, which does not know TY's fraction and refuses every send, and run its `install_twin_vm.sh`. It
rewrites the units and the start files, and its settings put the 03:00 in-process restart back. **It also
writes `DRY_RUN=1` into every twin job, so going back is not finished until the twin is armed again**, on
the recorded go and after the order list is shown; otherwise the next session sends nothing. **To arm it again,
after going back or after any install: set `DRY_RUN=0` in `quantt-twin-send.service` and `daemon-reload`, and
do not run `approve`.** The installer keeps AUTO_ARMED. An approval names one order list; the events book decides
on the morning of the session, so a list read before then has another hash, and the send refuses it.

A person who stops the Gateway on purpose is left
alone: the watchdog acts only on an active unit. **It also stands down while `quantt-ibgw-vnc.service`
is up (§9.5)**, recording LEFT and exiting 0: close the viewer when the login is done, because a
viewer left connected keeps the watchdog from acting and the health board shows the job as OK.

**Book files across the two clones (2026-12-04).** The twin reads three book files from the books'
clone (`quantt/twin/books.py` `BOOKS_CLONE_FILES`), the events one through the events runner's
loader, which refuses a top-level key it does not know. Both installers check this before they
switch a clone: `install_twin_vm.sh` runs the new twin's `python3 -m quantt.twin check-books-clone`
on the books' clone, and the core's `install_vm.py` runs the installed twin's own readers on the
new tag's copies before its checkout. Either refuses, naming the key. A books release that adds a
key therefore goes out in two releases: first a twin release whose loader knows the key, then
the books release that writes it.

### 9.4 The first session (agent, read-only, then TL)

1. `sudo sh <code>/quantt/deploy/vm/run_twin.sh probe`: logged in, base currency, NLV, counts.
2. Leftover open orders refuse everything (rule 2): the TL lists and cancels them (§9.6).
3. `run_twin.sh epoch` once: seeds the account's positions under `legacy`.
4. `run_twin.sh send --dry --session <a session with saved plans>`: the whole order list and
   every gate, nothing sent. **After an install or after going back, do not follow the rest of this step: arm as §9.3
   "To go back" says, without `approve`** (2026-12-24). For the first armed send of November 2026 the TL read that day's list, then
   `run_twin.sh approve --session <YYYY-MM-DD> --sha <plan_sha>` (`--session` is required, with
   no default; since 2026-11-26 the approval is written under THAT session, so a list read on
   Thursday evening for Friday arms Friday's send and no other day's; a past session or a day
   that does not trade is refused), and sets `DRY_RUN=0` in
   `/etc/systemd/system/quantt-twin-send.service` (release install only) and `daemon-reload`.
   On 2026-11-27 (13:00 close) the send fires at 12:30, with 12:40 as backup. From the release for 2026-12-28
   there are two backups, close − 26 and close − 20 (15:34 and 15:40; 12:34 and 12:40), once
   `install_twin_vm.sh` has run: moving the clone alone does not write the timer:
   on 2026-12-07 a 15:40-only backup had room for 108 of 112 orders (`quantt/twin/config.py`, THE SLOTS).
5. 17:45 (retries 18:30, 20:30, 23:00): `quantt-twin-verify`; then `run_twin.sh ... compare`.
   The run that wrote STARTED keeps `<D>/send.json`, written once; every other send run that day
   (a backup, a refusal, a dry run) writes its own `<D>/send_<HHMM>.json`, and verify reads
   the STARTED run's record, so a backup can never hide a first send that stopped.
   Every `run_twin.sh` call takes `--tree <clone> --python <venv python>` (and `--staging`).

### 9.5 A logged-out Gateway, and two-factor

The probe (09:00, 12:00, 15:15 and Sunday 19:30), the send and verify write "LOGGED OUT" into
`status.json`, shown by `python3 -m ops.orient` (IBKR TWIN) and `python3 -m ops.daily_page`.
Nothing alerts. To see why: `sudo tail -n 60 /var/log/quantt-twin/ibgw.out.log` (the twin's logs are in root's `/var/log/quantt-twin`, staging `/var/log/quantt-twin-staging`, since 2026-11-25: systemd opens them as root). **These logs can hold the paper account id.** IBC writes it into `ibgw.out.log` in the Gateway's dialog titles (e.g. "<id> Trader Workstation Configuration (Simulated Trading)"), and IBC's output is not filtered. The twin's own processes redact it from every log record (`quantt/broker/ibkr.py` `install_log_redaction`, installed by every entry point and by every connect: ib_async logs whole Trades, which carry it). The directory is root:quantt 0750, so `quantt-shadow` and other users cannot read it; never copy these logs into a tracked file, a report or a message (2026-11-26)
(IBC logs each dialog it meets; a second-factor dialog is named there). To log in by hand:
`sudo systemctl start quantt-ibgw-vnc.service`, then from the laptop
`ssh -L 5947:127.0.0.1:5947 quantt-vm` and a VNC viewer on `localhost:5947`; it closes when
the viewer leaves or after 15 minutes. **Record at the first login whether the paper username
asked for 2FA**: if it did, IBC cannot log in unattended and the stored login does not help.
A login made by hand lasts until 03:03 the next night, when the Gateway closes and IBC logs in again (§9.3):
while IBC cannot, a person must log in every day.

**Will today's session send?** (2026-12-28.) `scripts/ops/will_it_send.py` answers in one word, with every
reason, before the first slot: the Gateway's port and last login, the switches, the halts, each book's plan,
the positions' last comparison, and whether the orders fit the time. Read only, from the laptop, nothing to
install: `git show <reviewed commit>:scripts/ops/will_it_send.py | ssh quantt-vm 'cd / && sudo -n -u quantt
nice -n 10 /home/quantt/venv-twin/bin/python -B -I -'`. At 13:15, 14:30 and 15:23 on every trading day; any answer but READY, or none,
goes to the team lead at once.

### 9.6 Human-run tools (TL)

- Cancel every resting order on the account (rule 1: the list first, then the go):
  list with `run_twin.sh cancel-open`, then, as the TL, the same environment with `DRY_RUN=0`
  and `python3 -m quantt.twin cancel-open --confirm <the count listed>` (`reqGlobalCancel`;
  refused from the MOC freeze to the close and in staging).
- Flatten: there is no separate tool. `legacy` is flattened by the twin's own first session; a
  book is flattened by its own plan. A dedicated flatten tool (the archived
  `flatten_ibkr_account.py`) is not built.
- Halt the twin: `sudo -u quantt sh -c 'echo why > /home/quantt/quantt_state/twin/HALT'`.
- **One mode at a time.** Release and staging keep their Gateway session lock in their own state
  directories, so hand runs (`run_twin.sh`) must be in the mode the installed units are in;
  `run_twin.sh` reads the installed send unit and refuses the other mode. Every hand run is bounded
  (`timeout`: 10 minutes, the feed 100), as every unit is (`TimeoutStartSec`: send 1080 s, so the
  first slot's run is killed at 12:48 on a 13:00 close, 90 s after the batch stops placing at
  12:46:30; verify and probe 600 s). A killed send never leads to a second set: STARTED, written
  before the first order, refuses a backup, and a backup timer that fires while the first run is
  still going runs only when it ends (systemd never runs the send twice at once). From
  the release for 2026-12-28 the journal therefore shows, on a healthy day, a second send start right after
  the 15:30 batch, exiting 5 (IDLE on DONE): expected, not a fault. (Corrected 2026-12-08: this said
  such a timer starts nothing.)

The twin's units set `QUANTT_BOOKS_CLONE=/home/quantt/prod/quantt-alpaca` (the books' clone):
a halt written there stops the twin too, and a book whose own send is `DRY_RUN=1`, lacks its
`AUTO_ARMED` or is halted holds at the twin (RUNNER.md, "Each book's OWN arming").

### 9.7 An UNBOOKED session (a person repairs it)

`<state>/twin/<day>/UNBOOKED.json` names why verify could not book the session after its last
slot (no IBKR read was saved, or a crossed share has no official close). Every later send refuses
until it is repaired. Repair: book the session from `<day>/ibkr_read.json` and the official
closes with `quantt/sleeves/ledger.py` `apply`, exactly as verify would; check the result sums to
IBKR's positions; write `ledger.json`, `<day>/ledger_before.json` and `<day>/verify.json` with
`ledger_applied: true`; then delete `UNBOOKED.json`. A hand booking carries `ok: true` only after every name was compared with
IBKR's positions and matched, and the person writes that in `reason`; with a held or quarantined name it is `ok: false`. Never price a crossed share from a bar.

**The raw read (2026-12-03).** The verify saves IBKR's executions and positions as IBKR gave them,
in `<day>/ibkr_raw.json`, before any check, and the open orders and account summary beside them in
`<day>/ibkr_raw_rest.json`; `<day>/ibkr_read.json` is written only once those rows pass the parsers.
A read the parsers refused keeps its rows, and a later verify (a fixed parser, a recorded residue)
books the day from them without asking IBKR, which never returns a past day's executions. Repair
from `ibkr_raw.json` when `ibkr_read.json` is absent. If neither exists and the day's executions
were lost, fetch IBKR's Flex statement for the day (§9.9) and run the verify again.

**A quarantined name (`<state>/twin/quarantine.json`, `quantt/twin/quarantine.py`).** When one
name will not reconcile, or IBKR lists it on two rows, the verify holds that name back and books
the rest. It does so as expected (PASS, named) when an Alpaca corporate action names the name
between the ledger's last session and the day, and as a FAIL for a person when none does (at most
one such name held at a time; two or more still leave the day unbooked). The send then orders
nothing in it and leaves it out of the ledger check, and every slug holding it has no measured P&L
(the book's P&L of record has a gap) while it is held. **Every book that answers for it stops
trading while it is held:** a book answers for it when one of its slugs holds the name, or another
stock named by the corporate action that explains it (a spin-off's parent, when the quarantined
name is the new child). Its decide refuses ("holds a name the twin has quarantined"), because its
equity would value the ledger's old holdings at the new closes, and the twin's send holds that
book at its holdings as well. A quarantined name that no slug answers for stops every book, as
before the quarantine. The books that do not answer for it trade. A quarantine starts and ends
only at the verify of a session whose orders went: a change IBKR shows first at a send (an
overnight split, say) makes that send refuse for every book until the ledger is repaired, as
before, and on a day with nothing to send a held name is not released. It is released by itself only at a verify where
IBKR lists it on one row at the ledger's figure and no execution in it was held back; one still
held at the next booked session is a FAIL every day until a person settles it. A name with
held-back executions always waits for a person, whatever IBKR shows (the entry's note says what it
shows): if IBKR agrees with the ledger plus the held-back executions, those fills stood; if it
agrees with the ledger alone, they were undone, or they stood and the corporate action folded them
into IBKR's count (bought, then reverse-split), and only the account's cash tells which. Book them
by hand from the raw read of the day the entry names (`raw_read`), as above, or write them off,
then delete the entry. Never re-read IBKR for them. The morning health board shows every held-back name (twin `quarantine`: WATCH, or FAIL
when a person must look).

**A distribution paid in shares (`stock_distributions` in `ops/twin/residues.json`, 2026-12-23).**
IBKR adds the shares to the holding, usually with a fraction, and the ledger does not have them:
every send, verify and probe then refuses with "is not a whole number of shares", for every book.
A person records the extra, in a release; a release that has the `--held` check below also lists every
such name at once. The twin then takes it off IBKR's figure, compares the
whole shares left with the ledger as before, sends no order in that name, and trades and values
everything else (`quantt/twin/residues.py`). An extra that changes or vanishes refuses again.
Selling the extra, or releasing the name to trade, is the team lead's ruling; delete the entry only
once IBKR no longer holds it.

*The commands, in order.* `TW=/home/quantt/prod/quantt-twin` and `PY=/home/quantt/venv-twin/bin/python`,
on the VM.
1. *Read every name at once.* `sudo sh $TW/quantt/deploy/vm/run_twin.sh --tree $TW --python $PY probe`
   (read-only; the 09:00 probe's own output is in `/var/log/quantt-twin/`). It compares every position with
   the ledger as the send will, and prints one `PROBE OFF THE LEDGER` line for EVERY name whose figure is not
   the ledger's, in fractions or whole shares: IBKR's figure, the ledger's count, the difference, and the
   payment announced for it, if one is listed, with the shares held at its ex-date. `PROBE CANNOT COMPARE`
   means that the ledger is not current, and says why: run or repair that first. With `hold_one_name` on, the
   names held apart are the `PROBE HELD BACK` lines, with the same figures, one for each. Do steps 2 and 3 for all of them, then one
   release for all.
2. *What to record is IBKR's own figure less the ledger's, the "difference" of that line,* negative on a
   short. A notice seldom gives the price the shares were issued at, so the extra worked out from it will
   not equal IBKR's figure, and is not what is recorded. It is the check that the difference IS the payment:
   the shares held at the close before the ex-date (not the shares held now: a sale since then does not
   change it), times the dollars a share, over the difference, is the price the shares were issued at, and it
   has to be within 10% of the close on the day the fund priced them. Made-up figures: 100 held, $1.20 a
   share, a difference of 10.1010 shares: 100 x 1.20 / 10.1010 = $11.88, and the pricing day's close was
   $12.00, so it is 1% under and passes. A difference of 11.1010 would be $10.81, 9.9% under: on a payment of
   ten shares or more, one share too many can pass, so if the fund has published its issue price, use that in
   place of the close. For a payment that is not listed, the shares
   held then are the name's count under `positions_after` in the `verify.json` of the last booked session
   before the ex-date.
3. In a checkout, on a branch, once for each name:
   `python3 -m ops.record_stock_distribution --symbol XYZ --ibkr 50.1010 --ledger 40 --shares 10.1010
   --held 100 --amount 1.20 --price 12.00 --since 2026-12-23 --slug events/cef_exdate_after
   --action "<the notice: amount, dates, source>" --ruling "<who, when>"`. It writes the entry only if
   IBKR's figure less the extra is exactly the ledger's count and the price it implies is within 10% of
   `--price` (a payment in whole shares, with cash for the fraction, may be up to one share short). If it
   refuses the price, record nothing: a difference of the wrong size is a second fill or another payment until
   someone has explained it.
   **Copy its `RECORDED` line into the private record** (`desk/DECISIONS.md`, the entry for that ruling), as its
   last line says. IBKR's figure, the ledger's count and the issue price are only printed, because this
   repository is public. They are the evidence for the entry, and are lost when the window closes.
   **Record the extra, never the position.** 50.1010 in place of 10.1010, typed by hand, passes the
   probe, and every send then refuses for every book at `[ledger]`. The command refuses it.
4. Merge, tag, and move the twin's clone to the tag: §9.3, "Moving the installed twin to a new tag". **It has to
   be finished before 15:20, or before 12:20 on a day the market closes at 13:00.** After that the day's
   send is missed.
5. That section ends with the probe and the dry send. The probe must print no `OFF THE LEDGER` and no `CANNOT
   COMPARE` line. The dry send runs every other check too, sends nothing, and must show no `REFUSED [ledger]`
   and no `REFUSED [ibkr_read]`.

*The probe's comparison (2026-12-24), switch on or off.* The same comparison, by the same function, as the
send's: residues and recorded extras taken off, quarantined names and names held apart left out. Any name that
differs makes the probe exit 1, and the health board's twin line `positions` a FAIL that names it, at 09:00
and not at the send. Nothing reads the probe's result to decide a send: the send has its own check. From the
moment a day's orders go until its verify books them the ledger is meant to differ, so the probe compares
nothing and says so (the board shows PENDING); a session nobody booked, orders still working, or a ledger that
cannot be read is `CANNOT COMPARE` (UNMEASURED). A fill that reaches IBKR after the verify has booked the day IS
a difference.

**It cannot be recorded in advance.** An entry for shares IBKR does not show yet refuses every book
("IBKR lists it on 0 rows, not one", or "which leaves ... not whole shares"). Wait for IBKR's figure, and
record that figure's extra, not the one expected.

**A name held at a fraction of a share (`hold_one_name` in `ops/twin/ibkr_twin.json`,
`quantt/twin/hold_one.py`; ON for the paper account by the team lead's ruling of 2026-12-24,
`docs/SYSTEM.md` §5; a real-money account needs its own).** With the switch
off, a fraction nobody has recorded refuses every book, as the paragraph above says. With it on, the
twin holds apart every name whose difference is a payment a fund has announced (next paragraph), and at
most one name at a fraction that nothing explains, and trades the rest until a person records them.
Each is marked wherever it is shown. ANNOUNCED: a fund said this payment would come, and the size fits;
record it. UNEXPLAINED: nothing says what it is; **look at it that day**, because it may be a broker error or
a second fill. Both are a FAIL until a person records them, and the unexplained one is listed first.
**A name that already has an entry in `ops/twin/residues.json` is never held: a second difference in it still
stops every book, switch on or off, until a person corrects its entry.** The probe's line for it and the board's
`positions` line say so: it already has a record, so correct that entry and add no new one. A person corrects it
by hand, once the second difference is explained: the recording command refuses a second entry. The new `shares` is
the old extra plus the difference shown, signs kept and written as text, as in the file. Made-up figures: an
entry of "10.1010" and a difference of +0.5000 become "10.6010". It goes out as any record does (steps 4 and 5 above).
The switch is read from the twin's own clone, so turning
it on or off is a release; `false` or no key is off, and anything but `true` or `false` stops every
phase before it connects (the installer refuses such a file, and the health board's `settings` line
is then a FAIL).

*Announced payments (`ops/twin/announced_distributions.json`, `quantt/twin/announced.py`).* One entry for
each distribution that may be paid in shares: symbol, amount, ex-date, pay date, the day the fund prices the
shares (`pricing_date`), the price they are judged at and the day of that close (`price`, `price_date`), how
far from it they may be (`margin`), the terms, the source and the day it was read. A difference between IBKR
and the ledger is explained by an entry when its pay date has come, the ledger held the name at the close
before the ex-date (a sale since then does not matter), and the difference has that holding's sign and is
about holding x amount / price in size. If any one of those does not match, it is unexplained, and the line
says which payment it is not. Any number of explained names is held apart at once, in fractions or, for a
fund that pays cash for the fraction, in whole shares.
- *Adding one:* from the fund's own notice, with its address in `source`. A file with an entry that has no
  source, an amount that could add more than 35% to a holding (a decimal point in the wrong place), or a key
  given twice refuses every read while the switch is on, and the installer refuses it first. It goes out in a
  release like any other file. List it before its pay date: two unlisted payments on one day stop every book.
- *When the pricing date passes,* put that day's close in `price` and that day in `price_date`, in a release
  before the pay date. From the next morning until that is done the health board's `announced` line is a WATCH
  that names the entry. **Dated step: the BlackRock entries have the close of 2026-12-23; those shares are
  priced on 2026-12-30 and paid on 2027-01-13.**
- *A notice that gives no pricing date gets no entry.* Its margin would have to be so wide that something
  else could pass as the payment.
- *It never says what to record.* The sizes are expectations. What is recorded is IBKR's own figure.
- *A short* may be charged more shares short, or cash. How IBKR books it is not known [U]. With an entry,
  more shares short is explained like a long's extra. Cash changes no position, so nothing is held and the
  name trades.
- *A payment that is not listed,* on a long or a short: a fraction under 35% of the holding is the one
  unexplained name, and only the books it could put out by more than the limit below are held. A fraction of
  35% or more refuses every book. So does a difference of whole shares, which looks like any other mismatch.
  A payment of about a third of the holding is close to that limit: a little lower issue price puts it over.

*How long a name stays held, and how it is cleared.* Until a person records it: every morning's board and
every verify FAIL until then. An announced payment stops explaining anything 45 days after its pay date;
from then the name is the one unexplained name, and a second one refuses every book. After it is recorded,
the FAIL ends and the held book trades, but the name itself still gets no order, from any sleeve, until the
team lead rules on the extra (sell it, or release the name) and the entry is taken out.

**Read the health board every morning, not only the probe** (`python3 -m ops.health_board`, line `held_name`),
**and run it from a checkout of the tag the twin's clone is on.** An older checkout has no `held_name` line and
says nothing about a held name.
When a held name is the only difference, the probe exits 0 and its job looks healthy: it prints the name, and
nothing fails. The board's FAIL is the only alarm before the send, nobody is messaged, and somebody has to open
the board to see it. The verify fails too, but only that evening, after the send.

*Where it shows.* The 09:00, 12:00 and 15:15 probes print `PROBE HELD BACK UNEXPLAINED <name>` or
`PROBE HELD BACK ANNOUNCED <name>`. The morning health board has a twin line `held_name`, FAIL every
morning a name is held, with each name's mark, the date it began and the books held with it ("books judged at the send" until a send has run: the probe does not
judge them). The send's record and `verify.json` have it under `hold_one_name` (IBKR's figure, the
ledger's, the gap, the earlier holding that explains it, and what the gap could do to each book's
equity). The verify FAILs every day a name is held and still books every other name, so the FAIL is
expected: read its reason for a second cause.

*What trades.* No order goes in a held name, both legs of a change of side included. A book that holds any
trades its other names only when ALL the names held apart in it, announced and unexplained added together,
could put its equity out by at most 0.25% (`EQUITY_ERROR_MAX`). Above that the whole book stands at its
holdings and has no P&L until enough of them are recorded; its next measured day covers the held days, so its
record has fewer rows and no blank one. The reason names each name and its part of the total. **When several
funds pay on one day, a book can pass the limit on the total though no name does alone: a book may be held
from 2027-01-13, when four funds pay, until the payments are recorded. Recorded and installed before 15:20, it
trades the same day.**
- A name no sleeve holds any more is in no book's equity: it adds nothing to any total and holds no book, unless
  nothing explains it and a book sold it in the last session that compared it (below).
- A name whose holdings cancel out, across the account or between two sleeves of one book, holds every book
  that has it: no book's part of the difference can be worked out.
- An equity that cannot be read, or a close that is absent or whose price request fails, holds the books with
  that name. A price request that fails for any OTHER name stops the whole send, exit 20, as it does with
  nothing held.

*What a hold leaves out.* **A scheduled exit in the held name does not happen, and the orders around it
do.** The ex-date sleeves cover their IWM hedge on the exit day as if the fund had been sold, so the
events book keeps the fund without its hedge until the name is released. Nothing makes up the exit
afterwards but the sleeve's own next plan.

*What a person does, in this order.*
1. Read the name, IBKR's figure and the ledger's from the probe's line. Find the fund's notice of a
   distribution paid in shares with an ex-date or pay date since the ledger last agreed. With no such
   notice, or with an implied price more than 10% away, stop and tell the team lead: the fraction is
   unexplained, and the switch may be hiding a broker error or a second fill.
2. **Before anything is recorded, compare that name's executions with its orders**, on every day since IBKR
   and the ledger last agreed (`<day>/ibkr_raw.json`, or a Flex statement, §9.9). The recorder's 10% on the
   price does not do it for you: on STK's payment it can take up to 9 shares of a second fill for payment.
   Then record it with the commands above. The next probe then prints no `HELD BACK` line, and the next send
   trades any book that was held. The name itself still gets no order while it is recorded, and
   recording it does not put the extra's value into the ledger or into any book's equity.
   How IBKR settles a distribution in shares against a short position has not been seen [U]: read
   IBKR's own entry for it before recording one.
3. If the day before was left unbooked because two names disagreed, the next verify books it from the
   saved read once enough of them are recorded. Do not edit the saved read.

*What still refuses the whole account.*
- Two names at a fraction that nothing explains, held or sold (the refusal lists every name IBKR shows apart,
  with its mark); or one, beside a name in quarantine with no
  corporate action to explain it (beside a quarantined name a corporate action does explain, it does not
  refuse).
- Any other name off the ledger, by one share or more, that no announced payment explains.
- Two IBKR rows under the name. An unexplained figure on the other side from the ledger's, or 35% or more of
  the count away from it. Fewer shares than the ledger's, or a fraction in a name the ledger no longer holds,
  unless a ledger booked in the last 30 sessions held the name on the side of the difference and the
  difference is under 35% of that holding.
- `REFUSED [no_set_in_auction] ... cannot be told from a distribution`: the last session ordered the held
  name, and its verify did not account for those orders in full, or the difference is not the size of the
  payment due in it, or the difference is whole shares that a second fill of that order would also make.
  Compare that day's executions in the name (`<day>/ibkr_raw.json`, or a Flex statement, §9.9) with IBKR's
  figure before recording anything. The probe applies the same check and fails with the same words, so it is
  known by 09:00.

**Known limit: a pay date that brings no payment.** Once a listed payment's pay date has come, a difference of a
few whole shares inside its range is held apart as that payment, even if no payment arrived. Only an order of
the last session that could have made it refuses every book; with no such order, nothing does. It can happen in
a name with an entry and a holding at the ex-date, for 45 days or until a person records the difference. The
board fails on every day of it. Accepted after the review of 2026-12-24.

**A second fill that hides inside an unexplained difference holds the book.** For a name that nothing announced
explains, a payment and a second fill the other way partly cancel, and the difference that shows can be a share
or less. So the difference is not judged alone: the limit counts it PLUS the name's last order, as if that had
filled twice. The last order is the one of the newest session whose verify compared the name with IBKR, so it
does not become zero on the second morning, when the name was held and had no order. A book that sold the name
out in that session is charged for its own order, and if several books traded it, each for its own. The line in the
send's output says so: "its last order, N on DATE, counted as filled twice".
**If that session's records cannot be read, or its `STARTED` file is gone, every book that holds the name or
traded it last is held**, with the reason "the last order in <name> cannot be read". What a person does: read the
day and the cause in the send's record (`hold_one_name`, `held`, the name, `last_order`, `unread`); compare that
day's executions in the name (`<day>/ibkr_raw.json`, or a Flex statement, §9.9) with its orders (`<day>/STARTED`,
or `orders` in `<day>/send.json` if that file is gone). If nothing filled twice, record the extra with the
commands above: a recorded name is no longer judged by its last order, so the book trades at the next send. If
something did, record nothing and tell the team lead. Never write a `STARTED` or a `verify.json` by hand to clear it.
What it costs: an unexplained difference of any size, even a fraction of a share, holds each book whose last
order in the name was worth more than 0.25% of that book, whether or not anything filled twice. Compare the
name's executions with its orders, record the payment, and the book trades at the next send.
**What it still does not cover:** a last order filled more than twice, and a second fill from before the newest
session that compared the name. So a second fill of the last order that IBKR shows only days later, on the same
day as the payment, can go unseen, up to the full size of that order, and the book trades with its equity wrong by it.

**Known limit: a payment in whole shares in a name the books trade most days.** A whole-share difference looks
the same as the last session's order in that name filled a second time. When that order was on the same side
and at least as large as the payment, every book is refused until a person has recorded it. For a name with an
order in most sessions, expect that on the morning the shares arrive: read the 09:00 probe on the pay date and
record it before 15:20. The check is not to be loosened for this: a second fill of a whole order is the one
error the ledger comparison exists to stop.

`flex-check`, `ops/rebuild_twin_read.py` and the epoch refuse any unrecorded fraction, switch on or off.

*What it cannot see.* A second fill in the held name alone, which IBKR shows only after that evening's figure
had agreed to the share. In a name nothing was announced for, it can be any size that leaves the difference
under 35%. In an announced name it must leave the total inside the payment's range, so it can be at most the
width of that range: twice the margin times the shares expected (30% of them at a margin of 0.15), or up to
one share more when the payment is in whole shares, and where it falls depends on the price the fund issued
at, which is not known until then. A payment expected to be a few shares can hide one or two; a large one can
hide more. No order goes in the name while it is held, so
nothing is added to it. The price check when it is recorded (step 2 of the commands) refuses one share too
many on a payment of under nine shares; for a larger one, use the issue price once the fund has published it: a
difference of a whole share is a second fill until shown otherwise.

*If the twin ordered the name that same day*, and the payment landed between the send and the verify, the
name goes to the quarantine with its executions held back (the paragraph on quarantine above). **Every book
that holds it then stops, for STK both C4 and events, until a person settles the entry:** recording the extra
is not enough. **If no sleeve held the name
before that day** (a sleeve bought it from nothing, and a payment on shares sold earlier arrived the same
evening), nobody would answer for it in quarantine, so the day is left UNBOOKED instead: the verify FAILS with
"no sleeve held it before today", and every later send refuses. Record the extra with the commands above, move
the clone, and run `sudo sh $TW/quantt/deploy/vm/run_twin.sh --tree $TW --python $PY verify` before the
send: it books that day whole from its saved read. The 07:00 verify does the same by itself if the clone was
moved before it. **Switch off: the day stays unbooked; record the extra and run verify again.**

*The ruling, and the limits.* The team lead ruled on 2026-12-24 that the switch goes on for the paper account
once its order-safety review passes (`docs/SYSTEM.md` §5 has the words). The limits are the rule's own, as built
and reviewed, and are not in those words. When IBKR shows more or fewer shares of a name than our ledger, and
nobody has recorded why, the twin leaves that name alone and trades the others in two cases. First, when the
difference is the size of a distribution the fund has announced, on shares we held at the ex-date: any number of
names. Second, for one name at a fraction of a share that we cannot explain: one name only, and only if the
difference is under 35% of what we hold or held in the last 30 sessions. In both cases no order goes in the
name. A book does not trade if all such names together could make its equity wrong by more than 0.25%. For the
name we cannot explain, the difference we can see and its last order are both counted, as if that order had
filled twice. The board and the verify fail every day until a person records each name, and a person looks at an
unexplained one the same day. Anything else we cannot explain stops every book, as with the switch off. **Four
cases it does not cover, so every book still stops: a difference in whole shares that no announced payment
explains; a payment of 35% or more of the holding; any second difference in a name that already has a record
in `ops/twin/residues.json`; and a second name that nothing explains, while the first is held.** What this accepts:
a scheduled exit in a held name waits while its hedge trades, and a second fill can go unseen: a second fill of
the last order that IBKR shows only days later, on the same day as the payment, up to the full size of that order. The twin cannot tell it from the payment; a person who compares the name's executions
with its orders can. To go back, set `hold_one_name` to `false` and release the twin's
clone again. While a name is held, every book then stops until that name is recorded. **Never change the switch
between a send and its verify:** the verify would refuse the day it has to book.

### 9.8 The IBKR market-data feed for the shadow books (B10)

Design: `docs/RUNNER.md` "The IBKR market-data feed for the shadow books". It sends nothing; the
install is part of §9.3's (the same script, both modes).

**What it holds.** `/srv/quantt-ibkr-feed/<YYYY-MM-DD>/` (staging: `/srv/quantt-ibkr-feed-staging/`):
`bars-<run>.csv` (daily TRADES bars, every row `source=ibkr`, `data_type=historical`),
`quotes-<run>.csv` (intraday runs only, each value labelled live, frozen, delayed, delayed_frozen or
unlabelled) and `manifest-<run>.json`, written last: the files' sha256, the counts, every UNMEASURED
symbol with IBKR's codes and words, the rejected request lines, why a run stopped, and how many closes
changed since the session's previous run. No file holds an account id. Kept 30 days.

**Permissions.**

| path | owner:group | mode | who writes, who reads |
|---|---|---|---|
| `/srv/quantt-ibkr-feed` and each session directory | `quantt:quantt-shadow` | 2750 | quantt writes; quantt-shadow reads |
| its files | `quantt:quantt-shadow` | 0640 | the same; the producer refuses a file without that group and mode |
| `/srv/quantt-ibkr-feed/requests` | `quantt-shadow:quantt` | 2750 | quantt-shadow writes `<slug>.txt`; quantt reads (its unit sees it read-only) |
| `<twin state>/.gateway.lock` | `quantt:quantt` | 0600 | the twin and the feed; quantt-shadow cannot reach it |

The installer checks each line both ways and that `quantt-shadow` is not in group `quantt`, and that
a connection from `quantt-shadow` to the API port is refused by the port filter (§9.2; its counter must move). If
that check fails it stops and says to stop `quantt-ibgw.service` at once.

**A request file** is plain ASCII, one ticker a line (`[A-Z]{1,5}`, an optional `.X` class), `#`
comments, at most 16 KiB, owned by `quantt-shadow`, one link, not a symlink; at most 32 files and 200
requested symbols in all. A bad line is named by file and line number in the manifest and its text is
never copied. The books' own symbols always come first.

**How a shadow book opts in** (nothing changes for a book that does not). On the shadow branch, the
book's json adds a refresh command and a panel:

```json
"refresh": [["python3", "-B", "-m", "shadow.ibkr_feed", "request", "<slug>", "--feed", "/srv/quantt-ibkr-feed", "--universe", "<universe>"],
            ["python3", "-B", "-m", "shadow.ibkr_feed", "panel", "ibkr_<universe>_px", "--feed", "/srv/quantt-ibkr-feed", "--universe", "<universe>"]],
"panels": {"px_ibkr": {"path": "ibkr_<universe>_px.parquet", "date_col": "date", "required_asof": true}}
```

The first asks for the universe in the next feed run (19:05 picks up what the 18:50 shadow run asked);
the second writes the panel from the newest manifest, refusing any file whose sha256 does not match.

**By hand** (TL, sudo; read-only): `sudo sh <code>/quantt/deploy/vm/run_twin.sh feed --slot intraday`
during a session and outside the twin's windows (send, every verify slot, the probes). It refuses inside them and stands down if the twin
holds the Gateway. **The first run is the measurement this build could not make**: which data types
the paper account gets (read `quote_labels` and `unmeasured` in the manifest), whether bars come at all,
and whether the 16:20 bar is final (`revision` in the 19:05 manifest).

**Stop it:** `sudo systemctl disable --now quantt-twin-feed-close.timer quantt-twin-feed-evening.timer`.
Nothing of the twin depends on it.

### 9.9 IBKR Flex statements: the second source for a lost session (TL once, then anyone)

Why, what IBKR documents, and what is still unverified: `quantt/broker/ibkr_flex.py`. Nothing is
booked from Flex until `flex-check` has matched a statement against a day the twin read itself.

1. **TL, once, in the PAPER account's Client Portal** (Reporting > Statements > Flex Queries):
   create an Activity Flex Query with the sections **Trades** (level of detail **Execution**, with
   Order Reference) and **Open Positions** (Summary), and Corporate Actions if offered; period
   *Last Business Day*; format XML; date format `yyyyMMdd`, time format `HHmmss`, separator `;`.
   Note its query id. Then enable the Flex Web Service and generate a token, with the longest
   expiry offered (generating a new one ends the old one). Whether the web service answers for a
   paper account is not documented [U]: if the portal offers no token, stop here and say so.
2. **TL**: put `QUANTT_IBKR_FLEX_TOKEN` and `QUANTT_IBKR_FLEX_QUERY_ID` in the twin's environment
   file on the VM, the way §9.1 holds the other secrets. Never in git, a chat or a log.
3. **Check (anyone, read-only), on a business day after one the twin verified from its own read**:
   `python3 -m quantt.twin flex-check --date <that day>`. PASS writes `<state>/twin/flex_verified.json`.
   FAIL lists the differences (`<state>/twin/flex_checks/<day>.json`): an empty order reference, a
   time-zone shift, a different execution id or position are each a finding to report, not to work
   around. Run it again after any change to the query.
4. **A lost day**: `python3 -m quantt.twin flex-read --date <day>` saves `<day>/ibkr_flex.json` (no
   account id, no XML), then the verify books it on its next run, its net-liquidation residual
   UNMEASURED that day. Delete the day's `UNBOOKED.json` first if the last slot had passed (§9.7).

### 9.10 STK, RVT and RMT: a distribution prepared before it arrives (2026-12-24)

**Two texts of this section exist, on two branches. THIS ONE IS FOR THE RELEASE WITH `hold_one_name` ON.** The health board's
`settings` line says which holds: `hold_one_name on` is branch `fallback-on-hold-on`, `hold_one_name off` is `fallback-on-hold-rule`.
Follow the 9.10 of that branch, and merge no other.

IBKR may pay these in shares: STK from Monday 2026-12-28, RVT and RMT from Tuesday evening, 2026-12-29. **Record nothing before IBKR
shows the shares: that stops every book too.**

**When a count may be recorded.**
A count is recorded in ops/twin/residues.json only when that name's shares have arrived AND the name is stopping at least one book from sending; while the hold rule carries the name, nothing is published. This covers STK, RVT and RMT, and correcting TY's existing record. Any other name needs its own decision.

**STK only at the price that the fund itself published** for the new shares, on its page or in a filing, and only when IBKR's count then
agrees with the exact one, to the share. *Or, for STK alone, at the price that the fund's filed plan fixes by a rule,* if all five hold,
each stated in the private record with its evidence: (1) the filing is saved, its rule is quoted whole, and no later notice found amends it
or excludes this distribution; (2) the rule gives one price, with every branch worked out and the reason the others do not apply; (3) the
NYSE close and the net asset value are both of the ex-date, and the net asset value is the same to the cent on the fund's page, or on the
pages of two different publishers, each saved with its address, date and time read; (4) IBKR shows a fraction, and its difference is the
held count x the amount / that price **to all four decimals** (0.0001), with no other branch or neighbouring day's figure fitting; whole
shares are not recorded this way; (5) the checker of step 4 has worked out the rule, its branch and the price from the filing, and read the
net asset value again, without being given the owner's price. If one fails, STK is not recorded. `--source` begins with
`PRICE BY THE FUND'S FILED RULE, NOT PUBLISHED:`. If the fund publishes its price later, compare the record with it once.
So look for the price each morning, before the steps, and save the
page with its address in the private repository, `desk/twin/notices/<date>/`. The command refuses any other name too in which an order that
could have filled again unseen is more than a tenth of the payment.
*One exception, for STK while its price cannot be read,* if all three hold; the command checks them, and the private record states each with
its evidence: (a) on an evening without an STK order, after the last one, IBKR held the ledger's count (the verify's read, or on a day without
a send a probe after 17:00), and no STK order was sent since; (b) the shares are what a price between the closes of 12-22 and 12-23 makes,
51.32 and 39.09; (c) two probes of the day, 30 minutes apart or more, show the same count. It is not used when the filed rule gives a price
outside the two closes. **Otherwise STK is not recorded, and C4 stays
held** (every book, if it came whole). Report it the same morning: it needs a decision.

**Each morning, 09:00 to 09:10: is any book stopped?** Read the 09:00 probe (`/var/log/quantt-twin/`, or run it: step 1), the board's
`held_name`, `positions` and `quarantine` lines, and `books held` and `is held too` of the last send. Figures made up:
| what came | the probe | stopped | do |
|---|---|---|---|
| nothing | exit 0, no line with `HELD BACK`, `OFF THE LEDGER`, `CANNOT COMPARE` or `FAIL` | nothing | nothing |
| RVT or RMT | exit 0, `PROBE HELD BACK ANNOUNCED RVT: IBKR shows 8.2991, the ledger +0, ...` | no book, unless the send names one | nothing, although the line asks a person to record it |
| STK, a fraction | exit 0, `PROBE HELD BACK UNEXPLAINED STK: IBKR shows -133.8445, the ledger -100, ...` | C4, and another book if its last order in it was large | the steps, clock B |
| STK, a small fraction with the other sign than the ledger's count | the same line, or exit 1 | C4 at most, often no book; every book if no ledger of the last 30 sessions had that sign | nothing, or clock B; clock A if every book |
| STK in whole shares (if the evening's verify saw them first: "If STK came WHOLE", below), or a fraction of 35% or more of the count (it would be about 34%); two fractions that nothing explains | exit 1, `PROBE FAIL` or `PROBE OFF THE LEDGER` | every book | the steps, clock A |
| RVT or RMT in whole shares, after a buy at least as large in the last session that sent | exit 1 | every book | compare that session's executions with its order: the command refuses it too |
| a second difference in a recorded stock, TY included | exit 1, `..., recorded +7.9074, ...` | every book, with the switch on too | "A correction", below |
| no answer | `PROBE CANNOT COMPARE with the ledger: <why>`, or a Gateway that is busy, logged out or unresponsive | not known | settle that (below, §9.5), and probe again |

A name that stops no book is carried: the board and the evening's verify say FAIL every day, the day is still booked, and nothing is
recorded. Read the whole line each time, because a second cause may stand behind it. Which books are held only the send says. In the
morning, work it out: the difference (for STK, plus its last order) x the close, above 0.25% of a book's equity.

**Two clocks.** New York. No session closes at 13:00 from 12-28 to 2027-01-08, when the ruling ends.
| | A: every book is stopped | B: at least one book still trades |
|---|---|---|
| steps 1 to 7 | the same day, the second probe by 14:20 | the same day, after the 12:00 probe; the twin is not touched |
| steps 8 to 10 | straight on: step 8 begins by 15:03, and never from 12:20 to 13:00; on again before 15:20 | the next session's morning, from 09:50, when the events book's list is there, and on again by 12:00 |
| what is missed | nothing, if in time | the first day, for the book that is stopped |

IBKR must show the same count at 09:00 and on both probes of step 1. If they differ, it is still booking the payment: wait a day.

**The steps.** "Owner" is the agent running the release. `TW`, `PY` and `T` as in §9.3. Steps 2 to 7 on the laptop run in the new folder.

1. **IBKR shows the shares.** *Owner, 2 minutes, on the VM,* in one paste, the first line with it: nothing else says the day. Twice, at
   least 30 minutes apart, the first when the 12:00 probe has ended. Keep both outputs.
   ```bash
   TZ=America/New_York date '+PROBE OF %Y-%m-%d %H:%M New York'
   sudo sh $TW/quantt/deploy/vm/run_twin.sh --tree $TW --python $PY probe
   ```
   Pass: a `HELD BACK` or `OFF THE LEDGER` line for the name (none for a name in quarantine: then the board's `quarantine` line), and it
   stops a book.
2. **A branch from the installed tag, and the reviewed commit merged into it.** *Owner, 2 minutes.* Never from `main`, and never a rebase.
   ```bash
   R=<the full hash the review said GO on>; I=<the tag the twin's clone is on>; N=paid-$(date +%m%d)      # another N for a second one that day
   lim() { perl -e 'alarm shift; exec @ARGV' "$@"; }      # lim 120 <command>: stopped after two minutes
   lim 120 git fetch -q --tags origin && git worktree add -q -b $N ~/$N "$I^{commit}" && cd ~/$N
   git merge --no-ff --no-edit $R
   git diff --quiet $I HEAD -- ops/twin/ibkr_twin.json quantt/twin/hold_one.py && echo SAME SWITCH
   git diff --stat $R HEAD -- ops/record_prepared_distribution.py ops/record_stock_distribution.py ops/twin quantt/twin ':!ops/twin/residues.json' ':!ops/twin/prepared_distributions.json'
   git diff --name-only $I HEAD      # what the merge brings in
   ```
   Pass: no conflict; `SAME SWITCH`; the `--stat` line prints nothing; the last prints this file, the prepared entries, their command,
   `quantt/twin/__main__.py` and two test files, six in all. (Once a first name is installed: `Already up to date`, and no file.)
   **Anything else means that this branch was built on another release: stop.** It is rebuilt and reviewed before a newer release goes on
   the twin's clone, never on the day.
3. **The command takes the figures.** *Owner, 2 minutes,* once for each name that stops a book:
   ```bash
   RULING="main lead, 2026-12-24, under the team lead's paper ruling of the same day; desk/DECISIONS.md"
   F=~/$N.txt          # outside this repository, it has our counts: both outputs of step 1, and the script's (below) from now, whole
   python3 -m ops.record_prepared_distribution --symbol STK --read $F --held -100 --price 39.09 --source "<the fund's page or filing, its date>" --ruling "$RULING"
   #   while it cannot be read, in place of --price and --source: --unpublished "<where it was looked for, and when>"
   python3 -m ops.record_prepared_distribution --symbol RVT --read $F --held 100 --ruling "$RULING"
   git diff --stat          # ops/twin/residues.json and ops/twin/prepared_distributions.json, nothing else
   git commit -qam "Record <names>, paid in shares"; C=$(git rev-parse HEAD); echo $C      # everything below is about this commit
   { git rev-parse HEAD; git status --porcelain; python3 -m pytest -q; echo "pytest exit $?"; } > ~/$N.tests 2>&1; tail -1 ~/$N.tests      # the complete suite, 10 minutes, beside step 4
   ```
   `--held` is IBKR's count at the close before the ex-date (12-11 for RVT and RMT, 12-23 for STK), negative on a short: `IBKR held` on the
   script's last line before that day. If the difference has the other sign, the count of the record date (12-02 for STK): `IBKR held` less
   `executed` on the first line after it. Add `--since <day>` if the evening read first had the shares on another day than the prepared one.
   With a price by the filed rule, the command's words "published" and "NOTHING ASSUMED" do not hold, and the private entry must correct them.
   Pass: `RECORDED` for each name, and `pytest exit 0`. A `REFUSED` ends it: no other figure, command or hand edit gets round it. The second
   line says which of the two counts it went by. **Copy the printed lines and `$F` into the private record** (`desk/DECISIONS.md`, this
   ruling's entry): they are in no file here.
4. **Someone else rebuilds the difference.** *`independent-checker`, or any agent that built none of it; 10 minutes.* How: below. Pass:
   CONFIRMED for each name, and the private entry has the size of what the command printed as `ASSUMED`, if it did.
5. **Push, and open the pull request.** *Owner, 1 minute, then up to 9 for GitHub.* **Not before CONFIRMED and a passed suite: the push
   publishes the count,** nothing takes it back, and with the price anybody can work out what we held. Read the rule at the top once more:
   each name in the change has its shares at IBKR and is stopping a book today.
   ```bash
   lim 120 git push -u origin $N
   lim 120 gh pr create --base main --head $N --title "Record <names>, paid in shares" --body "docs/RUNBOOK.md 9.10; merge commit only"
   lim 120 gh pr checks $N          # again until `checks` says pass; `Workers Builds` is the site's, and failed on every recent one
   ```
   Pass: `checks` passed. If the branch conflicts with `main`, GitHub runs none: then the suite of step 3 stands in, and the record says so.
   No count goes in a title, a text or a commit message. **It is not merged yet.**
6. **The release check.** *the agent of step 4, or another that built none of it; 3 minutes.* How: below. Pass: `RELEASE CHECK: GO`, with
   the full commit, in this ruling's entry in the private record. `order-approver` refuses without it.
7. **Tag it, and try it beside the clone.** *Owner, 4 minutes.* The twin is still on, on its old tag.
   ```bash
   git tag -a $T -m "<names> recorded, paid in shares" $C && lim 120 git push origin $T          # laptop
   sudo -u quantt timeout 120 git -C $TW fetch -q --tags origin          # from here on the VM; T is today's date and the next free number
   sudo -u quantt git -C $TW rev-parse "$T^{commit}"          # the commit of the release check
   sudo -u quantt git -C $TW diff --stat HEAD $T
   sudo -u quantt mkdir /home/quantt/twin-check
   sudo -u quantt sh -c "git -C $TW archive $T | tar -x -C /home/quantt/twin-check"
   sudo -u quantt git -C /home/quantt/prod/quantt-alpaca describe --tags          # the books' tag; it may be newer than the twin's
   sudo -u quantt env HOME=/home/quantt sh -c "cd /home/quantt/twin-check && $PY -B -m quantt.twin check-books-clone --clone /home/quantt/prod/quantt-alpaca"
   sudo sh $TW/quantt/deploy/vm/run_twin.sh --tree /home/quantt/twin-check --python $PY probe
   sudo rm -r /home/quantt/twin-check
   ```
   Pass: that commit; `PASS check-books-clone` with each name and its extra under `stock_distributions`; the probe has exit 0 and no line
   for the names recorded.
   **Clock B stops here for the day.** The next morning go on only if the 09:00 probe still has the same IBKR figure.
8. **Off, then the clone, then the list.** *Owner, 5 minutes, one line at a time.* Turning the twin off needs nobody's go. **From here until
   step 10 it sends nothing for any book.**
   ```bash
   U=/etc/systemd/system/quantt-twin-send.service
   loaded() { systemctl show -p Environment quantt-twin-send.service | grep -o 'DRY_RUN=[01]'; }      # as systemd has it, not the file
   loaded                                                                        # must print DRY_RUN=0
   sudo sed -i 's/^Environment=DRY_RUN=0$/Environment=DRY_RUN=1/' $U; sudo systemctl daemon-reload
   [ "$(loaded)" = DRY_RUN=1 ] && echo OFF || echo "STILL ON: STOP, do not move the clone"
   ```
   **If the first `loaded` prints `DRY_RUN=1`:** go on if the private entry shows that our own step 8 turned the twin off on an earlier day.
   **Otherwise someone else has: stop, and report it.** It is not yours to turn on again. After `OFF`, write it in the private entry, with the
   time.
   **Only after `OFF`:** once the events book has decided, `sudo systemctl stop quantt-events-plan.timer` (why: at the end). Then §9.3, step
   2, without its `fetch`. That `send --dry` says `REFUSED [dry_run]` proves nothing: its script sets that itself. Pass: `git describe --tags`
   prints the new tag; the probe is as in step 7; `send --dry` prints the list and its `plan_sha`, with no other refusal; and `loaded` still
   prints `DRY_RUN=1`.
9. **The go.** *`order-approver`, 10 minutes,* on the installed tag and the list made from it. Give it the tag, `$C`, where step 6's GO is,
   and step 8's whole output. Tell it which names are recorded, and so get no order, and which the hold rule carries (`HELD BACK`): in both
   IBKR's count differs from the ledger's, and a target may have no order. Pass: its record in `desk/approvals/` says `verdict: GO` for `book:
   twin`, this session, tag, full commit and `plan_sha`.
10. **On again, and the proof.** *Owner, 1 minute, only with that GO, in the clock's time.* No `approve` (§9.3).
   ```bash
   sudo sed -i 's/^Environment=DRY_RUN=1$/Environment=DRY_RUN=0/' $U; sudo systemctl daemon-reload; loaded      # must print DRY_RUN=0
   ```
   Before the first send slot, 15:30, compare each book's `plan_sha` in its `plan.json` of the day with the list that has the GO. If one differs,
   the GO does not cover it: off again, as in step 8. After the close, `sudo systemctl start quantt-events-plan.timer`.
   Pass: `DRY_RUN=0`, read back; at the next send `send.json` has the names under `stock_distributions` and no refusal; the evening's
   verify says PASS. **Then merge the pull request into `main`, with a merge commit, before any other release is cut:** a twin release without
   this entry stops every book. A conflict with `main` is settled in the pull request; the tag stays as it is.
11. **The next morning, from 09:05 and before 09:30: the executions again.** *the same; 5 minutes.* Step 1's two lines, then the
   script. Pass: no line for the name; `PROBE gateway logged in` says `0 execution(s) today`; the script's line for the evening before, if
   the twin sent, says `sent 0 executed 0`. Write the result in the private entry, with the time and with what could not be shown.
   *What it cannot show:* IBKR's API gives the current day's executions only, so a fill dated on the evening of the last order is in none of
   these. **That reading counts as not made, and the name is held that day.** Nothing has to be done for it: no order goes in a recorded
   name. When an IBKR statement for those days is at hand, compare it with the record once, and correct the record if it differs. The same,
   once, when the fund publishes a price that could not be read on the day.
   *If one more execution appears:* the fill belongs in the ledger, and the extra is too large by it. A correction (below), with the fill
   counted in `--ledger`, and in step 8, before `send --dry`, a person books it by hand (§9.7): with one of the two alone every book is
   refused.

**When it stops.** Whatever fails, record nothing by another way.
| where | the twin is | do |
|---|---|---|
| steps 1 to 7 fail | on, on its old tag, as it was | leave it, close the pull request, miss the session. Nothing went into `main` |
| step 7 passed, and there is no time left for step 8 | the same | the next morning, from 09:50: if the 09:00 probe has the same IBKR figure and the clone is still on `$I`, go on at step 8 with the same tag. If not, leave the tag unused, close the pull request, and begin at step 1 with another `N` |
| step 8 prints `STILL ON` | **on**, on its old tag | undo the edit of the unit file, or a later reload turns the twin off and nobody notices. In the same shell: `sudo sed -i 's/^Environment=DRY_RUN=1$/Environment=DRY_RUN=0/' $U; sudo systemctl daemon-reload; loaded; grep ^Environment=DRY_RUN $U`. Both must say `DRY_RUN=0`. No GO is needed: it was never off. Then as in the row above, once it is known why |
| step 8 fails after `OFF`, or a NO-GO | **off** | the clone back on the tag written down (§9.3, step 3), still off, and close the pull request. Clock B: it needs a GO on that tag's own list before it sends, and there is time for that before 15:20. Clock A: that tag refuses every book, so it has no list and there can be no GO on it: it stays off. The next day start again at step 1, with another `N`; at step 8 go on, because the private entry shows that our own step 8 turned it off |
| no GO in time | **off** | leave it off. Every book misses the session. Ask for the GO the next morning, on the list of that day |

On a day that the twin was off, the evening's verify says `PASS twin not sent by choice (dry_run)`: that is not a day that traded. The
board shows it: ARMING says `WATCH twin quantt-twin-send.service: not armed (DRY_RUN=1, AUTO_ARMED present)`, and each book's `sent` line
`FAIL no STARTED for the twin`.

**For the checker.** Everything here only reads, and needs no knowledge of this code. *The rows,* on the VM: the day, then for each name
the ledger's count and one line for each evening since 12-01 on which the twin had sent orders, or, for a day on which it sent none, the
last probe after 17:00, if there was one.
```bash
sudo -u quantt python3 -I - STK RVT RMT <<'EOF'
import json, sys
from datetime import datetime
from decimal import Decimal as D
from pathlib import Path
from zoneinfo import ZoneInfo
T = Path("/home/quantt/quantt_state/twin")
NY, last = ZoneInfo("America/New_York"), {}
print(datetime.now(NY).strftime("SCRIPT OF %Y-%m-%d %H:%M New York"))
def read(p): return json.loads(p.read_text())
for p in sorted((T / "probe").glob("*.json")):
    r = read(p); at = datetime.fromisoformat(r["at"]).astimezone(NY)
    if at.hour >= 17: last[at.date().isoformat()] = r      # an evening's
led = read(T / "ledger.json")
for s in sys.argv[1:]:
    print(s, "ledger", sum(v["shares"].get(s, 0) for v in led["sleeves"].values()), "booked to", led["session"])
    for day in [T / d for d in sorted({d.name for d in T.glob("20??-??-??")} | set(last))]:
        if day.name < "2026-12-01": continue
        if not (day / "STARTED").exists():
            r = last.get(day.name)
            if r and not r["open_orders"] and not r["executions_today"]:
                now = r.get("hold_one_name", {}).get(s, {}).get("ibkr") or D(r["positions_by_symbol"].get(s, 0)) + D(r.get("stock_distributions", {}).get(s, "0"))      # saved since 12-23
                print("  ", day.name, "sent 0 executed 0 in 0 order(s), IBKR held", now)
            continue
        sent = sum(o["qty"] * (1 if o["side"] == "buy" else -1) for o in read(day / "STARTED")["orders"] if o["symbol"] == s)
        if not (day / "ibkr_raw.json").exists(): print("  ", day.name, "sent", sent, "NO ROWS SAVED"); continue
        raw = read(day / "ibkr_raw.json")
        held = sum(D(str(r["position"])) for r in raw["positions"] if r["local_symbol"] == s)
        ex = [r for r in raw["executions"] if r["local_symbol"] == s and r["time"] >= raw["since"]]
        done = sum(D(str(r["shares"])) * (1 if r["side"] == "BOT" else -1) for r in ex)
        print("  ", day.name, "sent", sent, "executed", done, "in", len({r["perm_id"] for r in ex}), "order(s), IBKR held", held)
EOF
```

*Step 4: did IBKR's count change by this much with no trade behind it, and is that what the fund announced?*
- *IBKR's count now:* run the probe yourself; for a name in quarantine, which has no line, `IBKR held` on the last line.
- *A. No trade behind it.* E is the last evening on which IBKR held a whole count without the shares, normally the last line. The difference
  is IBKR's count now, less what IBKR held on E, less everything executed after E. Made up: `2026-12-24 sent -10 executed -10.0 in 1 order(s),
  IBKR held -100.0`, and IBKR shows -133.8445 now: -133.8445 - (-100) - 0 = -33.8445. Pass: it is the figure recorded, to the last decimal.
- *B. No order filled twice.* Pass: on the last line with an order `executed` equals `sent`, in 1 order; on no line since the ex-date is it
  more; from each line to the next `IBKR held` moves by exactly what was executed; IBKR's count on E is the ledger's; no line after E says
  `NO ROWS SAVED`; and the probe says 0 executions today. **Whole shares, no larger than the last order and on its side: NOT CONFIRMED,**
  because such a fill looks just like them.
- *C. The size.* IBKR's count at the close before the ex-date, or on the record date: say which one fitted. That count x the dollars a
  share, over the price. Any name recorded with `--price`: read the price yourself in the saved copy of the fund's page or filing. STK at the price
  of the filed rule: check the five conditions yourself, the price before you look at the owner's, and the agreement to four decimals; the
  command checks only to half a share. IBKR's
  difference has to agree to the share: a fraction, less than half a share from the exact count; whole shares, the exact count without its
  fraction (100 x 13.2298 / 39.09 = 33.8445: 33.8445 or 33, never 34 or 34.8445). STK recorded with `--unpublished`: check the exception's
  three conditions yourself, (b) for 100 held is 25.7790 to 33.8445 shares, or 25 to 33 whole ones, and look for the price once more. RVT
  and RMT without `--price`: the count x the dollars over the difference is between 13.60 and 16.62 for RVT, 9.72 and 11.88 for RMT, and one
  share more may fit when the shares are whole. The dollars and the ex-date are in the saved notices, `desk/twin/notices/2026-12-24/`.
- *Assumed, not excluded,* for a name without `--price`, unless there was no order in it on E or later: that no order filled again after the
  evening's read at 17:45. Such a fill is in no line, and A, B and C pass with it. It can be as large as the orders in the name on E and
  later. Work the figure out yourself, and say it.
- *Answer* CONFIRMED only if A, B and C pass for every name; otherwise NOT CONFIRMED, with the line that fails.

*Step 6: is this commit the installed release, the reviewed fallback and the day's entry, and nothing else?* In `~/$N`, with `$I` read by
you on the VM (`git -C $TW describe --tags`), `$R` from the review and `$C` from the owner:
```bash
git diff --name-only $I $C                # step 2's six files and ops/twin/residues.json, or after a first release only the two of step 3
git merge-base --is-ancestor $R $C && git diff --quiet $R $C -- $(git diff --name-only $R~1 $R | grep -v -e RUNBOOK -e 'distributions.json') && echo AS REVIEWED
X=$(git diff --name-only $I $C | grep -vxF -e "$(git diff --name-only $R~1 $R)" -e ops/twin/residues.json); echo "OUTSIDE THE REVIEW: ${X:-nothing}"
git diff $R $C -- docs/RUNBOOK.md      # nothing, or only the text reviewed and recorded by hash in desk/DECISIONS.md
git diff $I $C -- ops/twin/residues.json      # one entry for each name CONFIRMED, with that figure, and nothing else
git log -1 --format=%H $C; head -2 ~/$N.tests; tail -1 ~/$N.tests; lim 120 gh pr checks $N      # `lim` as in step 2
```
GO needs: only those files; `AS REVIEWED` and `OUTSIDE THE REVIEW: nothing`, both; the count that step 4 CONFIRMED; `pytest exit 0`, in an
output that begins with `$C` and no changed file; and GitHub's `checks` passed, or a conflict with `main`
as the reason that there are none. GitHub tests the branch merged with `main`, not this commit.

**A correction: a second difference in a stock that is already recorded (TY today).** The hold rule never carries a recorded stock, so every
book is stopped, with the switch on too, and clock A holds. Say IBKR paid cash for the fraction. Made up: `PROBE OFF THE LEDGER TY: IBKR
47.0, recorded +7.9074, the ledger +40, difference -0.9074`, with a `PROBE FAIL`; the word `recorded` is the sign.
The same steps, with these changes. *Step 3:* the new extra is IBKR's figure less the ledger's, all of it (47 - 40 = 7), which is also the old
extra plus the difference (7.9074 - 0.9074). Take the old entry out, which prints it, and let the command write it again with the same terms:
```bash
python3 - TY <<'EOF'
import json, sys
p, s = "ops/twin/residues.json", sys.argv[1]
doc = json.load(open(p))
print(json.dumps({s: doc["stock_distributions"].pop(s)}, indent=2))
open(p, "w").write(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
EOF
python3 -m ops.record_stock_distribution --symbol TY --ibkr 47 --ledger 40 --shares 7 --held 100 --amount 2.3050 --price 29.15 --since 2026-12-23 --slug "<the old entry's>" --action "<the old entry's, without our counts; corrected on <date>: what IBKR did>" --ruling "$RULING"
```
`--held` is the count at the ex-date, as in the old entry; for STK, RVT and RMT the terms are the prepared file's, and STK's `--price` the
published one, or the filed rule's under its five conditions. **A `REFUSED` means that it is not this payment corrected,** but another one or an order filled twice: it needs its own
decision. If the new extra is 0, IBKR no longer holds the shares: take the entry out, run no command, and the stock trades again. Before the
commit, for TY, delete `test_the_shipped_file_records_ty_at_the_extra_ibkr_shows` in `quantt/twin/tests/test_residues.py`, which is about
the old figure. *Steps 4 and 6:* the script with `TY`; `residues.json` and that test change, beside what step 2 brought in, so `OUTSIDE THE REVIEW` names
that one test file.

**If the evening before was not booked,** the probe says `CANNOT COMPARE with the ledger: the session(s) of <day> sent orders and the verify
has not booked them`. Read why.
- *Something else stopped it* (the Gateway, a missing close): settle that, `run_twin.sh ... verify --date <day>`, probe, then step 1.
- *The arrival stopped it* (the verify names the stock): it cannot be booked before the record is on the clone. **Begin by 14:05:** no
  book decides until the day is booked, and the last time they try is 15:00. In steps 7 and 8 the probe passes with this one `CANNOT
  COMPARE` line. In step 8, after the move and before 15:00: delete `<day>/UNBOOKED.json`, run `run_twin.sh ... verify --date <day>`,
  probe again, now without that line, and run `send --dry` once the books have decided. If one name came that evening and another in the
  night, the saved rows have only the first: make two releases, the first with that name alone.

**If STK came WHOLE, between the send and the evening's verify,** the verify put it in quarantine: the probe has no line for it, only the
board's `quarantine` line, a FAIL. The books that hold STK are held, and the quarantine ends only at the verify after the record, a day
late. (RVT and RMT are held apart, whole or not.) Without the published price, and the filed rule does not serve here, it is not recorded: no probe shows the count, so (c) cannot be
met. Clock B. In step 8, after the move, take the entry out; C4 decides again at the next hour or half hour, and `send --dry` comes after
that. The go of step 9 has to name this too. The command refuses if an execution was held back with the name, which a person settles first
(§9.7):
```bash
sudo -u quantt python3 -I - STK <<'EOF'
import json, os, sys
from pathlib import Path
p, s = Path("/home/quantt/quantt_state/twin/quarantine.json"), sys.argv[1]
doc = json.loads(p.read_text())
if s not in doc["symbols"]: sys.exit(f"REFUSED: {s} is not in quarantine")
if doc["symbols"][s].get("held_back_executions"): sys.exit(f"REFUSED: executions in {s} were held back")
del doc["symbols"][s]
new = p.with_name(p.name + ".new")
new.write_text(json.dumps(doc, indent=2))
os.replace(new, p)
print("taken out:", s, "| still in quarantine:", sorted(doc["symbols"]) or "none")
EOF
```

**If the twin also ordered the name on the evening it arrived,** the verify can hold those executions back with it. The ledger then lacks them
and the command refuses (`the ledger may lack an execution`). A person settles that first (§9.7).

**Why it is done this way, and what else to know.**
- *What allows it:* the main lead's ruling of 2026-12-24 (`desk/DECISIONS.md`; paper only), one payment for each name, until 2027-01-08; the
  command refuses after that day. Its five conditions are steps 1, 2, 3, 4 and 9. No order filled twice is met with a late second fill
  assumed, not excluded, if the entry states its size and step 11 is done; with the published price it is excluded, because one share off
  is refused.
- *How long a name can be carried:* the announcement explains the difference until 2027-02-12, 45 days after the pay date; from the next day
  RVT and RMT count as unexplained, and two of those stop every book. STK is unexplained from the first day: it has no entry among the
  announced payments, because its notice gives no price and no pricing date (§9.7).
- *Recording takes the hold's protection away:* the twin then expects exactly the ledger's count plus the extra, and any other figure stops
  every book, with the switch on too. A name that is carried stays out of the file, even when another one goes in.
- *Why clock B waits for the morning:* the go is on a list. The core and C4 decide from 22:00, the events book at 09:45 (its 15:20 run saved
  the list within two minutes on every day of December), so the day's list is whole from about 09:50. From there step 8 takes 5 minutes, the
  go 10, and it is on by about 10:10, long before the first send slot at 15:30. Until then the twin sends for the other books as it did.
- *Why the events book's planning timer is stopped:* the book decides again at 10:15, 10:45, 11:15, 11:45, 12:15 and 15:20, with the day's
  short-sale flags, and an armed twin would send that list, not the one with the GO. A precaution: over 19 sessions the later runs never
  changed the plan. The order is: the book has decided, stop the timer, make the list, ask for the GO, compare the plans' hashes before
  the first send slot, start the timer again after the close. Stop it before the list is made, never after the GO; start it again without a
  GO too, or the book has no plan the next day. If a run was missed, the start makes it at once: it is REFUSED, because the send window has
  opened, writes no plan, and its service shows as failed until 09:45.
- *The minutes.* From 14:20: steps 1 to 3 until 14:26; the checker, with the suite beside it, until 14:36; the push and GitHub until 14:46;
  the release check until 14:49; step 7 until 14:53; step 8 until 14:58; the go until 15:08; on at 15:09, ten minutes before the last
  moment. Measured: the suite 10 minutes, with another one beside it; GitHub's `checks` 4.4 to 8.5 minutes, half of them
  under 6.6 (53 runs to 2026-12-24); the laptop's commands 1 to 3 seconds. The rest is estimated: write down the real ones. The probe, the dry send and the verify stop by themselves after
  10 minutes. A line that `lim` or `timeout` stops is tried once more; if it fails again, the step has failed. **No step opens a web page.**
- *Why a branch from the installed tag:* `main` moves on every day. So the difference from what is installed is always the reviewed fallback
  and the day's entry. Moving the clone needs only a `release-` tag on GitHub, not a commit on `main`.
- *A fraction, "to the share":* no notice says what becomes of one. IBKR may show it, as it did TY's, or whole shares, with cash for it. An
  order is whole shares, so one filled again is at least a share off, and refused in both. So are whole shares rounded UP: they look the
  same.
- **While a name is recorded no order goes in it,** whatever a plan wants. To trade the name, or sell the extra, is a ruling (§9.7).

### 9.11 The machine turns the twin's paper sending on and off (built 2026-12-29; NOT INSTALLED)

**What it is.** Three jobs on the VM, so that a session needs no laptop. The one that can turn sending on
acts since the ruling of 2026-12-29 (`ops/twin/switch.json`, mode `act`; mode `record` only writes down what it would do).

| job | when, New York | what it does |
|---|---|---|
| `quantt-twin-switch-off` | 16:05 Mon-Fri | `DRY_RUN=1` in the send's unit, and proof that systemd has it loaded |
| `quantt-twin-switch-boot` | every start of the machine, before the send's timer | the same; if it fails, the send's timer does not start |
| `quantt-twin-switch` | 13:00, 14:00, 15:24 Mon-Fri | every check in `quantt/deploy/vm/twin_switch.py`; one that fails or cannot be read means off |

**To stop sending and keep it stopped, a person makes one file.** It wins over every setting, at the send itself too:

```bash
sudo touch /etc/quantt-twin/PERSON_SAYS_OFF      # off until a person removes it; no program does
sudo rm /etc/quantt-twin/PERSON_SAYS_OFF         # allows sending again; it does not turn it on
```

It stops a send that has not begun. A send already placing its orders is not cut short, and orders already at IBKR
stay (§9.6). The folder exists once the switch-off is installed; the twin must be at a release that has this section.
`DRY_RUN=1` still stops sending at once (order-path rule 4), but it is also how sending rests between sessions. Set by
hand after the job turned sending on, it holds for that day, and so does the switch-off run by hand; set before, the
job cannot know a person meant it.

**Install** (sudo, outside 12:20-14:10 and 15:20-16:10 on a weekday; the installer refuses inside). Both clones first
move to the release that has it: the books' installer refuses beside units it does not know.
```bash
TW=/home/quantt/prod/quantt-twin
sudo sh $TW/quantt/deploy/install_twin_switch.sh off --tree $TW
sudo sh $TW/quantt/deploy/install_twin_switch.sh on --tree $TW --python /home/quantt/venv-twin/bin/python
```
After `off`, on a day when nothing is meant to send, run it once, or the health board's "send off" line fails until the next
weekday's 16:05: `sudo systemctl start quantt-twin-switch-off.service`.
`off` can go in alone, first. **From then on a send armed by hand is off again at 16:05 and after every restart, so
each session has to be armed.** `on` refuses until `off` is in. A new release of these files is in force only after
the installer is run again: root runs its own copies in `/opt/quantt-twin-switch`, never a file quantt owns.

**The approval reaches the machine as a file only root can write**, under the approver's own name for it, `_2` and
later included. All of the session's files go, a NO-GO too: a gap in the numbers refuses. **One NO-GO ends the day:** the switch
turns sending off and no later GO turns it on again. It also refuses a list of more than `max_orders` orders (root's copy of
`ops/twin/ask.json`), and one whose count it cannot read.
```bash
sudo install -o root -g root -m 600 2027-01-08_twin.md /var/lib/quantt-twin-switch/approvals/2027-01-08_twin.md
```
Who carries it there without a laptop: §9.12.

**Read it.** `sudo tail /var/log/quantt-twin/switch.record`, one line a run: the time, the result
(`WOULD-TURN-ON`, `WOULD-STAY-OFF`; when it acts, `ON`, `OFF`, `NOT-SHOWN-OFF`), and every reason. `TIMER-STOPPED`
from the switch-off means that `DRY_RUN=1` could not be proved, so it stopped the send's timer: read the unit and see
that `/run/quantt-twin/ibkr.env` is one line, then `sudo systemctl start quantt-twin-send.timer`. The health board's
"send off" line fails when sending is on after the close or the switch-off did not run.

**What it does not cover.** A day that closes at 13:00, whose sends are at 12:30 to 12:40: sending stays off. A real
account: the job knows one port, the paper one. **Making it act** takes the team lead's ruling, a release that changes
`ops/twin/switch.json` and `on` run again.

*To take it out:* `sudo sh $TW/quantt/deploy/install_twin_switch.sh uninstall`. It turns sending off first.

### 9.12 The daily check asks and answers without a laptop (built 2026-12-29; NOT INSTALLED)

**What it is.** The machine writes down today's order list and what explains it, and leaves that question in a private
repository, `switch-mail`. A scheduled check runs elsewhere at 13:12 and 14:12, answers it there, and the machine files
the verdict where §9.11's switch reads it. It asks since the ruling of 2026-12-29 (`ops/twin/ask.json`, mode `call`; mode
`write` makes the question, keeps it here and asks nobody). What an answer proves: `quantt/deploy/vm/twin_seal.py`.
**Whoever can read `switch-mail` could make a GO.** It could only release the machine's own list to the paper account. The
repository has no other use, and is never shared. The check answers one question only: today's, asked in the last 20
minutes. Both schedules are in New York time, so the change of the clocks on 14 March moves neither.

| job | when, New York | what it does |
|---|---|---|
| `quantt-twin-ask` | 13:05, 14:05 Mon-Fri | one question about the list the send would make now; the second only after no answer, or a GO for a list that changed |
| `quantt-twin-look` | every 5 minutes 13:10-15:15, and 15:23 | reads the answers and files a genuine one; any NO-GO ends the day |

**Install** (after §9.11's `on` from the same release, at its hours): `sudo sh $TW/quantt/deploy/install_twin_switch.sh ask
--tree $TW --python /home/quantt/venv-twin/bin/python`. `on` run again replaces the switch only; run `ask` after it.

**Read it.** `sudo tail /var/log/quantt-twin/switch.record`, jobs `ask` and `look`. In mode `write` each packet is in
`/var/lib/quantt-twin-switch/questions/packet_<date>_<n>.json`: names and share counts, so it stays on the machine.
A failed question or a day with no answer leaves the unit failed, which the health board shows.

**At the other end** the check follows `docs/DAILY_CHECK_RUN.md`: the approver opens the question with `python3 -m ops.twin.judge_packet` in a clone of this
repository at the installed tag. That program refuses a GO while the list does not add up, whatever the approver thinks.

**Before mode `call`** (ruled for the paper account on 2026-12-29, `docs/SYSTEM.md` §5): the set-up below; a rehearsal
that comes back genuine; and proof that no other machine is armed for this account, which the packet cannot
see. **Paper only.** Real money needs another design.

**The set-up for mode `call`.** There is no token and no vault entry.
1. The private repository that `ask.json` names, in the team lead's account.
2. `sudo sh $TW/quantt/deploy/install_twin_switch.sh mail-key` makes the machine's key once and prints its public half,
   which goes on that repository as a deploy key with write access.
3. A scheduled task (`CRON_TZ=America/New_York 12 13,14 * * 1-5`), each run in a new session, told to follow
   `docs/DAILY_CHECK_RUN.md`.
4. The `ask` step, from the release with mode `call`.
5. With the market closed, never 12:55 to 16:15 on a weekday, the rehearsal: `sudo python3 -I -B
   /opt/quantt-twin-switch/twin_ask.py rehearse --tree $TW --python /home/quantt/venv-twin/bin/python --session <the last
   session> --sha <its last dry send's plan_sha>`. A task scheduled for within 15 minutes after it, not one started by hand, does the check
   with `--rehearsal`; then the same command with
   `rehearsed`. **It passes only if** that says `GENUINE` and `NO-GO`, the answer came within 40 minutes, and `failed` in the check's totals file
   (`desk/approvals/<session>_twin_totals_*.json`) holds one line, the one about time. It files nothing.

**While the switch acts, the way round it is a file, not `sed`.** At 13:00, 14:00 and 15:24 it turns sending off unless a
GO for this very list is filed. So when no answer has come by 14:45, `order-approver` judges from the laptop as before, and
its GO or NO-GO is filed by hand before 15:23 (the approvals command in §9.11); the switch at 15:24 still does the arming. **The switch
keeps sending off, whoever filed the GO,** when the list has more than `max_orders` orders (`ops/twin/ask.json`; above it a person
decides) and when any NO-GO is filed for the day. Nobody arms the send from the laptop. **To go back to the laptop for good:** `install_twin_switch.sh uninstall`.

**Every verdict of the day is in two places:** on `main` of `quantt-research`, the one shared record, and on the machine, a GO
and a NO-GO alike. One made by hand is pushed there and filed here (§9.11's approvals command) under the same name.

**After a NO-GO that will repeat** (the last sent session did not agree with IBKR, or was booked by hand), the check gives the
same NO-GO every day. Once a NO-GO is filed for a day, no GO by any route replaces it that day. An unexplained difference is
never grounds for a GO. The way out loosens nothing:
1. The same evening a person finds the cause and repairs the record (§9.7). Then `sudo sh $TW/quantt/deploy/install_twin_switch.sh uninstall`.
2. The next session goes the old way, with the laptop open: `order-approver` judges by hand, on its own judgement, and the send
   is armed only on its GO.
3. Once that session is booked and agrees with IBKR, `off`, `on` and `ask` are installed again, from the installed release.

**A send that was killed before it wrote `send.json`** stops the question itself, for the next ten sent sessions, and it never
clears itself. Before step 1:
1. In TWS or the Gateway (§9.5), a person counts that day's orders that IBKR has: filled, part filled, or cancelled at the close, and
   none that it rejected. Compare each with `<day>/STARTED`. An order that is not in it, or twice: stop, and tell the team lead.
2. The evening's verify has to book the day. If it does not, §9.7 comes first. Its verdict stays FAIL: the send did not finish.
3. `sudo sh $TW/quantt/deploy/vm/run_twin.sh --tree $TW --python /home/quantt/venv-twin/bin/python killed-send --session
   <YYYY-MM-DD> --reached <the count>`. It refuses a count that is not the machine's own, and then nothing is recorded: tell the team lead.

Then the three steps above, in full. The record only lets the question be asked again: that day still counts as one that did not agree.

**If the rehearsal fails,** run `uninstall` the same evening, so that the next session goes the old way.

## Open questions (for the TL)

1. **Timezone:** set this Mac to `America/New_York`, or accept `America/Toronto`
   through the installer's equivalence check? (Section 0.1.)
2. ~~**Halt files inside the prod clone** are not gitignored.~~ **Closed
   (corrected 2026-10-07):** `.gitignore` has ignored `/ops/HALT*.md`,
   `/ops/halts/` and `/ops/heartbeat.json` since commit `23eb7bc`
   (2026-09-28). The runner reads the halt at run time, so ignoring the files
   cannot let a standing halt be skipped. This item was stale from that commit on.
3. **Key file location** (section 0.2): keep `config/.env` in `~/Downloads`
   (unproven under launchd) or move it to `~/.config/quantt/`?
