# QUANTT — the system

**The one document that says what this book is, how it runs, and what we know
about it.** Written 2026-09-13; rewritten for the move to Alpaca and the clean
slate on 2026-09-28 (the documents it replaced are at tag `pre-clean-slate`).

**It holds no figures that move.** Where a number matters, this document names
the command that produces it. Run the command. The only figures written here
are decisions (which carry a date and a decider) and a few observations that
are labelled `[V]` verified, `[S]` sourced but not re-read, or `[U]` uncertain,
each with a date and the note it came from. Why: every number this repo wrote
into prose about its own state was contradicted by another document within
days — the arm rate existed as four different fractions at once.

`docs/INDEX.md` lists which document owns which question. `CLAUDE.md` holds the
rules. `docs/ROADMAP.md` is the plan to prod. `docs/HISTORY.md` says what existed
before the clean slate; git (tag `pre-clean-slate`) holds it, as provenance, never
authority.

---

## 0. How to know anything

**Order of authority**, highest first. When two sources disagree, the higher one
is right and the lower one is a defect to fix — do not average them and do not
pick one silently.

1. **The broker** — what is resting, what executed, what is held.
2. **The frozen spec**, `ops/specs/cef_discount.frozen.json` — every live
   parameter. Prose about parameters is always downstream of it.
3. **A measuring command, run now** — `python3 -m ops.orient` first.
4. **This document** — the shape of the system and the standing decisions.
5. **A dated results note** in `results/` — true as of its date, by its method.
6. **Git history** (tag `pre-clean-slate`) — provenance only.

**Which artifact answers which question.** Keyed by question, not by quantity,
because most contradictions in this repo's history were two artifacts
answering different questions.

