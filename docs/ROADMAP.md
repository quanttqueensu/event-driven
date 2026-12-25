# Roadmap — from a clean slate to the Alpaca book in prod

**The one plan.** Every step between today and a strategy trading from the cloud
VM, in order, with who does it. Update the status column in the same commit as the
work. Figures are never written here: `python3 -m ops.orient` measures them. The
decisions behind this plan are `docs/SYSTEM.md` §5 (team lead, 2026-09-28).

*2026-12-01: phases 1 to 6 built and ran the Alpaca books, which sent their own
orders until 2026-12-01. From the session of 2026-12-02 every paper book's orders go
to IBKR paper through the IBKR twin (phase 8; team lead, 2026-11-30 and 2026-12-01,
`docs/SYSTEM.md` §5 and §4.1).*

**Who:** **TL** = the team lead (anything involving a credential or a broker
account). **A** = an agent. An agent transmits an order only when the team lead
asks in the session and says "go" to the concrete order list (`CLAUDE.md`,
order-path rule 1).

## Phase 0 — clean slate · DONE 2026-09-28

IBKR retired and its jobs unloaded; everything not needed for the Alpaca build
deleted (recoverable from tag `pre-clean-slate`, summary in `docs/HISTORY.md`). What
remains is the whole system: the strategy, its spec, the research harness and
fetchers, the research memory, `quantt/`, and the agent layer.

## Phase 1 — accounts and facts

| # | step | who | status |
|---|---|---|---|
| 1.1 | Create two Alpaca **paper** accounts at $100k: `cef` and `b6`. Regenerate the key pasted into the 2026-09-28 chat. | TL | `cef` done 2026-09-28; `b6` later (TL) |
| 1.2 | Put `ALPACA_CEF_KEY_ID`, `ALPACA_CEF_SECRET_KEY`, `ALPACA_B6_KEY_ID`, `ALPACA_B6_SECRET_KEY` in `config/.env` with a text editor. Never paste them into a chat. | TL | `cef` pair set 2026-09-28; `b6` later |
| 1.3 | `python3 -m quantt.broker.alpaca_probe --check-keys`, then the probe itself: which of the 17 CEFs and b6's 8 ETFs are tradable, shortable, easy- or hard-to-borrow, marginable. | A | `cef` done 2026-09-28 (`results/ops/alpaca_probe/2026-09-28_cef.json`): all 17 tradable; **4 not shortable, hard-to-borrow** — orient ALPACA lists them. `b6` after 1.2 |
| 1.4 | **Universe decision** if any name is untradable or hard-to-borrow — this can change the strategy. | TL | done 2026-09-28: drop NAD, NEA, NVG, NZF (17 → 13) |

## Phase 2 — the spec on Alpaca