| question | authoritative artifact |
|---|---|
| Where am I, what is the spec, what do the Alpaca accounts and the IBKR twin look like? | `python3 -m ops.orient` (its IBKR TWIN section reads the twin on the VM: the Gateway's login, the last send and verify) |
| Is anything trading, and from where? | `python3 -m ops.orient` PROD and IBKR TWIN: which machine is prod, at which tag, and whether each book and the twin are armed, measured each run. The SessionStart banner and status line read the same measurement (`ops/prod_state.py`). |
| What is held, resting or executed at the broker? | From the session of 2026-12-02, the one IBKR paper account the IBKR twin trades every book in (§4.1): the twin's verify reconciles its ledger with IBKR's positions and executions each session, and a book's share of the account is its slugs in that ledger (`cef`, `c4`, `events/<sleeve>`). Until 2026-12-01, the Alpaca paper account for that book — `python3 -m quantt.broker.alpaca_probe` (read-only snapshot, one account per book), which still reads what those accounts hold. The broker is the fact. |
| Is a name tradable / shortable / hard-to-borrow at Alpaca? | The probe snapshot's `assets`, dated — `borrow_status` changes daily. Alpaca stays the books' market-data source after the switch to IBKR, the shortable flags included (§4.1) |
| What is a book's P&L of record, and what does the public site show? | The book's `eod_equity.csv` on the VM, read by orient PNL: Alpaca's end-of-day history up to 2026-12-01, the IBKR twin's ledger at the official close from 2026-12-02, the change of source dated in `eod_equity_sources.json` (§4.1). The site shows that record (`dashboard/README.md`) |
| What did the IBKR-era book (to 2026-09-28) hold, send and fill? | History only, at tag `pre-clean-slate`: `pre-clean-slate:_archive/prod_state_2026-09-28/` and `pre-clean-slate:results/ops/ALPACA_MIGRATION_MANIFEST_2026-09-28.md` §7 |
| What are the live parameters? | orient SPEC, which reads the frozen spec through `scripts/cef/spec.py` |
| Gross / net Sharpe and turnover of the live policy? | `python3 scripts/cef/band_frontier.py`, re-run |
| IC, persistence, PCA, ADV, vol scalar? | `python3 scripts/cef/plan_diagnostics.py`, re-run |
| How many trials have been spent? | `docs/RESEARCH_STATE.md` counter table (not its prose); orient TRIALS derives the deflated-Sharpe bar |
| How many tests pass? | `python3 -m pytest`, run now. Never quote a stored count. |
| What is left to do (the Alpaca build, the move to IBKR paper, the standard)? | `docs/ROADMAP.md` |
| Is an external claim verified? | `docs/REFERENCES.md` |
| Do the documents still say true things? | `python3 -m ops.doc_audit` |

---

## 1. What we trade

> **2026-11-09 (team lead, §5): this section describes the core CEF sleeve.** Scope is now open and the
> CEF book is one sleeve among those the desk is building toward one combined book (`docs/MISSION.md`).

A **systematic credit closed-end-fund discount-reversion book** whose
orders go out on a schedule. It ran on an IBKR paper account until 2026-09-28
and traded on Alpaca paper from 2026-09-29 to 2026-12-01. From the session of
2026-12-02 its orders go to IBKR paper again, as MOC orders sent by the IBKR twin,
which nets it with C4 and the events book in one paper account (§4.1; team lead,
2026-11-30 and 2026-12-01, §5). Capital and universe are in the frozen spec.
**Mandate** (§5): on paper now, with **real capital planned** (team lead,
2026-10-09); judged on absolute return under a vol cap.

**The trade.** A closed-end fund publishes a net asset value daily and its
shares trade at whatever the market pays. Buy funds unusually cheap against
*their own* discount history, short the ones unusually rich, in equal dollars.

**Why it is not arbitraged away.** A CEF has a fixed share count and no
authorised participants. Nothing creates or redeems shares against the basket,
so no mechanism drags price back to NAV. The mechanisms, who is on the other
side and why they stay there: `docs/BRIEF.md` §2. How the
instruments actually trade — NAV timing, ex-distribution arithmetic, the
closing auction, the short side, corporate events: `docs/BRIEF.md` §3.

**Signal.** For fund *i* on day *t*, discount `d = 100·(P − N)/N`; z-score it
against that fund's own rolling mean and standard deviation, both **shifted one
day** (point-in-time), clipped. Window: orient SPEC `z_window`. It was once
changed to the argmax of a swept column, failed out of sample hours later, and
was reverted — the project's most instructive event.

**Weights.** Cross-sectionally demeaned z, negated, scaled to unit gross, times
a volatility scalar (`vol_target_annual` from the spec over trailing realised
vol, clipped). Three consequences:

- **Cross-sectional, not absolute** — a fund is cheap relative to today's mean
  z, which makes the book dollar-neutral by construction.
- **Ranked against its own history, not peers** — ranking on the raw discount
  would be a permanent long-muni bet dressed as a signal.
- **Volatility-targeted, measured not assumed** — the strategy is best in calm
  markets; a constant-notional book takes its worst losses when each unit of
  risk pays least.

Code: `src/deploy/sleeves/cef_discount.py` **is** the strategy.

**Trading policy: a no-trade band** (since 2026-09-06). The signal is recomputed
every session; a position is left alone unless it is more than `band_width`
(orient SPEC) from target, then traded back to the **band edge, not to target**
— the proportional-cost optimum (Constantinides 1986; Davis & Norman 1990). The
width was derived from a cube-root law, not swept. `rebalance_days` is inert
while `band_width` is set; deleting `band_width` restores the previous calendar
policy exactly, which is the revert path (the v5 spec file itself is at tag
`pre-clean-slate`, `pre-clean-slate:_archive/ops/_archive/cef_discount.v5.20260731.frozen.json`).
Pre-registration: `results/cef/PREREG_BAND_2026-09-06.md`.

**Execution: MOC, and `shift(2)`.** Decide at *t*, fill in the closing auction
of *t+1*, earn the *t+2* return. Every backtest must reproduce that;
`evaluate()` in `scripts/cef/band_frontier.py` is the canonical implementation,
and `EXEC_LAG` in `scripts/cef/validate.py` is asserted at runtime. Why MOC and
not a market order: `CLAUDE.md`, order-path rule 3. Neither paper account runs the
closing auction. At Alpaca the book sent market orders minutes before the close
under rule 3's paper exception (`late_market`, 2026-09-29), which covered the
Alpaca books only and applied until 2026-12-01. From 2026-12-02 the twin sends
MOC to IBKR paper, which filled the twin's MOC orders of 2026-11-30 from the quote
between 15:59:30 and 16:04:25 [V: `EVIDENCE_LOG` E-2026-11-30-67]. A live account
is where an MOC order reaches the real auction.

**Universe and holdouts.** The deployed names are the spec's `universe`;
`data/cef/cef_universe.csv` holds the wider set. Two holdouts are sealed until
a pre-registered test opens them (research agents may re-open one, each look counted
and labelled; the holdout ceremony itself was dropped on 2026-11-09, §5.8): **the untouched CEFs** outside the deployed universe (trading any of
them consumes the set), and **a 2023-01-01 time holdout** on every fit.

---

## 2. What is established, what is conditional, what is unknown

Keeping these apart is the most important discipline here. Each claim names
the command or note that settles it. **Before quoting one, check `results/` for
a later note** — this section records the state as of its date.

### Established

| claim | settle it with |
|---|---|
| The discount signal has a real, persistent IC at the traded horizon, present across sub-periods **on the wide 17-name set without the ADV filter** (−0.078, t −11.1, 2005–22; the −0.074 quoted elsewhere). *Corrected 2026-10-11 (team lead): this row read as if it held for the book. It does not; see the deployed signal under "Measured but conditional".* | `python3 scripts/cef/plan_diagnostics.py`; `python3 scripts/cef/w4_artifacts.py`; `pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md` |
| It is not credit beta, not one name, not reversal | `pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md` |
| The **retired calendar policy fails** the validation battery at an obtainable price (`shift(2)`): deflated Sharpe FAIL at every trial count tried | `python3 scripts/cef/validate.py --trials <CEF counter>`; `pre-clean-slate:results/cef/EXECUTION_CONVENTION_2026-09-10.md` |
| The sealed CEF holdout was opened and its recorded verdict is **FAIL** on net Sharpe; its gross figure is not out-of-sample evidence | `pre-clean-slate:results/cef/HOLDOUT_OPENED.json` |
| The book is not short volatility in a sense that gives a hedging option a job; credit gamma is not timeable by any declared conditioner | `pre-clean-slate:results/cef/STRESS_BETA_2026-09-11.md`; `pre-clean-slate:results/gamma/CONDITIONERS_2026-09-13.md` |

### Measured but conditional

- **The signal the book actually trades is much weaker than the wide set's**
  (W4, 2026-10-11, `results/cef/W4_ARTIFACTS_2026-10-11.md`,
  `python3 scripts/cef/w4_artifacts.py`; panels to 2022-12-30 only). The 13
  deployed names with the ADV filter: IC **−0.033 (t −1.68)** on 523
  non-overlapping dates from 2013-06, significant in no single era; half the
  summed IC sits on December–January signal dates. Its P&L is stronger than its
  rank IC (factor alpha t 2.94 daily on FF5 + momentum, every |β| ≤ 0.021; 3.22 monthly with Pástor–Stambaugh), and none of bounce, stale
  NAV, distributions, ex-dates or crises explains more than about 7% of it.
- **The band's net Sharpe and turnover** come from the correct harness but have
  **never been walk-forwarded, bootstrapped or deflated** — nothing in this repo
  tests the traded policy out of sample (2026-09-13 [S], `CLAUDE.md`). That is
  the largest open research gap.
- **Borrow drag** was first charged from one day of fees; the daily fee history
  (`data/cef/cef_borrow_history.parquet`) shows much higher historical borrow on
  some names, so any net-of-borrow figure computed on one day's fees is suspect
  until re-measured. `pre-clean-slate:results/cef/BORROW_NOTE_2026-09-06.md`, `docs/BRIEF.md` H4.

### Unknown, and the unknowns dominate

- **What execution actually costs.** Very few broker-confirmed MOC sessions
  exist (all IBKR, now deleted); the standard error is too wide to act on. Alpaca
  paper fills MOC at the quote rather than in the auction [V: staff forum post,
  2026-09-28], so its paper fills cannot settle this either. Nor can IBKR
  paper's, where the books trade from 2026-12-02: it fills MOC from the quote too
  (§1), so only a live account's fills will.
- **Whether the paper record means anything.** The pre-epoch ledger booked
  fills for sessions the account never made; only broker-confirmed fills count.
  The IBKR record ended on 2026-09-28 with 34 flatten orders left unacknowledged
  and the account's final state unknown by decision; the Alpaca book started a new
  track record on 2026-09-29. From 2026-12-02 each book's record continues from the
  IBKR twin's ledger at the official close: the level of equity changes at the
  switch, the daily P&L does not (`docs/RUNBOOK.md` §8.16, step 6).
- **Survivorship.** The panel holds only funds alive today; every CEF that
  closed or merged is absent. The bias is upward and unmeasured.

---

## 3. What binds

The book earns through one relation, Grinold's fundamental law in the Clarke,
de Silva & Thorley (2002) form: **IR ≈ IC · TC · √BR**. Derivation and the three
meanings of "finding alpha": `docs/BRIEF.md` §1.

- **IC** is good, and sharpening it has repeatedly been the least productive
  work.
- **TC, the transfer coefficient** — how much of the ideal book survives costs,
  borrow, availability, rounding and missed sessions — is low. Measure it as net
  ÷ gross from `band_frontier.py` with borrow charged.
- **BR, breadth** — the book holds many names but most of its variance is one
  factor, municipal CEFs against taxable ones, so its effective breadth is a
  small fraction of its name count. Measure on today's weights (the IBKR-era
  dashboard's `/api/factors` did this; it was deleted and has no replacement yet).
- **Uptime** — a session that does not arm earns nothing. On IBKR, before
  2026-09-28, the book armed on a small minority of eligible sessions (session logs
  at tag `pre-clean-slate`); the Alpaca runner must measure its own from day one,
  and so must the IBKR twin from 2026-12-02, where a logged-out Gateway is a missed
  session (orient IBKR TWIN; §5, 2026-11-25, "No phone").

**Work that raises TC or uptime beats work that sharpens IC, every time.**

---

## 4. How it runs

**Rewritten 2026-09-28.** The IBKR-era description — prod worktree and
promotion, launchd sessions, the shared account, halts, verification — is at tag
`pre-clean-slate` (`pre-clean-slate:_archive/docs/SYSTEM_2026-09-28.md` §4). None of it runs any more.
The IBKR twin that sends the books' orders from 2026-12-02 (§4.1) is a new build on
IBKR paper (2026-11-25), not that system revived.

### 4.1 Where things are

*Updated 2026-10-08: this list said "nothing trades" and "prod does not exist
yet", both true when written on 2026-09-28 and false from 2026-09-29.*
*Updated 2026-12-01: this list said "the book trades on Alpaca paper", true until
2026-12-01; the team lead switched every paper book to the IBKR twin from the
session of 2026-12-02 (§5, 2026-11-30 and 2026-12-01; `EVIDENCE_LOG` E-2026-12-01-60).*

- **The books decide on the VM and, from the session of 2026-12-02, trade on IBKR
  paper through the IBKR twin** (`docs/RUNBOOK.md` §8.16). Three paper books run:
  the core (`cef`), C4 (`c4`) and the eight-sleeve events book (`events`). Each
  decides from a prod clone of this repository at a release tag. The first armed
  session was 2026-09-29, on Alpaca paper from the laptop under launchd; on
  2026-10-08 prod moved to an Azure VM under systemd (§5, `docs/RUNBOOK.md` §8).
  Until 2026-12-01 inclusive each book sent its own orders to its own Alpaca paper
  account, and from 2026-11-27 the twin traded the same plans alongside them in
  IBKR paper (§5, 2026-11-26). **Which machine is prod now, at which tag, and
  whether each book and the twin are armed: `python3 -m ops.orient` PROD and IBKR
  TWIN.** It is never written here.
- **The IBKR twin** (`quantt/twin/`, `quantt/broker/ibkr.py`; design
  `docs/RUNNER.md` "The IBKR twin"; operations `docs/RUNBOOK.md` §9) runs on the VM
  from its own clone and release, beside IB Gateway. It trades every book in one
  IBKR paper account, the team lead's, the one the book traded on until 2026-09-28
  (§5, 2026-11-25). It nets the books' targets per symbol into one MOC order (order
  type MOC, time in force DAY), sends from 30 minutes before the close (15:30 New
  York on a full day) and places the last order by 15:46:30 on a full day, and keeps
  a per-book ledger (`quantt/sleeves/ledger.py`) whose slugs are `cef`, `c4` and
  `events/<sleeve>`. Its verify at 17:45 books the fills and reconciles the ledger
  with IBKR's positions; it refuses to send while a session is unbooked or the
  ledger disagrees with IBKR (§5, 2026-11-26).
- **What the switch changes for a book** (`quantt/session/switch.py`;
  `docs/RUNNER.md` "The switch to IBKR"). Each book still decides on the VM as
  before, but sizes from the twin's ledger: its holdings are its slugs' shares, and
  its equity is its capital plus its ledger P&L. The core's and C4's capital is the
  one in their frozen specs; the events book's is `capital_usd` in
  `ops/sleeves/events_sleeves.json`, 170,500 USD at the team lead's ruling of
  2026-11-30, the sum of its eight enabled sleeves' own capital (§5). The book's
  Alpaca send stands down by itself every session (exit 7, `AT_IBKR`). The twin sends
  a book's set only while that book's own send unit is armed (`DRY_RUN=0` with
  `AUTO_ARMED`) and no halt names it, so arming, disarming and halting a book work
  as before and stop it at IBKR.
- **The P&L of record** is each book's `eod_equity.csv` on the VM. Its rows up to
  2026-12-01 are Alpaca's end-of-day portfolio history (team lead, 2026-10-19,
  §5); from 2026-12-02 they are the twin's ledger at the official close, the book's
  capital plus its ledger P&L, written by the book's collector after the twin's
  verify, with the change of source dated in `eod_equity_sources.json`
  (`docs/RUNBOOK.md` §8.16, step 6). **The public site** (`event-driven.quantt.ca`,
  `dashboard/README.md`) shows that record, so it shows IBKR's numbers, not
  Alpaca's (team lead, 2026-11-30, §5). The team lead ruled that its latest-session
  panel reads the twin's records for each book's positions, exposure and fills,
  built in the switch's release ("Yes, same release", §5; `docs/ROADMAP.md` 8.7).
- **The Alpaca paper accounts** keep the positions they held at the switch;
  flattening them is a separate go from the team lead on the order list (§5).
  **Alpaca stays the market-data source** for the books and the twin: the clock and
  calendar, prices and bars, corporate-action announcements and the shortable flags.
- **IBKR was retired on 2026-09-28.** The scheduler's jobs were unloaded, a final
  flatten was sent and then abandoned (the team lead chose not to follow it up),
  and the repo was cut to a clean slate: everything not needed for the Alpaca
  system was deleted (tag `pre-clean-slate`; `docs/HISTORY.md`). `ibkr-final`
  tags the last IBKR-era commit. The twin above is a new build, not that system.
- **The strategy is unchanged in kind**: `src/deploy/sleeves/cef_discount.py` and
  its frozen spec, v7 on Alpaca since 2026-09-28 (§5). `python3 -m ops.orient`
  SPEC gives the live spec id.
- **The run package is `quantt/`**: the broker clients and the Alpaca probe
  (`quantt/broker/`), the session runner (`quantt/session/`, design
  `docs/RUNNER.md`) and its switch to IBKR (`quantt/session/switch.py`), the
  events runner (`quantt/sleeves/`), the IBKR twin (`quantt/twin/`), the nightly
  collector (`quantt/collect/`) and the prod installers (`quantt/deploy/`: launchd
  and systemd).

### 4.2 What the Alpaca system must be

Settled by the team lead on 2026-09-28 (§5) or measured from Alpaca's own
documentation the same day [V unless marked]. The design work is still ahead;
this is the brief it answers to.

*Updated 2026-12-01: this is the brief the Alpaca books were built to, and it
describes how they sent orders until 2026-12-01. From 2026-12-02 no book sends at
Alpaca (§4.1). The IBKR twin's counterparts are in `docs/RUNNER.md` "The IBKR twin":
every book in one IBKR paper account, netted per symbol; MOC with time in force DAY
in place of `cls`; rule 2 through its own guard (`quantt/twin/guard.py`); and a
per-book ledger reconciled with IBKR's positions.*

- **One Alpaca paper account per book**: the CEF book and the b6 equal-weight
  credit benchmark. Alpaca rejects opposite-side orders in one symbol as wash
  trades, so books cannot share an account safely.
- **MOC via `time_in_force=cls`**, whole shares only (fractional orders cannot
  be `cls` or short). Alpaca rejects `cls` entries between 15:50 and 19:00 ET.
  On paper the Alpaca books sent market `day` orders minutes before the close
  instead, under rule 3's paper exception (`execution.mode = late_market`, team
  lead 2026-09-29), until 2026-12-01. That exception covers the Alpaca accounts
  only; the twin sends MOC (§5, 2026-11-25).
- **Not idempotent.** A runner must refuse to send while a set is already
  headed for an unclosed auction; Alpaca's `client_order_id` is unique only
  among *active* orders.
- **The broker is the fact.** Reconcile from Alpaca's positions, orders and
  account activities, not from a local ledger. The IBKR design's ledger
  desyncs halted all three books in September. At IBKR from 2026-12-02 the books
  share one account, so a book's holdings are its slugs in the twin's ledger,
  checked against IBKR's positions at every send and every verify; the twin refuses
  to send while the two disagree (§5, 2026-11-26).