| # | step | who | status |
|---|---|---|---|
| 2.1 | Re-derive `max_gross_stress` with the pre-registered rule (`results/cef/PREREG_GROUP_CAP_2026-09-16.md`) on the Alpaca account: Reg T, one book per account. | A | done 2026-09-28: 1.80 (and `group_cap` left off — its rule gives k = 0 on 13 names) |
| 2.2 | Re-derive `min_trade_usd` (its old derivation used IBKR's $1 minimum commission; Alpaca charges none) and re-size capital to $100k. | A | done 2026-09-28: $0 (whole shares), $100k |
| 2.3 | One `/spec-change` to v7-on-Alpaca: universe, `max_gross_stress`, capital, min trade. Pre-registration, CEF counter in the same commit. | A, TL approves | done 2026-09-28: `cef_discount.v7.20260928`, `results/cef/PREREG_ALPACA_V7_2026-09-28.md`, CEF 48 → 50, revert tag `spec-cef_discount.v6.20260906` |
| 2.4 | One `/spec-change` to v8: `sizing_multiplier` 1.13 on the core (CEF trial 53, `results/cef/PREREG_VOLTARGET_2026-10-30.md`; the account holds 1.13x the unit book, `vol_target_annual` unchanged). C4's 1.27 goes in at C4's arming. | A, TL approves | spec edited 2026-11-01: `cef_discount.v8.20261101`, CEF 52 → 53, revert tag `spec-cef_discount.v7.20260928` (local). It trades from the first release that carries it. **Amendment 1 (2026-11-02):** core 1.30 on the live thin-day rule, spec `cef_discount.v9.20261102`, revert tag `spec-cef_discount.v8.20261101` (local); C4 1.26 (`c4_families.v4.20261102`); CEF stays 53 |

## Phase 3 — how Alpaca actually behaves (paper, before any code relies on it)

Each is an order-path action: the agent drafts it, shows the orders, the team lead
says go. **Team lead, 2026-09-28: design around them, no probe orders.** The runner
never relies on the uncertain answer (flips deferred, one netted order per symbol,
ids never reused); the first armed session's real orders answer 3.1 and 3.5.

| # | question | status |
|---|---|---|
| 3.1 | Does paper accept `time_in_force=cls`? At what price and time does a paper MOC fill, versus the official close from `/v2/stocks/auctions`? | open |
| 3.2 | Can a long flip to short in one order, or must it close then open? | open |
| 3.3 | Do opposite-side orders in one symbol in one account get the wash-trade 403? | open |
| 3.4 | Is `client_order_id` reusable after a fill or cancel? (It decides the idempotency key.) | open |
| 3.5 | Where do fills, fees and dividends appear in account activities on paper? | open |

## Phase 4 — build the runner (`quantt/`)

Tests first; each shown to fail against the wrong behaviour; `quant-reviewer` on
every piece. **Built 2026-09-28** (`docs/RUNNER.md`, release `release-20260928-1`);
4.1–4.7 done, 4.2 decided (day one trades to full target); 4.8 done 2026-10-08.

| # | piece | status |
|---|---|---|
| 4.1 | Data refresh: prices + NAV panels, freshness gate (stale NAV → no trade, still log). | open |
| 4.2 | Decision: sleeve targets from the frozen spec → whole-share orders, netted per symbol, flips split per 3.2. Note: from a flat book the band trades each name only to its band edge, so the first session's book is not exactly dollar-neutral (net −0.05 to −0.10 of NAV on the last three panel dates; v6 on 17 names does the same). Decide before the first armed session whether the opening session trades to target instead. | open |
| 4.3 | Pre-trade gate: `DRY_RUN`, halt file, buying power, borrow status, the "a set is already headed for this auction" refusal, record-before-first-order. | open |
| 4.4 | Transmit: MOC via `cls` before 15:50 ET, idempotent per 3.4. | open |
| 4.5 | Reconcile from the broker (positions, orders, activities, `trade_updates`), never a local ledger. | open |
| 4.6 | Scoring: Alpaca's fill P&L (official) and closing-auction-print P&L, side by side, gross. | open |
| 4.7 | Post-close verification: one log line per trading day, pass or fail — silence never reads as success. | open |
| 4.8 | `orient` / banner / status line read the live book's broker-confirmed fills. | done 2026-10-08: `ops/prod_state.py` measures both prod machines (laptop launchd; VM systemd over one read-only ssh call): which is armed (`DRY_RUN` + `AUTO_ARMED`, gates 1–2), tag, last verify verdict, the broker-confirmed `equity.csv`, and a WARNING if both are armed. orient PROD/ALPACA, the SessionStart banner and the status line all read it; the probe snapshot is labelled with its age. |

## Phase 5 — shadow on paper

**Skipped by the team lead, 2026-09-28:** armed on 2026-09-29 after one dry run,
with the first order list shown before transmit.

Run the full session daily with `DRY_RUN=1` against both paper accounts: decide,
gate, reconcile, score — send nothing. Exit when the team lead is satisfied with a
run of clean sessions (the length is the team lead's call, recorded here when made).

## Phase 6 — prod on the cloud VM

**Interim, team lead 2026-09-28: prod is this laptop** — `~/prod/quantt-alpaca` at
`release-20260928-1`, launchd jobs `com.quantt.alpaca.cef.{session,verify}`,
`DRY_RUN=1` until the go (`docs/RUNBOOK.md`). The VM steps below still apply later.

**The rule for prod: it contains only this repository at a tag, and nothing else.**
No copies of old trees, no IBKR software, no hand-edited files.

| # | step | who |
|---|---|---|
| 6.1 | Choose the provider and region; create the VM. **Chosen 2026-10-07: Azure for Students, `Standard_B2pts_v2` (Arm64, like the laptop), `canadacentral`**, the allowed region closest to New York (`docs/SYSTEM.md` §5). `Standard_B2ats_v2` is not offered there. **Created 2026-10-07**: Ubuntu 24.04, Standard SSD 32 GB, SSH from the team lead's IP only. | TL |
| 6.2 | Secrets on the VM through the provider's secrets manager, not a file copied from a laptop. **Azure Key Vault, secrets `alpaca-cef-key-id` and `alpaca-cef-secret-key`**, read through the VM's managed identity into a tmpfs file: once per boot when it succeeds, and again at every job start after a failure (`docs/RUNBOOK.md` §8). **Vault created 2026-10-07**; the two secrets are the team lead's to paste. | TL |
| 6.3 | Clone at a release tag; install `requirements.txt`; run `python3 -m pytest`, `python3 -m ops.doc_audit --check`, `python3 -m ops.orient` — all clean before anything is scheduled. **Done 2026-10-08 at `release-20261008-2`** on the VM: bootstrap, seeded from the laptop prod panels (through 2026-10-07), pytest 1038 passed / 2 skipped (httpfs, stated reason), doc_audit 0 DRIFT, orient exit 0. The first VM install found `duckdb` missing from `requirements.txt` (fixed in `release-20261008-2`). | A |
| 6.4 | Schedule the session (the VM's scheduler), `DRY_RUN=1` first. **Shadow started 2026-10-08 10:40 ET** (`DRY_RUN=1`, timers enabled, keys from the vault) beside the armed laptop. First comparison, 2026-10-08: the same 8 orders. 6 quantities were identical; JFR and PFN differed by 1 share, explained by equity read 0.02% apart (the VM decided in the morning, the laptop the evening before). Shadow length: 3 trading days by default (proposed to the team lead 2026-10-07; their call). The cut-over follows `docs/RUNBOOK.md` §8.5. | A, TL approves |
| 6.5 | Arm: `DRY_RUN=0` after the team lead's go. The first armed session's orders are shown before transmit. **Armed 2026-10-08 11:35 ET** at `release-20261008-2`; first send approved (plan `c5f20357…`, 8 orders) for that day's 15:52 window; `AUTO_ARMED` after its verify PASSes (`docs/SYSTEM.md` §5). | TL |
| 6.6 | **Laptop Alpaca jobs disabled 2026-10-08** (cut-over); their plists still say `DRY_RUN=0` on disk and should be re-installed disarmed or deleted. Retire this laptop's leftovers: `~/prod/QUANTT` (old IBKR worktree), `~/Library/LaunchAgents/com.quantt.*.plist`, `~/Library/Application Support/quantt/`, `~/ibc`, IB Gateway. | TL decides, A runs |
| 6.7 | Monitoring per the standing decision: dashboard and logs only (a dashboard rebuild is a later item). | A |

## Phase 7 — the platform to the standard (`docs/STANDARD.md` Part A)

From the first audit, `results/ops/STANDARD_AUDIT_2026-11-22.md`: of 45 checks, 1
passes, 17 are partial and 27 are gaps, read strictly by §0.3. Each row is one ranked
work order there (the `rank` column), and its details and file references are in
that note. Who: **TL** = a ruling, a GitHub or Azure setting, a login, a release; **A**
= an agent prepares it on a branch for a pull request. A work order that changes the
live path follows `docs/TEAM.md` §2 and reaches the VM only in a release.

**7a. These take effect on the day the events book is armed.** The team lead armed it for 2026-11-23 and ruled that 7.2 to 7.5 come first in the build ("Arm Monday, build them next").

| # | work order | checks | rank | who | status |
|---|---|---|---|---|---|
| 7.1 | Decide who can change the events book's orders: a ruleset on `shadow`, a §0.5 waiver, a narrower vault reach, or the decision code under the release tag | A8.1, A10.1, A7.4 | 1 | TL, then A | ruleset on `shadow` active 2026-11-23 (TL, "Protect it now"); the decision code and the vault reach still open |
| 7.2 | The events account on every state surface (`ops.prod_state` per account, the banner, `ops.daily_page`) | A8.5, A5.2 | 2 | A | built 2026-11-25 on branch `events-pnl-of-record` (team lead, "Build now, ship Saturday"; E-2026-11-25-61), to ship with the weekend release on 2026-11-28 and not live before it: `ops.prod_state` and orient PROD read the events book in the same ssh call (arming by its send unit, timers, AUTO_ARMED, newest verify.json, its plan and P&L files); orient PNL prints its official cumulative, high-water mark, drawdown, realised vol and last sessions (official, snapshot, ledger), never summed with another book; `ops.daily_page` adds it as a third account; the public site switches to its official history when the file exists (no site change). Open: the banner and status line print per machine and show neither C4 nor events |
| 7.3 | A P&L of record for the events account (collector, `pnl_report`, report units) | A6.2 | 3 | A | built 2026-11-25 on branch `events-pnl-of-record` (E-2026-11-25-61): the collector's `eod_equity` step for `--book events` only, in `quantt-events-collect.service`/`.timer` written by `install_events_vm.sh`, which now requires `--eod-from` (the account's first funded date, the team lead's to state). `pnl_report` is not extended: it is the CEF books' NAV/discount and factor attribution and does not fit; the events book's official-vs-snapshot-vs-ledger table is in orient PNL. Not live until the events installer is re-run at the weekend release (2026-11-28, the team lead's plan) |
| 7.4 | HALVE and KILL defined and reported for the events account | A4.3 | 4 | A, TL sets levels | open. TODO, now buildable: the events account has a P&L of record (`<state>/events/eod_equity.csv`, 7.3), the series `quantt/session/drawdown.py` reads by header. What is missing is the two levels (the team lead's) and where they are written (the events book file has no frozen spec); then a report-mode check in the events runner's PLAN and a risk report the daily page reads, as the core's and C4's |
| 7.5 | A corporate-action gate in the events runner; correct `quantt/sleeves/ledger.py`'s claim | A7.3 | 5 | A | open. The core and C4 half of A7.3 (the bond-ISIN fix and the CUSIP check, PR #68) is live from release-20261124-13, both books in `report` (team lead 2026-11-24, "Fix first, block later"; E-2026-11-24-13); the events runner still has no gate |
| 7.6 | One ruling on who may merge, tag, install and arm; then `docs/RUNBOOK.md:968` and `CLAUDE.md` point at it | A1.3, A10.4 | 6 | TL, then A | done 2026-11-23: "Agents release; arming is yours" (`docs/SYSTEM.md` §5); `CLAUDE.md`, RUNBOOK §8.6 and `docs/TEAM.md` follow it |

**7b. Stopping and recovering.**

| # | work order | checks | rank | who | status |
|---|---|---|---|---|---|
| 7.7 | A stop-all command (halt, cancel every open order, read back, optional flatten), from the VM and the laptop; then a monthly timed rehearsal, logged | A4.1, A4.2 | 7 | A; TL runs the rehearsal | open |
| 7.8 | A VM-failure procedure per account; a quarterly timed rehearsal; one tested rebuild | A9.1, A9.2, A9.3 | 8 | A; TL runs the rehearsal | open |
| 7.9 | A daily off-VM copy of every state directory, with its own verdict | A6.3 | 9 | A, TL chooses the storage | open |
| 7.10 | One rollback command to an older tag, replay first, refused in send windows; rehearsed | A8.3 | 10 | A | open |
| 7.11 | A verdict per job per run, MISSED for a timer that did not fire; then the dashboard page | A5.1, A5.2 | 11 | A | built 2026-12-24 on branch `work-ops`, tested on synthetic replies only and not yet run against the VM: `ops.health_board` judges every timer (MISSED, disabled or gone, UNMEASURED after a reboot) and `ops.operator_page` writes the one private page. Still open: the verdicts are worked out when a person runs them, so no job writes a verdict per run, a missed firing before one that ran is not seen, and no history is kept |
| 7.12 | Core and C4 verify against targets; a FAIL stops the next send until acknowledged; verify can run late; a broker outage reads MISSED | A6.1, A9.4 | 12 | A | open |

**7c. Order and data controls.**

| # | work order | checks | rank | who | status |
|---|---|---|---|---|---|
| 7.13 | Per-order limits (shares, notional, ADV share) as required book-file keys | A3.1 | 13 | A, TL sets levels | open |
| 7.14 | Input checks: stale NAV, core spike guard, events jump guard, a generated input list | A7.1 | 14 | A | open |
| 7.15 | A cross-source price and NAV gate, after a ruling that supersedes "Report only" and a chosen second NAV source | A7.2 | 15 | TL, then A | open |
| 7.16 | Correct `docs/TEAM.md` §2's live-path list; an import-boundary test in CI | A2.1, A7.4 | 16 | A | open |

**7d. Medium risk.**

| # | work order | checks | rank | who | status |
|---|---|---|---|---|---|
| 7.17 | A rules-in-force table at the head of `docs/SYSTEM.md` §5, checked by `doc_audit` | A1.3 | 17 | A, TL confirms rows | open |
| 7.18 | `CLAUDE.md` without stale facts; research rules to `.claude/rules/`; the first Part D review | A1.4 | 18 | A | open |
| 7.19 | The events runner's controls in `docs/RUNNER.md`; gate 6 and 9 drift fixed; a gate-name test | A1.5 | 19 | A | open |
| 7.20 | One shared send-time gate composite for the core and events | A2.8 | 20 | A | open |
| 7.21 | A price collar on every non-auction order | A3.2 | 21 | A, TL sets the band | open |
| 7.22 | A maximum order count for core and C4; a breach writes a halt only a person clears | A3.3 | 22 | A | open |
| 7.23 | Core and C4 send only what the plan holds; verify FAILs otherwise | A3.6 | 23 | A | open |
| 7.24 | Each book's account id hashed in its book file and checked before any order | A3.5 | 24 | A | open |
| 7.25 | A stored release-check verdict per commit for every book; installers refuse a tag without GO; RUNBOOK §8.6 for every unit | A8.2 | 25 | A | open |
| 7.26 | The release check proves each changed live-path test fails on the last tag; PR template updated | A2.4 | 26 | A | open |
| 7.27 | An install and arming log written by every installer and read by `ops.prod_state` | A8.4 | 27 | A | open |
| 7.28 | A `BrokerClient` interface and a broker-boundary test | A2.6 | 28 | A | open |
| 7.29 | A generated switch inventory; CI fails on a key nothing reads | A2.7 | 29 | A | open |
| 7.30 | CI: type checks, a coverage floor, a lint for silent excepts | A2.2, A2.3, A2.5 | 30 | A | open |
| 7.31 | Access: a 2FA checklist, key rotation for every secret unit, one access table, Bash deny rules | A10.2, A10.3, A10.4 | 31 | TL (2FA, rotation), A | open |
| 7.32 | Data terms per source, with a ruling each | A7.5 | 32 | A, TL rules | open |
| 7.35 | Events send capacity after pacing: read the assets in one request (`AlpacaClient.assets()`) instead of one per symbol before gate 4; correct the capacity figures in `quantt/sleeves/deploy/README.md` and `ops/sleeves/events_sleeves.json` (`max_orders`); extend the budget test to the reads before the gate (release check of df7f6fc) | A3.3 | — | A | open |
| 7.36 | A non-429 4xx on a resend after a 429 is read as ambiguous and stops the batch, not booked `rejected` (release check of df7f6fc) | A3.6 | — | A | open |
| 7.37 | The C4 families names table (`results/cef/cef_families/names_2026-10-12.csv`) carries per-fund CRSP fields (`current_shrcds`, `crsp_first`, `crsp_last`, `crsp_trade_rows` and the `crsp_cmp_*` comparisons) in a public repository, and `scripts/cef/tests/test_c4_paper_benchmark.py` needs it (15 tests, among them the frozen-spec-against-trial check). Split the CRSP columns into an ignored file the research scripts read, keep the columns the tests need tracked, then add the old file to the history rewrite (release check of 22cfa9b: untracking it whole failed those tests) | A10.1 | — | A; TL for the rewrite | open |
| 7.38 | `_CaCusipTable.load` (`quantt/broker/alpaca.py`) skips the shape checks the gate's own corporate-action read applies, so an odd response can build a partial CUSIP table that still reads PROVED. Harmless in `report` (a wrong record); under `halt` a missed block. Must land before any `halt` ruling (release check of 22cfa9b, quant-reviewer finding 2) | A3.6 | — | A | open |
| 7.39 | The CUSIP table adds two unpaced data-host reads at every late-market send; one stalled GET (about 250 s with retries) could push the 15:55 retry past its window. Give the table a deadline at the send, or skip it at the send while the mode is `report` (release check of 22cfa9b, execution-engineer R1) | A3.3 | — | A | open |
| 7.40 | The installer's git calls (`install_vm.Git`) and bootstrap's clone set `GIT_TERMINAL_PROMPT=0`, which does not stop ssh from prompting. Add `GIT_SSH_COMMAND="ssh -o BatchMode=yes -o StrictHostKeyChecking=yes"` so a missing host key or key fails at once, with a test. Today it fails anyway, because the install runs with no terminal (release check of 428d588) | A3.3 | — | A | parked: the repository stays public (team lead, 2026-11-24); needed only if it goes private |
| 7.41 | `shadow/deploy/install_shadow_vm.sh` (`ORIGIN`, on `main` and `shadow`) clones over https. Move it to the ssh spelling with the deploy key in place, as `bootstrap.sh` was (`docs/RUNBOOK.md` 8.14; release check of 428d588). The running shadow clone is moved by hand in 8.14 step 4 | A1.1 | — | A | parked: the repository stays public (team lead, 2026-11-24); needed only if it goes private |
| 7.33 | Small document contradictions (the audit's F7, F8, F13, F15, F16), including phase 4 above | A1.5 | 33 | A | open |

**7e. Already built.**

| # | work order | checks | rank | who | status |
|---|---|---|---|---|---|
| 7.34 | Merge PR #99 (`ops/checkout.py`, `ops/branch_inventory.py`); then archive-tag and delete the "none" rows on the team lead's go for the list | A1.1, A1.2 | 34 | TL merges; A deletes on go | done 2026-11-23: PR #99 merged; 116 worktrees, 147 local and 88 GitHub branches removed, each merged into `main` (E-2026-11-23-04). Left for a decision: 10 local and 3 GitHub branches holding commits not on `main` |

## Phase 8 — the paper books move to IBKR paper (team lead, 2026-11-25)

The design, the bar and the build contract are `results/ops/IBKR_PAPER_MOVE_2026-11-25.md`;
the rulings are `docs/SYSTEM.md` §5, 2026-11-25 to 2026-12-01; the switch is
`docs/RUNBOOK.md` §8.16, the twin and its Gateway §9. The IBKR twin (`quantt/twin/`) trades
every book in the team lead's one IBKR paper account, netted per symbol, as MOC orders
(order type MOC, time in force DAY), with a per-book ledger. Each book still decides on the
VM. Alpaca stays the market-data source. IBKR paper does not run the closing auction either:
it filled the twin's MOC orders of 2026-11-30 from the quote between 15:59:30 and 16:04:25
(E-2026-11-30-67), so a live account is where MOC reaches the real auction.

| # | step | who | status |
|---|---|---|---|
| 8.1 | Build the twin (contract B1–B8), independent review, release check; install from its own clone, not armed | A | done 2026-11-26: release-20261126-1, after four NO-GO checks, each fixed (E-2026-11-26-60) |
| 8.2 | The paper login in the vault; the Gateway logs in by itself (IBC) | TL | done by 2026-11-26: IBC logged in with no 2FA (E-2026-11-26-60). Its daily and Sunday restarts are 8.8 |
| 8.3 | Arm the twin, its last dry run shown | TL | done 2026-11-26: "Yes, auto-arm from Friday"; the first armed send was 2026-11-27 (`docs/SYSTEM.md` §5) |
| 8.4 | Side-by-side sessions beside the Alpaca books; the comparison to the team lead | A | done. 2026-11-27: verify FAIL, the batch stopped after the first order (E-2026-11-27-60); fixed in release-20261129-1 to release-20261130-1. 2026-11-30: the first clean full send, 223 of 223 MOC orders placed (E-2026-11-30-65), verify PASS, reconciled with IBKR on every symbol (E-2026-12-01-60) |
| 8.5 | The switch (contract B9, `quantt/session/switch.py`), shipped dormant | A | done: in release-20261129-1 and every release since |
| 8.6 | **Cut-over: every book switched** (the core `cef`, C4 `c4`, the events book), its Alpaca send standing down and its P&L of record from the twin's ledger | TL rules; A releases and installs | **scheduled for the session of 2026-12-02.** Ruled 2026-11-30 ("Tue 1 Dec"), moved on 2026-12-01 to "Wed 2 Dec" (E-2026-12-01-60). Each settings file carries `broker` from 2026-12-02; the events book's capital is 170,500 USD. The release check, the release and the install from its tag land before the books decide the 2026-12-02 plans, every book kept armed ("Yes, keep all armed"); the twin's clone stays on release-20261130-1. Until 2026-12-01 inclusive the Alpaca books trade as before with the twin alongside. After the first session, `docs/RUNBOOK.md` §8.16 steps 4 to 6 are read back |
| 8.7 | The public site on IBKR's numbers: each book's P&L of record from the twin's ledger, and the latest-session panel from the twin's records | A | ruled 2026-11-30 ("Yes, same release"). Built in the switch's release (E-2026-12-01-61): the exporter starts each book's IBKR record from a base row (the ledger's value at the last Alpaca session's close), and reads each book's latest session from the twin's verify, ledger and STARTED for the book's own slugs, aggregates only. Open: the events book's capital-by-strategy chart still reads `sleeve_scores.csv`, which stops at the switch, and the Alpaca record before 2026-12-02 is labelled but not shown (the page has had no earlier-record table since 2026-11-24) |
| 8.8 | The IBKR fixes ruled 2026-11-30: confirm refusals, the lost-connection guard, the login check and restart, the Sunday restart order; and the watch for a late-listed order | A; TL's go on the release | open: the release checks of 7b27144 and 796df79 were NO-GO (E-2026-11-30-66, -67); "Keep fixing tonight". They reach the twin's clone only after a check passes |
| 8.9 | Flatten the Alpaca paper accounts, which keep their positions after the switch | TL: a go on the order list, shown first | open. Not before 2026-12-02 (`docs/RUNBOOK.md` §8.16 step 7) |
| 8.10 | The comparison toward a live account: each book's IBKR fills scored against the official close, beside its Alpaca record up to 2026-12-01, for a go-live proposal, which also carries the MOC cap design, a live test of our impact on the print and the account structure (`docs/SYSTEM.md` §5, 2026-11-25) | A; the team decides | open. One session so far, and not like-for-like order sets (E-2026-12-01-60) |
| 8.11 | The twin's record: IBKR sent no commission reports for the 2026-11-30 executions; official closes are unmapped for six symbols listed on TXSE (E-2026-12-01-60); the after-close market-data feed (16:20) exited 11 on 2026-11-27 and 2026-11-30 (E-2026-11-30-67) | A | open |
| 8.12 | The read-only forward record of would-be MOC size reads the core's orders from Alpaca and needs an IBKR read path from the switch (`results/ops/IBKR_PAPER_MOVE_2026-11-25.md` §7) | A | open |

## Phase 9 — the CIO's review (team lead, 2026-12-02)

The rulings are `docs/SYSTEM.md` §5, "Team lead, 2026-12-02 — the CIO's review"; what the review found
is `EVIDENCE_LOG` E-2026-12-02-01. New shadow books reach the VM despite the freeze; any change to what
a live sleeve trades waits for the planned release after it.

| # | step | who | status |
|---|---|---|---|
| 9.1 | Capped ex-date shadow books (`cef_exdate_after_cap`, `cef_exdate_before_after_cap`, `units_exdate_after_cap`, `units_exdate_before_after_cap`): no name above 10% of the book, sides balanced, each paired with its original on the private scoreboard | A | started 2026-12-02 on `shadow` |
| 9.2 | The four live ex-date sleeves trade the capped rule: `ops/sleeves/events_sleeves.json` reads the capped books' decisions (or the uncapped functions take the cap), with a test, in the planned release after the freeze | A; TL's go on the release | open |
| 9.3 | Units ex-date: score every 2026 event through December, then put the units sleeves to the team lead again | A; TL rules | open |
| 9.4 | Borrow collected: IBKR's public file stored each night by the flat shadow book `borrow_collect` (`shadow/fetch/ibkr_borrow.py`) | A | started 2026-12-02 on `shadow`; the VM's reach to interactivebrokers.com and its free disk are checked on the first run |
| 9.5 | Borrow reported: `harness.report(..., fee_pct=)` prints a labelled net-of-measured-borrow line with coverage | A | done 2026-12-02 on `main` |
| 9.6 | Borrow reported for every book's shorts: a labelled net-of-measured-borrow line in each book's daily report (core, C4, events) from the stored file | A; live part in the planned release | open |
| 9.7 | Hedge shadow books: `core_rates_hedge` (v1 of Ryan's rule; Ryan confirms or replaces thresholds and sizing) and `specdiv_wait_beta` (each name's own IWM beta, shrunk toward 1; James reviews) | A builds; Ryan and James own the rules | started 2026-12-02 on `shadow` |
| 9.8 | Deeper, not wider: the next hunt takes the families held further (unit trusts: more sponsors, the rollover purchase side, sizing by ownership share) before any new family | A | open |
| 9.9 | The P&L record restarts at IBKR from zero on 2026-12-02 (team lead): orient and the daily page count each book from its ledger's value at the 2026-12-01 close, and print the three books summed | A | done 2026-12-02 (laptop tools) |
| 9.10 | The VM's own reports start the record at IBKR from the same base: `scripts/ops/risk_daily.py` `pnl_block` and `quantt/session/drawdown.py` start at the first IBKR row, so the risk report's to-date figure leaves out the first IBKR session's P&L and the drawdown record's high-water mark leaves out the base close | A; TL's go on the release | open: planned release after the freeze |
| 9.11 | The IBKR twin hardened after 2026-12-02 (team lead, 2026-12-03, "implement these"): IBKR's raw read saved before any check (`<day>/ibkr_raw.json`) and booked from on a later run; Alpaca's corporate actions read before the booking; one name that will not reconcile quarantined (`quantt/twin/quarantine.py`) so the rest books and the books not holding it trade (a book holding it is held: release check of f6c4a01, 2026-12-04); replays of 2026-11-30 and 2026-12-02; the health board's twin `quarantine` line; both installers refuse a book file the twin's loader cannot read (2026-12-04, from the ops tab) | A; TL's go on the release | built 2026-12-03 on branch `twin-hardening`; planned release after the freeze. Follow-up after the release (team lead, 2026-12-05, "release as is"): start a quarantine at the verify of a session whose send refused on the ledger check, so a change IBKR shows first at a send (an overnight split) stops only the books that answer for it from the next session |
| 9.12 | IBKR Flex statements as the second source for a lost session (`quantt/broker/ibkr_flex.py`, `quantt/twin/flex.py`): built, unused until the TL creates the token and query and `flex-check` passes (RUNBOOK §9.9) | A builds; TL creates the token and query | built 2026-12-03 on `twin-hardening`; waiting on the TL |

## Later

- A read-only dashboard, rebuilt fresh.
- New research work orders, written against `docs/BRIEF.md` and checked against
  `/graveyard` first. **The programme from 2026-10-09 is
  `results/cef/RESEARCH_PLAN_2026-10-09.md`.** It covers foundations
  (0 trials), zero-trial gates, then trials on the CEF, EVENTS, XASSET and GAMMA
  counters, under the team lead's rulings of 2026-10-09 (`docs/SYSTEM.md` §5).
  Two of its foundation items touch the live path, so each goes through a test
  and `/release-check`: the official-close mapping beyond NYSE, and the
  distribution-adjusted third P&L line.