- **Score both P&Ls on paper.** Alpaca paper fills MOC at the quote [V: staff
  forum post], so record Alpaca's fill as the official record and the P&L at the
  official closing-auction print (`/v2/stocks/auctions`, SIP feed) beside it,
  labelled. Gross P&L only (D19/D20, 2026-09-15). The official Alpaca number is
  its end-of-day portfolio history; a reading taken after the close is a
  labelled snapshot (team lead, 2026-10-19, §5). That history was each book's P&L
  of record until 2026-12-01; from 2026-12-02 the record is the twin's ledger at
  the official close (§4.1).
- **Alerting is dashboard and logs only** (hardening D3/D4, 2026-09-21,
  confirmed 2026-09-28). A monitor will be rebuilt later.

### 4.3 What counts as evidence

**Only broker-confirmed fills** count toward any live statistic. Modelled
sessions are not evidence. On paper the fill price itself is simulated, at Alpaca
(above) and at IBKR (§1), which is why the P&L at the official close is kept beside
the broker's fill. A live account is where an MOC order reaches the real auction.

### 4.4 Setting up, and reference

- Environment and data: `README.md` (setup).
- The plan to prod: `docs/ROADMAP.md`.
- Credentials live in `config/.env`, which is never printed, copied or read by
  an agent (`CLAUDE.md`, order-path rule 5). The IBKR paper login the twin's
  Gateway uses is in the VM's vault, stored there by the team lead; no agent sees
  it (§5, 2026-11-25; `docs/RUNBOOK.md` §9.1).

---

## 5. Standing decisions

**Rewritten 2026-12-23** (team lead: "delete old agents, rulings and other things so we can start fresh with new agents";
by question prompt, "Keep only those in force"). This section holds only the team lead's rulings in force
on that date, by subject, one row each. Nothing was re-decided. Superseded, finished and one-off rulings
were removed; the full dated text of every ruling is at tag `pre-fresh-start-20261223`:

```bash
git show pre-fresh-start-20261223:docs/SYSTEM.md      # section 5 there, by date
```

The two rulings of 2026-12-23 on the twin's records (the two-day change, and TY's distribution paid in shares)
are in full in the same file at `release-20261223-2`.

The date beside a row is the ruling's. Code, specs and other documents cite rulings as "§5, <date>"; where
that date is not below, the ruling is no longer in force and its text is at the tag. **A new ruling on the
same question replaces the row here** and takes its own date; changing a row needs the team lead's name and
a date (§7). A live parameter's value is the frozen spec's or the book file's, never this section's.

### 5.1 What the desk is, and what it is working toward

| subject | in force | date |
|---|---|---|
| Scope | **Open**: any asset class, any style, options and futures included. An event-driven and special-situations desk as well as a systematic one; every hunt also looks for niche verticals. The CEF book is one sleeve | 2026-11-09, 2026-11-11 |
| Depth | **Deeper, not wider.** Start from the economic mechanism (who loses money to us, and why they keep doing it) and take the families already held further before adding new ones | 2026-12-02 |
| What the book is judged on | **Absolute return**: the percentage return on all capital. Any vol target is capped at 20% a year. Risk premia may be sized sleeves; exposures are reported and managed at book level | 2026-09-08, 2026-10-30, 2026-11-09 |
| The portfolio | **Toward one combined alpha model**, shrunk toward equal risk and sized to a risk target the paper record supports. No combined risk budget on paper yet; one is **required before real capital** | 2026-11-09, 2026-11-18, 2026-11-22 |
| Real capital | **Planned, not soon.** The real-money broker waits for Alpaca Canada (re-check its status each quarter); every runner is written broker-neutral | 2026-10-09, 2026-10-28, 2026-11-22 |
| Data | **Free and public only.** No paid options data and no paid auction-imbalance data | 2026-10-12, 2026-11-09, 2026-11-25 |
| The platform | **`docs/STANDARD.md`** covers every book, sleeve, shadow book, collector and report job. It gates platform changes and real money, not ideas; research does not pause for it. CI on the live path: types, a coverage floor, the import boundary | 2026-11-22 |

### 5.2 Orders, arming and releases

| subject | in force | date |
|---|---|---|
| Who releases | **"Agents release; arming is yours."** An agent in the team lead's session runs the release check, merges, tags and installs. Arming or disarming a book, and any order an agent sends, needs the team lead's go in the session after the order list is shown | 2026-11-23 |
| Daily sends | **An armed book sends every decided plan on schedule, with no daily go**: the core and C4, the events book, and the IBKR twin | 2026-10-08, 2026-11-23, 2026-11-26 |
| Merging to `main` | `--admin` only after CI has passed on the pull request's exact head, with `--match-head-commit` | 2026-11-02 |
| Order type | **MOC.** The `late_market` exception covers the Alpaca paper accounts only; the IBKR twin sends MOC | 2026-09-29, 2026-11-25 |
| Schedule | Decide at 22:00 ET, retry every 30 minutes to 01:00, then a morning backstop every 30 minutes from 06:00 to 15:15 ET | 2026-09-29 |
| A rejected order | **Skip that name, send the rest**; the day is a FAIL naming it. If the closing-auction order type itself is rejected: no trade, then ask the team lead | 2026-09-28 |
| An order with no reply (twin) | **"Ask IBKR, then continue."** Look at the open orders once a second from 1 s to 10 s, and once more at 30 s. Listed at any look, the order is live and the batch goes on; never listed, the batch stops. **Never a resend** | 2026-11-29, 2026-11-30 |
| The twin's refusal watch | Counted from placement: 10 s for the closing leg of a change of side and for an opening or added short, 3 s otherwise. A short watch after a late listing was also ruled ("fix late case tonight") | 2026-11-30 |
| HTTP 429 at Alpaca | The client paces the host; a 429 is waited out and looked up before any resend | 2026-11-23 |
| Hard-to-borrow shorts | **Allowed if `shortable`**; a warning in the preview | 2026-09-28 |
| Opening session | Trade to the full target, not the band edge. C4 opens from a flat account at full target | 2026-09-28, 2026-11-03 |
| A missed day | A no-trade day not explained by `DRY_RUN`, arming or a halt is a `MISSED:` FAIL | 2026-10-09 |
| Stress cap | A plan that does not add gross always passes. An adding plan is judged on the lower of planned and live equity, and scaled to fit rather than refused | 2026-10-09, 2026-10-11 |
| Alerts | **Dashboard and logs only**: no phone, no email, for paper and for real money. The report e-mail settings unit is retired | 2026-09-28, 2026-11-22, 2026-11-25, 2026-12-01 |
| Changes to the live system | Known gaps ship together in a planned release, rehearsed on staging and recorded sessions and installed in a morning, never at a window's edge. `python3 -m ops.health_board` is read first each morning | 2026-12-01 |
| How work reaches the VM | Built and tested locally, staged on the VM with `DRY_RUN=1`, then one push | 2026-11-25 |
| VM failure on a trading day | A written procedure, rehearsed on paper each quarter and timed; the stop-everything command rehearsed monthly | 2026-11-22 |
| Review of the order path | Agent review is enough | 2026-11-22 |
| Hosting | An Azure for Students VM in `canadacentral`; no paid resize. If the credit or the 12 free months run out **the book stops**: check the balance, renew yearly | 2026-10-07, 2026-11-25 |

### 5.3 The paper books at IBKR, and the P&L of record

| subject | in force | date |
|---|---|---|
| Where the books trade | **Every paper book trades at IBKR paper from the session of 2026-12-02**, through the twin: the team lead's existing account shared by all three, netted per symbol into one MOC order, with a per-book ledger | 2026-11-25, 2026-11-30 |
| P&L of record | **The twin's ledger at the official close, from zero on 2026-12-02**, on a base of its value at the 2026-12-01 close. The Alpaca history before that is the earlier record, kept and never added. orient and the daily page also print the three books summed; the public site stays per book | 2026-11-30, 2026-12-02 |
| The record to 2026-12-01 | Alpaca's end-of-day portfolio history. The after-close `equity - last_equity` reading is a labelled snapshot, never blended. The events account's record starts 2026-11-20 | 2026-10-19, 2026-11-25 |
| Distributions | A third, distribution-adjusted P&L line sits beside the fill and closing-print P&L, because Alpaca paper credits none | 2026-10-09 |
| Alpaca's role now | **The market-data source.** Its three paper accounts keep their positions until the team lead rules; flattening is a separate go on the order list | 2026-11-30, 2026-12-02 |
| A session with no ledger value | **"Two-day change."** When a missing official close leaves a book unvalued for a session, that session keeps no row and the next row's change runs across it, labelled. Never for a quarantined name, and nothing is guessed | 2026-12-23 |
| Two official closes for one fund-day | Take the later print only if it equals that day's raw daily bar, and name the earlier one; any other case stops | 2026-11-22 |
| The Gateway's login | The paper username, password and account id are in the vault, stored by the team lead; no agent sees them. IBC logs the Gateway in | 2026-11-25 |
| A hung Gateway | A root timer restarts it when its API port stays closed, never in a twin window or beside a twin job, at most three times a day. The three send slots were left out of that release | 2026-12-21 |
| The twin after a failed verify | Stays armed and refuses every later send itself while a session is unbooked or its ledger disagrees with IBKR | 2026-11-26 |
| A corporate action's untradable leftover (PBT.ESC) | Held apart at its recorded quantity, labelled, value unknown; no number is put on it | 2026-12-02, 2026-12-03 |
| A distribution paid in shares (TY) | **Hold back only TY, so every other name trades.** The extra shares are recorded in `ops/twin/residues.json` and taken off IBKR's figure; no order goes in TY while they are recorded, and the events book is not held | 2026-12-23 |
| Account structure for real money | A trading-group account with sub-accounts, through a corporation, is recorded for the go-live proposal | 2026-11-25 |

### 5.4 The core and C4

| subject | in force | date |
|---|---|---|
| Changing them | They may be reworked, retired or folded into a combined book, on paper first; a change reaches the VM as a release | 2026-11-09 |
| Core universe and limits | 13 names (NAD, NEA, NVG and NZF dropped as not shortable at Alpaca); `max_gross_stress` 1.80 under Reg T; `group_cap` off; no minimum trade | 2026-09-28 |
| Sizing | `vol_target_annual` stays 0.06. Core `sizing_multiplier` 1.30, C4 1.26. **Paper only:** the framework's gate on a vol increase is waived on paper and never for real money | 2026-11-01, 2026-11-02 |
| The raise's stops | R1 (drawdown), R2 (120-session return), R3 (60-session vol) per account, re-measured by `results/cef/prereg_voltarget/stops.py`, acted on by the team lead by reverting the multiplier. Core: 10.14%, −3.06%, 12.07% | 2026-11-01, 2026-11-02 |
| The core's cap scaling the book each day | Measured, then "leave it as it is" | 2026-11-19 |
| No-trade band | Both books keep 4.8%. Re-measure C4's on its own fill cost after 21 sessions (from 2026-12-03), and both on live auction impact before real capital | 2026-11-05 |
| Post-then-cross | Not now; re-test after 60 or more sessions of fills | 2026-11-05 |
| C4 | Paper only, its own $100k. Gross cap 1.90, **a stated override** of the 1.80 its frozen margin rule gives. The family-level signal is on (`level_signal`). No CEFConnect for C4. Halt on a fidelity break; reverse below the price-only 5th percentile at 120 sessions or on a drawdown past the fit's worst | 2026-10-19, 2026-10-26, 2026-11-03 |
| C4's market exposure | A fix is researched and shadowed first; the live C4 book is unchanged until the team lead has seen the result | 2026-11-24 |
| Single-name size | Measured in the daily risk report, never capped | 2026-11-08 |
| HALVE and KILL | **Report only on paper**, on the official P&L of record, reading the as-of's own row or else the session before, labelled. C4 uses the core's levels. **On real money they act automatically**: HALVE halves the next plan's gross; KILL sends nothing new until a person re-arms | 2026-10-19, 2026-10-30, 2026-11-22, 2026-11-24 |
| A thin session | The core closes its book when too few names are eligible. The approved alternative, `below_min_names = "trade_eligible"`, is **paper only, never live money**, and starts only from its own activation commit | 2026-11-03 |
| Every eligible z equal | Every name keeps its shares and the plan says why; a zero or missing trailing vol on any other day stops the decide | 2026-11-19 |
| A missing NAV | Hold that fund and trade the rest, for at most two sessions in a row | 2026-10-29 |
| A repeated NAV | Defer the decide through the evening slots; from 06:00 ET on the session date, decide on the panel as it is. No CEFConnect read under `wait` | 2026-11-24, 2026-11-25 |
| Two price or NAV sources disagree | Report only; trade on the panel. Never averaged, never blocking | 2026-09-29 |
| A second NAV source | The team lead is asking Nuveen and Nasdaq Fund Network; no code | 2026-10-29 |

### 5.5 Corporate actions (the core's and C4's gate)

| subject | in force | date |
|---|---|---|
| Mode | **`report`** for both books. `halt` returns only on a later ruling, after the team lead has read what the gate would have refused | 2026-11-24 |
| Which actions, and the windows | A non-dividend action naming a held or targeted name, at decide and again at the send. An acquirer, a reorganisation's allocated leg and a process-date match use the short window `(as-of, session]`; every other role reaches back to when the name's shares were last set | 2026-10-28, 2026-10-29 |
| A malformed row | Skipped and recorded, unless it could concern one of our funds | 2026-10-29 |
| An unresolved row (a missing party symbol) | Blocks only when a well-formed row with the same type and dates would block for a held fund. The team lead clears it with `ca-ack`, matched on its full content | 2026-11-02 |
| An action that never clears | Cleared by the team lead's recorded `ca-ack` of that action only | 2026-10-29 |
| A CUSIP-format party | Checked against our funds' CUSIPs, read at run time; if that cannot be proved the row stays unresolved, never "not ours". No acks unless needed | 2026-11-09 |
| A row with neither a symbol nor a CUSIP | Recorded and shown as INFO in data QA; blocks nothing | 2026-11-24, 2026-11-25 |

### 5.6 The events book

| subject | in force | date |
|---|---|---|
| Capital and gross | 170,500 USD at IBKR, the sum of its eight sleeves' own capital. Gross cap 1.8x; opening orders are scaled to buying power with 3% kept spare, and the day reads WATCH when under half the opening notional was sent. Raising a sleeve above its own capital is a separate ruling | 2026-11-25, 2026-11-30 |
| Sizing the sleeves | **Equal risk per family**; variants of one idea are one family and share its size. `specdiv_wait_small` is capped at $25,000 | 2026-11-16, 2026-11-18 |
| Promotion from shadow to paper | **Ten clean, on-time shadow sessions in a row**: each measured, with the decision that fills on it written on time; a flat day counts. Waived for the first eight sleeves | 2026-11-18, 2026-11-19 |
| The ladder | Counted in sessions holding a position. Under 20: a quarter of full size. 20 to 59: half, if paper P&L trails the shadow book by no more than twice the modelled fill cost. From 60: full above −1 sigma x sqrt(T), half between −1 and −2, stopped below −2; sigma is the sleeve's backtest vol | 2026-11-18 |
| A sleeve clustered on dated, recurring events | **"Count reviews"**: a quarter until 2 clean reviews, half until 4, then full | 2026-12-06 |
| Modelled fill cost per side | 13.5bp `specdiv_wait_small`, 7bp `specdiv_wait`, 15bp the rest, until paper fills replace them. Only real market fills count as dollars traded | 2026-11-19 |
| The ex-date sleeves | **"Cap names, keep units."** The four live ex-date sleeves move to the capped rule in a planned release. The units sleeves stay at a quarter until every 2026 units event has been scored through December | 2026-12-02 |
| Shorts into a pending deal | A screen for the events book, built off and not yet released. **"Refuse new and adds"**: no order opens or increases a short in a name with a merger, reorganisation or conversion filing in the last 365 days; a held short is never force-covered, and netting never takes the book newly or further short in it. The buying fund's filings are read as well as the target's. An HTTP 401 or 403 from the SEC refuses the plan; a timeout or outage blocks new shorts for that day only | 2026-12-03, 2026-12-04 |

### 5.7 Shadow books

| subject | in force | date |
|---|---|---|
| Who may start one | **An agent, without asking**, through the approved runner (`results/mission/SHADOW_RUNNER_DESIGN_2026-11-09.md`, package `shadow/`). It has no account and sends no order. A new **paper account** is a separate approval; real money is always the team's | 2026-11-09 |
| Where it runs | On the VM as its own unix user, following the branch `shadow`, which only the team lead's account may update. It holds a copy of the core account's Alpaca key for data and cannot read prod's state | 2026-11-09, 2026-11-23 |
| Size and marks | $1M a book, capacity shown at $1M, $5M and $10M. Alpaca's closing prints, with yfinance as the cross-check | 2026-11-09 |
| New books and live sleeves | A new shadow book may go in at any time. Anything that changes what a live sleeve trades waits for a planned release | 2026-12-02 |
| Hedge books | C4 with its full SPY hedge; `core_rates_hedge` (a first version of Ryan's rule, for Ryan to confirm or replace); `specdiv_wait_beta`. Shadow only. The C4 hedge books stay off the public site | 2026-11-24, 2026-11-25, 2026-12-02 |

### 5.8 Research

| subject | in force | date |
|---|---|---|
| What tests an idea | **Paper trading.** Research is judged on gross signal with no modelled costs. Pre-registration, trial counters and deflated-Sharpe bars, the holdout ceremony and the alpha-only gate are dropped | 2026-11-09 |
| What stays | No lookahead, no invented numbers, no silent fallbacks, one time split (early against late, at least two regimes), and one line per idea in the ledger | 2026-11-09 |
| Borrow | **"Collect and report."** Every backtest and every book's shorts carry a separate net-of-measured-borrow line with its coverage. It never rejects an idea | 2026-12-02 |
| Setting an idea aside | The agent judges, with reasons and what would reopen it. **Nothing is banned**; one that failed on a data error deals with that error first | 2026-11-08 |
| Where research goes | **New research is private**: `simonjarviss/quantt-research`, under `desk/`. This repository takes only what the VM runs, plus generic library code that shows no results. Analysts' research stays here | 2026-11-24 |
| Fetching data | Agents run the free fetchers, into a research folder and never the live `data/` panels. The team lead runs the R2 pulls that need the token. SEC requests use the address in `config/.env`, never written here | 2026-10-12, 2026-11-09 |
| Set aside until real capital | The CEF merger pair (E1), because no paper account processes mergers; NAV tenders, which do not suit a paper record that pays no distributions | 2026-10-28 |
| Built and off | The ex-date drift short and PCEF reconstitution, as sleeves beside the core and C4. Invesco's written consent for PCEF holdings is held by the team lead | 2026-10-30 |
| The closing auction | A read-only daily record of would-be MOC size against the cross, in the private repository | 2026-11-25 |
| Evidence log | Live data in this repository is **daily aggregates only**; rows stay in the gitignored cache | 2026-11-03 |

### 5.9 What real money needs

Each go-live proposal states its own bar and the team signs it (2026-11-09). It must also carry:

- a per-order MOC cap design and a live test of our impact on the closing print (2026-11-25);
- HALVE and KILL acting, and a combined risk budget (2026-11-22);
- costs measured from fills, distributions owed on shorts, and the band re-derived on live impact (2026-10-09, 2026-11-05);
- the count of variants tried, from the idea ledger, with the Sharpe deflated for them (2026-11-22);
- `below_min_names = "trade_eligible"` deleted, and no `late_market` (2026-10-09, 2026-11-03);
- the team lead's go, in the session, on every order (`CLAUDE.md`, order-path rule 1).

### 5.10 The team and the repository

| subject | in force | date |
|---|---|---|
| Review | **The team lead is the only reviewer and the only person who merges.** Analysts deliver by pull request, live-path changes included | 2026-10-22 |
| The analysts' work | Open-ended, with starting points: `ryan` FICC risk, `james` equity risk, `lucy` cross-asset signals and the dashboard. Any analyst may propose a signal; the team lead approves every test. `docs/TEAM.md` is their process | 2026-11-05, 2026-11-09 |
| Whose work feeds what | Everything feeds one multi-sleeve book. The team lead's own rows (the event sleeves, the options work) do not move to an analyst | 2026-10-26 |
| Branches | `main`, `simon`, `ryan`, `james`, `lucy`, plus a branch per open pull request. One with no open pull request, not a lane, and no commit in 14 days is tagged `archive/<branch>` and deleted. Those first names are public; nothing else names a person | 2026-10-26, 2026-11-22 |
| Access | Each analyst holds their own read-only R2 token, Alpaca paper account and SEC address; none holds a key to a book's account or a route to the VM. The desk's `data/` is copied to R2 for them, and research inputs go the same way as named handoffs. The organisation's owners keep admin; the two club accounts stay | 2026-10-22, 2026-10-26, 2026-11-24 |
| This repository | **Public for now.** If it ever goes private: `docs/RUNBOOK.md` 8.14, and delete the team lead's public fork first | 2026-11-24 |
| Account identifiers and git history | The probe writes no account number. Rewriting public history is the team lead's to push | 2026-10-12, 2026-11-24 |
| A record of progress | `docs/JOURNAL.md`, and `results/report/EVIDENCE_LOG.md` in the same commit as the event | 2026-10-29, 2026-11-03 |
| The agent layer | **Deleted, to start fresh**: every agent, skill, workflow and the research loop. The hooks and path rules stay. **No release check exists until a new one is built** | 2026-12-23 |

### 5.11 The public site

| subject | in force | date |
|---|---|---|
| What and where | Public, at `event-driven.quantt.ca`, built and served on the VM through the Cloudflare Worker. Nothing about positions or P&L is committed. An agent may install the site's own units after the release check, and touches no trading unit | 2026-11-23 |
| Whose figures | **The record at IBKR only, from 2 Dec 2026**, with no mention of Alpaca. A book without one is left out and named; the Event Book's strategies come from the twin's records | 2026-11-30, 2026-12-03 |
| What it may show | **Aggregates only**: no symbol, share count, order line or system note | 2026-11-23 |
| Consistency | One computation feeds every figure, so the books always sum to the portfolio. AUM is the first headline figure. A book's latest session is its record's newest row; an older positions reading is labelled with its date | 2026-11-24, 2026-11-29 |
| Pages | The team page is home: people first (headshot, title, name, LinkedIn; no bios), then the pod. Performance is charts plus an overall table. The library has topics and a search box. The research page stays under construction; if it opens it carries an outlook, not findings | 2026-11-23, 2026-11-24 |
| Look | Minimalist, few words, title-case headings, Toronto photographs and a Queen's campus photograph on the team page, credits in the footer. "Queen's University Algorithmic Network & Trading Team" spelled out. **No Queen's logo** (its student-group rules forbid it), no GitHub link; a link to quantt.ca | 2026-11-24 |
| Contact | `simon.jarvis@queensu.ca` | 2026-11-23 |

### 5.12 Open: asked or noticed, not ruled

- What to do with the positions left in the three Alpaca accounts.
- What to do with the 1.3443 extra TY shares at IBKR, and when TY may trade again.
- A replacement second NAV source for the core.
- When the corporate-action gate goes back to `halt`.
- The events sleeves' larger account before any sleeve reaches half size, and a demotion rule on drawdown.
- What makes an index review "clean" for the review ladder, and which sleeves count as event-clustered.
- The rest of audit work order 7.1: the events decision code under the release tag, and a narrower vault reach.
- Whether a person must acknowledge the last verdict before a real-money book sends (ask at the first go-live proposal).
- An independent risk function (`docs/STANDARD.md` C.2).

---

## 6. Governance — where each rule lives

| subject | owner |
|---|---|
| Hard rules: order path, code, data, research | `CLAUDE.md` |
| Ideas tested, and what each showed | `results/IDEA_LEDGER.md` (a record, not a gate; from 2026-11-09). `docs/RESEARCH_STATE.md` is the history before it: its counters are frozen |
| Harness rules H1–H15 (`shift(2)`, turnover matching, cost grid, eras, IC, holdouts, H14) | `docs/BRIEF.md` §5, and `.claude/rules/research-harness.md` |
| The mission and the pipeline (idea, explore, paper, go-live proposal, live) | `docs/MISSION.md`; §5, 2026-11-09. Pre-registration is retired for research |
| Changing a frozen spec key | `.claude/rules/frozen-specs.md` |
| Ideas that have failed so far — check before proposing anything; nothing is banned (2026-11-08) | `results/IDEA_LEDGER.md`, and the KILLED table of `docs/RESEARCH_STATE.md` |
| External claims | `docs/REFERENCES.md` |
| Work orders and the plan | `docs/ROADMAP.md`. The old work orders were deleted 2026-09-28 (tag `pre-clean-slate`). |
| What "done properly" means for the platform and for real money; the audit against it | `docs/STANDARD.md` |
| Which document owns which question | `docs/INDEX.md`, checked by `python3 -m ops.doc_audit` |
| Who keeps which lane; how work reaches `main` and prod; the shared-ledger rules | `docs/TEAM.md` |

---

## 7. Changes

| date | change | by |
|---|---|---|
| 2026-09-13 | Written, replacing six overlapping descriptions of the system. §5 moved verbatim; no decision re-made. | documentation cleanup, for the team lead |
| 2026-09-28 | §0, §4 rewritten for the IBKR retirement and the move to Alpaca; §5 gains the 2026-09-28 decisions; §2 and §6 repointed. Earlier text at tag `pre-clean-slate`. | Alpaca migration, for the team lead |
| 2026-09-28 | Clean slate: archive references replaced by the tag; plan moved to `docs/ROADMAP.md`. | clean slate, for the team lead |
| 2026-10-07 | §5 gains the cloud-VM decision. | cloud VM, for the team lead |
| 2026-10-08 | §5 records the cut-over to the VM and full automation. | cloud VM, for the team lead |
| 2026-10-11 | §5 records the 2026-10-09 missed-day fix and the 2026-10-11 stress-cap ruling. | release work, for the team lead |
| 2026-10-12 | §2's IC row corrected to the wide set, the deployed IC added under conditional (W4); §5 records the 2026-10-12 rulings. | for the team lead |
| 2026-10-14 | §5 records the release-20261014-1 install, the C5, C4 and XASSET (N = 4) approvals, and the ruling to leave git history alone. | for the team lead |
| 2026-10-13 | §5 records the stale-NAV ruling ("Use CEFConnect, else drop") and, the same day, its redesign: defer and hold instead of drop; report mode first. | for the team lead |
| 2026-10-19 | §5 records the rulings on the interrupted work: C4's verdict, C5's repair rule, HALVE/KILL in report mode, CEFConnect, IBKR, and the EVENTS slate. | for the team lead |
| 2026-10-19 | §5 records the HALVE/KILL report-mode ruling and the official equity series it reads. | for the team lead |
| 2026-10-19 | §5 records the P&L-of-record ruling: Alpaca's end-of-day history is official; the 17:30 reading is a snapshot. | hotfix, for the team lead |
| 2026-10-20 | §5 records IBKR waiting for a trigger, SPACs closed (D4), the three event-path closes, the trials' Stage-0 rulings and C4's split ruling. | for the team lead |
| 2026-10-22 | §5 records the pod: the lanes, review and merge, GitHub access and analysts' data access; §6 points at `docs/TEAM.md`. | team setup, for the team lead |
| 2026-10-22 | §5 records the lanes revised: MACRO (a new counter), equities and ETFs on XASSET, the dashboard; EVENTS and GAMMA work to the team lead; branches renamed. | team setup, for the team lead |
| 2026-10-26 | §5 records what the lanes feed (one multi-sleeve book), no hand-offs, MACRO widened to all of fixed income, the data platform to the dashboard lane, the dashboard's snapshot in the repository, and the branches renamed for the people. | team setup, for the team lead |
| 2026-10-28 | §5's research-method table records the team lead's 2026-10-28 ruling to keep the paper-admission rule as written, and that the later paper-view finding is not ruled on. | re-open (1), for the team lead |
| 2026-10-28 | §5's research-method table records the team lead's ruling that a counter with one stored trial gates on the desk's bar until a second is stored. | research loop, for the team lead |
| 2026-11-01 | §5 records the vol-target raise (CEF trial 53: ×1.13 / ×1.27, `sizing_multiplier`), the framework gate waived for paper, the raise's stops, and the correction that the core's 2023+ has been seen. | CEF trial 53, for the team lead |
| 2026-11-02 | §5's trial-53 table records amendment 1: core ×1.30 (spec v9), C4 ×1.26 (spec v4), the core's stops recalibrated on the live thin-day rule; CEF stays 53. | CEF trial 53 amendment 1, for the team lead |
| 2026-11-03 | §5 records the evidence pack's live-data ruling: aggregates in the repository, rows in a gitignored cache. | research evidence pack, for the team lead |
| 2026-11-05 | §5 records the analysts' roles reopened as starting points, any analyst may propose a signal, and the end-of-November pitch. | analyst guide, for the team lead |
| 2026-11-08 | §5 records that research is not pass or fail; §1's holdout sentence and the 2026-10-27 power and admission rows point at it. | research method, for the team lead |
| 2026-11-09 | §5 records the mission (`docs/MISSION.md`): open scope, paper as the test, no costs in research, the research gates dropped, self-promotion to paper through a separate path, releases by the team lead only, alpha-only dropped. §1 and §6 point at it. | the mission, for the team lead |
| 2026-11-22 | §5 records the standard's rulings (`docs/STANDARD.md`); §6 points at it. | the standard, for the team lead |
| 2026-11-23 | §5 records the rulings after the first audit: the `shadow` ruleset, events arming kept for Monday, who runs a release (superseding the two 2026-11-19 rows), and the events book's first go. | the standard's audit, for the team lead |
| 2026-11-23 | §5 records the public site's rulings: public, on the VM at `event-driven.quantt.ca`, its content, snapshots kept on the VM (superseding 2026-10-26's repository route). | the public site, for the team lead |
| 2026-11-23 | §5 records the clean-up's go, AUTO_ARMED on a passing VERIFY, and the rulings after the events book's partial first send (disarm, hold, fix and release). | the 429 incident, for the team lead |
| 2026-11-23 | §5 records "AUTO_ARMED now" for the events book, superseding "Yes, if VERIFY passes". | release-20261123-2, for the team lead |
| 2026-11-24 | §5 records the team's `data/` copy in R2 (ruled 2026-10-26, merged with pull request #3 after the team lead confirmed on 2026-11-24 that the analysts still need it). | team data, for the team lead |
| 2026-11-24 | §5 records the rulings on the seven old pull requests and the corporate-action gate ("Fix first, block later", superseding 2026-11-09's "Halt in tonight's release"), the clean-up's go and the arming read-back. | the old pull requests, for the team lead |
| 2026-11-24 | §5 records the private repository: why, analysts to read access with private forks, the club accounts kept, the team lead's fork made private, the VM's deploy keys, GitHub off the site. | a private repository, for the team lead |
| 2026-11-24 | §5 records that the repository stays public for now, superseding the same day's "Go private". | keep it public, for the team lead |
| 2026-11-24 | §5 records that new research is private (`simonjarviss/quantt-research`), what still comes here, the Research tab, and the team lead's new public fork. | private research, for the team lead |
| 2026-11-24 | §5 records the rulings after the health check of the three books: C4's research, waiting on repeated NAVs, HALVE/KILL on the previous close, symbol-less corporate-action rows, the events cap at 1.6×, the weekend release, the reboot. | the health check, for the team lead |
| 2026-11-25 | §5 records the rulings on the build after the health check: the wait's 06:00 cutoff, no CEFConnect under `wait`, INFO for rows that name nothing; the missed reboot moved to the weekend release; the C4 hedge books off the public site; the C4 study private with its helper. | the health check, for the team lead |
| 2026-11-25 | §5 records the closing-auction rulings: rule 3 stands until a go-live proposal carries an MOC cap design and a live impact test; a read-only forward record of would-be MOC size against the cross; no paid imbalance data. | the closing auction, for the team lead |
| 2026-11-25 | §5 records the events account's P&L of record: "Build now, ship Saturday", its `--eod-from` of 2026-11-20, and the daily page's combined line over all three accounts only. | events P&L of record, for the team lead |
| 2026-11-25 | §5 records the move of the paper books to IBKR paper: the bar, ten sessions side by side, the existing account shared by all three books with a per-book ledger, no phone alert, the build started; 2026-10-28's "Alpaca paper, unchanged" marked superseded. | the IBKR move, for the team lead |
| 2026-11-26 | §5 records the IBKR twin's arming (auto-armed from 2026-11-27), side by side until the team lead rules, the release moved to Sunday 2026-11-29 16:00, arming restored after Sunday's installs, stay armed on a FAIL, the events capital of $170,500, and the Alpaca log fix. | the IBKR twin's arming, for the team lead |
| 2026-12-01 | §0, §1, §2 and §4 follow the switch of every paper book to the IBKR twin from the session of 2026-12-02 (§5's rows of 2026-11-30 and 2026-12-01, recorded with the switch; `EVIDENCE_LOG` E-2026-12-01-60): where the books trade and who sends, MOC at IBKR (the `late_market` exception was the Alpaca books' until 2026-12-01), the P&L of record and the site from the twin's ledger, the Alpaca accounts and market data. What was true until 2026-12-01 is kept, dated. | the IBKR switch, for the team lead ("update all docs / everything accordingly") |
| 2026-12-02 | §5 records the team lead's rulings on the CIO's review: capped ex-date shadow books and the live sleeves' switch after the freeze, borrow collected and reported but never gating (amends MISSION §1.3), the two hedge shadow books, new shadow books outside the freeze, and depth before breadth (supersedes MISSION §4.2). | the CIO's review, for the team lead |
| 2026-12-02 | §5 records the P&L record's restart at IBKR from 2026-12-02, from zero, with a portfolio line in orient and the daily page. | team lead, in the session |
| 2026-12-03 | §5 records the team lead's rulings of 2026-12-02 and 2026-12-03: Alpaca kept for its data, the twin's feed fixed ahead of the freeze, PBT's reorganization (an untradable leftover held apart, 2026-12-02 booked once by a checked one-off, the send re-armed after it), the release check's preview step waived for release-20261203-1, and the escrow's value labelled unknown. | team lead, in the session |
| 2026-12-03 | §5 records the team lead's ruling that the public site shows IBKR's record only, the Event Book's strategies rebuilt from the twin, and a screen for shorts into a pending reorganization to build for after the freeze. | team lead, in the session |
| 2026-12-21 | §5 records the team lead's ruling of 2026-12-21: a watchdog restarts the IB Gateway when its API port stays closed, installed the same night; the three send slots stay out. | team lead, in the session |
| 2026-12-23 | §5 records the team lead's rulings of 2026-12-23: a session with no ledger value gives the next row a change across it (two-day change, logged), shipped tonight if the release check passes, with every book kept armed through the installs. | team lead, in the session |
| 2026-12-23 | §5 records the team lead's go to hold TY's distribution paid in shares apart and install it before the 15:30 send, with TY held and every other name trading. | team lead, in the session |
| 2026-12-23 | §5 rewritten to hold only the rulings in force, by subject; superseded, finished and one-off rulings removed (full text at tag `pre-fresh-start-20261223`). It takes in two rulings that had not reached it: the events book's 1.8x gross cap (2026-11-25, from `ops/sleeves/events_sleeves.json`) and the review ladder (2026-12-06, pull request #149). §6 repointed: the agents, skills and workflows are deleted. | the clean-up, for the team lead |
