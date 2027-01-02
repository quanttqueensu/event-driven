# Evidence log

**The dated record a research report on this desk will be written from.** One entry per result,
ruling, release, incident or live-P&L day, from the desk's first commits (tag `pre-clean-slate`)
to today. What the pack is and the report skeleton the `supports:` field points at:
`results/report/README.md`. The format is checked by `scripts/report/evidence_log.py`; the
reproducer for the pack's figures is `python3 -m scripts.report.build_pack`.

**How it is appended to.**
- **Append-only.** A new entry goes at the end, in the same commit as the change it records
  (`CLAUDE.md`, research rules; `.claude/rules/report.md`). Live days are appended by
  `python3 -m scripts.report.snapshot_live` (ids `E-<date>-90` for the core, `-91` for C4).
- **Corrections are dated, never silent edits.** An existing entry is never changed or deleted.
  A correction is a new entry (`kind: correction`) giving the old and the new figure and what it
  supersedes. `build_pack.py` and `snapshot_live.py` refuse a log whose existing entries changed.
- **The backfill of 2026-11-03** (everything before the first live-day entry) was copied from
  the named files by the pack's agents, file by file, and is in date order; later entries are in
  the order they were appended.

**Tags on every figure.**
- `[S]` copied verbatim from the named committed file, not re-run by the pack (the default);
- `[V]` the named file itself labels the figure verified or re-run, or `build_pack.py` re-derived it
  from committed data;
- `[U]` the source labels it uncertain, or two sources disagree. Then both figures are given, each
  tagged `[U]`, and the entry says which is the record (`docs/SYSTEM.md` §0, order of authority).

**Eras.** `HISTORY` is everything before the 2026-09-28 clean slate, read from tag
`pre-clean-slate` (f6d155f) or `ibkr-final` (db795a9): **provenance, never evidence of what is
true now** (`CLAUDE.md`). Where a later correction superseded a HISTORY figure, both are shown,
dated. `ALPACA` is 2026-09-28 onward.

**Sources.** `path @ commit` is the file the figures were copied from and its last commit on
`main` (or the tag's commit). A branch file not yet on `main` says so. A live day cites the VM
pull it came from (`pull:<sha12>`, recorded in `data/live/<book>/pulls.csv`), because the commit
that adds it does not exist when it is written.

## Entries

### E-2026-07-28-01 · credit_rv, the first family: a real cross-sectional signal on credit ETFs that was far too small to pay for its own execution
- kind: result
- era: HISTORY
- date: 2026-07-28
- figures:
  - signal information coefficient (h=1..20) −0.076 to −0.082, t = −12 to −13 [S]
  - gross Sharpe, costs switched off +0.56 (CAGR +5.15% at 7.5% vol) [S]
  - net Sharpe, realistic costs −0.62 (CAGR −3.49%) [S]
  - net edge per trade at |s|≥2, ex-COVID +2.51bp, t = 3.71 [S]
  - trials consumed 82 against a pre-registered budget of 60 [S]
- source: `pre-clean-slate:results/credit_rv/FINDINGS.md` @ `f6d155f`
- supports: §6
- status: superseded by E-2026-07-30-01 (2026-07-30)

### E-2026-07-30-01 · credit_rv was killed at its sealed holdout: the gross edge was negative before costs (D1)
- kind: kill
- era: HISTORY
- date: 2026-07-30
- figures:
  - gross edge NEGATIVE before costs (−0.19%/yr) [S]
  - sealed holdout net SR −1.44, t −2.29 [S]
  - holdout n_obs 644; spec_id credit_rv.v1.20260730 [S]
  - credit_rv got 141 trials and a sealed holdout before being killed [S]
- source: `pre-clean-slate:results/credit_rv/HOLDOUT_OPENED.json` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `pre-clean-slate:results/AUDIT_2026-07-31.md` @ `f6d155f`
- supports: §6
- status: provenance only

### E-2026-07-30-02 · E1 (HYG vs JNK premium/discount reversion) died because the dislocation collapsed, not because the mechanism was wrong; its band form went to WATCH (D1 reclassified D5)
- kind: kill
- era: HISTORY
- date: 2026-07-30
- figures:
  - relative-premium σ_eq IS 2007–2019 65.2bp → OOS 2020–2023 14.2bp [S]
  - gross bp/turn IS 3.72 → OOS −0.15; net SR IS +0.64 → OOS −6.65 [S]
  - headline net conservative Sharpe −0.17 in-sample, −3.97 out-of-sample [S]
  - band form: Sharpe held 0.75→2.64→0.41→0.48 across eras while return fell 2.54%→0.05%/yr [S]
- source: `pre-clean-slate:results/e1/E1_RESEARCH_NOTE.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-30-03 · Night one found that HYG's published NAV is smoothed and that the ETF "opportunity" shrank with the smoothing: the stale-price well is dry in ETFs
- kind: result
- era: HISTORY
- date: 2026-07-30
- figures:
  - today's published-value change predicts tomorrow's +0.388; price change −0.005 [S]
  - published-value volatility 6.05% vs the fund's 9.51% [S]
  - smoothing and apparent opportunity by era: 2007–10 +0.580 / 187.9bp; 2011–14 +0.427 / 14.0bp; 2015–18 +0.303 / 5.6bp; 2023–26 +0.148 / 3.8bp [S]
- source: `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §3, §6
- status: provenance only

### E-2026-07-30-04 · S1-as-specified was killed: cross-issuer bond-price disagreement carries no information because every issuer buys from the same vendor (D1)
- kind: kill
- era: HISTORY
- date: 2026-07-30
- figures:
  - median disagreement 0.09bp, p99 1.03bp across 1,132 shared bonds [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §6
- status: provenance only

### E-2026-07-30-05 · S3 forced flow: index deletion of fallen angels causes real, temporary price pressure, but only as a rare crisis-regime sleeve (WATCH, D6)
- kind: result
- era: HISTORY
- date: 2026-07-30
- figures:
  - 16,388 bonds, 2003 to 2025 [S]
  - −424bp trough, t −17.5, 82–85% reversal with dropouts carried flat [S]
  - the first run showed a 414% recovery, caused by survivorship and broken event time [S]
  - crisis regime (>400 migrations/mo) fired 4× in 273 months; 104 migrating bonds vs 350 holdings is 5× noise [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §6
- status: provenance only

### E-2026-07-30-06 · S3-wrapper was killed: the fallen-angel ETF expression was a credit-quality premium in costume, and the unconditional pair beat the signal (D4)
- kind: kill
- era: HISTORY
- date: 2026-07-30
- figures:
  - alpha t 1.98 (need 3.0), HY beta −0.163, IG beta +0.123 (need ≤0.10) [S]
  - unconditional pair (0.37) BEATS signal-conditioned (0.03–0.24) [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-30-07 · raw-flow-z was killed: an ETF creation/redemption z-score is a precise zero, and the Treasury control is equally flat (D1)
- kind: kill
- era: HISTORY
- date: 2026-07-30
- figures:
  - 28,025 obs, all |t|<0.8 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-30-08 · Benchmarks and a random null trader were run through one accounting path; the null trader lost exactly its costs, so the accounting does not invent profit
- kind: method
- era: HISTORY
- date: 2026-07-30
- figures:
  - null trader lost 20.68% a year against a modelled cost of 21.2% a year [S]
  - before-cost Sharpe of the null trader −0.77 before the financing fix, −0.39 after [S]
- source: `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §2
- status: provenance only

### E-2026-07-31-01 · The 21.2%/yr cost headline was a full-sample artefact of 2007–14 ETF illiquidity; current-era cost is 1.73bp per trade, and fixing it rescued no dead signal
- kind: correction
- era: HISTORY
- date: 2026-07-31
- figures:
  - 2007–10 13.91bp/trade, 42.5%/yr; 2023–26 1.73bp/trade, 5.9%/yr [S]
  - current-era cost 1.73bp/trade, 3.7× cheaper than the full-sample 6.36bp [S]
  - ANGL modelled 4.334bp vs measured 1.735bp, over-charged by exactly 2.5× [S]
  - half-spread modelled/measured 1.00–1.02 on 7 of 8 names [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §2, §6
- status: provenance only

### E-2026-07-31-02 · single-fund-PD was killed: wide ETF premium/discount dispersion is NAV staleness, and trading it fades price discovery (D1)
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - dispersion EMB 28.6bp, ANGL 23.3bp, viability 6-19x cost [S]
  - PD predicts the NAV revision at t=15-24; where it predicts price the sign is positive (EMB +15.3, LQD +11.7, HYG +10.0) [S]
  - Treasury controls mid->mid t=-15..-18 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-31-03 · leadlag was killed: thin-wrapper lag was non-synchronous trading measured on a price that cannot be traded (D1)
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - raw mean t by group IG_long 17.7, HY 12.4, MBS 11.7, EM 11.0, PREF 9.5 on (H+L)/2 [S]
  - executable close-to-close overall mean t 5.20 -> −0.50 [S]
  - Treasury CONTROL +3.48, higher than every credit group but one [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-31-04 · nport-trace-nav was infeasible: the bonds that print on TRACE each day cover too little of a fund and are selected for news (D7)
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - daily TRACE coverage of HYG's N-PORT weight 17-30% and declining (26.5% in 2020 -> 17.4% in 2022) [S]
  - N-PORT 136,268 rows, 95.3% CUSIP overlap vs the live iShares file [S]
  - fair_val_level degenerate: 135,850/135,870 corporate bonds are Level 2 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-31-05 · dealer-constraint was killed: no credit name responds to primary-dealer inventory, and the Treasury control shows the same magnitude (D1)
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - ZERO credit names significant at any horizon 5-63d (best t=1.59, ANGL 42d) [S]
  - UST control mean t 0.95-1.50 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-31-06 · short-pressure was killed: crowded credit hedges do not reverse, and the rates comparison group scores higher (D1)
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - credit mean t 0.28/0.03/-0.20/-0.42 at h=1/3/5/10d; 2/10 names significant at the best horizon [S]
  - RATES comparison group 1.01/0.92/1.05/0.45 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-31-07 · pair-reversion was killed on arithmetic: the 22 pairs diversified, but costs do not, and the book could not reach the mandate's vol (D2 + capacity)
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - mean pairwise correlation +0.027, combined GROSS Sharpe +1.03, net -0.16 [S]
  - combined vol 0.37%; the 12% mandate needs 32.8x leverage against a ~2x Reg T ceiling [S]
  - capacity chain: all 22 pairs achievable vol 0.65%; best subset (both legs >$100M ADV) net SR +0.03 at 4.85% vol, ~0.15%/yr [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §5, §6
- status: provenance only

### E-2026-07-31-08 · The trial counters as they stood when the ETF search was stopped: LEGACY carried the ETF work, and each new data source got its own counter
- kind: counter
- era: HISTORY
- date: 2026-07-31
- figures:
  - LEGACY 162 (counter table, the file's canonical record) [`pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md`]; the record, because the file states the counter table is canonical and its prose is not [U]
  - "Global trial count: 156" and "the legacy counter (156)" (same file's header and prose); `results/credit_rv/trial_log.csv` "holds 156 numbered trials" [`pre-clean-slate:_archive/docs/SUMMER_2026_SUMMARY.md`]; not the record [U]
  - NPORT 1, BREADTH 4, DISP 3, DEALER 1, MBS 0, CEF 18, POSITIONING 1 [S]
  - "Thirteen mechanisms tested. Twelve dead."; the luck threshold had risen to about 3.2; our best real result was 0.37 [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/SUMMER_2026_SUMMARY.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §5, §6
- status: provenance only

### E-2026-07-31-09 · The pivot: "credit" had silently meant "credit ETFs"; the instruction "it has to be credit" opened closed-end funds
- kind: ruling
- era: HISTORY
- date: 2026-07-31
- figures:
  - none (a ruling)
- source: `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §3, §6
- status: provenance only

### E-2026-07-31-10 · The CEF premise was checked first: credit CEF discounts are about 150× the ETF gap, and the ETF decomposition reverses — the discount predicts price, not NAV
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - credit CEF discounts average −3.16% with sd 5.95%, p5 −11.88%, p95 +7.11%, roughly 150x the ETF gap [S]
  - discount → NAV revision: ETF t = +15 to +24 (artifact); CEF t = +1.72 (weak) [S]
  - discount → PRICE: ETF ~0; CEF t = −1.75 mean, 6/18 at t<−2 [S]
  - joint regression against trailing 21d price return: 11/18 funds keep a significant discount effect (mean joint t = −3.16) [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §2, §3, §6
- status: provenance only

### E-2026-07-31-11 · The first CEF sleeve was the first candidate to pass Test 7 (not a market exposure); its modern-era alpha t missed the 3.0 gate, and the gate was lowered to 2.0 on instruction
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - long 4 cheapest / short 4 richest, 5d hold: gross SR 1.06, net SR 0.76, CAGR 2.69%, vol 3.57%, maxDD −7.3% [S]
  - Test 7 full 2005–26: R² 0.005, alpha +2.68%/yr, t +3.11, 5/5 factor betas pass [S]
  - modern 2019–26: alpha +5.10%/yr, t +2.58, FAIL against a 3.0 gate [S]
  - era net SR 1.17 (2010–14), 0.62 (2015–19), 1.87 (2020–22), 0.13–0.32 (2023–26) [S]
  - opportunity narrowed: discount sd 15.22% → 9.52%, top-bottom spread 27.48% → 22.47% [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §3, §6
- status: provenance only

### E-2026-07-31-12 · Sizing up into dislocation was backwards: the strategy is best in calm markets, so vol targeting replaced dispersion sizing
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - net Sharpe by quintile of discount dispersion, calm → dislocated: 1.24 / 0.59 / 0.80 / -0.23 / 0.68 [S]
  - sizing up into dislocation produced 2008: -12.9% return at 35.8% vol with a -31.5% drawdown [S]
  - universe-wide flat gross 0.97 / net 0.73 → vol-target 6% gross 1.09 / net 0.72; turnover 24 -> 29/yr [S]
  - maxDD -27.1% → -15.4% (spec table) [`pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md`]; the record, because it is the measured row for the vol-targeted spec [U]
  - "Vol targeting cut full-sample drawdown −27% → −12%" [`pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md`; also HOW_WE_GOT_HERE §4.6]; not the record [U]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`
- supports: §3, §5, §6
- status: provenance only

### E-2026-07-31-13 · Hard group (muni) neutrality was measured and rejected: within-group demeaning throws away most of a thin cross-section
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - group-neutral, flat: gross 0.97 → 0.82, net 0.73 → 0.57 [S]
  - with only 18 funds across 5 groups, several groups hold 2-3 members [S]
  - later nextgen reading (GN-N1): traded turnover 1.5002× the reference, stress cap breached on 83.3% of last-12m days [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/cef/PREREG_GROUP_CAP_2026-09-16.md` @ `6217c96`
- supports: §6
- status: provenance only

### E-2026-07-31-14 · Sizing up on |z| was rejected: every threshold above zero lowers the Sharpe, so the edge is spread across the cross-section
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - every |z| threshold above zero lowers the Sharpe (0.81 → 0.40 → 0.29 → 0.27) [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-07-31-15 · How the names were chosen: a credit-only CEF list, a first cut on today's ADV that was then rebuilt point-in-time, and 17 names frozen at a $3m ADV screen
- kind: method
- era: HISTORY
- date: 2026-07-31
- figures:
  - staging universe is credit ONLY: municipal, high yield, bank loan, EM debt, and multi-sector credit; no equity or covered-call funds [S]
  - closed-end funds: 44 funds, 265,615 price rows, 232,799 value rows, back to 1986 [S]
  - the first version picked 18 funds using today's trading volumes; point-in-time rebuild improved net Sharpe 0.72 → 0.82 (median 8 eligible, up to 25) [S]
  - specification under test: 17 credit CEFs, PIT-eligible, ADV >= $3m evaluated per date [S]
- source: `pre-clean-slate:scripts/cef/stage_cef.py` @ `f6d155f`; `pre-clean-slate:_archive/docs/HOW_WE_GOT_HERE.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/RESEARCH_AND_METHODOLOGY.md` @ `f6d155f`; `pre-clean-slate:results/cef/HOLDOUT_PREREG.md` @ `f6d155f`
- supports: §2, §5
- status: provenance only

### E-2026-07-31-16 · The CEF search was stopped at ten specifications, with a deflated Sharpe that passed only because the trial count was recorded as ten
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - SEARCH STOPPED at 10 specifications; DSR haircut at N=10 is sqrt(2*ln 10) = 2.15 [S]
  - deflated Sharpe 0.956, roughly a 95.6% probability the edge is real [S]
  - 0.956 was computed at N=10 by a validate.py that hard-coded N_SPECS_TRIED = 10 [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/RESEARCH_AND_METHODOLOGY.md` @ `f6d155f`; `pre-clean-slate:ops/specs/cef_discount.frozen.json` @ `f6d155f`
- supports: §6
- status: superseded by E-2026-09-09-01 and E-2026-09-10-01 (2026-09-10)

### E-2026-07-31-17 · The CEF book was deployed to IBKR paper at $500k on a validation battery that later failed to reproduce
- kind: release
- era: HISTORY
- date: 2026-07-31
- figures:
  - evidence block: gross_sharpe 1.26, net_sharpe 0.82, vol_pct 6.0, cagr_pct 4.85, max_dd_pct -12.0 [S]
  - purged_walkforward "9/9 blocks positive, median 1.12, worst 0.01"; block_bootstrap_p_sr_le_0 0.0; deflated_sharpe 0.956; test7_alpha_t 3.11 [S]
  - known weaknesses: kurtosis 41.2; most recent walk-forward block 0.05; 2023-26 era net Sharpe 0.30 [S]
  - deployed at $751,463 gross, long $375,678 / short $375,784, net -$106 [S]
- source: `pre-clean-slate:_archive/ops/_archive/cef_discount.v5.20260731.frozen.json` @ `f6d155f`; `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §2, §4, §5
- status: superseded by E-2026-09-10-01 (2026-09-10)

### E-2026-07-31-18 · Day one: plain market orders rested overnight and filled pre-market, costing far more than the modelled spread; the order type was changed to MOC
- kind: incident
- era: HISTORY
- date: 2026-07-31
- figures:
  - traded $682,351, slippage $6,405, realised 0.94% vs modelled ~0.10%, ratio 9.4x [`pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md`]; $6,405 / $682,351, not the record [U]
  - 2026-07-31 overnight market orders realised 100.5bp against a 32.6bp breakeven [`pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md`]; the record, the figure CLAUDE.md rule 3 cites; it is the share-weighted mean of the 16 rows [U]
  - 16 fills, 120.6bp realised vs 15.5 modelled [`pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md`]; the simple mean of the 16 rows, not the record [U]
  - priced at decision prices +$50 (+0.01%); at fills −$7,350; difference $7,399 [S]
  - fills at 07:27 ET; worst names BIT 2.87%, DSL 2.62%, PFN 2.27% [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`
- supports: §4, §5
- status: provenance only

### E-2026-07-31-19 · Standing instruction: the paper book runs observe-only; the pre-committed kill rule became a human checklist and automatic drawdown suspends were raised to 99%
- kind: ruling
- era: HISTORY
- date: 2026-07-31
- figures:
  - original rule: KILL if, after 60 live sessions, (a) live net Sharpe < 0.0; (b) realised slippage exceeds modelled by more than 2x for 5 consecutive sessions; (c) top-bottom discount spread below 12% (half its current 22.5%) [S]
  - every book-level drawdown suspend is raised to 99% [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §5
- status: provenance only

### E-2026-07-31-20 · The 2026-07-31 audit tried twice to kill the alpha as a muni-vs-taxable bet and failed; the signal is a breadth machine, not a timing machine
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - live book 66% net short municipal CEFs and 57% net long multi-sector taxable; full-sample mean net muni −5.1% of gross [S]
  - Test 7 set alpha +8.21%/yr, t +5.67; + MUB, HYD, duration spread +8.83, t +5.67 [S]
  - all five CEF group factors: alpha +7.63%/yr, t +5.90, R² 0.0057; every group beta ≤ 0.025 [S]
  - IC 0.040 at 1d rising to 0.103 at 42d; IC/√h half-life 31.1 trading days; n = 41,000–42,000 fund-days per horizon [S]
- source: `pre-clean-slate:results/AUDIT_2026-07-31.md` @ `f6d155f`
- supports: §3, §6
- status: provenance only

### E-2026-07-31-21 · The audit diagnosed that the headline backtest entered at a price that did not exist (shift(1)), predicted its cost, and left it unfixed
- kind: correction
- era: HISTORY
- date: 2026-07-31
- figures:
  - gross SR shift(1) 1.26 → shift(2) 0.95 (−25%) [S]
  - net SR at hold=5 0.82 → 0.51 (−38%) [S]
  - the honest expected net Sharpe of the running configuration is 0.51 [S]
- source: `pre-clean-slate:results/AUDIT_2026-07-31.md` @ `f6d155f`
- supports: §2, §6
- status: superseded by E-2026-09-10-01 (2026-09-10)

### E-2026-07-31-22 · Specification, code and optimum disagreed on the holding period: the spec said 5 days, the sleeve traded every session, and the measured optimum was 2
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - net SR at shift(2), what MOC gets: hold 1 0.62, hold 2 0.73, hold 3 0.70, hold 5 0.51 [S]
  - turn/yr: hold 1 52.8, hold 2 36.8, hold 5 24.2 [S]
- source: `pre-clean-slate:results/AUDIT_2026-07-31.md` @ `f6d155f`
- supports: §2, §5
- status: superseded by E-2026-09-06-04 (2026-09-06)

### E-2026-07-31-23 · Order stacking during the fix: repeated armed runs queued orders unseen from fresh client ids, which established that the trade phase is not idempotent
- kind: incident
- era: HISTORY
- date: 2026-07-31
- figures:
  - reqAllOpenOrders() finally showed 79 PreSubmitted MOC orders [S]
  - end state: one clean set of 16 MOC orders, $27,790 notional [S]
- source: `pre-clean-slate:results/AUDIT_2026-07-31.md` @ `f6d155f`
- supports: §5
- status: provenance only

### E-2026-07-31-24 · The graveyard's two patterns: most deaths were stale-price artefacts, the next most common a control group scoring as well as the treatment
- kind: method
- era: HISTORY
- date: 2026-07-31
- figures:
  - six were stale-price artifacts: credit_rv (bid-ask bounce), S1 (one vendor prices every issuer), single-fund-PD (NAV staleness, sign positive), leadlag (non-synchronous trading), E1, nport-trace-nav [S]
  - three lost to their own control group: dealer-constraint, short-pressure, S3-wrapper [S]
  - two died on arithmetic: pair-reversion needed 32.8× leverage [S]
  - the well is dry in ETFs because APs arbitraged it (188bp → 3.8bp); CEF discount works because no AP mechanism exists there [S]
- source: `pre-clean-slate:results/AUDIT_2026-07-31.md` @ `f6d155f`; `.claude/skills/graveyard/SKILL.md` @ `20e9755`; `docs/HISTORY.md` @ `bdbe563`
- supports: §3, §6
- status: provenance only

### E-2026-07-31-25 · A distribution-cut filter was rejected: cuts do re-rate the discount, but the damage arrives at 63 days and excluding cut funds costs more breadth than it saves
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - 11,988 distributions across 44 funds, 1987–2026, of which 1,145 cuts [S]
  - cuts widen the discount −0.580pp at t+60; raises tighten +0.557 [S]
  - cut-minus-no-cut excess return at 63d −0.486%, t −2.91; at 5–21d |t| < 0.8 [S]
  - only one of eight variants beats baseline (+0.83 → +0.88 shift2), chosen after looking at eight [S]
  - CEF counter +9 [S]
- source: `pre-clean-slate:results/cef/DIST_CUT_NOTE.md` @ `f6d155f`
- supports: §6
- status: provenance only

### E-2026-07-31-26 · A Kalman state-space estimator was built and lost to a shorter rolling window; z_window 252 → 63 was recommended, at a cost of 29 trials
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - phi = 0.9722 measured, a 24.6-day dislocation half-life [S]
  - rolling z net SR: 21d 0.37, 63d 0.84, 126d 0.65, 252d (live) 0.69; turn/yr 63d 45.3, 252d 26.3 [S]
  - Kalman lam=30 gross 1.60, net 0.81 [S]
  - distribution cuts inside the Kalman: cuts-on 1.28 vs cuts-off 1.60 [S]
  - CEF source counter +29: 9 (distribution-cut study) + 16 (Kalman sweeps) + 4 (window control) [S]
- source: `pre-clean-slate:results/cef/ESTIMATOR_NOTE.md` @ `f6d155f`
- supports: §2, §6
- status: superseded by E-2026-07-31-28 (2026-07-31)

### E-2026-07-31-27 · Spec v3 (z_window 63, rebalance 2) was frozen and the 2024+ holdout pre-registered with a decision rule written before it was run
- kind: ruling
- era: HISTORY
- date: 2026-07-31
- figures:
  - spec_id cef_discount.v3.20260731: z_window 63, rebalance_days 2, execution shift 2 [S]
  - holdout window 2024-01-01 → 2026-07-30; rule ≥ +0.40 PASS, 0.00 to +0.40 WEAK, < 0.00 FAIL [S]
  - 0.40 is roughly half the pre-holdout net of 0.84; haircut at N=29 is sqrt(2*ln 29) = 2.60 [S]
- source: `pre-clean-slate:results/cef/HOLDOUT_PREREG.md` @ `f6d155f`
- supports: §5, §6
- status: provenance only

### E-2026-07-31-28 · The holdout was opened once and the z_window 63 change failed on net: the signal generalised but its turnover did not (the argmax lesson)
- kind: kill
- era: HISTORY
- date: 2026-07-31
- figures:
  - v3 (63/2), 646 days: gross_sharpe 1.75, net_sharpe -0.298, net_t_stat -0.48, cagr_pct -2.05 [S]
  - turnover_per_yr 102.6 (vs 45.3×/yr in-sample); cost_pct_of_gross 117.2 [S]
  - by year 2024 0.02, 2025 -1.12, 2026 0.61; verdict FAIL [S]
  - reference as deployed (252/5): gross 0.962, net 0.352, net t 0.56, turnover 32.0, cost_pct_of_gross 63.8 [S]
  - opened_utc 2026-07-31T21:47:15 [S]
- source: `pre-clean-slate:results/cef/HOLDOUT_OPENED.json` @ `f6d155f`; `pre-clean-slate:results/cef/ESTIMATOR_NOTE.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §5, §6
- status: provenance only

### E-2026-07-31-29 · Spec v4 reverted to z_window 252 and a 5-day rebalance after the holdout failure; the 16 queued MOC orders for the failed configuration were cancelled
- kind: release
- era: HISTORY
- date: 2026-07-31
- figures:
  - reverted to z_window=252, rebalance_days=5 (cef_discount.v4.20260731) [S]
  - the 16 MOC orders queued for Monday's close were cancelled [S]
- source: `pre-clean-slate:results/cef/ESTIMATOR_NOTE.md` @ `f6d155f`
- supports: §2, §5
- status: superseded by E-2026-07-31-30 (2026-07-31)

### E-2026-07-31-30 · Spec v5 set the calendar to 2 days with a cadence gate and fixed the order type at MOC; it was the live spec until the band
- kind: release
- era: HISTORY
- date: 2026-07-31
- figures:
  - rebalance_days changed 5 -> 2 on 2026-07-31 with user sign-off; the sleeve gained the cadence gate [S]
  - measured net Sharpe at shift(2): hold=1 0.62, hold=2 0.73, hold=3 0.70, hold=5 0.51, hold=10 0.30, hold=21 0.20 (36.8 vs 24.2 turns/yr) [S]
  - order_type MOC; on 2026-07-31 market orders filled at 07:27 ET at up to 2.9% from the decision price against a ~0.1% modelled cost [S]
  - capital_usd 500000.0; kill_drawdown 0.18, halve_drawdown 0.12, max_gross_exposure_usd 1300000.0 [S]
  - in force from 2026-07-31 to 2026-09-06 [S]
- source: `pre-clean-slate:_archive/ops/_archive/cef_discount.v5.20260731.frozen.json` @ `f6d155f`; `pre-clean-slate:_archive/ops/_archive/README.md` @ `f6d155f`
- supports: §2, §5
- status: superseded by E-2026-09-06-04 (2026-09-06)

### E-2026-07-31-31 · The first execution study rejected a no-trade band on the 5-day calendar and found that holding longer destroys the edge; price-weighting was recommended but never entered a frozen spec
- kind: result
- era: HISTORY
- date: 2026-07-31
- figures:
  - baseline hold 5d net 0.82; no-trade band 0.01 net 0.83; band 0.05 net 0.74 (rejected) [S]
  - hold 10d net 0.47, hold 21d 0.27 [S]
  - price-weighted, hold 5d: gross 1.37, net 0.98, modelled cost 265 → 215bp [S]
  - January CEF basis: +11.71bp/day, t 3.99, 20/23 Januaries positive, correlation with the deployed strategy -0.001 [S]
- source: `pre-clean-slate:results/cef/research/NICHE_EDGE_RESEARCH.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §2, §6
- status: superseded by E-2026-09-06-02 (2026-09-06)

### E-2026-09-01-01 · A 21-session silent outage ended: the book had refused to arm on a broker-port misconfiguration while every surface read "ok"
- kind: incident
- era: HISTORY
- date: 2026-09-01
- figures:
  - 21 consecutive silent dry-runs, 08-03 → 08-28, all ok_not_armed, reason "nothing listening on 127.0.0.1:4002" [V]
  - config/.env had IBKR_PORT=7497 (TWS paper) while the gateway serves 4002; corrected by ops/switch_broker.py at 2026-09-01 16:58 [S]
- source: `pre-clean-slate:_archive/results/ops/NUMBER_CONSISTENCY_2026-09-10.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`; `docs/HISTORY.md` @ `bdbe563`
- supports: §4, §5
- status: provenance only

### E-2026-09-01-02 · The units trap: a drawdown limit meant to be off at 99% was live at 0.99% because the code divides percent keys by 100
- kind: incident
- era: HISTORY
- date: 2026-09-01
- figures:
  - book_drawdown_suspend_pct read 0.99; cap = -abs(pct)/100 made it live at 0.99%, breached 2026-08-31 at -1.84%; now 99.0 [S]
  - kill_drawdown (0.18) and halve_drawdown (0.12) read by no code path [S]
  - pointing risk.py at kill_drawdown (0.18, a fraction) would arm a KILL at -0.18% [S]
- source: `pre-clean-slate:_archive/ops/books/phase0_book.json` @ `f6d155f`; `pre-clean-slate:.claude/skills/spec-change/SKILL.md` @ `f6d155f`; `pre-clean-slate:results/ops/hardening_2026-09-21/FINDINGS.json` @ `f6d155f`
- supports: §5
- status: provenance only

### E-2026-09-01-03 · The first MOC session realised a few basis points, but it was one session, and its own documents disagree on the cost, the dispersion and the fill count
- kind: live-pnl
- era: HISTORY
- date: 2026-09-01
- figures:
  - 15 fills, realised 2.8bp vs 12.1 modelled; n=1, dispersion ±93.8bp [`pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md`]; taken as the record because it is the per-session row with its modelled comparator that later documents cite, though broker_fills.csv is the authority and was not re-read [U]
  - one MOC session (2026-09-01, 15 fills), 3.4bp, dispersion ±25bp per fill [`pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md`]; not the record [U]
  - 2026-09-01: 19 broker-confirmed executions [`pre-clean-slate:_archive/results/ops/NUMBER_CONSISTENCY_2026-09-10.md`]; broker_fills.csv is the fact under SYSTEM.md §0's order of authority, so 19 executions is the record for the count [U]
- source: `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`; `pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md` @ `f6d155f`; `pre-clean-slate:_archive/results/ops/NUMBER_CONSISTENCY_2026-09-10.md` @ `f6d155f`
- supports: §4, §5
- status: provenance only

### E-2026-09-05-01 · An independent alpha audit confirmed the discount IC at a tradable lag, distinct from reversal, not credit beta, not one name, and present in every era
- kind: result
- era: HISTORY
- date: 2026-09-05
- figures:
  - 17 frozen names, 6,989 days, 1998-11-18 to 2026-09-02 [S]
  - IC 1d / 2d / 5d / 21d traded at close t+1: −0.053 (t −12.1) / −0.074 (t −11.6) / −0.096 (t −9.4) / −0.131 (t −6.1) [`pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md`]; the record, because the archived SYSTEM.md names this note as what settles the claim [U]
  - IC 0.040 at 1d and 0.097 at 21d, n = 41,000–42,000 fund-days per horizon [`pre-clean-slate:results/AUDIT_2026-07-31.md`]; a different construction, not the record [U]
  - operative cell −0.074, t −11.6, 57.9% of periods correctly signed; lagging a day costs ~31% of the 1d IC and ~10% of the 21d IC [S]
  - price-reversal control IC −0.046 (t −6.7); the two IC series correlate 0.575 [S]
  - beta on the equal-weighted universe +0.013, R² 0.0008 [S]
  - leave-one-out gross Sharpe 2.23 (without PFN) to 2.93 (without PHK) against 2.49 [S]
  - mean IC by period 1998-2004 −0.094, 2005-2010 −0.086, 2011-2015 −0.091, 2016-2020 −0.047, 2021-2026 −0.064 [S]
  - the deployed 13-name, ADV-filtered IC is about half the 17-name figure the docs quote (W4, 2026-10-11) [S]
- source: `pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md` @ `f6d155f`; `pre-clean-slate:results/AUDIT_2026-07-31.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/SYSTEM_2026-09-28.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §2, §3, §6
- status: provenance only

### E-2026-09-05-02 · The audit fixed the strategy's cost threshold: breakeven is 32.6bp per unit turnover, so whether the edge is harvestable is a question of execution
- kind: result
- era: HISTORY
- date: 2026-09-05
- figures:
  - 2-day rebalance, 6% vol target, T+1: gross 17.68%, Sharpe 2.90; net @ 15bp 1.57; net @ 30bp 0.23; net @ 50bp −1.46 [S]
  - turnover 21.5% of gross per day, 54x annualised [S]
  - breakeven 32.6bp full sample, 28.9bp for 2021-2026 [S]
  - survivorship: the panel contains only funds alive today; PDO 1,402 days of history, MHD 6,989 [S]
- source: `pre-clean-slate:results/cef/ALPHA_AUDIT_2026-09-05.md` @ `f6d155f`
- supports: §3, §5
- status: provenance only

### E-2026-09-06-01 · The short leg was charged for the first time: borrow cost about a quarter of a Sharpe on one day's fees, and availability bound on two Nuveen munis
- kind: result
- era: HISTORY
- date: 2026-09-06
- figures:
  - borrow 1.22%/yr on held short market value, 0.23 of Sharpe [S]
  - net after spread and borrow: calendar 2d 0.10; band 4.8% 0.43; band 6.4% 0.48 [S]
  - fees median 0.83%, mean 2.29%, max 10.56%; HYT 10.56, NAD 9.98, NVG 4.23 [S]
  - PHK 1.06%, PTY 1.09%, PCN 0.63%: premium does not predict borrow cost [S]
  - NAD binds at $44,978; 11.4% of the desired short book unfillable at $500k; capacity roughly $5m [S]
- source: `pre-clean-slate:results/cef/BORROW_NOTE_2026-09-06.md` @ `f6d155f`
- supports: §3, §5
- status: superseded by E-2026-09-10-05 and E-2026-09-10-06 (2026-09-10)

### E-2026-09-06-02 · On the 2-day calendar, a no-trade band dominated the calendar at matched turnover and stayed positive at 30bp where every calendar went negative
- kind: result
- era: HISTORY
- date: 2026-09-06
- figures:
  - 5,452 trading days, identical signal and T+1 MOC execution [S]
  - calendar 2d: gross 1.20, 31.1 turn/yr, net@15bp 0.33, net@30bp −0.55 [S]
  - band 4.8%: gross 1.16, 17.6 turn/yr, hold 12.6d, net@15bp 0.66, net@30bp 0.17 [S]
  - band 6.4%, which topped the swept column: gross 1.11, 14.2 turn/yr, net@15bp 0.71 [S]
  - turnover sd/mean 2015+: calendar 2d 12.2%, band 6.4% 20.9% (the band's turnover is less stable) [S]
  - capture after measured borrow: calendar 1.20 gross → 0.10 net, kept 8% [S]
- source: `pre-clean-slate:_archive/docs/PLAN.md` @ `f6d155f`
- supports: §2, §3
- status: provenance only

### E-2026-09-06-03 · The band width was derived from the cube-root law on measured target-weight dynamics, not swept; the sweep-topping 6.4% was deliberately not chosen
- kind: method
- era: HISTORY
- date: 2026-09-06
- figures:
  - σ_w = 0.04083/day, φ_w = 0.95280, κ_w = 0.04835, half-life 14.3d [S]
  - h* = 4.26% at 15bp, 4.85% at 22bp [S]
  - h(30)/h(15) = 1.260 against 2^(1/3) = 1.2599 [S]
  - 4.8% is the lower edge of the measured plateau (4.8–9.6%) [S]
- source: `results/cef/PREREG_BAND_2026-09-06.md` @ `9636502`
- supports: §2
- status: provenance only

### E-2026-09-06-04 · Spec v6 replaced the 2-day calendar with the 4.8% band (CEF trial 48), proved a byte-identical no-op with the key absent
- kind: release
- era: HISTORY
- date: 2026-09-06
- figures:
  - spec cef_discount.v5.20260731 → cef_discount.v6.20260906; band_width = 0.048; rebalance_days retained and inert [S]
  - Trial 48 of the CEF counter [S]
  - committed readout: turnover ~17.6×/yr against 31.1, average hold ~6 to ~12 business days, within 20 armed sessions [S]
  - the book had armed on 3 of 26 sessions when this was written [S]
- source: `results/cef/PREREG_BAND_2026-09-06.md` @ `9636502`; `pre-clean-slate:ops/specs/cef_discount.frozen.json` @ `f6d155f`
- supports: §2, §5
- status: provenance only

### E-2026-09-06-05 · Per-name OU reversion speed in the score was withdrawn: the z-score already carries κ^(1/2), so the extra term double-counts
- kind: kill
- era: HISTORY
- date: 2026-09-06
- figures:
  - band 6.4% net@15bp: A live z 0.70; C OU shrunk per-name κ 0.49; E raw κ 0.35 [S]
  - score = x·κ^p/σ^d, band net@15bp: p −0.50 0.70, 0 (live) 0.71, +0.50 0.65, +1.00 0.57 [S]
  - slope of log σ^d on log κ across 17 names −0.463 against OU's predicted −0.500 [S]
  - Trials: 0 — withdrawn [S]
- source: `pre-clean-slate:_archive/docs/PLAN.md` @ `f6d155f`
- supports: §2, §6
- status: provenance only

### E-2026-09-06-06 · Σ⁻¹α construction confirmed the concentration diagnosis and raised gross Sharpe, but bought breadth with turnover; it wins only if execution is cheap
- kind: result
- era: HISTORY
- date: 2026-09-06
- figures:
  - w ∝ Σ⁻¹(σz) (LW): gross 1.54, 44.4 turn/yr, net@15bp 0.28, BR_eff 3.95 vs live 1.20 / 31.1 / 0.33 / 2.24 [S]
  - turnover-matched: Σ⁻¹ band 6.4% net@5bp 1.11 vs live 0.97; net@30bp −0.03 vs 0.31 [S]
- source: `pre-clean-slate:_archive/docs/PLAN.md` @ `f6d155f`
- supports: §2, §6
- status: provenance only

### E-2026-09-06-07 · Sequential Σ⁻¹α plus a scalar band was rejected: the band gives back what Σ⁻¹ buys
- kind: kill
- era: HISTORY
- date: 2026-09-06
- figures:
  - at matched turnover gross 1.07, below plain α's 1.10 [S]
  - Σ⁻¹α + band 12.1% (sequential), 14.2 turn/yr: net@15bp 0.62 [S]
- source: `pre-clean-slate:_archive/docs/PLAN.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: provenance only

### E-2026-09-06-08 · A joint cost-aware optimiser beat the band at matched turnover but was not deployed, on turnover stability and an ADV modelling fork
- kind: result
- era: HISTORY
- date: 2026-09-06
- figures:
  - turnover-matched at 14.2 turns/yr: joint net@15bp 0.90 vs band 6.4% 0.70; c_model 25.2bp [S]
  - turnover stability era sd/mean 36.9% vs 11.9%; 2013–16 loses (0.92 vs 1.43) [S]
  - leaving ineligible names as decision variables puts 28% of gross in untradeable names and loses (0.54) [S]
- source: `pre-clean-slate:_archive/docs/PLAN.md` @ `f6d155f`
- supports: §2, §6
- status: superseded by E-2026-09-10-04 (2026-09-10)

### E-2026-09-06-09 · Effective breadth was 2.24, not 17: two-thirds of book variance was one unmanaged muni-versus-taxable factor
- kind: result
- era: HISTORY
- date: 2026-09-06
- figures:
  - PC1 3.6%, PC2 65.7% (muni vs taxable), PC3 9.6%, PC4–17 21.1% [S]
  - BR_eff = 2.24 of 17 names; IR computed on 17 names overstates by 2.75× [S]
  - effective breadth 1.17 on the live weights and 2.24 historically, as of 2026-09-07 [S]
- source: `pre-clean-slate:_archive/docs/PLAN.md` @ `f6d155f`; `docs/BRIEF.md` @ `df87c59`
- supports: §3, §5
- status: provenance only

### E-2026-09-06-10 · Combining the discount with a price-reversal signal was rejected: the price signal is almost entirely subsumed
- kind: kill
- era: HISTORY
- date: 2026-09-06
- figures:
  - optimal combined |IC| 0.0748 vs 0.0747 for discount alone = +0.1% [S]
  - price signal 95% subsumed (weights −0.95/−0.05) [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`
- supports: §6
- status: provenance only

### E-2026-09-06-11 · Cointegration pairs were listed among the rejected CEF construction variants, on the same figures as the ETF pair-reversion kill
- kind: kill
- era: HISTORY
- date: 2026-09-06
- figures:
  - gross 1.03 → net −0.16; needed 32.8× leverage against a 2× ceiling [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`
- supports: §6
- status: provenance only

### E-2026-09-08-01 · Team lead: keep the 17 as the liquid set, treat the other 27 CEFs as the illiquid tail and a sealed holdout, and add a 2023 time holdout to every fit
- kind: ruling
- era: HISTORY
- date: 2026-09-08
- figures:
  - Keep the 17. They already are the liquid set (median $5.6m ADV). The 27 are the illiquid tail [S]
  - Holdout: keep the 27 and add a 2023–2026 time holdout to every fit [S]
  - later correction: for the core book the 2023+ has been seen; 2024–26 was opened on 2026-07-31 [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §5
- status: provenance only

### E-2026-09-08-02 · Team lead's standing decisions of 2026-09-08: two trial counters (CEF and GAMMA), HALVE/KILL to be armed on broker NAV, paper indefinitely, retire the null trader
- kind: ruling
- era: HISTORY
- date: 2026-09-08
- figures:
  - Trial counters: two, CEF and GAMMA, each its own bar; GAMMA opened at 0 [S]
  - Judged on absolute return; derive the vol target, cap 20% [S]
  - Risk controls: arm HALVE/KILL on broker-confirmed NAV once W6 §A lands [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §5
- status: provenance only

### E-2026-09-08-03 · Dust orders: band HOLDs were leaking out as small live orders through a price mismatch; HOLDs were expressed in shares and a derived $517 minimum trade added
- kind: correction
- era: HISTORY
- date: 2026-09-08
- figures:
  - 12 orders/session of share-rounding drift, $3,019 gross, ~$14.91/session = 0.75%/yr of the book [S]
  - 1.52x/yr of phantom turnover against the band's pre-registered 17.6x readout [S]
  - min_trade_usd N = 1e4/(30 − 10.67) = $517.33, floored to $517 [S]
  - not a trial; the CEF counter stays at 48 [S]
- source: `pre-clean-slate:results/cef/DUST_ORDERS_2026-09.md` @ `f6d155f`; `pre-clean-slate:ops/specs/cef_discount.frozen.json` @ `f6d155f`; `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §2, §5
- status: provenance only

### E-2026-09-09-01 · The CEF trial counter was corrected from 18 to 48: it had missed the 29 trials of the estimator session and the band trial
- kind: counter
- era: HISTORY
- date: 2026-09-09
- figures:
  - the CEF row read 18 until today; 48 is correct [S]
  - it missed the +29 (9 distribution-cut + 16 Kalman sweeps + 4 window control) and the band trial [S]
  - GAMMA opened by the 2026-09-08 standing decisions at 0 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §5, §6
- status: supersedes the CEF 18 of E-2026-07-31-08

### E-2026-09-09-02 · The harness books raw-price returns, so longs were never credited distributions; the bias nets out on average but swings by era
- kind: correction
- era: HISTORY
- date: 2026-09-09
- figures:
  - band holdings path, 3,962 ex-dates, 2005–2026: −0.01%/yr full sample [S]
  - −0.77%/yr in 2010–14, +0.25 to +0.36 since 2015; standard deviation 1.23%/yr [S]
- source: `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §2
- status: provenance only

### E-2026-09-09-03 · The book's first real band trades were transmitted from the 2026-09-09 decision, sized against the epoch NAV row
- kind: live-pnl
- era: HISTORY
- date: 2026-09-09
- figures:
  - transmitted JFR SELL 4,630; MHD BUY 115; MQY BUY 185; NEA SELL 4,458 [V]
  - SKIP NAD +37 @ 11.15 = $413 < min_trade_usd $517 [V]
  - placement sized against the epoch NAV $500,000.00; the 09-09 mark of $504,573.20 is 0.914% larger [V]
- source: `pre-clean-slate:_archive/results/cef/FIRST_BAND_SESSIONS.md` @ `f6d155f`
- supports: §4
- status: provenance only

### E-2026-09-10-01 · The headline validation was re-scored at shift(2) with its announced embargo applied: the retired calendar fails its deflated-Sharpe bar at every trial count
- kind: correction
- era: HISTORY
- date: 2026-09-10
- figures:
  - point-in-time: gross 1.26 → 1.27 (shift(1), 14:37) → 0.94; net 0.82 → 0.83 → 0.51 [S]
  - walk-forward 9/9 (as run 07-31) → 8/9 (shift(1), 14:37) → 7/9, median 0.63, worst −0.45 [S]
  - block bootstrap P(SR≤0) 0.000% → 0.300%; 5th/95th 0.20/0.79 [S]
  - DSR 0.956 at N=10 → 0.870 at N=48 → 0.333 at N=48; also 0.588 at N=10, 0.197 at N=162 [S]
  - observed Sharpe 0.51 below the best-of-48 null of 0.60 [S]
  - shift(2) era gross: 2005-2009 −0.18, 2010-2014 1.26, 2015-2019 0.89, 2020-2022 1.74, 2023-2026 0.83 (universe 2.6 / 6.3 / 9.3 / 11.8 / 12.3 funds) [S]
  - counter stays at 48: a lookahead fix re-measures an existing trial [S]
- source: `pre-clean-slate:results/cef/EXECUTION_CONVENTION_2026-09-10.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`; `pre-clean-slate:ops/specs/cef_discount.frozen.json` @ `f6d155f`
- supports: §2, §5, §6
- status: supersedes the shift(1) figures (E-2026-07-31-16, E-2026-07-31-17, E-2026-07-31-21)

### E-2026-09-10-02 · "Gross 1.23 in-sample, 1.75 out-of-sample" was withdrawn as evidence: 1.75 is the gross of a holdout whose recorded verdict is FAIL
- kind: correction
- era: HISTORY
- date: 2026-09-10
- figures:
  - 1.23 reproduces from nothing currently runnable [S]
  - 1.75 is the gross of a holdout with net_sharpe -0.298 and cost_pct_of_gross 117.2 [S]
- source: `pre-clean-slate:results/cef/EXECUTION_CONVENTION_2026-09-10.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/PLAN.md` @ `f6d155f`
- supports: §5, §6
- status: provenance only

### E-2026-09-10-03 · The traded band policy has never been walk-forwarded, bootstrapped or deflated; its only figures come from the full-sample harness
- kind: result
- era: HISTORY
- date: 2026-09-10
- figures:
  - band 4.8% on the same panel: gross 1.17, net@15bp 0.67, turn 17.6×/yr, hold 12.6d [S]
  - band_frontier output byte-identical before and after the validate.py change [S]
- source: `pre-clean-slate:results/cef/EXECUTION_CONVENTION_2026-09-10.md` @ `f6d155f`; `docs/HISTORY.md` @ `bdbe563`
- supports: §2, §5
- status: provenance only

### E-2026-09-10-04 · The joint optimiser's comparison had been run against the band width not chosen; re-run against the live 4.8% band its edge was larger
- kind: correction
- era: HISTORY
- date: 2026-09-10
- figures:
  - as first written: matched at 14.2/yr, net@15bp 0.90 vs the band's 0.70, against band(T, 0.064) [S]
  - corrected: turnover-matched at 17.6/yr, net@15bp 0.91 vs the band's 0.67; +0.24 at 15bp, +0.26 at 5bp [S]
  - c_model "moved 25.4 → 20.1bp" [`pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md`]; the record for the corrected 20.1bp, which no other file contradicts [U]
  - c_model 25.2bp in the original turnover-matched table [`pre-clean-slate:_archive/docs/PLAN.md`]; disagrees with the 25.4 the correction says it moved from, not the record [U]
- source: `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`
- supports: §2, §6
- status: supersedes E-2026-09-06-08

### E-2026-09-10-05 · Borrow history overturned the one-day borrow estimate: the PIMCO premium funds had borrowed at double-digit fees over 2021–26
- kind: correction
- era: HISTORY
- date: 2026-09-10
- figures:
  - daily fee series by name, 2021-09-13 onward, 43 of 44 names, 52,978 rows, as built 2026-09-10 [S]
  - 2021–26 averages PTY 29.7% (max 178%), PFN 19.7%, PHK 16.6%, PCN 13.8%, PDO 13.4%, against 0.3–1% today [S]
  - every net-of-borrow figure computed on today's fees (the 1.22%/yr drag included) is suspect until re-measured [S]
  - on the live 4.8% band the top three borrow names are 28.2 / 27.1 / 12.1 = 67.4% of the drag (was "70%" on the retired calendar) [S]
- source: `docs/BRIEF.md` @ `df87c59`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`
- supports: §5
- status: supersedes E-2026-09-06-01

### E-2026-09-10-06 · The borrow-availability dispute could not be settled: the two sources never reported on the same day, and the public file died
- kind: result
- era: HISTORY
- date: 2026-09-10
- figures:
  - NAD available: 3,000 (public file, 2026-09-06 and -08) vs 83,942 (TWS tick 236, 2026-09-10) [V]
  - paired readings in the panel: zero; the public file returns HTTP 404 [V]
  - NAD fee 9.98 → 10.21 → 10.88 %/yr over the four dates [V]
  - no live short under 5× cover; NEA returned no availability tick [V]
- source: `pre-clean-slate:results/cef/BORROW_AVAILABILITY_2026-09-10.md` @ `f6d155f`
- supports: §5
- status: supersedes E-2026-09-06-01

### E-2026-09-10-07 · The IBKR arm rate and fill record as re-measured on 2026-09-10: few sessions armed, three dates with broker-confirmed fills, and a ledger of modelled fills
- kind: live-pnl
- era: HISTORY
- date: 2026-09-10
- figures:
  - 5 of 29 sessions reached ARMED: 08-31, 09-01, 09-04, 09-08, 09-09 [V]
  - "armed on 3 of 26 sessions" was stale, repeated undated in eight places [V]
  - 294 broker-confirmed executions, 3 fill dates (07-31: 257, 09-01: 19, 09-08: 18) [V]
  - 22 of 24 ledger trade dates are modelled, true only against the pre-epoch archive [V]
- source: `pre-clean-slate:_archive/results/ops/NUMBER_CONSISTENCY_2026-09-10.md` @ `f6d155f`
- supports: §4
- status: provenance only

### E-2026-09-10-08 · The honest CEF track record on IBKR was two NAV observations: the pre-epoch ledger had booked fills for sessions the account never made
- kind: live-pnl
- era: HISTORY
- date: 2026-09-10
- figures:
  - pre-epoch ledger booked 22 sessions of fills the account never made (broker port misconfigured 2026-08-03..2026-09-03) [S]
  - archived series 2026-07-30 → 2026-09-03 ends at 498,178.71; live restarts at 500,000.00 on 2026-09-08 [V]
  - NAV observations 2; trades in the live ledger 0; broker-confirmed fills post-epoch 0; quotable return +0.9146% over one session [S]
- source: `pre-clean-slate:results/ops/LEDGER_DIVERGENCE_2026-09-10.md` @ `f6d155f`
- supports: §4, §5
- status: provenance only

### E-2026-09-11-01 · The book is not short volatility in a way an option can profitably hedge: the convexity overlay's pre-written gate failed on both conditions
- kind: result
- era: HISTORY
- date: 2026-09-11
- figures:
  - β_ΔVIX −0.000092/pt, t −0.69 (NW5, n = 2,742); univariate −0.000343 (t −2.80) [S]
  - 0 of 10 worst 21-session windows start in the top VIX quintile [S]
  - SHORTVOL loading +0.105 (t +1.34) full sample [S]
  - full-model R² 0.036, alpha +10.09%/yr (t +5.05) [S]
  - IC by VIX tercile −0.0392 / −0.0417 / −0.0936 [S]
  - Feb–Mar 2020: book −3.98%, PHK −8.37%, the other sixteen names +4.39% [S]
  - Trials spent: 0 on either counter [S]
- source: `pre-clean-slate:results/cef/STRESS_BETA_2026-09-11.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/RESEARCH_STATE_2026-09-14.md` @ `f6d155f`
- supports: §5
- status: provenance only

### E-2026-09-11-02 · The live band held nothing before 2013-06-14, so the book has never traded a credit crisis; the documented flat-period count was wrong
- kind: correction
- era: HISTORY
- date: 2026-09-11
- figures:
  - flat on 2,126 of 5,456 sessions, first position 2013-06-14 (measured on the live band) [`pre-clean-slate:results/cef/STRESS_BETA_2026-09-11.md`]; the record, measured on the live policy [U]
  - "the 2411 dates before 2013 are flat" [`pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md`, CLAUDE.md landmine 6 as then written]; not the record [U]
  - traded sessions only: gross SR 1.551, 28.8 turn/yr, 2013-06-14 .. 2026-09-10; full panel 1.210 [S]
- source: `pre-clean-slate:results/cef/STRESS_BETA_2026-09-11.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`
- supports: §2, §5
- status: provenance only

### E-2026-09-13-01 · The options programme was closed: credit gamma is far more expensive than equity gamma and no declared conditioner times it; GAMMA stays at 0
- kind: kill
- era: HISTORY
- date: 2026-09-13
- figures:
  - variance ratio HYG (credit) 2.77x vs SPY (equity) 1.28x; HYG implied 7.78% vs realised 4.68% [S]
  - implied below subsequent realised on 9.1% of days full sample, 1.8% in 2023–2026 [S]
  - C3 beside C1: β +0.0097, t +2.42, incremental R² +0.0358 [S]
  - C3 on the 2023–2026 holdout falls to 24% of full sample, t +1.69; on the stated target −0.20 [S]
  - best cell C3 > 2.0 at −0.0113 [S]
- source: `pre-clean-slate:results/gamma/CREDIT_BASE_RATE_2026-09-13.md` @ `f6d155f`; `pre-clean-slate:results/gamma/PREREG_GAMMA_TIMING_2026-09-13.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §5, §6
- status: provenance only

### E-2026-09-13-02 · The vol scalar was measured over its history: the "1.5×" in the sizing note was never a bound, and the real bound is the gross-exposure cap
- kind: result
- era: HISTORY
- date: 2026-09-13
- figures:
  - 3,046 decision dates 2013-06-14 .. 2026-09-11: scalar median 1.330, mean 1.345 [S]
  - above 1.5 on 1,115 dates (36.6%); at the 2.5 cap on 75 (2.5%) [`pre-clean-slate:results/cef/VOL_SCALAR_2026-09-13.md`]; the record, measured on the traded window with its command named [U]
  - "pinned at its 2.5 cap on 5.2% of days" [`pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md`, 2026-09-06]; sample not stated, not the record [U]
  - 2026-09-11 scalar 0.06/0.0379 = 1.58; gross $813,682, 63% of max_gross_exposure_usd $1,300,000 [S]
  - Trials: 0 [S]
- source: `pre-clean-slate:results/cef/VOL_SCALAR_2026-09-13.md` @ `f6d155f`; `pre-clean-slate:_archive/docs/SYSTEM_AND_STRATEGY.md` @ `f6d155f`
- supports: §5
- status: provenance only

### E-2026-09-13-03 · The W3 go-live moved decisions to the morning on yesterday's complete pair and re-seeded the CEF ledger from broker positions at a clean epoch
- kind: release
- era: HISTORY
- date: 2026-09-13
- figures:
  - re-seeded at epoch 2026-09-11, NAV $500,000, at 2026-09-13 23:04 [V]
  - prod worktree detached at v2026.09.13.4 when IBKR was retired [S]
- source: `pre-clean-slate:results/ops/GO_LIVE_W3_2026-09-13.md` @ `f6d155f`; `pre-clean-slate:results/ops/LEDGER_NOOP_MORNING_2026-09-15.md` @ `f6d155f`; `pre-clean-slate:_archive/prod_state_2026-09-28/README.md` @ `f6d155f`
- supports: §2, §5
- status: provenance only

### E-2026-09-14-01 · Team lead, 2026-09-14: the frozen vol target stays in force until W6 derives a new one; retiring the null trader is open
- kind: ruling
- era: HISTORY
- date: 2026-09-14
- figures:
  - vol_target_annual stays in force (0.06 when this was decided) until W6 derives a new value [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5
- status: provenance only

### E-2026-09-15-01 · Ledger desyncs halted all three IBKR books: the morning schedule's first sessions sent orders the ledger never recorded; the last broker-confirmed fills were on 2026-09-15
- kind: incident
- era: HISTORY
- date: 2026-09-15
- figures:
  - cef_discount_paper halted 2026-09-15 08:39:04; benchmarks_paper 2026-09-14 17:25:10; phase0_null 2026-09-10 [V]
  - broker_fills.csv carries 4 executions on 2026-09-14 and 4 on 2026-09-15, filled in the closing auction [V]
  - UnbookedExecution: the broker reports 4 execution(s) that no ledger order accounts for [S]
  - last broker-confirmed fill 2026-09-15 [V]
- source: `pre-clean-slate:results/ops/LEDGER_NOOP_MORNING_2026-09-15.md` @ `f6d155f`; `pre-clean-slate:_archive/prod_state_2026-09-28/ops/HALT_cef_discount_paper.md` @ `f6d155f`; `pre-clean-slate:results/ops/ALPACA_MIGRATION_MANIFEST_2026-09-28.md` @ `f6d155f`
- supports: §4, §5
- status: provenance only

### E-2026-09-15-02 · Team lead (D19/D20): the paper account is scored on gross P&L with no borrow or execution cost
- kind: ruling
- era: HISTORY
- date: 2026-09-15
- figures:
  - none (a ruling)
- source: `pre-clean-slate:CLAUDE.md` @ `f6d155f`; `ng/05_research_no_borrow_rescore.md` @ `7b8eb25` (branch nextgen-20260914, no PR, unmerged)
- supports: §3, §5
- status: provenance only

### E-2026-09-16-01 · Spec v7 (group cap 0.30, gross ceiling 1.90×) was pre-registered on the nextgen branch as a risk change, not a return change; it never traded on IBKR
- kind: release
- era: HISTORY
- date: 2026-09-16
- figures:
  - spec cef_discount.v6.20260906 → cef_discount.v7.20260916 [S]
  - group_cap k = 0.30 from the pre-2023 median |net group weight| 0.304953; the argmax k = 0.15 (traded gross SR 1.706) was not chosen [S]
  - max_gross_stress = floor₀.₀₅(1.930940 − 0.02) = 1.90 [S]
  - v6 live band traded era: gross SR 1.537, ann 10.10%, vol 6.57%, maxDD −9.47%, turn 28.8/yr, max gross 2.77× [S]
  - v7 both: gross SR 1.724, vol 5.45%, maxDD −5.58%, turn 25.6/yr, max gross 1.90× [S]
  - paired change vs v6: traded −0.71 %/yr, t −1.06; pre-2023 −1.16 %/yr, t −1.71 [S]
  - counter on the nextgen branch: CEF 55 → 56, bar √(2 ln 56) = 2.836 [S]
- source: `results/cef/PREREG_GROUP_CAP_2026-09-16.md` @ `6217c96`; `docs/HISTORY.md` @ `bdbe563`
- supports: §2, §5
- status: superseded by the Alpaca v7 pre-registration, group_cap not adopted (2026-09-28)

### E-2026-09-21-01 · The hardening freeze decisions D1–D20: no external alerting, retire the null trader before re-arming, nextgen and spec v7 parked
- kind: ruling
- era: HISTORY
- date: 2026-09-21
- figures:
  - D3/D4: no external dead-man; alerts local only [S]
  - D6: retire phase0 BEFORE re-arm [S]
  - D14: nextgen and spec v7 parked and pushed, never merged; eligible after 20 clean sessions [S]
  - D19 (off-disk copy) and D20 (20-session bar: launch-to-trade ≤ 30 min, verifier PASS) are different questions from the 2026-09-15 D19/D20 scoring ruling [S]
- source: `pre-clean-slate:results/ops/hardening_2026-09-21/DECISIONS.md` @ `f6d155f`
- supports: §5
- status: provenance only

### E-2026-09-28-01 · IBKR was retired: a final flatten of 34 MOC orders was sent, reached the broker as PendingSubmit, and was left unconfirmed by the team lead's decision
- kind: incident
- era: HISTORY
- date: 2026-09-28
- figures:
  - all 12 com.quantt.* launchd jobs unloaded; launchctl list | grep quantt empty afterwards [V]
  - dry run: 34 whole-share USD stock positions, no open orders [V]
  - 15:05:57 ET re-read: exactly 34 open orders at the broker, all MOC, no duplicates, all PendingSubmit [V]
  - whether the account ended flat is unknown and will not be checked [S]
  - three scoped halts active in prod: cef_discount_paper, benchmarks_paper, phase0_null [V]
- source: `pre-clean-slate:results/ops/ALPACA_MIGRATION_MANIFEST_2026-09-28.md` @ `f6d155f`
- supports: §4, §5
- status: provenance only

### E-2026-09-28-02 · Team lead, 2026-09-28: move to Alpaca paper with one account per book, keep only the CEF book and the b6 benchmark, and hold main's CEF counter of 48 as authoritative
- kind: ruling
- era: HISTORY
- date: 2026-09-28
- figures:
  - Books: CEF strategy + b6 equal-weight credit benchmark; phase0/null trader, b1/b3/b4/b5 and credit_rv retire [S]
  - CEF trial counter 48 (main) is authoritative; nextgen's 53–56 were shadow research [S]
  - Spec: v7 from day one on Alpaca, superseding hardening D14 [S]
  - max_gross_stress re-derived on Alpaca; its 1.90 came from the IBKR-Canada account [S]
  - Capital $100k default per paper account [S]
- source: `pre-clean-slate:results/ops/ALPACA_MIGRATION_MANIFEST_2026-09-28.md` @ `f6d155f`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §5
- status: supersedes the nextgen counter of E-2026-09-16-01

### E-2026-09-28-03 · The 17-name v6 spec was tagged as the revert path for v7-on-Alpaca; ibkr-final marks the last IBKR-era commit
- kind: release
- era: HISTORY
- date: 2026-09-28
- figures:
  - spec_id cef_discount.v6.20260906, 17 names, capital_usd 500000.0, band_width 0.048, z_window 252 [S]
  - revert path example: spec-cef_discount.v6.20260906 [S]
- source: `ops/specs/cef_discount.frozen.json` @ `22b3a64` (tag spec-cef_discount.v6.20260906); `ibkr-final:ops/specs/cef_discount.frozen.json` @ `db795a9`; `.claude/skills/spec-change/SKILL.md` @ `b2b0509`
- supports: §2, §5
- status: provenance only

### E-2026-09-28-04 · IBKR was retired and the book moved to Alpaca paper, one $100k account per book, with both P&Ls recorded
- kind: ruling
- era: ALPACA
- date: 2026-09-28
- figures:
  - Accounts: "One Alpaca paper account per book, $100k each (the default)" [S]
  - Books: "The CEF strategy and the b6 equal-weight credit benchmark"; phase0/null trader, b1/b3/b4/b5 and credit_rv retire [S]
  - CEF trial counter: "48 is authoritative; adopting v7 makes it 49" [S]
  - The IBKR record ended "with 34 flatten orders left unacknowledged and the account's final state unknown by decision" [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`
- supports: §4, §5
- status: current (the scoring row was refined by E-2026-10-19-02; hosting by E-2026-10-07-02)

### E-2026-09-28-05 · Spec v7 for Alpaca spent two CEF trials: the universe cut 17 → 13 (trial 49) and a 1.80 gross ceiling derived from Reg T (trial 50)
- kind: counter
- era: ALPACA
- date: 2026-09-28
- figures:
  - Counter "CEF, 48 → 50. Bar √(2 ln 50) = 2.797" [S]
  - NAD, NEA, NVG, NZF "`shortable: false`, `borrow_status: hard_to_borrow`" on the first Alpaca probe [V]
  - G_stress = 1.843041 from NLV $100,000, m 0.50 (Reg T), w5 0.0425814 ending 2020-03-18; floored to 0.05 → `max_gross_stress` 1.80 [S]
  - without a cap "the 13-name band reaches 2.77× gross, and exceeds 1.80× on 13.2% of traded days" [S]
  - plateau: gross SR 1.141 / 1.155 / 1.170 / 1.174 / 1.168 / 1.160 at caps 1.60 / 1.70 / 1.80 / 1.843 / 2.00 / none [S]
  - `group_cap` not adopted: its rule gives k = 0.00 on 13 names (0.304953 on 17 [V]); R² of the 13-name P&L to the muni-minus-taxable spread 0.091 against 0.754 on 17 [S]
  - `min_trade_usd` 517 → 0.0, `capital_usd` 500,000 → 100,000, `risk.max_gross_exposure_usd` 1,300,000 → 260,000 [S]
- source: `results/cef/PREREG_ALPACA_V7_2026-09-28.md` @ `fcf0f27`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §3, §5
- status: current (v7's `sizing_multiplier` was later added by v8/v9: E-2026-11-01-01, E-2026-11-02-17)

### E-2026-09-28-06 · The v7 report-only backtest (2013-06-14 → 2026-09-21) showed the 13-name book weaker than the 17 overall but stronger since 2023
- kind: result
- era: ALPACA
- date: 2026-09-28
- figures:
  - v7-on-Alpaca (13 + cap 1.80): gross SR 1.17, ann 7.29%, vol 6.23%, maxDD −12.78%, turn 22.2/yr; net@5/15/30 0.99 / 0.64 / 0.10 [S]
  - v6 band, 17 names: gross SR 1.54, ann 10.15%, maxDD −9.47%, turn 28.8/yr; net@30 0.23 [S]
  - by era, v7: 2010–14 0.72 (2.2), 2015–19 0.82 (5.6), 2020–22 1.06 (6.7), 2023–26 1.90 (10.4), last 12m 1.60 (9.9) [S]
  - "This is a report, not a gate" — the change went ahead on tradability grounds whatever §5 showed [S]
- source: `results/cef/PREREG_ALPACA_V7_2026-09-28.md` @ `fcf0f27`
- supports: §2, §5, §6
- status: current; its 2023–26 rows mean the core's 2023+ is no longer sealed (E-2026-11-01-02)

### E-2026-09-28-07 · release-20260928-1: the first Alpaca runner release, laptop prod, DRY_RUN=1 until the team lead's go
- kind: release
- era: ALPACA
- date: 2026-09-28
- figures:
  - tag message: "First Alpaca runner release: laptop prod, DRY_RUN=1 until the team lead's go" (tag at aa244f4, created 2026-09-28 17:24:28 −0400) [S]
  - "The build, two independent reviews (quant, execution) and the fixes changed or settled these points" (flips deferred; reject skips a symbol; gate 8 on Reg T) [S]
  - release-check verdict: none recorded in the tag or the files read [U]
- source: `tag:release-20260928-1` @ `aa244f4`; `docs/RUNNER.md` @ `8ce0395`; `docs/ROADMAP.md` @ `82a30f6`
- supports: §2, §5
- status: superseded by release-20260928-2 (2026-09-28)

### E-2026-09-28-08 · release-20260928-2: verify reads closing-auction prints in a timestamp window (Basic-plan SIP 403 fix)
- kind: release
- era: ALPACA
- date: 2026-09-28
- figures:
  - tag message: "Verify reads auction prints with timestamp window (Basic-plan SIP 403 fix)" (b9cd0a3, 2026-09-28 19:56:27 −0400) [S]
  - release-check verdict: none recorded [U]
- source: `tag:release-20260928-2` @ `b9cd0a3`
- supports: §2, §5
- status: superseded by release-20260929-1 (2026-09-29)

### E-2026-09-28-09 · Go-live rulings: arm on 2026-09-29, trade day one to full target, no fallback from `cls` to `day`, skip a rejected name and send the rest
- kind: ruling
- era: ALPACA
- date: 2026-09-28
- figures:
  - none (a ruling)
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/ROADMAP.md` @ `82a30f6`
- supports: §4, §5
- status: current ("If cls is rejected: no trade" was overtaken on paper by the late_market exception, E-2026-09-29-02)

### E-2026-09-29-01 · The first armed Alpaca session sent 13 MOC (`cls`) orders; paper filled 2 and let 11 expire
- kind: incident
- era: ALPACA
- date: 2026-09-29
- figures:
  - "13 `cls` orders accepted at 10:33 ET, plan_sha `74154e1e…`, sent on the team lead's go" [S]
  - "paper filled 2 of 13 `cls` orders (PHK 4,019/4,019, PFN 1,529/2,227; eleven expired)" [S]
  - every NYSE auction printed more shares than were asked for; Alpaca staff say paper treats `cls` as a market order at the close with random partial fills [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`
- supports: §4, §5
- status: current

### E-2026-09-29-02 · Paper-only exception to the MOC rule: decide in the evening, send market `day` orders 8 to 2 minutes before the close, fully automatic
- kind: ruling
- era: ALPACA
- date: 2026-09-29
- figures:
  - "obviously this is unacceptable" (team lead) → `execution = {mode: late_market, window_minutes_before_close: [8, 2]}`, paper only [S]
  - schedule: evening 22:00 ET retrying every 30 min until 01:00; morning backstop every 30 min 06:00–15:15 ET [S]
  - "Fully automatic from 2026-09-29 evening: prod installed with DRY_RUN=0 and AUTO_ARMED" [S]
  - the two unhedged longs (PHK 4,019, PFN 1,529) were not flattened [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`
- supports: §4, §5
- status: current (never for a live-money account)

### E-2026-09-29-03 · release-20260929-1: evening decision, morning backstop, nightly collector and shadow benchmark
- kind: release
- era: ALPACA
- date: 2026-09-29
- figures:
  - tag message: "Evening decision + morning backstop, nightly collector, shadow benchmark, review fixes" (7051359, 2026-09-29 18:00:57 −0400) [S]
  - release-check verdict: none recorded; the commit is "Review fixes: send window, collector independence, no silent data loss" [U]
- source: `tag:release-20260929-1` @ `7051359`; `commit:7051359` (subject) @ `7051359`; `docs/RUNNER.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20260929-2 (2026-09-29)

### E-2026-09-29-04 · release-20260929-2: paper late-market execution (decide in the evening, send market `day` from 15:52)
- kind: release
- era: ALPACA
- date: 2026-09-29
- figures:
  - tag message: "Paper late-market execution (decide evening, send 15:52 market day), review fixes" (e465f56, 2026-09-29 19:15:44 −0400) [S]
  - release-check verdict: none recorded [U]
- source: `tag:release-20260929-2` @ `e465f56`; `docs/RUNNER.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261007-1 (2026-10-07)

### E-2026-10-07-01 · The laptop prod sent no orders on three of its first six sessions; two sources give different causes for 2026-10-06
- kind: incident
- era: ALPACA
- date: 2026-10-07
- figures:
  - "from 2026-09-30 to 2026-10-07 the laptop sent no orders on 2026-10-02, 2026-10-05 and 2026-10-06, each time because it was asleep or offline" (SYSTEM.md §5) [U]
  - "2026-10-06's 21 buying-power refusals"; "The old `min(buying_power, regt_buying_power)` refused 2026-10-06's catch-up plan that Alpaca would have accepted" (RUNNER.md) [U]
  - the two disagree on 2026-10-06's cause. SYSTEM.md ranks above design notes in SYSTEM.md §0, but neither cites a broker read; unresolved, both kept [U]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`
- supports: §4, §5
- status: current

### E-2026-10-07-02 · The cloud VM was chosen: Azure for Students, Standard_B2pts_v2 (Arm64) in canadacentral
- kind: ruling
- era: ALPACA
- date: 2026-10-07
- figures:
  - "The VM size is free for 12 months; anything else ... comes out of the $100 student credit" [S]
  - when the credit or the 12 months run out "the subscription is disabled and the book stops" [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/ROADMAP.md` @ `82a30f6`
- supports: §5
- status: current

### E-2026-10-07-03 · release-20261007-1: verify parses `sell_short` fills
- kind: release
- era: ALPACA
- date: 2026-10-07
- figures:
  - tag message: "Verify parses sell_short fills" (415eb59, 2026-10-07 10:39:29 −0400) [S]
  - release-check verdict: none recorded [U]
- source: `tag:release-20261007-1` @ `415eb59`
- supports: §2, §5
- status: superseded by release-20261007-2 (2026-10-07)

### E-2026-10-07-04 · release-20261007-2: the exposure gate becomes two checks, plans scale to fit, fills are polled and TCA is recorded
- kind: release
- era: ALPACA
- date: 2026-10-07
- figures:
  - tag message: "Exposure gate two checks, scale-to-fit, polling, TCA, regime-proof test, frontier repro" (fce577e, 2026-10-07 16:49:28 −0400) [S]
  - maintenance at the account's live measured ratio, "47.8% on 2026-10-06" [S]
  - slower rebalancing re-tested: "no slower policy matches or beats the live band on the fit period; no trial spent" [S]
  - release-check verdict: none recorded ("Execution-desk review after the first week") [U]
- source: `tag:release-20261007-2` @ `fce577e`; `docs/RUNNER.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261008-1 (2026-10-08)

### E-2026-10-08-01 · release-20261008-1: the Azure VM prod package and the late-market send-budget gate, after eight release-check NO-GOs
- kind: release
- era: ALPACA
- date: 2026-10-08
- figures:
  - tag message: "Azure VM prod package (systemd installer, Key Vault boot secrets, bootstrap, runbook) + late-market send budget gate" (e8fde26, 2026-10-08 08:56:06 −0400) [S]
  - commits marked "release-check no-go" #1 to #8 on 2026-10-07/08, the last being e8fde26 itself [S]
  - send budget `n_orders × 3 s + 42 s` (margin corrected from 30 s, release-check #7) [S]
  - final release-check verdict: not recorded [U]
- source: `tag:release-20261008-1` @ `e8fde26`; `git-log:35202aa..e8fde26` (commit subjects, 2026-10-07/08) @ `e8fde26`; `docs/RUNNER.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261008-2 (2026-10-08)

### E-2026-10-08-02 · release-20261008-2: a duckdb pin with no order-path change; the VM was armed at this tag
- kind: release
- era: ALPACA
- date: 2026-10-08
- figures:
  - tag message: "duckdb==1.5.2 pin (research R2 layer) + test_r2 httpfs skip; no order-path change" (d769fb3, 2026-10-08 10:36:15 −0400) [S]
  - "Armed 2026-10-08 11:35 ET at `release-20261008-2`" [S]
  - release-check verdict: none recorded [U]
- source: `tag:release-20261008-2` @ `d769fb3`; `docs/ROADMAP.md` @ `82a30f6`
- supports: §2, §5
- status: superseded by release-20261011-1 (2026-10-11)

### E-2026-10-08-03 · Prod cut over from the laptop to the VM the same morning, skipping the shadow, and the VM was made fully automatic
- kind: ruling
- era: ALPACA
- date: 2026-10-08
- figures:
  - shadow: "same 8 orders; 2 names 1 share apart, explained by equity read 0.02% apart" [S]
  - cut-over "2026-10-08 11:32–11:38 ET"; laptop launchd jobs unloaded and disabled [S]
  - first VM send: "the laptop's decided plan `c5f20357…` (8 orders)", approved by the team lead and sent by the VM's 15:52 timer [S]
  - "I want the VM fully automated and deployed" — `AUTO_ARMED` after the first armed send's verify PASSes [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/ROADMAP.md` @ `82a30f6`
- supports: §4, §5
- status: current

### E-2026-10-09-01 · On 2026-10-09 the VM refused both sends on the stress cap, for a plan that took gross down, and verify read PASS
- kind: incident
- era: ALPACA
- date: 2026-10-09
- figures:
  - "projected gross $182,154.75 > max_gross_stress 1.8 x equity $100,666.16" [S]
  - sized at 1.7994× the evening's equity ($101,229.74); equity 0.56% lower at 15:52, so 1.8095× live [S]
  - the plan took gross down from $183,413.36 to $182,154.75; refusing it left the book at 1.83× [S]
  - replay of 40 recorded runs (38 replayable): the old rule passed 10-07 by $168 and 10-08 by $765, refused 10-09 by $956 at 15:52 and $702 at 15:55; the new code refuses none [S]
- source: `docs/RUNNER.md` @ `8ce0395`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §4, §5
- status: current (fixed by E-2026-10-11-01, E-2026-10-11-02)

### E-2026-10-09-02 · Real capital was planned, the target set at ≥10%/yr gross, the book made alpha-only, and EVENTS and XASSET opened as counters
- kind: ruling
- era: ALPACA
- date: 2026-10-09
- figures:
  - "≥10%/yr absolute return, measured gross of costs, with net shown beside it. Reg T for now (`max_gross_stress` 1.80). The vol target is derived under W6 (cap 20%)" [S]
  - "the real-money cost re-run is the gate for deploying any capital" [S]
  - the 27-name holdout opened for event trades; "The 2023-01-01 time holdout stays sealed" [S]
  - a passing sleeve runs "Inside the CEF account, one combined book"; dividends on paper get a third, distribution-adjusted P&L line [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §3, §4, §5
- status: superseded by E-2026-10-28-05 (2026-10-28) for "real capital soon", by E-2026-10-27-01 (2026-10-27) for "one combined book", and by E-2026-11-01-02 (2026-11-01) for "2023+ stays sealed" as applied to the core

### E-2026-10-09-03 · The research plan put C4 (the z-score on other CEF families) on the slate to add breadth, the book's binding weakness
- kind: method
- era: ALPACA
- date: 2026-10-09
- figures:
  - "The book's effective breadth is a small fraction of its name count — 1.17 on the live weights and 2.24 historically when this was written (2026-09-07 [S]) — because most of its variance is one factor: municipal CEFs against taxable ones ... This is the biggest hole in the strategy" (BRIEF.md §1) [S]
  - the group spread M5: "Taken by accident at 92.5% of risk" (BRIEF.md M5 row) [S]
  - "N independent sleeves of equal Sharpe combine to about √N times that Sharpe" (SCALING_RESEARCH_2026-10-08, "Arithmetic") [S]
  - "Return comes from breadth and the vol target"; plan row 9: "C4: discount z-score on equity, preferred and multi-asset CEF families", kill on "D1/D4, or correlation with the book ≥ 0.5" [S]
- source: `docs/BRIEF.md` @ `df87c59`; `results/cef/SCALING_RESEARCH_2026-10-08.md` @ `8315ba7`; `results/cef/RESEARCH_PLAN_2026-10-09.md` @ `deba719`
- supports: §2, §3, §6
- status: current; the 1.17 / 92.5% figure was later shown to be a 17-name fact (E-2026-10-12-02)

### E-2026-10-11-01 · The stress cap is judged on the lower of the sized and the live equity for a plan that adds gross; a plan that cuts gross always passes
- kind: ruling
- era: ALPACA
- date: 2026-10-11
- figures:
  - judging on sized equity alone "lets an adding plan exceed the derived G_stress 1.843 × live once equity falls more than 2.34% after decide" [S]
  - a no-trade day not explained by DRY_RUN, arming or a halt becomes a `MISSED:` FAIL [S]
  - pre-flight: the worst one-day loss of the book held into 2026-10-12 was $2,074.61 (2.06% of equity) on 2026-03-20 [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-10-11-02 · release-20261011-1: the missed-day fix, release-check GO on cd5082e after a NO-GO on b3e4e9e
- kind: release
- era: ALPACA
- date: 2026-10-11
- figures:
  - tag message: "Missed-day fix: stress cap on the lower of sized and live equity (team lead 2026-10-11), fit rounds whole shares the safe way, missed days FAIL, evening pre-flight. Release-check GO 2026-10-11 on cd5082e." [S]
  - "Release-check of b3e4e9e (2026-10-11) said NO-GO on one order-path defect" (commit cd5082e) [S]
- source: `tag:release-20261011-1` @ `cd5082e`; `commit:cd5082e` (message body) @ `cd5082e`; `docs/RUNNER.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261014-1 (2026-10-14)

### E-2026-10-11-03 · W4: the signal the book actually trades is about half as strong as the documents quoted, and no artifact explains it
- kind: result
- era: ALPACA
- date: 2026-10-11
- figures:
  - deployed 13 with the ADV filter: IC "−0.033 (t −1.68) on 523 non-overlapping dates" [S]
  - factor alpha "t 2.94 daily on FF5 + momentum, every |β| ≤ 0.021; 3.22 monthly with Pástor–Stambaugh" [S]
  - "half the summed IC sits on December–January signal dates"; none of bounce, stale NAV, distributions, ex-dates or crises explains more than about 7% [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `results/cef/W4_ARTIFACTS_2026-10-11.md` @ `b466565`
- supports: §2, §5, §6
- status: current

### E-2026-10-12-01 · SYSTEM.md's IC row was corrected: the −0.074 is the wide 17-name set, the deployed book's is −0.033
- kind: correction
- era: ALPACA
- date: 2026-10-12
- figures:
  - wide 17-name set, no ADV filter: "−0.078, t −11.1, 2005–22; the −0.074 quoted elsewhere" [S]
  - deployed 13 with the ADV filter: "−0.033 (t −1.68)" [S]
  - record: the deployed figure for anything about the book that trades (team lead, 2026-10-12: "Corrected") [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/BRIEF.md` @ `df87c59`
- supports: §2, §5
- status: supersedes the −0.074 row as a statement about the book (provenance at tag pre-clean-slate)

### E-2026-10-12-02 · W10-B: the "BR_eff 1.17, 92.5% of risk" figure is a 17-name fact; the deployed 13's fit book had median BR_eff 3.30, and its edge is within-group selection
- kind: correction
- era: ALPACA
- date: 2026-10-12
- figures:
  - "today PC2 is 92.5%, BR_eff 1.17, net muni weight −74.9%" is "a 17-name measurement from before v7" (W10_PARTB) [U]
  - 13-name deployed fit book: BR_eff median 3.30 (p10–p90 2.25–5.55), between risk share 0.140 (W10_PARTB) [U]
  - record: W10_PARTB for the deployed 13 (the later dated note, by its method); BRIEF.md §1 still reads "1.17 on the live weights" and was not edited [S]
  - within −9.07bp/z (t −3.02), between −3.29 (t −0.87); "today's book is 67% between (long multi, short muni and JFR)" [S]
- source: `results/cef/W10_PARTB_2026-10-12.md` @ `b466565`; `docs/BRIEF.md` @ `df87c59`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §2, §3, §6
- status: current

### E-2026-10-12-03 · The real-money cost gate failed: net of measured borrow the deployed book lost money over 2021-09-14 → 2022-12-30, so real capital waits
- kind: result
- era: ALPACA
- date: 2026-10-12
- figures:
  - gross, total returns: +9.63%/yr (SR 1.57) [V]
  - measured borrow (IBKR FEE_RATE by name-date): −13.11%/yr [V]
  - net, MOC at the print: −3.51%/yr (t −0.65 / −0.64; CI [−11.5, +5.6]); net at 30bp −11.57 [V]
  - "The short book paid a short-weighted 19.91%/yr in that window, against a breakeven fee of 14.58%/yr (at MOC)" [V]
- source: `results/cef/REAL_MONEY_COSTS_2026-10-12.md` @ `7e8dc83`
- supports: §5
- status: current

### E-2026-10-12-04 · Live NAV quality: Yahoo served stale NAV copies at decision time, and real orders were sized on them
- kind: incident
- era: ALPACA
- date: 2026-10-12
- figures:
  - "stale copies at decision time on 28 of 73 checkable name-days on the laptop" [S]
  - "11 submitted orders were in a name whose own NAV" was stale [S]
- source: `results/cef/LIVE_NAV_QUALITY_2026-10-12.md` @ `eeb5cb2`; `docs/RUNNER.md` @ `8ce0395`
- supports: §2, §5
- status: current (answered by E-2026-10-13-01)

### E-2026-10-12-05 · Appendix — CORE-a/CORE-b: no distribution adjustment around specials, and no December–January tax-loss sleeve or gate
- kind: kill
- era: ALPACA
- date: 2026-10-12
- figures:
  - (a) around specials the deployed z "reads funds rich and is right (slope −49.5bp/z, t −3.76; 22 dates, D7)" [S]
  - (b) the loser/winner gradient holds in Feb–Nov too; "there are 9 seasons (D7)"; kept as a declared stratum; zero trials [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-13-01 · The stale-NAV gate was redesigned the same day to defer and hold rather than drop, and starts in report mode
- kind: ruling
- era: ALPACA
- date: 2026-10-13
- figures:
  - the first rule "Use CEFConnect, else drop" was replayed: "on 2026-10-05 the drops would have flattened the whole book" [S]
  - under the redesign, worst case "2026-10-05: 9 names held, 4 left eligible, so the whole book holds that day"; "No date flattens the book" [S]
  - "Report mode first, `on` after a measured week" [S]
  - the released book json still sets `data.stale_nav = report` at 4485a96 [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`; `ops/books/cef_discount_book.json` @ `de75da4`
- supports: §2, §5
- status: current

### E-2026-10-13-02 · Appendix — E1-G1a: E1's short-acquirer leg cannot be built at Alpaca for munis, where the merger-pair effect lives
- kind: kill
- era: ALPACA
- date: 2026-10-13
- figures:
  - pending muni acquirers "1 of 2 shortable (NZF no, MMU yes)"; historical muni acquirers "7 of 23 on today's flags: FAIL" [S]
  - taxable (78%) and equity (62.5%) pass, but their at-announcement medians (+4.6bp, +15bp [S]) are under E1's kill line; zero trials [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-14-01 · release-20261014-1: the stale-NAV gate in report mode, MISSED on a send scaled to zero, the exact fit and the third P&L line
- kind: release
- era: ALPACA
- date: 2026-10-14
- figures:
  - tag message: "stale-NAV gate in report mode (record failure never stops the session; no scripts/ on the send path); verify MISSED on a zero-order send; exact fit; phase 0 (third P&L line, borrow snapshot, ADV-NaN guard)" (0e99db2) [S]
  - "Release-check said GO on the second run, after the first run's two defects were fixed"; the first run was NO-GO on 35c6514 [S]
  - installed on the VM, armed, "at 17:05 ET, after the day's send" [S]
  - exact fit: on the 2026-10-07 plan after a 0.5% dip it keeps 98.7% of traded notional against the grid's 72.0%; mean share kept 48.3% → 60.0% over 1,741 binding draws [S]
- source: `tag:release-20261014-1` @ `0e99db2`; `commit:0e99db2` (message body) @ `0e99db2`; `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261019-1 (2026-10-19)

### E-2026-10-14-02 · CEF 50 → 52: C5 (the opening-auction fill) became trial 51 and C4 (the z-score on five other CEF families) trial 52
- kind: counter
- era: ALPACA
- date: 2026-10-14
- figures:
  - "Both are judged at N = 52, bar √(2 ln 52) = 2.811" [S]
  - C4's holdout "ends 2026-09-30, fixed" [S]
  - C4 universe: "74 of the 105 pool funds tradable and shortable, all easy to borrow", frozen at one `GET /v2/assets` read at 2026-10-14T21:40:33Z [S]
  - by family: sector 29, covered-call 15, multi-asset 15, preferred 9, domestic 6 [S]
  - breadth: the declared C4 book's median eligible funds per session is 10 over the fit 2005–22 (13 in 2023–26); "The deployed 13 have a median of 5 eligible by the same rule over 2013–22"; "Breadth is about twice the deployed set's" [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/cef/PREREG_C4_FAMILIES_2026-10-13.md` @ `9131197`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §6
- status: current

### E-2026-10-14-03 · C4 (CEF trial 52) passed all six fit stages: gross Sharpe 1.217 over 2005–22, positive in 16 of 18 years, with costs flipping its sign by 30bp
- kind: result
- era: ALPACA
- date: 2026-10-14
- figures:
  - 74 frozen funds, 65 with paired price and NAV before 2023; fit 2005-02-22 → 2022-12-30, 4,497 sessions, CRSP total return [S]
  - gross SR 1.217, ann 7.16%, vol 5.89%, turn 38.1/yr; net@5/15/30 0.894 / 0.247 / −0.724, flips between 15 and 30bp [S]
  - `_dsr` 0.991 at N = 52, NW t 5.32; both independent reviews confirmed the fit [S]
  - eras: 2005–09 1.135, 2010–14 1.004, 2015–19 1.217, 2020–22 1.686 [S]
- source: `results/cef/C4_RESULT_2026-10-14.md` @ `daac2bb`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §2, §6
- status: current

### E-2026-10-14-04 · Appendix — C5 (CEF trial 51), the opening-auction fill, was killed at the fit: a placebo earned more than the treatment
- kind: kill
- era: ALPACA
- date: 2026-10-14
- figures:
  - gain +293bp/yr (SR 1.16, t 2.82, 2016–22 WIDE); the same open fill on the trade decided a day earlier earns +351bp/yr [S]
  - also fails D4 (MUB β −0.22) and `_dsr` (0.61 at N = 52) [S]
  - holdout opened once on 2026-10-19 under the D-5 repair rule: G +313.6bp/yr, SR 2.12, NW t 4.66, the fit's sign; "C5 stays KILLED (D1)" [S]
  - evidence outcome (2026-10-27): gain PRESENT, lagged-placebo split INCONCLUSIVE (t −0.56) [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/cef/C5_RESULT_2026-10-14.md` @ `6096ef9`
- supports: §6
- status: current (D1; evidence PRESENT / INCONCLUSIVE)

### E-2026-10-14-05 · Appendix — XASSET-X1, credit and rates trend (MOP TSMOM on nine ETFs): D1
- kind: kill
- era: ALPACA
- date: 2026-10-14
- figures:
  - slate declared at N = 4, bar √(2 ln 4) = 1.665 [S]
  - sized gross Sharpe 0.41, NW t 1.62 < 1.96 (2008-05 to 2022-12); holdout Sharpe −0.39; spanned by AQR TSMOM^FI (alpha t 0.65) [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/xasset/XASSET_RESULTS_2026-10-14.md` @ `c52a3ec`
- supports: §6
- status: current (D1; spanned, D4 in substance)

### E-2026-10-14-06 · Appendix — XASSET-X2, front-running pension rebalancing (SPY vs IEF): D1
- kind: kill
- era: ALPACA
- date: 2026-10-14
- figures:
  - Sharpe 0.33, NW t 1.59 (2002-09 to 2022-12); the rates control scores 0.18; 57 turns a year, net −1.09 at 15bp; holdout 0.25 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current (D1)

### E-2026-10-14-07 · Appendix — XASSET-X3, month-end Treasury extension: real effect, but term premium in a part-time wrapper (D4, and D2)
- kind: kill
- era: ALPACA
- date: 2026-10-14
- figures:
  - Sharpe 1.04, NW t 4.94; `_dsr` 0.999; but TERM β 0.34 / 0.33 (> 0.10); 58 turns a year, net −0.42 at 15bp; holdout 0.59 [S]
  - the TERM-hedged re-open was closed at the power gate on 2026-10-28: P(pass) ≤ 0.13 over 10 years [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current (D4; re-open UNDERPOWERED)

### E-2026-10-14-08 · Appendix — XASSET-X4, multi-asset trend: D4 on the historical-mean rule; the XASSET slate closed with no sleeve
- kind: kill
- era: ALPACA
- date: 2026-10-14
- figures:
  - Sharpe 0.45, NW t 1.964; alpha t 1.00; `_dsr` 0.58; holdout 0.19; spanned by AQR TSMOM (t 5.3) [S]
  - "XASSET is at 4 = N. The slate is closed" [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current (D4)

### E-2026-10-18-01 · C4's holdout, opened once, first read gross Sharpe 0.725 and net −0.304 at 15bp (labelled D2)
- kind: result
- era: ALPACA
- date: 2026-10-18
- figures:
  - holdout 2023-01-03 → 2026-09-30, 939 sessions: mean daily gross +2.07bp (+5.20%/yr), gross SR 0.725 (NW t 1.32) [S]
  - net 0.382 / −0.304 / −1.332 at 5 / 15 / 30bp; 2023–24 +12.78%/yr, 2025–26 −3.50%/yr [S]
  - 82% of the holdout P&L in the ex-date window [0,2] (fit 33%) [S]
- source: `results/cef/C4_RESULT_2026-10-14.md` @ `daac2bb`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §2
- status: superseded by E-2026-10-18-02 and the ruling E-2026-10-19-01 (2026-10-19)

### E-2026-10-18-02 · An independent review found four bad IGR price bars in C4's holdout; corrected, gross Sharpe is 1.434 and net at 15bp turns positive
- kind: correction
- era: ALPACA
- date: 2026-10-18
- figures:
  - four bars (2026-07-29, 08-04, 08-07, 08-11), post-split basis inside a raw pre-split series, flagged by Stage 0 Q5 on 2026-10-14 and never triaged, "costing −10.87% of capital" [S]
  - as committed: gross SR 0.725, net@5/15/30 0.382 / −0.304 / −1.332, NW t21 1.32 [S]
  - corrected: gross SR 1.434, net@5/15/30 0.999 / +0.130 / −1.174, NW t21 2.89 [V]
- source: `results/cef/C4_RESULT_2026-10-14.md` @ `daac2bb`
- supports: §2, §5
- status: supersedes E-2026-10-18-01

### E-2026-10-18-03 · Appendix — SS5-MA / SS5-IBKR: equity merger arbitrage is D4 in costume on the published evidence; IBKR's cost and unlocks measured
- kind: kill
- era: ALPACA
- date: 2026-10-18
- figures:
  - MP2001's index manager net of costs: α t 2.9, β 0.12, and β 0.49 in months below −4% (a short index put) [S]
  - regex reader right on all fields for 0 of 16 sampled deals; IBKR would short the six munis Alpaca cannot at 0.83–5.15%/yr today; zero trials [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-19-01 · C4's verdict is the corrected book: PASS, with a recorded deviation, paper only and no real-money sleeve
- kind: ruling
- era: ALPACA
- date: 2026-10-19
- figures:
  - verdict book: gross SR 1.434, net@15 +0.130; "Stage 9 (net@15 > 0) now passes, so the D2 label does not apply" [S]
  - paper only because "The grid turns negative by 30bp" and borrow is a single-snapshot counterfactual at 0.000%/yr; measured borrow cost the core 13.11%/yr over 2021-09-14 → 2022-12-30 [V]
  - "The CEF counter stays at 52" [S]
- source: `results/cef/C4_RESULT_2026-10-14.md` @ `daac2bb`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §5
- status: current

### E-2026-10-19-02 · Alpaca's end-of-day portfolio history became the paper book's official daily P&L; the 17:30 reading is a labelled snapshot
- kind: ruling
- era: ALPACA
- date: 2026-10-19
- figures:
  - on four sessions (2026-09-29, 10-05, 10-07, 10-16) the snapshot "differed from Alpaca's end-of-day change on every day, by tens to hundreds of dollars" [V]
  - "The end-of-day change agreed with verify's auction-marked score to within fifty cents on every day" [V]
  - 1D stamps read at 00:00 UTC of the day after the session (2026-10-17T00:00Z carries the 2026-10-16 close) [V]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/REFERENCES.md` @ `1be6750`; `docs/RUNNER.md` @ `8ce0395`
- supports: §4, §5
- status: supersedes the 2026-09-28 "Alpaca's paper fill is the official record" reading of E-2026-09-28-04

### E-2026-10-19-03 · HALVE/KILL had been read by no code on the Alpaca path; they were wired in report mode on the official equity series
- kind: ruling
- era: ALPACA
- date: 2026-10-19
- figures:
  - "The frozen spec's two drawdown lines were read by no code on the Alpaca path, and the runner never called `risk_check`" [S]
  - series: Alpaca's end-of-day history in `<state>/eod_equity.csv`; "Absent or unreadable is UNMEASURED; never a fallback" [S]
  - "An acting mode is not built"; the book json sets `risk.drawdown = report` [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`; `ops/books/cef_discount_book.json` @ `de75da4`
- supports: §5
- status: current

### E-2026-10-19-04 · release-20261019-1: the official daily P&L is Alpaca's end-of-day history; the collector writes eod_equity.csv
- kind: release
- era: ALPACA
- date: 2026-10-19
- figures:
  - tag message: "Official daily P&L = Alpaca end-of-day history; collector writes eod_equity.csv (team lead ruling 2026-10-19). release-20261014-1 + 64c253b, 109cb2b, abc20b9. Release-check GO." [S]
- source: `tag:release-20261019-1` @ `abc20b9`
- supports: §2, §5
- status: superseded by release-20261019-2 (2026-10-20)

### E-2026-10-19-05 · Appendix — SSX-1: of 57 special-situation candidates, 8 passed a zero-trial gate and 20 were killed
- kind: kill
- era: ALPACA
- date: 2026-10-19
- figures:
  - "8 pass a gate" (D1 clustered insider buying, CR15 PFF additions, D9 earnings delay, A2, A1, D6, D8, B4); "20 killed" [S]
  - "The adversary's base rate: 2 of 207 published predictors pass the desk's D4 as published"; no trial spent [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-20-01 · release-20261019-2 (tagged 2026-10-20): the HALVE/KILL drawdown check in report mode, orders proved unchanged
- kind: release
- era: ALPACA
- date: 2026-10-20
- figures:
  - tag message: "Drawdown check HALVE/KILL in report mode (risk.drawdown = report; orders unchanged, proved); orient official P&L section; equity.csv labelled a snapshot. release-20261019-1 + 97 commits. Release-check GO (wf_2b4ca4ae-f6b)." (ebf1fac, 2026-10-20 11:39:39 −0400) [S]
- source: `tag:release-20261019-2` @ `ebf1fac`
- supports: §2, §5
- status: superseded by release-20261028-1 (2026-10-28)

### E-2026-10-20-02 · Appendix — IBKR as a second broker waits for a trigger: its benefit to the core is small and indistinguishable from zero
- kind: ruling
- era: ALPACA
- date: 2026-10-20
- figures:
  - extreme case f = 1: +0.33%/yr gross (NW t 0.26) on the deployed set, +0.76%/yr (t 0.64) on WIDE; after IBKR's own borrow and commissions +0.12 and +0.09%/yr [V]
  - VM resize USD 26.86 a month; "52 manual logins a year" [V]
  - "MHD never cleared the ADV floor before 2023, and MQY did on 3.7% of 2013-06 → 2022 sessions" while the live book holds both short at 13–26% of equity each [V]
- source: `results/ops/IBKR_WORTH_IT_2026-10-19.md` @ `a255aa7`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5, §6
- status: current

### E-2026-10-20-03 · Appendix — EVENTS trial 2, NAV tenders: a real gross payoff that costs eat (D2 at stage 3)
- kind: kill
- era: ALPACA
- date: 2026-10-20
- figures:
  - 104 events (96 groups), 2010–22: gross +1.08% per event (cluster t 2.80), above the placebo p95 (+0.74%); net at 15bp +0.59% (t 1.53) [S]
  - sleeve gross Sharpe 0.450, net 0.381 / 0.244 / 0.037 at 5 / 15 / 30bp; D4 fails (alpha t 1.92, MUNI β 0.17); `_dsr` 0.39 at N = 6 [S]
  - holdout halted at its own 20% unread gate (14 of 42); paper admission (2026-10-28): gross Sharpe 0.055 on paper's convention, the combined book falls 0.959 → 0.738, "does not qualify" [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/events/NAV_TENDER_RESULT_2026-10-20.md` @ `ac2c7ca`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current (D2)

### E-2026-10-20-04 · Appendix — SPAC-DL: the deadline-only SPAC route is a premium in costume (D4), closed at zero trials
- kind: kill
- era: ALPACA
- date: 2026-10-20
- figures:
  - every pre-deal SPAC common 2019–22: alpha 8.93%/yr t 2.18; MKT β 0.090 daily, 0.154 weekly, 0.463 monthly; β 0.53 in months below −4% [S]
  - −6.6% over bills in Feb–Mar 2020; top 5 names 34% of gross [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current (D4)

### E-2026-10-20-05 · Appendix — MA-HZ, merger arbitrage on the completion-hazard hump: mechanism holds, cost marginal; WATCH, then closed UNDERPOWERED
- kind: kill
- era: ALPACA
- date: 2026-10-20
- figures:
  - hump holds on unseen 2001–09 deals (High-week hazard 0.069 vs Low-1 0.025); half-spread drag 202–233bp/yr between the decayed (174) and late-sample (276) gross; P(D4 t ≥ 3) ≈ 1–10% [S]
  - 2026-10-28: closed UNDERPOWERED, P(pass) ≤ 7% after post-publication decay [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current (WATCH → UNDERPOWERED)

### E-2026-10-20-06 · Appendix — A1-ISSUANCE: CEF share issuance at a premium gives no event the z-score misses; closed at zero trials
- kind: kill
- era: ALPACA
- date: 2026-10-20
- figures:
  - 33 programme events in 31 funds, 2008–22; only 7 have a premium path outside the 44; premium +10.9% at the event, live z +2.02 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-20-07 · Appendix — A2-INSIDER: insider buying in CEFs and BDCs is the book's own signal; gate G2 fails
- kind: kill
- era: ALPACA
- date: 2026-10-20
- figures:
  - event z mean −0.35 vs +0.03 for all fund-days; matched on z, 21-session discount excess +0.15pp (t 1.09), price excess +9.5bp (t 0.44), 1,179 events 2006–22 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-20-08 · Appendix — MUNI-HZ (B1, B2): subtract-only muni hazard flags are not worth building, not even in report mode
- kind: kill
- era: ALPACA
- date: 2026-10-20
- figures:
  - B1 fails on its source: EMMA's terms bar monitoring and "the MSRB feed costs $45,000/yr"; N-PORT default flags are quarterly, 54–59 days late [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-22-01 · The book missed 2026-10-22: one late NAV refused all 13 names, because CEFConnect had refused every scripted request since 2026-10-21
- kind: incident
- era: ALPACA
- date: 2026-10-22
- figures:
  - "PDO's NAV was late, there was no fallback, and gate 5 refused all 13" [S]
  - "CEFConnect has refused every scripted request since 2026-10-21 (JSONDecodeError)"; the collector ended INCOMPLETE and the stale-NAV gate could verify nothing (found 2026-10-29) [S]
  - CEFConnect's terms prohibit automated commercial use (2026-10-19 ruling: options brief first; NAV licensing is upstream, at Nasdaq Fund Network) [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §5
- status: current (answered by the missing-NAV hold, E-2026-10-29-06)

### E-2026-10-22-02 · Appendix — EVENTS trial 1, E1 (the CEF merger pair): Stage 0 cleared on 2026-10-22; the fit's alpha failed D4 on power; parked until real capital
- kind: kill
- era: ALPACA
- date: 2026-10-22
- figures:
  - "Stage 0 CLEAR 2026-10-22 at 732fc9d: all seven gates pass" (RESEARCH_STATE ACTIVE row, which still says "The fit has not run") [U]
  - "muni pair median +167.4bp, t 2.79"; "D4 alpha t 1.90 < 3.0, with max |Σβ| 0.021"; the pre-registration forecast P(alpha t ≥ 3) ≈ 0.28 (DESK_METHOD, citing `E1_RESULT_2026-10-22.md` on branch trial-events-e1, not read here) [U]
  - record: the later dated DESK_METHOD note and the 2026-10-27 relabel (alpha INCONCLUSIVE); the ACTIVE row is stale [S]
  - 2026-10-28: "Parked until real capital. No paper account open to the desk processes mergers" [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/research/DESK_METHOD_2026-10-27.md` @ `db88b14`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current (D4; evidence INCONCLUSIVE)

### E-2026-10-26-01 · C4's ex-date P&L concentration was MIXED: the drift is generic, and paper overstates C4; the team lead sent C4 to paper anyway
- kind: result
- era: ALPACA
- date: 2026-10-26
- figures:
  - ex-date window P&L share: fit 33.1%; holdout 82.1% committed, 52.6% corrected [S]
  - data causes carry 12.6% of window P&L; once the z-blind ex-date profile is removed, C4's own window excess is t 1.69 against the 2.0 bar [S]
  - "Paper overstates C4: price-only Sharpe 1.360 vs total return 1.217 on the fit" [S]
  - ruling: "Proceed anyway (2026-10-26). Paper is scored against a price-only backtest" [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: current

### E-2026-10-26-02 · Live session 2026-10-26: PASS, 6 of 6 orders filled; snapshot −$446.70, auction-marked −$520.85
- kind: live-pnl
- era: ALPACA
- date: 2026-10-26
- figures:
  - "PASS, 6 orders, 6 filled. Snapshot −$446.70 gross; auction-marked −$520.85" [V]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §4
- status: superseded by E-2026-11-02-03 (2026-11-02) as a P&L figure; the order count stands

### E-2026-10-26-03 · Appendix — SCR-MACRO-STATE: no fund group's own macro observable changes the within-group IC
- kind: kill
- era: ALPACA
- date: 2026-10-26
- figures:
  - no own-observable split reaches |t| 2 on the deployed 13 or the wide 17; within-muni IC holds in every SIFMA state (−0.077 to −0.123, all t ≤ −3.7) [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-26-04 · Appendix — SCR-MACRO-DAYS: discount moves on FOMC, CPI and NFP days do not revert more; the placebo scores more
- kind: kill
- era: ALPACA
- date: 2026-10-26
- figures:
  - extra reversion −6.9bp per unit (t −0.36); placebo weeks +19.1 (t +0.97); ordinary-day reversion runs through price (−37.3, t −3.39), not NAV [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-27-01 · C4 goes in its own paper account (the spare connector account), an exception to "one combined book", because one account couples the books
- kind: ruling
- era: ALPACA
- date: 2026-10-27
- figures:
  - "the runner's gates refuse a shared account (`quantt/session/gate.py` gates 6 and 9)" [S]
  - one account couples the 13 in five places: gate 9, gate 6, gate 5 ("any one missing NAV"), verify's missing print, and `max_gross_stress`'s M_other = $0 [S]
  - "An enabled C4 entry in the core book json would make the 13's refresh exit 4 every day"; the universes are disjoint (0 of 74 in the core panel [V]) [S]
  - C4's setup as a set: its own $100k, the spec's vol target, its own gross cap, no CEFConnect (the NAV-repeat mask instead) [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `results/cef/C4_DEPLOY_PLAN_2026-10-27.md` @ `da72ebb`
- supports: §3, §5
- status: current; confirmed 2026-11-02 and 2026-11-03 (E-2026-11-02-05, E-2026-11-03-06)

### E-2026-10-27-02 · The 82-kill audit: most kills were sound, but four of seven counted-trial kills since 2026-09-28 had a real gross effect killed by a gate their own power forecast said they would fail
- kind: method
- era: ALPACA
- date: 2026-10-27
- figures:
  - 82 ideas: CORRECT KILL 29, IMPLEMENTATION 26, UNDERPOWERED 20, STANDALONE 3, PROCESS ERROR 1 (C5) [S]
  - "Four of the seven counted-trial kills since 2026-09-28 (C5, E1, NAV tenders, X3) had a real gross effect that beat its own control or placebo" [S]
  - named failures: power computed and then ignored; verdicts that name the gate, not the evidence; a passing component dying with a failing expression; sleeves judged alone; a bar stricter than the method it cites [S]
- source: `results/research/DESK_METHOD_2026-10-27.md` @ `db88b14`
- supports: §2, §6
- status: current

### E-2026-10-27-03 · Research-method rulings: evidence outcomes beside every D-code, a power gate in the workflow, paper-only admission by marginal contribution, and the paper's deflated-Sharpe bar once trial series are stored
- kind: ruling
- era: ALPACA
- date: 2026-10-27
- figures:
  - "The workflow stops when any P(pass) is below 0.5, unless overridden" [S]
  - evidence outcome PRESENT / ABSENT / INCONCLUSIVE; "Only ABSENT justifies 'never re-test without new data'" [S]
  - admission by marginal contribution: "Allowed, paper only" (SR > ρ·SR_book across ρ's range and the combined net positive across 5/15/30bp) [S]
  - trial P&L series: "Backfill what is reproducible" [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §2, §5
- status: current

### E-2026-10-27-04 · The autonomous research loop: a daily cycle on the laptop that approves its own trials, and the canonical evaluate() restructured into a harness byte-identical on the live book
- kind: ruling
- era: ALPACA
- date: 2026-10-27
- figures:
  - "Who approves a trial: The loop, with no cap"; each trial is counted and stores its daily P&L [S]
  - `band_frontier.evaluate` delegates to `scripts/research/harness.py`, "byte-identical on the live book" [S]
  - revised 2026-10-28: the lab uses the spare connector account, which C4 also trades in [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §5
- status: current; the 2026-11-02 autonomy table lists "approving a trial stays the team lead's" as unchanged, which reads against "The loop, with no cap"; not reconciled in the files read

### E-2026-10-27-05 · A "pytest exit 0" had been read through a pipe, so it measured tail's exit; re-verified and corrected
- kind: correction
- era: ALPACA
- date: 2026-10-27
- figures:
  - "commit 7c02236's 'pytest exit 0' had been read through a pipe (`| tail`) ... It was re-verified and corrected in ef6b1b4" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-10-27-06 · Live session 2026-10-27: PASS, 6 of 6 orders filled; snapshot +$251.43, auction-marked +$192.95
- kind: live-pnl
- era: ALPACA
- date: 2026-10-27
- figures:
  - "PASS, 6 orders, 6 filled. Snapshot +$251.43; auction-marked +$192.95" [V]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §4
- status: superseded by E-2026-11-02-03 (2026-11-02) as a P&L figure; the order count stands

### E-2026-10-27-07 · Appendix — SCR-IDX-REBAL: fund-of-CEF index reconstitution pressure is an artifact when pooled; the placebo scores more
- kind: kill
- era: ALPACA
- date: 2026-10-27
- figures:
  - 137 events ≥ 1 ADV: pressure +50bp (t 2.23), reversal −73bp (t −3.58); the placebo one month earlier +113bp (t 2.87) [S]
  - PCEF alone +184bp (t 5.5) then −120bp (t −5.6), a post-hoc subgroup [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-27-08 · Appendix — SCR-BDC-DISC: the discount z-score on BDCs is nothing in the tradable set; at ADV ≥ $3m it is short-term reversal
- kind: kill
- era: ALPACA
- date: 2026-10-27
- figures:
  - all 54 BDCs: IC +0.0258 (t 5.14); at ADV ≥ $3m, 2012–17 is null and the 2018–22 NAV term is t 0.48 next to 5-day reversal [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-28-01 · fetch_daily had written yfinance's empty ex-date rows over good bars; prod's panel held 91 empty closes, 24 of them on the live book
- kind: incident
- era: ALPACA
- date: 2026-10-28
- figures:
  - empty rows: "no close, volume 0"; "The laptop's refresh had blanked 15 bars; prod's panel held 91 empty closes (Feb–Apr 2026), 24 of them on the live book" [S]
  - rulings: fix the fetcher, NAV side included, in one release; repair prod's panel from Alpaca's official closing prints [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §5
- status: current

### E-2026-10-28-02 · release-20261028-1: empty fetched rows and non-finite NAVs are refused (PR #6), release-check GO
- kind: release
- era: ALPACA
- date: 2026-10-28
- figures:
  - tag message: "empty fetched rows and non-finite NAVs are refused (de6e9c5; PR #6; release-check GO 2026-10-28)" [S]
  - installed 16:30 ET; "Empty price or NAV rows are never merged; NAVs must be finite (and later positive)" [V]
- source: `tag:release-20261028-1` @ `de6e9c5`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261029-1 (2026-10-29)

### E-2026-10-28-03 · Prod's panel was repaired from Alpaca's closing-auction prints; the day's plan barely moved
- kind: incident
- era: ALPACA
- date: 2026-10-28
- figures:
  - "87 closes filled from Alpaca's closing-auction prints"; one log line per cell [V]
  - "Measured effect on the day's plan: weights moved ≤ 0.0008, and PTY went flat" [V]
  - "4 NYSE American cells (DHY, EAD) are left empty. DHY's history is split-adjusted, so a raw print would be 10× off" [V]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: current

### E-2026-10-28-04 · The trial-series backfill: EVENTS and XASSET qualify for the paper's deflated-Sharpe bar (with safeguards); CEF stays on the desk's √(2 ln N)
- kind: method
- era: ALPACA
- date: 2026-10-28
- figures:
  - stored: EVENTS 2 of 2, XASSET 4 of 4, CEF 2 of 52 (C5 and C4) [V]
  - safeguarded hurdles (annualised): EVENTS 0.363 against the desk's 0.530; XASSET 0.337 against 0.435; unfloored, EVENTS would be 0.060 [V]
  - CEF: "every committed CEF headline before C4 and C5 used data from 2023 on"; trials 1–18 were scored at `shift(1)` [S]
  - ruling: "The desk's √(2 ln N) on the raw counter, unchanged" for CEF, because 50 of its 52 trials cannot be rebuilt [S]
- source: `results/research/BACKFILL_TRIAL_SERIES_2026-10-28.md` @ `73324fe`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §6
- status: current

### E-2026-10-28-05 · Real capital is deferred until Alpaca Canada is approved; paper stays on Alpaca because no paper broker processes corporate actions
- kind: ruling
- era: ALPACA
- date: 2026-10-28
- figures:
  - "Alpaca Clearing & Custody Canada Ltd. is not yet a CIRO Dealer Member" [V]
  - "IBKR Canada is the only candidate that meets every hard requirement"; it was not chosen [V]
  - approval "takes at least six months, scope [U]"; re-check each quarter [U]
  - IBKR paper: "certain corporate actions like dividends and splits won't be processed" [V]
- source: `results/ops/BROKER_OPTIONS_CANADA_2026-10-28.md` @ `8b180ca`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5
- status: supersedes the "real capital soon" row of E-2026-10-09-02

### E-2026-10-28-06 · A corporate-action HALT guard was ruled for the paper runner, because Alpaca paper processes no splits or mergers
- kind: ruling
- era: ALPACA
- date: 2026-10-28
- figures:
  - "paper accounts do not implement any corporate actions such as stock splits or dividends" (Alpaca staff, 2026-07-15) [V]
  - the session refuses when Alpaca lists a non-dividend corporate action naming a held or targeted name in its window, and when the list cannot be read; modes off / `report` / `halt` [S]
  - twelve months of the real feed (2025-10-29 → 2026-10-29): 3,443 rows across 13 non-dividend types [V]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`; `docs/REFERENCES.md` @ `1be6750`
- supports: §5
- status: current (shipped in report mode, E-2026-11-02-12)

### E-2026-10-28-07 · Live session 2026-10-28: PASS, 10 of 10 filled; the "equity at the close" figure was a 17:10 after-hours read
- kind: live-pnl
- era: ALPACA
- date: 2026-10-28
- figures:
  - "PASS, 10 orders, 10 filled. Snapshot +$414.46; auction-marked +$421.90" [V]
  - "Equity $99,528.31 at the close" [U]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §4
- status: superseded by E-2026-11-02-04 (2026-11-02): official close $99,535.06, official day +$421.21

### E-2026-10-28-08 · Appendix — A1-BOOK: the live book's shorts earned more, not less, inside share-issuance windows; blocking them would cost Sharpe
- kind: kill
- era: ALPACA
- date: 2026-10-28
- figures:
  - out − in −0.935bp per short name-day (SE 0.552), INCONCLUSIVE; blocking costs gross Sharpe 0.955 → 0.735 [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current

### E-2026-10-28-09 · Appendix — GAMMA G2 (TLT short-variance) closed UNDERPOWERED with no data pulled; GAMMA stays at 0
- kind: kill
- era: ALPACA
- date: 2026-10-28
- figures:
  - "G2's variance premium is t 1.33 before 2023, which no cost convention makes significant" [S]
  - the GAMMA holdout was touched before it was opened: on the strict window the upper bound nets −18.9 %² (t −1.12) against −18.4 (t −1.09) [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §6
- status: current (UNDERPOWERED)

### E-2026-10-29-01 · An order-path defect reached main in PR #20: gate 6 judged order lists read before the corporate-action fetch
- kind: incident
- era: ALPACA
- date: 2026-10-29
- figures:
  - "One GET that exhausts its retries takes about 250 s", so a stall could send on lists minutes old, blind to a set placed meanwhile [S]
  - "Nothing from `main`'s head is released until it is fixed" (branch `fix-gate6-stale`) [S]
- source: `docs/RUNNER.md` @ `8ce0395`; `docs/JOURNAL.md` @ `8ce0395`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5
- status: current (fixed in release-20261102-1)

### E-2026-10-29-02 · C4's spec v1 was frozen with its own gross cap, 1.90, derived by the core's Reg T rule; the team lead ruled it is not a trial
- kind: counter
- era: ALPACA
- date: 2026-10-29
- figures:
  - G_stress = 1.900638 → 1.90; w5 = 0.0261393 ending 2008-07-23 (IGR, RQI and RNP short and rising) [S]
  - the uncapped band "reaches 3.20x and is above 1.90x on 34.1% of fit sessions" [S]
  - plateau fit gross SR: 1.60 1.247, 1.70 1.233, 1.80 1.217, 1.90 1.200, 2.00 1.185, none 1.137 [S]
  - "Not counted as a CEF trial: applying a frozen rule with no performance test, unlike trial 50"; CEF stays 52 [S]
- source: `ops/specs/c4_families.frozen.json` @ `ccf783e`; `docs/SYSTEM.md` @ `4ed3c04`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §2, §5
- status: current (spec moved to v2–v4 for trial 53, E-2026-11-02-20)

### E-2026-10-29-03 · C4 step 2: the live sleeve rebuilds trial 52's book on 907 of 907 fit sessions; at the 1.90 cap paper trades a book the trial did not test exactly
- kind: result
- era: ALPACA
- date: 2026-10-29
- figures:
  - "sessions compared 907: trial trades on 829, holds on 78; matched 907 (100.0000%)" at tolerance 1e-12 [S]
  - spec book (1.90): gross SR 1.200 TR / 1.344 PR; trial book (1.80): 1.217 / 1.360 [S]
  - re-run on spec v4 (2026-11-02): matched 907 of 907 again [S]
- source: `results/cef/c4/c4_paper_benchmark_2026-10-29.txt` @ `6f62527`; `results/cef/c4/c4_paper_benchmark_2026-11-02.txt` @ `ccf783e`
- supports: §2, §5
- status: current

### E-2026-10-29-04 · The independent risk-split review chose equal risk per account; core + C4 came to about 9% gross on the fit
- kind: result
- era: ALPACA
- date: 2026-10-29
- figures:
  - "Core + C4 is about 9% gross on the fit, with a realistic Sharpe of 1.2–1.5 and P(HALVE in 12m) of 4–6%. Three sleeves is about 10.6% in-sample. Reg T binds before KILL" (journal; its owner, scratchpad `alloc/` and `alloc_review/`, is not committed) [U]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5
- status: superseded by the 2026-10-30 sizing ruling (E-2026-10-30-02)

### E-2026-10-29-05 · "Add all 3": C4, the ex-date short as a forward test and PCEF (EVENTS trial 4) were all to go to paper at a full equal-risk share
- kind: ruling
- era: ALPACA
- date: 2026-10-29
- figures:
  - PCEF as "EVENTS trial 4 (N = 8) in a third paper account"; "Its counter moves in the commit that records its pre-registration" [S]
  - "Full equal-risk share for every sleeve from day one" [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §5
- status: superseded by E-2026-10-30-02 (2026-10-30): core + C4 only; the ex-date short and PCEF built but off

### E-2026-10-29-06 · One missing NAV no longer refuses the book: the fund is held for at most 2 sessions (a policy, not derived) and the rest trade; switched ON the same day
- kind: ruling
- era: ALPACA
- date: 2026-10-29
- figures:
  - limit `data.missing_nav_max_sessions` = 2; "prod's NAV panel (copy of 2026-10-28) shows no gap in 12 months", and PDO's 10-22 gap was one session long [S]
  - refused as before past `gate.max_missing_nav_holds` = n − `min_names` missing NAVs [S]
  - "Switched ON 2026-10-29 (`release-20261029-3`)"; the collector records CEFConnect as an unavailable second source [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RUNNER.md` @ `8ce0395`; `ops/books/cef_discount_book.json` @ `de75da4`
- supports: §2, §5
- status: current

### E-2026-10-29-07 · release-20261029-1: the multi-sleeve combiner, dark for the one-sleeve book, GO after a first NO-GO on two defects
- kind: release
- era: ALPACA
- date: 2026-10-29
- figures:
  - tag message: "multi-sleeve combiner, dark for the one-sleeve book; stale-NAV gate on fetch exit 4; overlapping universes refused (bd87144; PR #19; release-check GO 2026-10-28)" [S]
  - "The first release-check was NO-GO on two defects, both fixed"; installed 10:36 ET [V]
- source: `tag:release-20261029-1` @ `bd87144`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261029-2 (2026-10-29)

### E-2026-10-29-08 · release-20261029-2: the missing-NAV hold built dark, CEFConnect-down status and NYSE American/Nasdaq official closes; both reviewers GO
- kind: release
- era: ALPACA
- date: 2026-10-29
- figures:
  - tag message: "missing-NAV hold for gate 5 (dark, data.missing_nav) with a 2-session limit and the min_names refusal; collector reports CEFConnect down; NYSE American and Nasdaq official closes; C4 sleeve keys (no-op when absent). PR #21. quant-reviewer GO ... + execution-trader GO (run separately after the workflow failed to start it)" [S]
  - installed 19:04 ET [V]
- source: `tag:release-20261029-2` @ `5e627ff`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261029-3 (2026-10-29)

### E-2026-10-29-09 · release-20261029-3: the missing-NAV hold switched ON, deliberately excluding PR #20's corporate-action gate; the VM armed at it
- kind: release
- era: ALPACA
- date: 2026-10-29
- figures:
  - tag message: "missing-NAV hold ON (data.missing_nav hold, missing_nav_max_sessions 2; team lead 2026-10-29). Book json + one test only over release-20261029-2; excludes PR #20's corporate-action gate (merged later, NO-GO). quant-reviewer GO (wf 2026-10-29 on cee16ad) + execution-trader GO (separate run)" [S]
  - every release that day "passed a release-check (both reviewers) and a history replay (0 new refusals), and was applied with `--armed`"; installed 20:20 ET [V]
- source: `tag:release-20261029-3` @ `cee16ad`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261102-1 (2026-11-02)

### E-2026-10-29-10 · The corporate-action gate's windows and malformed rows were ruled: two windows, and a malformed row is skipped and recorded unless it could be ours
- kind: ruling
- era: ALPACA
- date: 2026-10-29
- figures:
  - a merger acquirer and a process-date-only match use the short window `(as-of, session]`; every other role keeps the long window back to when the name's shares were last set [S]
  - "Skip it, and record it, unless it could concern one of our funds; refuse only then" [S]
  - a stuck backfilled action "clears by the team lead's recorded acknowledgement of that action ID only (`ca-ack` CLI, logged)" [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5
- status: current (the missing-party case was re-ruled on 2026-11-02, E-2026-11-02-01)

### E-2026-10-29-11 · Live session 2026-10-29: PASS, 3 of 3 filled; the "equity at the close" figure was again a 17:10 read
- kind: live-pnl
- era: ALPACA
- date: 2026-10-29
- figures:
  - "PASS, 3 orders, 3 filled. Snapshot +$78.64; auction-marked −$13.43" [V]
  - "Equity $99,530.59 at the close" [U]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §4
- status: superseded by E-2026-11-02-04 (2026-11-02): official close $99,521.57, official day −$13.49

### E-2026-10-29-12 · Appendix — EVENTS trial 3, the post-ex-date short: passes D4 on the full 2005–22 fit but every era fails alone; kept built and off as a forward test
- kind: kill
- era: ALPACA
- date: 2026-10-29
- figures:
  - approved 2026-10-27 at N = 7, bar √(2 ln 7) = 1.973; part (a) withdrawn on power (expected t 0.80) [S]
  - full fit: "+11.6bp per event, t 3.87, alpha t 4.57, rate betas ≈ −0.05. Every 3.8-year era fails D4 on its own"; amendment 1 (a duration hedge) was worse and withdrawn [S]
  - Stage 0 CLEAR on 649 events; `open` (the sealed 2023+ test) waits on French's 202610 vintage; not run [S]
  - 2026-10-30: built but off, "because they lower the percentage" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current (no verdict; forward test, off)

### E-2026-10-29-13 · Appendix — EVENTS trial 4, PCEF reconstitution: approved, weakly powered, built and kept off; its counter never moved
- kind: kill
- era: ALPACA
- date: 2026-10-29
- figures:
  - "PCEF pre-registration drafted: about 23 test events, so power is weak" [S]
  - EVENTS counter reads 3 at 5dbd739; the PCEF pre-registration is not on main [S]
  - 2026-10-30: "PCEF's $100k sits idle on 93% of days"; built but off [U]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current (off; no verdict)

### E-2026-10-30-01 · Four sleeves across three $100k accounts would give only about 6.1%/yr gross; core + C4 gives about 9%
- kind: result
- era: ALPACA
- date: 2026-10-30
- figures:
  - "The four-sleeve, three-account split (zero trials, fit) gives 6.1%/yr gross at full equal shares. Reg T caps each account, and PCEF's $100k sits idle on 93% of days. Core + C4 gives about 9%" (journal; owner scratchpad `alloc4/NOTE.md`, not committed) [U]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5
- status: current

### E-2026-10-30-02 · The book optimises % return on all capital: core + C4 only, the ex-date short and PCEF built but off, and the core's vol-target raise pre-registered as trial 53
- kind: ruling
- era: ALPACA
- date: 2026-10-30
- figures:
  - "Core + C4 at their per-account equal-risk multipliers (core ×1.24, C4 ×1.41, 5.75% combined target; about 9% gross on the fit)" [S]
  - "C4's HALVE/KILL drawdown levels: The core's levels, in report mode" [S]
  - "Invesco gave written consent" for PCEF holdings (team lead, 2026-10-30) [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §4, §5
- status: supersedes E-2026-10-29-05; the multipliers were superseded by trial 53's approval (E-2026-11-01-01)

### E-2026-10-30-03 · The corporate-action gate's release-check found a second order-path defect: rows with a null id were de-duplicated as one
- kind: incident
- era: ALPACA
- date: 2026-10-30
- figures:
  - "two rows with `id: null` counted as one, and the second was dropped. In the reviewer's probe that was a split effective on the session date, and the gate read CLEAR under `halt`" (release-check of 9630322) [S]
- source: `docs/RUNNER.md` @ `8ce0395`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §5
- status: current (fixed from 9cf5cf2)

### E-2026-10-30-04 · Live session 2026-10-30, the first with the missing-NAV hold on: PASS, 7 of 7 filled
- kind: live-pnl
- era: ALPACA
- date: 2026-10-30
- figures:
  - "2026-10-30 PASS, 7 orders, 7 filled (the first session with the missing-NAV hold on)" [V]
  - "Equity $99,124.35 at the close" [U]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §4
- status: superseded by E-2026-11-02-04 (2026-11-02): official close $99,017.86, official day −$503.71

### E-2026-11-01-01 · CEF 52 → 53: the vol-target raise was approved at the milder pair, core ×1.13 and C4 ×1.27, through a new `sizing_multiplier` key; spec v8 activated
- kind: counter
- era: ALPACA
- date: 2026-11-01
- figures:
  - derived 1.1357 / 1.2712 at a 5.25% combined target, rounded down to 1.13 / 1.27; chosen over the draft's ×1.24 / ×1.39 at 5.75% [V]
  - "Judged at N = 53, bar √(2 ln 53) = 2.818"; the raise claims no Sharpe and is judged by its stops [S]
  - expected (fit, model): combined 8.50%/yr TR, 9.18% PR, Sharpe 1.681 / 1.756; net +6.63 / +2.88 / −2.73 %/yr at 5 / 15 / 30bp [V]
  - core account P(HALVE, 12m, zero edge, through 2008) 7.2 / 15.2 / 51.4% (min/median/max); C4 16.3% [V]
  - stops at approval: core R1 11.17%, R2 −3.52%, R3 12.12% [V]
  - framework gate on a vol increase "Waived for paper only ... Never for real money"; core activation eca5feb (v7 → v8) [S]
- source: `results/cef/PREREG_VOLTARGET_2026-10-30.md` @ `debb128`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by E-2026-11-02-17 (2026-11-02) in its multipliers and stops; the trial and its key stand

### E-2026-11-01-02 · The core's 2023+ is not sealed: its 2024–26 returns were opened on 2026-07-31 and the v7 pre-registration computed 2013-06-14 → 2026-09-21
- kind: correction
- era: ALPACA
- date: 2026-11-01
- figures:
  - "its 2024-01-01 → 2026-07-30 returns were opened on 2026-07-31 (`pre-clean-slate:results/cef/HOLDOUT_OPENED.json`, FAIL on net, for z 63)" [S]
  - "the v7 pre-registration then computed the deployed book over 2013-06-14 → 2026-09-21" [S]
  - "Treat the core's 2023+ as seen. The rule still holds for any book whose 2023+ has not been computed" [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §2, §5
- status: supersedes the 2026-10-09 "2023-01-01 time holdout stays sealed" as applied to the core

### E-2026-11-01-03 · After two more corporate-action NO-GOs, "any null party symbol refuses" was recorded as a team-lead ruling; it was not one
- kind: correction
- era: ALPACA
- date: 2026-11-01
- figures:
  - release-checks NO-GO on 10-30 (null `id` de-duplication) and 11-01 (null subject, then null acquirer, skipped as "not ours") [S]
  - the rule was recorded on 2026-11-01 as "any null party symbol refuses" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`
- supports: §5
- status: superseded by E-2026-11-02-01 (2026-11-02)

### E-2026-11-02-01 · The null-party rule was corrected: a row with a missing party symbol halts only where a well-formed row would halt for one of our held funds, and ca-ack clears it on its full content
- kind: correction
- era: ALPACA
- date: 2026-11-02
- figures:
  - the 2026-11-01 "any null party refuses" rule "would stop the book indefinitely: one malformed row anywhere in the market halts every session, and `ca-ack` could not clear it" (release-check of 709d6cb) [S]
  - "It was the agent's reading of ruling A, so it is corrected in place in `docs/SYSTEM.md` §5" [S]
  - team lead, 2026-11-02: it halts only "when a well-formed row with the same type and dates would halt for one of our held funds"; outside those windows it is recorded only [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`
- supports: §5
- status: supersedes E-2026-11-01-03

### E-2026-11-02-02 · The corporate-action reader now validates every field; the journal and the runner design give different failure counts for the property test on 1c64638
- kind: correction
- era: ALPACA
- date: 2026-11-02
- figures:
  - "A property test (4,598 adversarial cases) fails 794 on 1c64638 and 0 on a40170c" (JOURNAL.md) [U]
  - "On 1c64638 the property test fails 2026 of its 4598 cases; 794 of those raise" (RUNNER.md) [U]
  - record: RUNNER.md, the design that owns the gate; the journal says "It owns nothing ... If this journal and an owner disagree, the owner is right" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-11-02-03 · Reconciled against Alpaca's official closes, the desk's own records had flattered the account: the 17:30 snapshot ran $560 too favourable over 10-07..10-30
- kind: correction
- era: ALPACA
- date: 2026-11-02
- figures:
  - 10-07..10-30 total: Alpaca official end-of-day (the P&L of record) −$1,794.53 [U]
  - same window: auction-marked score −$1,789.74 ($4.79 from official; never more than $0.69 on a day) [U]
  - same window: 17:30 snapshot (`alpaca_equity_change_usd`) −$1,234.29, "+$560.24: after-hours marks" [U]
  - record: Alpaca official end-of-day history (the broker, SYSTEM.md §0 rank 1; team lead ruling 2026-10-19) [S]
  - `equity.csv`'s 17:10 read differs from the official close by $52.88 a day on average, at most $332.00 (10-09) [S]
  - "This journal's 10-26..10-30 snapshots sum to −$89.05; official is −$424.44" [S]
  - "Official total since $100,000, to the 10-30 close: −$982.14" [V]
  - days with no score at all, 2026-09-30..10-02 and 10-06: official −$192.97, +$626.70, $0.00, +$252.63 [S]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §4, §5
- status: supersedes the snapshot figures of E-2026-10-26-02 and E-2026-10-27-06 as P&L

### E-2026-11-02-04 · The journal's "equity at the close" for 10-28, 10-29 and 10-30 were 17:10 ET after-hours reads; the official closes differ
- kind: correction
- era: ALPACA
- date: 2026-11-02
- figures:
  - 10-28: $99,528.31 (17:10 read) against the official close $99,535.06; official day +$421.21 [U]
  - 10-29: $99,530.59 (17:10 read) against $99,521.57; official day −$13.49 [U]
  - 10-30: $99,124.35 (17:10 read) against $99,017.86; official day −$503.71 [U]
  - record: the official close (Alpaca end-of-day history, the broker) [S]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §4
- status: supersedes the equity figures in E-2026-10-28-07, E-2026-10-29-11, E-2026-10-30-04

### E-2026-11-02-05 · Trial 53 ships tonight even if the gate fails review, and C4 uses the existing spare account: no new account, and not inside the core's
- kind: ruling
- era: ALPACA
- date: 2026-11-02
- figures:
  - "if the gate fails its release-check, the book runs with `corporate_actions` in report mode (records, does not block). Prod had no gate at all before this" [S]
  - C4 inside the core's account was declined: "shared gross cap, the combiner cannot yet run with the missing-NAV hold, and the trial-53 sizing assumes two accounts" [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-11-02-06 · The release-check of 3478159 was NO-GO on three market-wide unresolved rows; the corporate-action gate shipped in report mode under the fallback ruling
- kind: incident
- era: ALPACA
- date: 2026-11-02
- figures:
  - "Today's real feed carries three market-wide rows with a missing party symbol: a partial call, an SNTI spin-off and a JAGX merger"; under halt each halts for every held fund [S]
  - "`ca-ack` could write a file the gate then rejects"; "Two no-op pins still skipped on the v7 hash" [S]
  - book json `corporate_actions.mode = report` at release; the bond-ISIN misread must be fixed before it returns to `halt` [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `ops/books/cef_discount_book.json` @ `de75da4`
- supports: §5
- status: current

### E-2026-11-02-07 · Alpaca's winter end-of-day stamps are 01:00Z, which the client refused; from 11-02 the official P&L would have stayed PENDING
- kind: incident
- era: ALPACA
- date: 2026-11-02
- figures:
  - "Alpaca's winter end-of-day stamps are 01:00Z (20:00 EST), and the client accepted only 00:00Z" [S]
  - "prices and NAVs are unaffected, since collector steps are independent. Fixed in this release" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/REFERENCES.md` @ `1be6750`
- supports: §5
- status: current

### E-2026-11-02-08 · Paper does charge SEC and CAT regulatory fees on this account, contradicting CLAUDE.md landmine 1; the team lead deferred the correction
- kind: correction
- era: ALPACA
- date: 2026-11-02
- figures:
  - CLAUDE.md landmine 1: paper charges "no borrow, no dividends and no regulatory fees [V: docs]" [U]
  - broker: "GET /v2/account/activities/FEE lists 37 REG (SEC) and CAT rows, summing to −6.16" over 09-29..10-30; the per-session totals equal the modelled fees on 34 of 34 sessions [U]
  - record: the broker's FEE activities (SYSTEM.md §0 rank 1); "The paper-fees correction ... Not yet (2026-11-02)" [S]
- source: `results/cef/LIVE_ATTRIBUTION_2026-11-02.md` @ `32d9961`; `CLAUDE.md` @ `9cd5951`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §4, §5
- status: current

### E-2026-11-02-09 · Live attribution 09-29 → 10-30: the signal's discount leg earned +$1,583; unchosen NAV exposure, mostly the muni shorts, lost −$2,251
- kind: live-pnl
- era: ALPACA
- date: 2026-11-02
- figures:
  - official EOD equity change 09-28 close → 10-30 close −982.14 USD; rebuilt hold + fill + fees −982.14; largest single-session residual 0.00 over 34 sessions [V]
  - hold −667.27 = NAV part −2,250.74 + discount part +1,583.47 USD [V]
  - muni group NAV part −1,849.36 USD (short MQY/MHD), after 10-13 [V]
  - fill against that day's close −308.71 USD (−5.5bp) on $558,926.55 traded; regulatory fees −6.16 [V]
  - distributions paper did not book +320.85 USD (long +956.04, short −635.19) [V]
  - EOD equity peak 2026-10-12, 101,474.24; 10-13..10-30 fill −9.5bp [V]
- source: `results/cef/LIVE_ATTRIBUTION_2026-11-02.md` @ `32d9961`
- supports: §4, §5
- status: current

### E-2026-11-02-10 · Live fill cost and live turnover: two zero-trial notes measure them on different windows and reach different readings
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - fill vs close −5.5bp on $558,926.55 traded, 09-29..10-30 (LIVE_ATTRIBUTION, reconciled to the official EOD to $0.00) [U]
  - "The late-market fill cost (5.1bp vs close) is the quoted half-spread (6.2bp) less about 1bp of drift"; "The live account traded $570,482 in 20 sessions on about $100,000: 5.7× capital", against the fit's 20-session 95th percentile 4.42× (UNIQUE_ANGLES) [U]
  - "The live rate of about 58.7/yr [U] ... matches the policy's trailing-year rate: 57.2/yr"; "I found no sign that the live book trades more than the policy" (turnover-live) [U]
  - record: for fill cost, LIVE_ATTRIBUTION (broker-reconciled); for turnover neither is a broker figure, and the two compare against different baselines (fit windows vs the policy's trailing year) [S]
- source: `results/cef/LIVE_ATTRIBUTION_2026-11-02.md` @ `32d9961`; `results/cef/screens_2026-11-02/UNIQUE_ANGLES.md` @ `69609e6`; `results/backtests/turnover-live-2026-11-02/REPORT.md` @ `32f69df`
- supports: §4, §5
- status: current

### E-2026-11-02-11 · The canonical harness holds the last target on thin sessions where the live sleeve flattens, so the fit-era cost case for the live policy was weaker than stated
- kind: correction
- era: ALPACA
- date: 2026-11-02
- figures:
  - "Thin, held books earn 3,484 of the 4,531 fit-period P&L days"; they carry 1.41 of the fit period's 3.29%/yr [V]
  - under the live flatten rule, "Fit break-even is 18.6bp, against 45.8bp on the hold book. H13 break-even is 23.8bp under either rule" [V]
  - "There has been no thin session since 2026-09-28" [V]
- source: `results/backtests/turnover-live-2026-11-02/REPORT.md` @ `32f69df`
- supports: §2, §5
- status: current (fed trial 53 amendment 1, E-2026-11-02-17, and trial 55)

### E-2026-11-02-12 · release-20261102-1: CEF trial 53 live at ×1.13 (spec v8), the corporate-action gate in report mode, the gate-6 fix and the winter stamp fix; GO after six NO-GOs
- kind: release
- era: ALPACA
- date: 2026-11-02
- figures:
  - tag message: "CEF trial 53 (spec cef_discount.v8.20261101, sizing_multiplier 1.13); corporate-action gate in report mode; gate-6 fresh reads; winter EOD stamps" (f83b2a3; PR #28, merged as 862b1d0) [S]
  - "The release-check was GO on f83b2a3, after NO-GOs on 9630322, 9cf5cf2, 04aca24, 709d6cb, 1c64638 and 3478159" [V]
  - "History replay: 67 runs, 0 refused now. Dry run clean. Applied with `--armed`"; first decided at the 22:00 ET slot [V]
  - main's CI had been red since 2026-10-29 on a research test needing `arch`; PR #29 (26ed351) made it green [S]
- source: `tag:release-20261102-1` @ `f83b2a3`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261103-1 (2026-11-03)

### E-2026-11-02-13 · Autonomy: agents may run releases and arming end to end when every gate passes; the journal is the only notice
- kind: ruling
- era: ALPACA
- date: 2026-11-02
- figures:
  - "Do the trades need the team lead's approval? No, and they never did. The VM has been armed since 2026-10-08" [S]
  - unchanged: `DRY_RUN=1` set by the team lead wins; credentials are never read or moved; "approving a trial stays the team lead's" [S]
  - agents merge "with `--admin`, only after CI has passed on the PR's exact head" [S]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-11-02-14 · Two accounts as one portfolio: arming C4 is the largest available gain, about +6%/yr gross on all capital, and the accounts are uncorrelated
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - arm C4 at ×1.27: +6.0 / +5.4 %/yr gross on all capital (PR / TR, W1); combined Sharpe 0.97 → 1.84 PR; net +4.5 / +1.5 / −3.1 at 5 / 15 / 30bp, flips [V]
  - daily ρ core–C4, W1 2013-06 → 2022: +0.011 (−0.029, +0.055) [V]
  - "Reg T's 2× never binds"; joint re-split +0.07 / +0.10, "On a plateau and inside the noise" [V]
  - "The fit's core book never held the muni group": MHD clears the ADV floor on 0% of W1 sessions [V]
- source: `results/cef/screens_2026-11-02/PM_TWO_ACCOUNTS.md` @ `69609e6`
- supports: §2, §3, §5
- status: current

### E-2026-11-02-15 · Thin sessions: the harness's hold rule out-earned the live flatten rule on the fit, but the gap is one name, ten days and one stretch, not alpha
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - hold − flatten, fit before 2023: +1.71pp/yr (NW t 2.13); 2015–19 +4.76 (1.81); H13 2023 on −0.02 (−0.03) [V]
  - "Take PHK's own P&L out of the gap and the fit edge falls from 1.71 to 0.58pp/yr (t 0.87)" [V]
  - "The ten best days of the gap in 2015-19 sum to 23.77pp, against an era total of 23.74pp" [V]
  - report labelled 2026-11-03, committed 2026-11-02 21:44 −0500 (c7a1635) [S]
- source: `results/backtests/thin-days-2026-11-03/REPORT.md` @ `c7a1635`
- supports: §2, §5
- status: current

### E-2026-11-02-16 · Trial 53 re-measured on the live flatten rule: the core is flat on 56% of W1, and the same sizing rule on the sessions it trades gives ×1.30
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - "W1 sessions on which the core earns: 1,045 of 2,398 (43.6%)" [V]
  - core unit daily sd: hold 0.004095; flatten 0.002351 calendar, 0.003556 on earning sessions [V]
  - the rule literally (calendar sd): core 1.9675 → 1.96, C4 1.2642 → 1.26; on earning sessions: core 1.3007 → 1.30 [V]
  - at ×1.13 on earning sessions zero-edge P(HALVE) / P(KILL) 10.3% / 0.66% against 15.9% / 1.5% approved on the hold book [V]
  - the hold-calibrated stops under-fire while the book trades: 0.4% (R1), 3.1% (R2), 3.6% (R3) against a 5% design [V]
  - the note recommended keeping ×1.13 and amending only the stops; ×1.30 was "The team lead's alternative" [S]
- source: `results/cef/prereg_voltarget/FLATTEN_REMEASURE_2026-11-02.md` @ `50af817`
- supports: §2, §5
- status: current

### E-2026-11-02-17 · Trial 53 amendment 1: core ×1.13 → ×1.30 (spec v9), C4 ×1.27 → ×1.26 (spec v4), the core's stops recalibrated; CEF stays 53
- kind: counter
- era: ALPACA
- date: 2026-11-02
- figures:
  - approved "about 22:00 ET"; "It is an amendment, NOT a new trial: CEF stays 53"; bar stays 2.818 [S]
  - while trading at ×1.30, zero-edge P(HALVE) / P(KILL) in 12 months 16.7% / 1.68% [V]
  - new core stops R1 10.14%, R2 −3.06%, R3 12.07%; C4 at ×1.26 R1 10.04%, R2 −3.02%, R3 9.90% [V]
  - expected core account: 3.78%/yr over the calendar and 8.67%/yr while trading (SR 1.222); combined +0.21pp/yr (model) [V]
  - the literal ×1.96 "was not chosen"; activation commits 82a30f6 (core v8 → v9) and ccf783e (C4 v3 → v4) [S]
- source: `results/cef/PREREG_VOLTARGET_2026-10-30.md` @ `debb128`; `docs/SYSTEM.md` @ `4ed3c04`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `git-log:ops/specs/` (commit subjects 82a30f6, ccf783e) @ `ccf783e`
- supports: §2, §5
- status: supersedes the values of E-2026-11-01-01

### E-2026-11-02-18 · C4's corporate-action halt was measured on today's unresolved rows; C4's gate was ruled into report mode, as the core's
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - on a replica of the three unresolved rows "a flat C4 book is refused only on 11-03 (the JAGX merger); a held one on every session" [S]
  - on every unresolved row in the day's read "a flat book would have been refused on 17 of the 23 sessions from 10-01 to 11-02 [U: feed as read today]" [U]
  - ruled: "C4's gate runs in REPORT, as the core, until the ISIN fix and the re-ruling of the unresolved rows land" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5
- status: current

### E-2026-11-02-19 · The release-check of 8b14298 was NO-GO: C4 could decide on an unruled spike bar on a day with a late NAV; fixed by exit-code precedence
- kind: incident
- era: ALPACA
- date: 2026-11-02
- figures:
  - "C4's fetch exited 4 (INCOMPLETE) over 6 (unruled spike), and C4's missing-NAV hold accepts 4 at the final check"; now 6 outranks 4 [S]
  - "The core runs no spike guard: its fetch is still proved byte-identical to cee16ad's" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-11-02-20 · C4's spec moved v1 → v4 before arming: ×1.27 (v2), the core's halve/kill levels in report (v3), ×1.26 (v4)
- kind: counter
- era: ALPACA
- date: 2026-11-02
- figures:
  - v2.20261101: `sizing_multiplier` 1.27 (3961ba7); v3.20261102: the core's halve/kill levels, report only (8c92088); v4.20261102: 1.26 (ccf783e) [S]
  - at 1.26 (fit only): W1 10.05%/yr total return, SR 1.449; at the cap's decided-gross line on 46.2% of W1 sessions; zero-edge P(HALVE) 15.95%, P(KILL) 1.52% through 2008 [S]
  - "The unit book's effective cap is 1.90 / 1.26 = 1.508"; effective ex-ante vol target 0.06 × 1.26 = 7.56% [S]
  - C4 spends no trial; "the CEF counter is 53 because of trial 53, not C4" [S]
- source: `ops/specs/c4_families.frozen.json` @ `ccf783e`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/ops/C4_DRY_RUN_CHECKLIST_2026-10-29.md` @ `8ce0395`; `git-log:ops/specs/` (commit subjects 3961ba7, 8c92088, ccf783e) @ `ccf783e`
- supports: §2, §5
- status: current

### E-2026-11-02-21 · The research loop's standing exception lets it trade in the same spare account C4 will use; the account read flat, and the loop must be confirmed off before C4 arms
- kind: incident
- era: ALPACA
- date: 2026-11-02
- figures:
  - "That account is flat today [V, connector read: $100,000 cash, no positions]" [V]
  - "The repository has no lab book today (`BOOKS` holds `cef` and `c4` only), and the loop's wrapper denies `python3 -m quantt.session` and holds no key file" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `results/ops/C4_DRY_RUN_CHECKLIST_2026-10-29.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-11-02-22 · The 2026-11-02 alpha slate found one signal to pursue: C4's discount level against its family peers, which the z-score cannot see; it went to a pre-registration
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - S5-C4 (monthly, yfinance leg, fit only): book gross SR +1.12, 5.77%/yr, turn 5.4; net +1.06 / +0.96 / +0.80 at 5/15/30bp, no flip [S]
  - NC1 NAV leg −0.26bp/pp (t −0.32); placebo 20 of 20; corr with C4's z book +0.10; "Equal-risk blend SR 1.52 vs z alone 1.13" [S]
  - the same signal on the credit names fails its own control: NAV leg +1.17bp/pp (t 3.01) [S]
  - expected "+0.4 to +1.0%/yr [model, U]", corrected from +0.8 to +1.5 once the shared 1.90 cap was measured [U]
  - ruling: "The C4 family-level discount signal only" goes to a pre-registration; Gate 0 (survivorship with dead funds) before any 2023+ return [S]
- source: `results/cef/screens_2026-11-02/ALPHA_SLATE.md` @ `4ed3c04`; `docs/SYSTEM.md` @ `4ed3c04`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §6
- status: current

### E-2026-11-02-23 · Gate 0 became a post-data judgment ("keep it flexible and make judgment off results"); the first CRSP pull was too thin to test survivorship
- kind: ruling
- era: ALPACA
- date: 2026-11-02
- figures:
  - "A gate decided after its data have been seen is not a pre-registered gate ... It cannot claim a pre-registered pass" [S]
  - pull 1: 1,003 CEF permnos; "0 of 36 matches are on CUSIP. 34 are recycled tickers"; only 2 genuine, 9 fund-half-years [S]
  - survivors' semiannual slope b_A −27.24bp/pp (t −4.55); with pull 1's NAVs P(flag | halving) = 0.00 [S]
- source: `results/cef/PREREG_C4_LEVEL_2026-11-02.md` @ `4ed3c04`
- supports: §2, §5
- status: current

### E-2026-11-02-24 · Appendix — the rest of the 2026-11-02 alpha slate: tax-loss on WATCH; distribution cuts, lead-lag, fast/slow z and own-name corporate events killed
- kind: kill
- era: ALPACA
- date: 2026-11-02
- figures:
  - S1 tax-loss WATCH: discount leg t 3.54, but tradable price TR +191 (t 1.25); P(pass) 0.06 [S]
  - S2 distribution cuts KILL as a sleeve (D2): cut-book gross SR 0.33, net 0.20 / −0.06 / −0.45 [S]
  - S3 lead-lag KILL (D1): wrong sign, −40bp per pp (t −2.16) [S]
  - S4 fast + slow z KILL (graveyard `z_window = 63`); S6 own-name events KILL (D7): 0 NAV tenders on the deployed 13, 2005–22 [S]
- source: `results/cef/screens_2026-11-02/ALPHA_SLATE.md` @ `4ed3c04`
- supports: §6
- status: current

### E-2026-11-02-25 · Appendix — the 2026-11-02 unique angles: turn-of-month found post hoc and left on WATCH; the NAV drag, muni recall, bond holidays and leverage cost killed; paper scoring an artefact
- kind: kill
- era: ALPACA
- date: 2026-11-02
- figures:
  - F turn-of-month: +54.6bp a month, t 5.06 (CRSP, 187 months), placebo 10 sessions earlier −42.4bp (t −3.28); "a hypothesis found after the fit was seen, not evidence"; WATCH by ruling until a test anchored on pay dates [S]
  - A NAV drag KILL: the NAV part is unpriced, −0.27%/yr (t −0.36), against the discount part's +6.70%/yr (t 3.29) [S]
  - E bond holidays KILL: 0.17% of fit turnover; D leverage cost KILL: +0.61 (t 1.20), the wrong sign; C muni recall KILL: +0.003 (t 0.08) [S]
  - B paper scoring: PAPER ARTEFACT; the distribution leg averages −0.21%/yr (t −0.65) on the fit [S]
- source: `results/cef/screens_2026-11-02/UNIQUE_ANGLES.md` @ `69609e6`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §6
- status: current

### E-2026-11-02-26 · Appendix — NAV-HEDGE-1: an ETF overlay to hedge the core's NAV moves was closed at the power gate (UNDERPOWERED), zero trials
- kind: kill
- era: ALPACA
- date: 2026-11-02
- figures:
  - "P(pass) 0.07–0.11 one-sided at the factor R² 0.011–0.074 on record, and it cannot raise return on capital under Reg T"; replaced by a report-only exposure readout [S]
- source: `docs/RESEARCH_STATE.md` @ `5dbd739`; `docs/SYSTEM.md` @ `4ed3c04`
- supports: §5, §6
- status: current

### E-2026-11-02-27 · Paper fills cost 10.8bp against the 15:50 mid: about 6.2bp half-spread at the fill and 4.6bp mid drift to 15:52
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - scope 344 fills, 2026-09-29..2026-11-02, 20 sessions, 13 names [V]
  - 99.4% of fills in the 15:52 ET minute (paper late_market); earliest 15:52:02, latest 15:59:58 [V]
  - A (fill vs 15:50 mid) 10.76bp, notional-weighted, positive = worse [V]
  - B (fill vs close) 5.1bp; C (15:50 mid to close, in trade direction) 5.67bp; A = B + C asserted [V]
  - D (15:50 mid to fill-time mid) 4.6bp; E (fill vs fill-time mid, effective half-spread) 6.16bp [V]
  - buys A 14.97bp against sells 6.59bp [V]
- source: `results/cef/FILL_DRIFT_2026-11-02.md` @ `45b7c9d`; `results/cef/fill_drift_2026-11-02/aggregates_2026-11-02.json` @ `45b7c9d`
- supports: §4, §3
- status: current (report only, zero trials; twenty sessions, no cell is a tested effect)

### E-2026-11-02-28 · The fill-vs-close cost splits by period: zero to 2026-10-12, 8.6bp from 2026-10-13, because the post-15:50 market move stopped running against the book
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - to 10-12: 97 fills, B −0bp, C 12.64bp, A 12.64bp [V]
  - 10-13 on: 247 fills, B 8.63bp, C 0.83bp, A 9.46bp [V]
  - over the 338 fills to 10-30, B in USD is a $308.71 cost, equal to the live attribution's fill line −$308.71 [V]
- source: `results/cef/FILL_DRIFT_2026-11-02.md` @ `45b7c9d`; `results/cef/LIVE_ATTRIBUTION_2026-11-02.md` @ `9bd43ad`
- supports: §4
- status: current

### E-2026-11-02-29 · No evidence that the pre-15:50 move predicts the fill cost or the move to the close (127 symbol-days)
- kind: result
- era: ALPACA
- date: 2026-11-02
- figures:
  - difference (+1 minus −1), clustered by date over 17 days: B 2.95bp (t 0.55), C 0.03bp (t 0.0) [V]
  - Spearman over 127 symbol-days: x vs B 0.009, x vs C 0.061 [V]
- source: `results/cef/FILL_DRIFT_2026-11-02.md` @ `45b7c9d`
- supports: §4, §3
- status: current (INCONCLUSIVE at this sample)

### E-2026-11-03-01 · release-20261103-1: trial 53 amendment 1 (core ×1.30, spec v9) with C4 integrated dark (spec v4, ×1.26); GO for the core only
- kind: release
- era: ALPACA
- date: 2026-11-03
- figures:
  - tag message: "CEF trial 53 amendment 1: core sizing_multiplier 1.30 (cef_discount.v9.20261102); C4 integrated dark (c4_families.v4.20261102, x1.26)" (336df9d, 2026-11-03 02:14:36 −0500; merged to main as f27ef81, PR #36) [S]
  - "That release was GO for the core only" [S]
  - whether it was installed on the VM is not recorded in the files read [U]
- source: `tag:release-20261103-1` @ `336df9d`; `git-log:f27ef81` (merge subject, PR #36) @ `f27ef81`; `results/ops/C4_DRY_RUN_CHECKLIST_2026-10-29.md` @ `8ce0395`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261103-2 (2026-11-03)

### E-2026-11-03-02 · A third thin-session rule, trading the 4 or 5 eligible names, scored the highest gross return in every window but was not shown to be alpha
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - gross ann %, fit before 2023 (instant / deferred flips): hold 3.29 / 3.16, flatten (live) 1.58 / 1.46, te4 5.77 / 5.35 [V]
  - at matched turnover (H2) the gap over flatten is +2.13pp/yr, NW t 2.34, under the bar of 2.818; `read_result` INCONCLUSIVE, interval [−0.87, +5.14] [V]
  - "Take PHK's and PDI's own P&L out, and the fit gap is +1.08 (t 1.43)"; the six PIMCO funds carry +3.63 of the +4.19pp/yr [V]
  - 2023 holdout gap +0.87pp/yr (t 0.72); net of measured 2023+ borrow −2.33pp/yr [V]
  - "There has been no thin session since 2023-08-30" [V]
- source: `results/backtests/thin-third-rule-2026-11-03/REPORT.md` @ `9245459`
- supports: §2, §5
- status: current

### E-2026-11-03-03 · Gate 0 evidence for trial 54: dead CEFs show the family-level discount effect at least as strongly as survivors, so survivorship does not explain it
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - pull 2 (EDGAR N-CSR): 1,795 NAVs for 148 of 190 dead candidates; coverage 0.642, below the 80% reference [V]
  - slopes (bp per pp, half-year-clustered t): b_A −27.35 (t −4.96) on 65 funds; b_D −37.19 (t −6.48) on 133; b_B −32.90 (t −7.55) [V]
  - b_D/b_A +1.360, 95% CI 0.799–2.127 by fund-half-year, 0.946–2.321 by calendar half-year; b_B/b_A +1.203 (0.955–1.542) [V]
  - dead-only slope negative in 30 of 33 half-years; P(b_D ≥ 0) 0.000 [V]
  - the 42 never-covered funds earned −1,535bp against covered dead funds in their last year (t −2.70); the adverse imputation still gives b_B/b_A 1.031 [V]
- source: `results/cef/screens_2026-11-02/gate0_analysis_output.txt` @ `389f61a`; `results/cef/PREREG_C4_LEVEL_2026-11-02.md` @ `4ed3c04`
- supports: §2, §5
- status: current (post-data evidence, not a pre-registered pass)

### E-2026-11-03-04 · release-20261103-2: C4 arming prep — the opening-session probe, specs named everywhere, and a C4 install that scans every book's units
- kind: release
- era: ALPACA
- date: 2026-11-03
- figures:
  - tag message: "C4 arming prep (QR1 opening-session probe, QR3 book text, ET1 C4 unit scan); core order path unchanged since release-20261103-1" (de75da4; merged as f7f7be5, PR #37) [S]
  - QR1: in the shared spare account a past fill "would open C4 at the band edge: 28–42% of target, net long" [V]
  - release-check of de75da4: verdict word not recorded; it "left" R1 (the first-session gate in code) [U]
- source: `tag:release-20261103-2` @ `de75da4`; `git-log:f7f7be5` (merge subject, PR #37) @ `f7f7be5`; `docs/JOURNAL.md` @ `8ce0395`; `results/ops/C4_DRY_RUN_CHECKLIST_2026-10-29.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261103-3 (2026-11-03)

### E-2026-11-03-05 · The journal and the C4 checklist had named f27ef81 as release-20261103-1; the tag's commit is 336df9d
- kind: correction
- era: ALPACA
- date: 2026-11-03
- figures:
  - "this line first said f27ef81 = release-20261103-1, but `git rev-parse release-20261103-1^{commit}` is 336df9d" [S]
- source: `docs/JOURNAL.md` @ `8ce0395`; `results/ops/C4_DRY_RUN_CHECKLIST_2026-10-29.md` @ `8ce0395`
- supports: §5
- status: current

### E-2026-11-03-06 · CEF 53 → 54: Gate 0 cleared post-data ("I approve, lets try and deploy as fast as possible"), trial 54 approved, on the two existing accounts, with C4 to open from flat
- kind: ruling
- era: ALPACA
- date: 2026-11-03
- figures:
  - Gate 0 "Not a pre-registered pass, and never to be described as one" [S]
  - pass rule unchanged: P1 alpha NW t ≥ √(2 ln 54) = 2.825 on the fit, the deflated-Sharpe bars at N = 54, NC1, the placebo, D4, P3, then the 2023–26 holdout's sign, opened once [S]
  - accounts: "use the 2 accounts I gave you, i dont hvae any other" — the core account and the C4 (spare) account [S]
  - C4's first session: "just flat it" — the research loop's fills do not count against C4's opening; any position does [S]
  - risk split 0.50; the 1.90 cap kept; expected +0.4 to +1.0%/yr gross on all capital [U]
- source: `docs/SYSTEM.md` @ `4ed3c04`; `docs/RESEARCH_STATE.md` @ `5dbd739`; `results/cef/PREREG_C4_LEVEL_2026-11-02.md` @ `4ed3c04`
- supports: §2, §5
- status: current

### E-2026-11-03-07 · release-20261103-3: C4 opens correctly in the shared spare account (`own_prefix`), and an armed first session is gated in code
- kind: release
- era: ALPACA
- date: 2026-11-03
- figures:
  - tag message: "C4 own_prefix opening rule + first-session gate (R1 amended; team lead 2026-11-03 'just flat it'); core identical to release-20261103-2" (4f759a9; PR #38 merged as 61589a8) [S]
  - on the loop-history fixture armed C4 opens at full target: "the same 63 orders and $188,509 gross as a fresh account"; with the key absent "11 band-edge orders ($20,377), which the gate refuses" [S]
  - release-check of 4f759a9: verdict word not recorded; it left five fixes [U]
- source: `tag:release-20261103-3` @ `4f759a9`; `git-log:61589a8` (merge subject, PR #38) @ `61589a8`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: superseded by release-20261103-4 (2026-11-03)

### E-2026-11-03-08 · Trial 54 Stage 0: the second-source gate cleared and the team lead signed the data-flag rulings as proposed (KEEP 237, MASK 9)
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - DG-L2: level-only book gross SR +0.882 on CRSP against +0.810 on the yfinance leg; |difference| 0.071 against 0.2: CLEAR [V]
  - DG-L3: 242 fit name-days with |price TR − NAV TR| > 10%; signed "KEEP 237, MASK 9" (the masks on the level leg's discount only) [V]
- source: `results/cef/prereg_c4_level/dgl2_output_2026-11-03.txt` @ `3d1c37c` (branch trial54-run, PR #42, unmerged); `results/cef/prereg_c4_level/TRIAL54_RESULT_2026-11-03.md` @ `f78255a` (branch trial54-run, PR #42, unmerged)
- supports: §2
- status: current

### E-2026-11-03-09 · CEF 54 → 55: the thin-session rule `trade_eligible` (floor 4) was approved for paper only, against the drafting session's recommendation
- kind: counter
- era: ALPACA
- date: 2026-11-03
- figures:
  - approved "at about 09:25 ET, for paper only, with K0"; judged at N = 55, bar 2.831, one-sided p 0.00232; each declared PRESENT read at p / 4 = 0.00058 [V]
  - trial 53 under te4 at ×1.30: zero-edge P(HALVE) / P(KILL) 23.2% / 3.28%, against 16.7% / 1.69% at ×1.15 and flatten's 17.1% / 1.75% [V]
  - "The drafting session recommended keeping flatten (§10 Q1, option c). The team lead chose approval" [S]
  - key absent until activation, after the core's 60-session review is graded; "This commit changes no spec and no live code" [S]
- source: `results/cef/PREREG_THIN_TRADE_ELIGIBLE_2026-11-03.md` @ `ac15d09`; `docs/RESEARCH_STATE.md` @ `5dbd739`
- supports: §2, §5
- status: current

### E-2026-11-03-10 · Trial 54's fit stages, as committed: P1 passed at the bar, P2, K1 and K2 passed, and K3 (D4) killed it on the level book's post-2007 alpha t 2.96
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - P1 level-only on z-only: alpha +5.72%/yr, β +0.191, t 2.8271 at lag 6 against 2.8245; "2.791 at lag 5 on the dependent series" [V]
  - P2 blend desk DSR 0.9997 (SR 1.481, SR0 0.669); K1 NAV leg −0.26bp/pp (t −0.32); K2 real +0.882 above 20 of 20 placebos [V]
  - K3 level-only: full fit alpha t 3.06 (pass); "from 2007-04-12 with HY: alpha +7.14%/yr, t 2.96, max|β| 0.082 (fail)"; on the blend D4 passes (alpha t 6.68) [V]
  - fit books gross SR: z-only 1.269, level-only 0.882, blend 1.481; net@15 0.256 / 0.269 / 0.424 [V]
- source: `results/cef/prereg_c4_level/TRIAL54_RESULT_2026-11-03.md` @ `f78255a` (branch trial54-run, PR #42, unmerged)
- supports: §2
- status: superseded by E-2026-11-03-12 (2026-11-03) in its P1 figure; K3 overridden by E-2026-11-03-11 (2026-11-03)

### E-2026-11-03-11 · The team lead overrode trial 54's K3 kill post-data ("revive it and figure out a way to not kill it"); it is not a pass of K3, and the holdout decides
- kind: ruling
- era: ALPACA
- date: 2026-11-03
- figures:
  - "verdict_as_committed": "KILL (D4)", "is_a_pass": false, "ruled_by": "team lead (post-data, asked interactively)" [V]
  - "The coordinator had recommended recording the KILL and was overruled" [V]
  - covers K3 only: "a failure at P3, DG-L4 or the holdout is a KILL" [V]
- source: `results/cef/prereg_c4_level/k3_override_2026-11-03.json` @ `e4b0d71` (branch trial54-run, PR #42, unmerged); `results/cef/prereg_c4_level/TRIAL54_RESULT_2026-11-03.md` @ `f78255a` (branch trial54-run, PR #42, unmerged)
- supports: §2, §5
- status: current

### E-2026-11-03-12 · DG-L4 halted trial 54 on a defect in the trial script (a truncated vol lookback); the corrected run matched the sleeve on 907 of 907 sessions and moved P1 to t 2.8315
- kind: correction
- era: ALPACA
- date: 2026-11-03
- figures:
  - first read: key present against the trial's blend 901 of 907; "6 breaks, all from 2005-02-23 to 2005-03-31, largest gap 0.0499 (RNP 2005-03-09)" [V]
  - corrected (2ed752f): 907 of 907, 61,346 cells, gap 5.6e-16 [V]
  - P1 t: first read 2.8271 → corrected 2.8315 (L = 5: 2.80; L = 21: 2.80), bar 2.8245; "lag-fragile" [V]
  - every other fit stage unchanged; K3 still reads KILL (D4), overridden [V]
- source: `results/cef/prereg_c4_level/TRIAL54_RESULT_2026-11-03.md` @ `f78255a` (branch trial54-run, PR #42, unmerged)
- supports: §2, §5
- status: supersedes the P1 figure of E-2026-11-03-10

### E-2026-11-03-13 · Trial 54 P3 passed: the blend beat the z-only book at matched turnover on the fit
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - blend gross SR 1.481 at 51.2 turns/yr against the z-only spec book at its turnover-matched band 0.0447: 1.310 at 51.2/yr [V]
  - `sharpe_diff`, reported and not gated: Δ +0.17/yr, d 0.93, p 0.353 (corrected run p 0.354) [V]
- source: `results/cef/prereg_c4_level/TRIAL54_RESULT_2026-11-03.md` @ `f78255a` (branch trial54-run, PR #42, unmerged)
- supports: §2
- status: current

### E-2026-11-03-14 · release-20261103-4: the C4 arming fixes; the team lead ruled "no dry sessions", so C4 arms at the night's install
- kind: release
- era: ALPACA
- date: 2026-11-03
- figures:
  - tag message: "C4 arming fixes (first_session gate name, cls-path test, UNMEASURED open orders, probe paging, ruling citations); core unchanged" (8ce0395; PR #40 merged as 4485a96) [S]
  - the probe pages the whole closed-order history and "caps at 200 pages, beyond which it reads UNMEASURED"; each fix's test fails on 61589a8 [S]
  - "the team lead ruled 'no dry sessions': C4 arms at tonight's install" [S]
  - release-check verdict for 8ce0395: none recorded [U]
- source: `tag:release-20261103-4` @ `8ce0395`; `git-log:4485a96` (merge subject, PR #40) @ `4485a96`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §2, §5
- status: current (newest release tag)

### E-2026-11-03-15 · Trial 54's holdout, opened once (2023-01-03 → 2026-09-30), passed: the level book earned a gross Sharpe of 1.636 and the blend beat C4's z book; the evidence is still INCONCLUSIVE
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - z-only: gross SR +1.497, ann +10.32%, net@5/15/30 +1.040 / +0.125 / −1.247 [V]
  - level-only: gross SR +1.636, ann +12.18%, net +1.394 / +0.911 / +0.186, no flip [V]
  - blend ½ : ½: gross SR +2.065, ann +14.56%, vol 7.05%, turn 57.4/yr, net +1.658 / +0.843 / −0.378 [V]
  - rule: level gross SR > 0 and blend ann above z-only: PASS; net@15 0.843 ≥ 0.125, so no D2 [V]
  - level-on-z alpha +10.43%/yr, SE 3.80, NW t 2.74 (lag 7); Šidák interval at N = 54 −2.14 to +22.99%/yr: INCONCLUSIVE, straddling the declared 0.8%/yr [V]
  - C4's z-only 2023–26 had been seen for trial 52; "This signal's 2023+ is new" [V]
- source: `results/cef/prereg_c4_level/holdout_output_2026-11-03.txt` @ `f78255a` (branch trial54-run, PR #42, unmerged); `results/cef/prereg_c4_level/TRIAL54_RESULT_2026-11-03.md` @ `f78255a` (branch trial54-run, PR #42, unmerged)
- supports: §2, §5
- status: current (PASS on the pre-registered remainder; K3 overridden post-data; not yet activated: spec c4_families.v5 pending)

### E-2026-11-03-16 · Release tag release-20261103-4 is commit 8ce0395, carrying core spec v9 at ×1.30 and C4 spec v4 at ×1.26 with C4's arming fixes
- kind: release
- era: ALPACA
- date: 2026-11-03
- figures:
  - Capital and limits follow the frozen spec cef_discount.v9.20261102 (capital_usd 100000, risk.max_gross_exposure_usd 260000, sizing_multiplier 1.3 from CEF trial 53 amendment 1 (from `ops/books/cef_discount_book.json`) [S]
  - Capital and limits follow the frozen spec c4_families.v4.20261102 (CEF trial 52's book; sizing_multiplier 1.26 from CEF trial 53 amendment 1 (from `ops/books/c4_families_book.json`) [S]
  - Each fix's test fails on 61589a8, and the core is unchanged by its pins. (from `docs/JOURNAL.md`) [S]
  - It caps at 200 pages, beyond which it reads UNMEASURED and plan.json is the authority (from `docs/JOURNAL.md`) [S]
- source: `ops/books/cef_discount_book.json` @ `8ce0395`; `ops/books/c4_families_book.json` @ `8ce0395`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §1, §2, §3, §5
- status: current

### E-2026-11-03-17 · The core account trades cef_discount.v9.20261102: 13 credit CEFs, a 6% unit vol target held at ×1.30, a 4.8% no-trade band and a 1.80× gross cap
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - universe AWF, BIT, DSL, HYT, JFR, MHD, MQY, PCN, PDI, PDO, PFN, PHK, PTY (13 names) [S]
  - z_window 252; min_names 6; min_adv_usd 3000000.0; max_nav_age_bd 3; min_abs_weight 0.005 [S]
  - the account's effective ex-ante vol target is 0.06 x 1.30 = 7.8% on the unit book's 6% scale [S]
  - band_width 0.048: gives 4.26% at 15bp and 4.85% at 22bp; the lower edge of the measured plateau (4.8-9.6%) [S]
  - 6.4% topped the swept column and was NOT chosen [S]
  - Measured full sample: gross 1.16, turnover 17.6x/yr (vs 31.1 on the calendar), net@15bp 0.66 (vs 0.33), and net@30bp +0.17 [S]
  - 17 -> 13 … traded-era gross SR 1.54 -> 1.16 on the band alone [S]
  - capital_usd 100000.0; risk.max_gross_exposure_usd 260000.0 [S]
- source: `ops/specs/cef_discount.frozen.json` @ `8ce0395`
- supports: §1, §2, §3
- status: current

### E-2026-11-03-18 · The core's sizing multiplier 1.30 was re-derived on the live thin-day rule (flatten); 1.13 and 1.96 were not chosen
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - the core is flat on 1,353 of W1's 2,398 sessions [S]
  - 1.2642 x 0.003659 / 0.003556 = 1.3007, written to 2 dp ROUNDED DOWN: 1.30 [S]
  - NOT CHOSEN: 1.13 (v8: the hold book's sd 0.004095 … zero-edge P(HALVE)/P(KILL) 10.3% / 0.66% while trading) [S]
  - and 1.96, the same rule fed the flatten book's CALENDAR sd 0.002351, which is inflated because the flat sessions count as zero risk [S]
  - with C4 at 1.26 the combined Sharpe is 1.624-1.638 for every core multiplier from 0.8 to 2.5; 1.30 is at 1.626 [S]
  - exact-build gross 3.78%/yr total return over the calendar and 8.67%/yr while trading (SR 1.222), against 3.31 / 7.59 at 1.13 [S]
  - max drawdown 8.39% (7.53% at 1.13); zero-edge P(HALVE in 12 months) 16.7%, P(KILL) 1.68% while trading [S]
  - It is an amendment, not a new trial: CEF stays 53 [S]
- source: `ops/specs/cef_discount.frozen.json` @ `8ce0395`
- supports: §1, §2, §3, §5
- status: current

### E-2026-11-03-19 · C4 is spec c4_families.v4.20261102: the core's z-score on 74 non-credit CEFs in five families, ×1.26, its own 1.90× cap, holding on thin days; its book json says DARK
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - 74 of the 105 pool funds tradable, shortable and easy to borrow [S]
  - By family: sector 29, covered-call 15, multi-asset 15, preferred 9, domestic 6 [S]
  - G_stress = 1.900638; no mark sensitivity (no other book's margin) -> floor_0.05 = 1.90 [S]
  - w5 = 0.0261393, the worst 5-session total-return loss per unit gross held of C4's UNCAPPED 4.8% band [S]
  - PLATEAU (fit gross SR; the value comes from the arithmetic, not from this): 1.60 1.247, 1.70 1.233, 1.80 1.217, 1.90 1.200, 2.00 1.185, none 1.137 [S]
  - -> 1.2642, written to 2 dp ROUNDED DOWN: 1.26 [S]
  - the account's effective ex-ante vol target is 0.06 x 1.26 = 7.56% [S]
  - W1 10.05%/yr total return, SR 1.449; held at the cap's decided-gross line on 46.2% of W1 sessions [S]
  - The declared book had fewer than 6 eligible on 10.5% of fit sessions [S]
- source: `ops/specs/c4_families.frozen.json` @ `8ce0395`
- supports: §1, §2, §3, §5
- status: current

### E-2026-11-03-20 · The b6 equal-weight credit benchmark has a frozen spec but no book json and no runner entry, so nothing trades it at this tag
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - capital_usd 20000.0 (from `ops/specs/bench_b6_ew_credit.frozen.json`) [S]
  - weights HYG, JNK, LQD, VCIT, USHY, SHYG, EMB, ANGL 0.125 each; rebalance_days 21 (from `ops/specs/bench_b6_ew_credit.frozen.json`) [S]
  - BOOKS holds "cef" and "c4" only (from `quantt/session/run.py`) [S]
- source: `ops/specs/bench_b6_ew_credit.frozen.json` @ `8ce0395`; `quantt/session/run.py` @ `8ce0395`
- supports: §1, §3, §5
- status: current

### E-2026-11-03-21 · The run pipeline: collector at :10/:40; session slots at 22:00–01:00 and 06:00–15:15 ET; final check at close − 90 min; late send at 15:52/15:55; verify at 17:30 ET
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - every :10 and :40, every day (from `quantt/deploy/templates/systemd/quantt-cef-collect.timer.tmpl`) [S]
  - every :00 and :30, every day. The runner decides whether this is a slot (evening 22:00-01:00 ET, morning 06:00-15:15 ET) and otherwise idles (from `quantt/deploy/templates/systemd/quantt-cef-session.timer.tmpl`) [S]
  - 15:52 and 15:55 Mon-Fri: the paper account's late-market send window for a 16:00 close. 12:52 and 12:55: the same window for a 13:00 early close (from `quantt/deploy/templates/systemd/quantt-cef-session.timer.tmpl`) [S]
  - 17:30 ET Mon-Fri, after the close and the auction prints (from `quantt/deploy/templates/systemd/quantt-cef-verify.timer.tmpl`) [S]
  - The final check is the session's calendar close minus 90 minutes, on the session date: 14:30 ET, or 11:30 ET on a 13:00 close (from `docs/RUNNER.md`) [S]
  - At the live size (13 orders) the budget is 81 s. A set may start until 15:56:39 (from `quantt/session/gate.py`) [S]
  - The refresh timeout is capped at 25 minutes (from `docs/RUNNER.md`) [S]
- source: `quantt/deploy/templates/systemd/quantt-cef-collect.timer.tmpl` @ `8ce0395`; `quantt/deploy/templates/systemd/quantt-cef-session.timer.tmpl` @ `8ce0395`; `quantt/deploy/templates/systemd/quantt-cef-verify.timer.tmpl` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`; `quantt/session/gate.py` @ `8ce0395`
- supports: §1, §5
- status: current

### E-2026-11-03-22 · Both paper books decide in the evening and send market day orders 8 to 2 minutes before the close, the recorded paper-only exception to the MOC rule, because paper runs no closing auction
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - on 2026-09-29 eleven of thirteen cls orders expired unfilled although every NYSE closing auction printed more shares than we asked for (from `ops/books/cef_discount_book.json`) [S]
  - window_minutes_before_close [8, 2] (15:52-15:58 ET; 12:52-12:58 on a 13:00 early close) (from `ops/books/cef_discount_book.json`) [S]
  - paper filled 2 of 13 `cls` orders (PHK 4,019/4,019, PFN 1,529/2,227; eleven expired) (from `docs/RUNNER.md`) [S]
  - Overnight market orders realised 100.5bp against a 32.6bp breakeven on 2026-07-31 (from `CLAUDE.md`) [S]
- source: `ops/books/cef_discount_book.json` @ `8ce0395`; `ops/books/c4_families_book.json` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`; `CLAUDE.md` @ `8ce0395`
- supports: §1, §2, §5
- status: current

### E-2026-11-03-23 · The official daily P&L is Alpaca's end-of-day portfolio history (1D); the 17:30 ET equity reading is a labelled snapshot, never blended
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - On the four days compared on 2026-10-19 it disagreed with the history every time, while the history agreed with the auction-marked score (from `docs/RUNNER.md`) [S]
  - It stamped the 2026-10-16 close at 20:00 ET (from `docs/RUNNER.md`) [S]
  - Alpaca's winter end-of-day stamps are 01:00Z (20:00 EST), and the client accepted only 00:00Z (from `docs/JOURNAL.md`) [S]
  - Each write rewrites every funded session from 2026-09-28, atomically (from `docs/RUNNER.md`) [S]
- source: `docs/RUNNER.md` @ `8ce0395`; `docs/SYSTEM.md` @ `8ce0395`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §1, §4, §5
- status: current

### E-2026-11-03-24 · Nine pure pre-transmit gates run on every send, and every refusal is returned; only dry_run, arming and halt explain a no-trade day, and any other refusal is a MISSED FAIL
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - CLS_CUTOFF_ET = dt.time(15, 45); QUEUE_OPEN_ET = dt.time(19, 15) (from `quantt/session/gate.py`) [S]
  - SEND_MARGIN_S = 10 + 30 + 2; MEASURED_MAX_ORDER_CYCLE_S = 0.259 (from `quantt/session/gate.py`) [S]
  - SHORT_ORDER_BP_MULTIPLIER = 1.03 (from `quantt/session/gate.py`) [S]
  - DELIBERATE_GATES = frozenset({"dry_run", "arming", "halt"}) (from `quantt/session/verify.py`) [S]
  - One GET that exhausts its retries takes about 250 s (from `docs/RUNNER.md`) [S]
  - The late window is 360 s (15:52–15:58 ET), and a 13-order set needs 81 s of it (from `docs/RUNNER.md`) [S]
- source: `quantt/session/gate.py` @ `8ce0395`; `quantt/session/verify.py` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`
- supports: §1, §5
- status: current

### E-2026-11-03-25 · C4's first armed session must be an opening session: only C4's own c4- fills count against it, and a position, another runner's open order or an unreadable order list refuses it under its own gate
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - 28-42% of full target and net long +4.7% to +11.1% (the release-check of 336df9d, data/cef_families to 2026-10-09, spec v4) (from `ops/books/c4_families_book.json`) [S]
  - armed C4 now opens at full target: the same 63 orders and $188,509 gross as a fresh account. With the key absent it is still 11 band-edge orders ($20,377) (from `docs/JOURNAL.md`) [S]
  - OPENING_REQUIRED_BOOKS = frozenset({"c4"}) (from `quantt/session/run.py`) [S]
- source: `ops/books/c4_families_book.json` @ `8ce0395`; `quantt/session/run.py` @ `8ce0395`; `docs/JOURNAL.md` @ `8ce0395`
- supports: §1, §5
- status: current

### E-2026-11-03-26 · Data gates at the tag: the core's stale-NAV gate records only (report); both books hold a late-NAV fund for at most 2 sessions; C4 has no stale-NAV gate and relies on its NAV-repeat mask
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - stale_nav report: 28 of 73 checkable laptop name-days decided on NAV(D-1), 11 orders sized on one (from `ops/books/cef_discount_book.json`) [S]
  - missing_nav_max_sessions 2: the team lead's POLICY of 2026-10-29, 2 consecutive sessions, NOT derived (from `ops/books/cef_discount_book.json`) [S]
  - more missing NAVs than n - min_names from the frozen spec (13 - 6 = 7 (from `ops/books/cef_discount_book.json`) [S]
  - The name limit is derived by the runner from the C4 spec's min_names (74 - 6 = 68) (from `ops/books/c4_families_book.json`) [S]
  - prod's NAV panel (copy of 2026-10-28) shows 0 gaps in 12 months (from `ops/books/cef_discount_book.json`) [S]
- source: `ops/books/cef_discount_book.json` @ `8ce0395`; `ops/books/c4_families_book.json` @ `8ce0395`; `quantt/session/gate.py` @ `8ce0395`
- supports: §1, §2, §5
- status: current

### E-2026-11-03-27 · The corporate-action gate runs in report mode on both books at this tag, recording events and sending anyway, until the ISIN fix and the re-ruling of unresolved rows
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - today's real feed carries three market-wide rows with a missing party symbol (a partial call, an SNTI spin-off, a JAGX merger) (from `ops/books/cef_discount_book.json`) [S]
  - on all 43 unresolved rows in the core's 2026-11-02 read, a flat C4 book would have been refused on 17 of the 23 sessions 2026-10-01..11-02 (the feed as read on 11-02, not as it stood on each date) (from `ops/books/c4_families_book.json`) [U]
  - The query asks for process dates from 31 days before the earliest window to 731 days after the session (from `docs/RUNNER.md`) [S]
  - On twelve months of the real feed, 29 reorganizations carried such legs (from `docs/RUNNER.md`) [S]
- source: `ops/books/cef_discount_book.json` @ `8ce0395`; `ops/books/c4_families_book.json` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`
- supports: §1, §5
- status: current

### E-2026-11-03-28 · HALVE/KILL are measured on the EOD equity series in report mode only, and trial 53's stops R1–R3 are read and acted on by the team lead; no stop is enforced in code
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - risk.halve_drawdown 0.12; risk.kill_drawdown 0.18 (from `ops/specs/cef_discount.frozen.json`) [S]
  - THE STOPS (pre-registration section 0.B): R1 10.14%, R2 -3.06%, R3 12.07% … read and acted on by the team lead; nothing in code reads them (from `ops/specs/cef_discount.frozen.json`) [S]
  - the stops R1 10.04%, R2 -3.02%, R3 9.90% (stops.py --m-c4 1.26) (from `ops/specs/c4_families.frozen.json`) [S]
  - Review at 60 live sessions, not before. KILL if any of: (a) live net Sharpe < 0.0; (b) realised slippage > 2x modelled for 5 consecutive sessions (from `ops/specs/cef_discount.frozen.json`) [S]
  - REVERSE at 120 armed sessions if the live cumulative gross return on the official-fill line is below the 5th percentile (from `ops/specs/c4_families.frozen.json`) [S]
  - book_drawdown_suspend_pct 99.0: Effectively disabled 2026-07-31 on standing instruction (from `ops/books/cef_discount_book.json`) [S]
- source: `ops/specs/cef_discount.frozen.json` @ `8ce0395`; `ops/specs/c4_families.frozen.json` @ `8ce0395`; `ops/books/cef_discount_book.json` @ `8ce0395`; `ops/books/c4_families_book.json` @ `8ce0395`
- supports: §1, §5
- status: current

### E-2026-11-03-29 · The gross ceiling is derived from Reg T initial margin and the worst five-session loss; gate 8 judges it on the lower of sized and live equity and always passes a plan that does not add gross
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - G_stress = 1.843041; no mark sensitivity (no other books) -> floor_0.05 = 1.80 (from `ops/specs/cef_discount.frozen.json`) [S]
  - w5 = 0.0425814 = worst 5-session total-return loss per unit gross held of the 13-name band, ending 2020-03-18 (from `ops/specs/cef_discount.frozen.json`) [S]
  - Reg T initial margin 50%, so 1.80x gross needs $90k of margin against $100k equity (from `ops/specs/cef_discount.frozen.json`) [S]
  - more than 1 - 1.8/1.843 = 2.34% under the sized equity (from `quantt/session/gate.py`) [S]
  - projected gross $182,154.75 > max_gross_stress 1.8 x equity $100,666.16 (the 2026-10-09 refusal) (from `docs/RUNNER.md`) [S]
  - Alpaca's maintenance on these names is 0.30 (from `ops/specs/cef_discount.frozen.json`; the core spec's stated rate, not what gate 8 uses) [U]
  - maintenance at the account's LIVE measured ratio, maintenance_margin / current gross, 47.8% on 2026-10-06 (from `quantt/session/gate.py`; gate 8 uses this live ratio, never a literal, so it is the record) [U]
- source: `ops/specs/cef_discount.frozen.json` @ `8ce0395`; `quantt/session/gate.py` @ `8ce0395`; `docs/RUNNER.md` @ `8ce0395`
- supports: §1, §5
- status: current

### E-2026-11-03-30 · Each book has its own Alpaca paper account because Alpaca rejects opposite-side orders in one symbol and gates 6 and 9 refuse a shared account; paper diverges from a live account
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - One Alpaca paper account per book, $100k each (the default) (from `docs/SYSTEM.md`) [S]
  - Putting C4 inside the core's account was declined: shared gross cap, the combiner cannot yet run with the missing-NAV hold, and the trial-53 sizing assumes two accounts (from `docs/SYSTEM.md`) [S]
  - REG_T_INITIAL = 0.5 (from `quantt/session/gate.py`) [S]
  - Paper DOES charge regulatory fees on this account: 37 SEC and CAT fee activities, −$6.16 over 09-29..10-30 (from `docs/JOURNAL.md`, a broker read of FEE activities; the record, since the broker ranks first in docs/SYSTEM.md §0) [U]
  - Paper also charges no borrow, no dividends and no regulatory fees (from `CLAUDE.md` landmine 1, labelled verified from Alpaca docs; the team lead ruled the correction Not yet on 2026-11-02) [U]
- source: `docs/SYSTEM.md` @ `8ce0395`; `quantt/session/gate.py` @ `8ce0395`; `docs/JOURNAL.md` @ `8ce0395`; `CLAUDE.md` @ `8ce0395`
- supports: §1, §3, §4, §5
- status: current

### E-2026-11-03-31 · The pack's own re-derivation of paper fill cost against the official close agrees with FILL-DRIFT within 0.2bp
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - notional-weighted fill vs primary-exchange official close (condition M), 115 name-side-days in 18 sessions, 2026-09-29..2026-11-02: +4.99bp, positive = worse (fill_cost_pooled.csv, group all) [V]
  - FILL-DRIFT's B (fill vs the SIP daily-bar close, 344 fills, same window): 5.1bp [V]
  - the references differ (official closing print against the SIP daily close; per name-side-day against per fill), so agreement is a cross-check, not an identity [S]
- source: `results/report/data/live/cef/fill_cost_pooled.csv` @ `pull:24d55dcbfe1b` (figure F09); `results/cef/FILL_DRIFT_2026-11-02.md` @ `45b7c9d`
- supports: §4
- status: current

### E-2026-11-03-32 · The 17:10 ET equity snapshot and the P&L of record disagree over 2026-09-28..10-30; Alpaca's own last_equity confirms the record
- kind: correction
- era: ALPACA
- date: 2026-11-03
- figures:
  - official EOD equity change 09-28 close → 10-30 close: −982.14 USD (Alpaca portfolio history, the record) [U]
  - collector snapshot equity on 2026-10-30 (read 21:10 UTC): 99,124.35 USD, i.e. −875.65 USD against the 100,000 funding [U]
  - the 2026-11-02 snapshot's last_equity (Alpaca's prior-close equity) 99,017.86 USD = 100,000 − 982.14, so the record reconciles and the 10-30 snapshot carried after-hours marks [V]
  - the record is the EOD history (docs/SYSTEM.md §5, 2026-10-19) [S]
- source: `results/cef/LIVE_ATTRIBUTION_2026-11-02.md` @ `9bd43ad`; `results/report/data/live/cef/equity_snapshot.csv` @ `pull:24d55dcbfe1b`
- supports: §4, §5
- status: current

### E-2026-11-03-33 · The research evidence pack opens: an append-only evidence log, the sanitised live record, and figures rebuilt from committed sources
- kind: method
- era: ALPACA
- date: 2026-11-03
- figures:
  - first live pull ingested: 22 core score days, 2026-09-28..2026-11-02, 245 name-day rows, 115 name-side fills; verify lines from 2026-10-08 [V]
  - the official EOD line is PENDING: the pull carries no eod_equity.csv [V]
- source: `results/report/data/live/cef/pulls.csv` @ `pull:24d55dcbfe1b`
- supports: §4, §5
- status: current

### E-2026-09-28-90 · cef paper book, 2026-09-28: FAIL, did not trade
- kind: live-pnl
- era: ALPACA
- date: 2026-09-28
- figures:
  - verify verdict FAIL; orders sent 0, filled 0 [S]
  - 17:30 ET snapshot equity change 0.00 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 0.00 USD [S]
  - distribution-adjusted P&L 0.00 USD (credits distributions paper does not) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-09-29-90 · cef paper book, 2026-09-29: FAIL, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-09-29
- figures:
  - verify verdict FAIL; orders sent 13, filled 1 [S]
  - 17:30 ET snapshot equity change -80.38 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 0.00 USD [S]
  - fills vs official close 0.00 bp (+ = worse) [S]
  - distribution-adjusted P&L 0.00 USD (credits distributions paper does not) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-05-90 · cef paper book, 2026-10-05: FAIL, did not trade
- kind: live-pnl
- era: ALPACA
- date: 2026-10-05
- figures:
  - verify verdict FAIL; orders sent 0, filled 0 [S]
  - 17:30 ET snapshot equity change 1068.53 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 126.05 USD [S]
  - distribution-adjusted P&L 126.05 USD (credits distributions paper does not) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-07-90 · cef paper book, 2026-10-07: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-07
- figures:
  - verify verdict PASS; orders sent 12, filled 12 [S]
  - 17:30 ET snapshot equity change 368.67 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 329.08 USD [S]
  - fills vs official close -17.95 bp (+ = worse) [S]
  - TCA notional-weighted slippage -17.95 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 329.08 USD (credits distributions paper does not) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-08-90 · cef paper book, 2026-10-08: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-08
- figures:
  - verify verdict PASS; orders sent 8, filled 8 [S]
  - 17:30 ET snapshot equity change -8.91 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 71.09 USD [S]
  - fills vs official close 15.75 bp (+ = worse) [S]
  - TCA notional-weighted slippage 15.75 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 71.09 USD (credits distributions paper does not) [S]
  - shadow book 131.47 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-09-90 · cef paper book, 2026-10-09: PASS, did not trade
- kind: live-pnl
- era: ALPACA
- date: 2026-10-09
- figures:
  - verify verdict PASS; orders sent 0, filled 0 [S]
  - 17:30 ET snapshot equity change -445.67 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -777.67 USD [S]
  - distribution-adjusted P&L -777.67 USD (credits distributions paper does not) [S]
  - shadow book -777.67 USD (MODELLED, not broker evidence) [S]
  - refusing gate(s): exposure [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-12-90 · cef paper book, 2026-10-12: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-12
- figures:
  - verify verdict PASS; orders sent 4, filled 4 [S]
  - 17:30 ET snapshot equity change 1085.88 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 1040.50 USD [S]
  - fills vs official close 9.52 bp (+ = worse) [S]
  - TCA notional-weighted slippage 9.52 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 1040.50 USD (credits distributions paper does not) [S]
  - shadow book 1053.60 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-13-90 · cef paper book, 2026-10-13: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-13
- figures:
  - verify verdict PASS; orders sent 13, filled 13 [S]
  - 17:30 ET snapshot equity change -1249.71 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -1238.87 USD [S]
  - fills vs official close 11.86 bp (+ = worse) [S]
  - TCA notional-weighted slippage 11.86 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L -717.71 USD (credits distributions paper does not) [S]
  - shadow book -1198.00 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-14-90 · cef paper book, 2026-10-14: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-14
- figures:
  - verify verdict PASS; orders sent 7, filled 7 [S]
  - 17:30 ET snapshot equity change -748.26 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -791.69 USD [S]
  - fills vs official close 15.06 bp (+ = worse) [S]
  - TCA notional-weighted slippage 15.06 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L -574.33 USD (credits distributions paper does not) [S]
  - shadow book -732.18 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-15-90 · cef paper book, 2026-10-15: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-15
- figures:
  - verify verdict PASS; orders sent 6, filled 6 [S]
  - 17:30 ET snapshot equity change -233.09 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -238.34 USD [S]
  - fills vs official close 9.89 bp (+ = worse) [S]
  - TCA notional-weighted slippage 9.89 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L -656.01 USD (credits distributions paper does not) [S]
  - shadow book -193.74 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-16-90 · cef paper book, 2026-10-16: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-16
- figures:
  - verify verdict PASS; orders sent 5, filled 5 [S]
  - 17:30 ET snapshot equity change 242.56 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 160.68 USD [S]
  - fills vs official close 29.77 bp (+ = worse) [S]
  - TCA notional-weighted slippage 29.77 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 160.68 USD (credits distributions paper does not) [S]
  - shadow book 428.59 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-19-90 · cef paper book, 2026-10-19: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-19
- figures:
  - verify verdict PASS; orders sent 6, filled 6 [S]
  - 17:30 ET snapshot equity change -573.86 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -579.99 USD [S]
  - fills vs official close 19.90 bp (+ = worse) [S]
  - TCA notional-weighted slippage 19.90 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L -579.99 USD (credits distributions paper does not) [S]
  - shadow book -531.51 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-20-90 · cef paper book, 2026-10-20: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-20
- figures:
  - verify verdict PASS; orders sent 5, filled 5 [S]
  - 17:30 ET snapshot equity change 162.04 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 235.81 USD [S]
  - fills vs official close 24.33 bp (+ = worse) [S]
  - TCA notional-weighted slippage 24.33 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 235.81 USD (credits distributions paper does not) [S]
  - shadow book 234.54 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-21-90 · cef paper book, 2026-10-21: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-21
- figures:
  - verify verdict PASS; orders sent 9, filled 9 [S]
  - 17:30 ET snapshot equity change 261.16 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 309.02 USD [S]
  - fills vs official close 8.92 bp (+ = worse) [S]
  - TCA notional-weighted slippage 8.92 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 309.02 USD (credits distributions paper does not) [S]
  - shadow book 314.92 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-22-90 · cef paper book, 2026-10-22: FAIL MISSED, did not trade
- kind: live-pnl
- era: ALPACA
- date: 2026-10-22
- figures:
  - verify verdict FAIL MISSED; orders sent 0, filled 0 [S]
  - 17:30 ET snapshot equity change -216.30 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -94.28 USD [S]
  - distribution-adjusted P&L -94.28 USD (credits distributions paper does not) [S]
  - shadow book -136.03 USD (MODELLED, not broker evidence) [S]
  - refusing gate(s): data [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-23-90 · cef paper book, 2026-10-23: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-23
- figures:
  - verify verdict PASS; orders sent 2, filled 2 [S]
  - 17:30 ET snapshot equity change 210.25 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 207.85 USD [S]
  - fills vs official close 9.79 bp (+ = worse) [S]
  - TCA notional-weighted slippage 9.79 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 207.85 USD (credits distributions paper does not) [S]
  - shadow book 242.96 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-26-90 · cef paper book, 2026-10-26: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-26
- figures:
  - verify verdict PASS; orders sent 6, filled 6 [S]
  - 17:30 ET snapshot equity change -446.70 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -520.85 USD [S]
  - fills vs official close 1.43 bp (+ = worse) [S]
  - TCA notional-weighted slippage 1.43 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L -520.85 USD (credits distributions paper does not) [S]
  - shadow book -536.83 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-27-90 · cef paper book, 2026-10-27: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-27
- figures:
  - verify verdict PASS; orders sent 6, filled 6 [S]
  - 17:30 ET snapshot equity change 251.43 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 192.95 USD [S]
  - fills vs official close 2.22 bp (+ = worse) [S]
  - TCA notional-weighted slippage 2.22 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 192.95 USD (credits distributions paper does not) [S]
  - shadow book 19.41 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-28-90 · cef paper book, 2026-10-28: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-28
- figures:
  - verify verdict PASS; orders sent 10, filled 10 [S]
  - 17:30 ET snapshot equity change 414.46 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 421.90 USD [S]
  - fills vs official close -4.57 bp (+ = worse) [S]
  - TCA notional-weighted slippage -4.57 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L 421.90 USD (credits distributions paper does not) [S]
  - shadow book 518.50 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-29-90 · cef paper book, 2026-10-29: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-29
- figures:
  - verify verdict PASS; orders sent 3, filled 3 [S]
  - 17:30 ET snapshot equity change 78.64 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -13.43 USD [S]
  - fills vs official close 21.27 bp (+ = worse) [S]
  - TCA notional-weighted slippage 21.27 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L -13.43 USD (credits distributions paper does not) [S]
  - shadow book -86.17 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-10-30-90 · cef paper book, 2026-10-30: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-10-30
- figures:
  - verify verdict PASS; orders sent 7, filled 7 [S]
  - 17:30 ET snapshot equity change -386.88 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -503.50 USD [S]
  - fills vs official close -6.82 bp (+ = worse) [S]
  - TCA notional-weighted slippage -6.82 bp, fill rate 1.0000 of shares [S]
  - shadow book -525.84 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-11-02-90 · cef paper book, 2026-11-02: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-02
- figures:
  - verify verdict PASS; orders sent 4, filled 4 [S]
  - 17:30 ET snapshot equity change 103.87 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 178.71 USD [S]
  - fills vs official close -15.25 bp (+ = worse) [S]
  - TCA notional-weighted slippage -15.25 bp, fill rate 1.0000 of shares [S]
  - shadow book 174.59 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/verify.csv` @ `pull:24d55dcbfe1b`; `results/report/data/live/cef/tca.csv` @ `pull:24d55dcbfe1b`
- supports: §4
- status: current

### E-2026-11-03-34 · Ruling: the public repository keeps the live record as daily aggregates; per-name and per-fill rows stay in a gitignored cache
- kind: ruling
- era: ALPACA
- date: 2026-11-03
- figures:
  - none (a ruling: "Aggregates in repo, rows private", team lead, on PR #45)
- source: `docs/SYSTEM.md` @ `8ed6135`; `.gitignore` @ `8ed6135`; `scripts/report/snapshot_live.py` @ `8ed6135`
- supports: §4, §5
- status: current (the branch's history was rewritten so the row files never appear in it)

### E-2026-11-02-30 · The Sharpe-framed NAV hedge on the core book was closed as underpowered at Stage 0, spending no trial; a report-only exposure readout replaces it
- kind: ruling
- era: ALPACA
- date: 2026-11-02
- figures:
  - "close the Sharpe-framed NAV hedge as UNDERPOWERED at Stage 0"; "Zero trials, no hedged return computed, no data pulled" (team lead, 2026-11-02) [S]
  - the factor R² on record is 0.011–0.074 [S]
  - with an oracle hedge, at book Sharpe 0.96 over 9.5 years: P(paired ΔSR passes one-sided 5%) is 0.07–0.11, and P(PRESENT at N=54) is at most 0.002 [V]
  - P(pass) = 0.5 needs the hedge to remove R² ≥ 0.51 (one-sided) or 0.79 (Šidák, N=54) [V]
  - "NYSE Arca's closing freeze is 15:59", recorded as a dated correction (SEC Rel. 34-103886) [S]
- source: `results/cef/NAVHEDGE_SCREEN_2026-11-02.md` @ `df87c59`; `results/cef/navhedge_2026-11-02/navhedge_power.py` @ `df87c59`; `docs/REFERENCES.md` @ `8ed6135`
- supports: §3, §5
- status: current

### E-2026-11-03-35 · The exposure readout's declared lag rule gave L = 0, and the team lead made MUNI its headline, with TERM, CREDIT and LOANS indicative
- kind: ruling
- era: ALPACA
- date: 2026-11-03
- figures:
  - "THE RULE'S RESULT: L = 0, so DIMSON_LAGS = 0", run 2026-11-02, 5 s after the commit that declared the rule (09d3dad) [V]
  - "Keep DIMSON_LAGS = 0, the declared rule's output, and make MUNI the headline; TERM, CREDIT and LOANS are marked indicative. No new lag rule is declared." (team lead, 2026-11-03) [S]
  - a factor whose vol contribution exceeds REVIEW_FRACTION = 0.10 × vol_target_annual goes to the team lead's review; "No hedge is ever added automatically" [S]
- source: `scripts/cef/exposure_readout.py` @ `6eee579`; `results/cef/NAVHEDGE_SCREEN_2026-11-02.md` @ `df87c59`
- supports: §5
- status: current

### E-2026-11-03-36 · On the current window the muni funds' own MUNI beta rises with the lag choice, unlike the fit era; the L = 0 headline is unchanged pending the team lead
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - summed MUNI beta on the 252 sessions strictly before 2026-10-30, at L = 0, 1, 2, 3: MHD +1.21 +1.49 +1.59 +1.65, MQY +1.27 +1.33 +1.44 +1.67 [V]
  - the taxable names' group medians fall from L = 0 to L = 3: hy +0.02 to -0.31; loan (JFR alone) -0.13 to -0.55; multi +0.24 to -0.06 [V]
  - "it changes nothing; whether it bears on the ruling is the team lead's call" [S]
- source: `scripts/cef/exposure_readout.py` @ `6eee579`
- supports: §3, §5
- status: current

### E-2026-11-03-37 · Ruling: on a te4 reduced session, a short skipped at send time is accepted and labelled; the send path is unchanged
- kind: ruling
- era: ALPACA
- date: 2026-11-03
- figures:
  - none (a ruling: "Ruled: accept it and label it." Today's skip-and-send stays on reduced and full sessions alike; the owning session's preference, refusing the whole reduced send, was not chosen; team lead, 2026-11-03)
- source: `results/cef/PREREG_THIN_TRADE_ELIGIBLE_2026-11-03.md` @ `ac15d09`
- supports: §5
- status: current

### E-2026-11-03-38 · Release: release-20261103-4 installed; the core armed at ×1.30 (spec v9) and C4 installed and armed on v4 after VM pre-arm reads
- kind: release
- era: ALPACA
- date: 2026-11-03
- figures:
  - tag release-20261103-4 = 8ce0395 (release-check GO 12:21 ET) [V]
  - replay: 69 runs, 0 refused now [V]
  - C4 pre-arm (VM probe): positions 0, open orders 0, equity $100,000.00, 0 closed orders in the account's history, opening_session True under own_prefix; cap re-check G_stress 1.900638 → 1.90 [V]
  - C4 seed sha256 3fb68e38… / c7073db8…, the same on laptop and VM; treated_closes = IGR's four rebases [V]
- source: `docs/JOURNAL.md` @ `0aaaa1f`
- supports: §1, §4
- status: superseded the same evening by E-2026-11-03-40 (release-20261103-5)

### E-2026-11-03-39 · Ruling: C4 v5's gross cap stays 1.90 over the frozen rule's 1.80 (the blend's w5 0.0536 against the z book's 0.0261)
- kind: ruling
- era: ALPACA
- date: 2026-11-03
- figures:
  - blend w5 0.0536 (total return), 0.0560 (price only); z book 0.0261; the rule gives 1.80 / 1.75 / 1.90 (release-check of e41f10b, measured two ways) [S]
  - a 2020-03-12..18 week held at 1.90×: blend about −10.2% of NLV, z book about −4.6% [S]
- source: `docs/SYSTEM.md` @ `b95296d` (§5 "Team lead, 2026-11-03 — C4 v5's gross cap"; the release-check of e41f10b, workflow run wf_266f659d-5f8)
- supports: §1, §5
- status: current. An override of the rule, made with these figures in front of the team lead ("Keep 1.90, install tonight"). The arming gate's `recap` still read the z book's w5 at install, and is to be fixed

### E-2026-11-03-40 · Release: release-20261103-5 installed; C4 re-armed on the v5 blend (CEF trial 54's level_signal); the core byte-identical
- kind: release
- era: ALPACA
- date: 2026-11-03
- figures:
  - tag release-20261103-5 = e41f10b (PR #41 merged d963fb1); spec `c4_families.v5.20261103`; the core `cef_discount.v9.20261102` unchanged [V]
  - v5 on the VM's C4 panel as of 2026-11-02 (read-only): 74 targets, 18 eligible (8 long / 10 short), held gross 1.667× NAV, net 0.000 [V]
  - C4 AUTO_ARMED 18:02 ET; the first armed decide 22:00 2026-11-03; first sends 2026-11-04 15:52 [V]
- source: `docs/JOURNAL.md` (PR #48); `ops/specs/c4_families.frozen.json` @ `d963fb1`
- supports: §1, §4
- status: current

### E-2026-11-03-41 · Finding: the drawdown read is UNMEASURED at every 22:00 decide, because the EOD row for the as-of date is never written yet
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - 4 of 4 core decides that carry the field (as-of 10-28, 10-29, 10-30, 11-02): UNMEASURED, each because eod_equity.csv's newest row is D−1 (prod plan.json records, read 2026-11-03) [V]
  - the missing-NAV field: present in 3 decides, 0 holds (n too small) [V]
- source: `results/cef/PREREG_THIN_TRADE_ELIGIBLE_2026-11-03.md` @ `37806f7` (the K0 ruling that answers this finding); the VM's `quantt_state/cef/<date>/plan.json` records, read over ssh, read-only, not tracked
- supports: §5
- status: open. HALVE/KILL in `on` mode would refuse every decide, and te4's K0 would flatten every reduced session, until the read rule is ruled on

### E-2026-11-03-42 · Ruling: te4's K0 reads the previous session's EOD row, answering E-2026-11-03-41 (the 22:00 decide never has the day's row); the missing-NAV hold frequency stays unmeasured
- kind: ruling
- era: ALPACA
- date: 2026-11-03
- figures:
  - The drawdown field exists in 4 decides (as-of 10-28, 10-29, 10-30, 11-02). All 4 read UNMEASURED for the same reason: "eod_equity.csv's newest row on or before the as-of is D−1, not the as-of D" [S]
  - "Ruled: K0 reads D−1's row, labelled one session stale." If that row is older than D−1, missing or bad, K0 reads UNMEASURED and the session flattens (team lead, 2026-11-03) [S]
  - §6.3's bootstrap modelled K0 acting from the second session after the crossing; under D−1 it acts from the third, so §6.3's K0 figures are slightly optimistic [U]
  - The `missing_nav` field exists in 3 decides, none with a hold; the hold frequency stays UNMEASURED [S]
- source: `results/cef/PREREG_THIN_TRADE_ELIGIBLE_2026-11-03.md` @ `e45e852`
- supports: §5
- status: current (answers E-2026-11-03-41, the owning session's finding; covers te4's K0 only)

### E-2026-11-03-43 · The first plans at release-20261103-5: the core's first ×1.30 and C4's first armed plan on the v5 blend (session 2026-11-04)
- kind: result
- era: ALPACA
- date: 2026-11-03
- figures:
  - core `cef_discount.v9.20261102`, smult 1.30: decided, no refusals; 11 orders (buy $14,313, sell $36,892); gross 1.025× → 1.797× NAV against the 1.80 cap (binding: gmax 1.80×0.9237); net −0.010×; pre-flight ok, stressed equity $98,431.87 (shock $1,529.38, 2026-03-20); gate 8 bp_scale 1.0, not binding; missing NAV none; 3 unresolved corporate-action rows BLOCKING in report mode, so nothing refused (the VM's quantt_state/cef/2026-11-04/plan.json) [V]
  - C4 `c4_families.v5.20261103`, smult 1.26: decided, no refusals; 15 orders (buy $63,363, sell $63,331); gross 0 → 1.267× NAV against the 1.90 cap; net 0.000×; all 74 targets tagged `level z_share=0.5000`; opening_session True, first_session CLEAR (0 foreign fills, 0 positions); missing NAV none; borrow: 7 names not shortable (DNP, HGLB, NFJ, PFO, RFI, RNP, SCD), none of them among the plan's shorts (quantt_state/c4/2026-11-04/plan.json and data/2026-11-03/report.json) [V]
  - C4's first fetch: `fetch_daily` exit 0, prices 402,947 rows and NAV 326,846 rows to 2026-11-03; 12 NAV-repeat flags masked by C4's M1; VM memory 292 MB used of 950 with both books [V]
- source: `docs/JOURNAL.md` @ `f296969` (2026-11-03, 22:17–23:50 ET); the VM's plan.json and collect report, read-only, not tracked
- supports: §1, §4
- status: the core's plan stands; C4's is withheld (E-2026-11-03-44)

### E-2026-11-03-44 · Incident: C4's first fetch wrote IGR's split-adjusted pre-split closes against unadjusted NAVs; C4 halted for the 2026-11-04 session
- kind: incident
- era: ALPACA
- date: 2026-11-03
- figures:
  - IGR closes for 2026-05-04..2026-09-04 replaced at a constant ×3.0 against the seed (83 rows); NAVs unchanged; IGR's discount reads about +200% (05-04: close 14.04 vs NAV 4.64; seed close 4.68) instead of about +1.5% (the VM's data/cef_c4 against ~/c4_seed) [V]
  - the 2026-11-04 plan bought 520 IGR (about $5,876, 5.9% of NAV) on z=−0.79, mostly the artifact; the other 14 orders were clean (no other price row moved beyond 0.5%; one SCD NAV row 0.7%) [V]
  - checklist step 5 (a step, not a spike, means STOP): the team lead ruled "Hold C4 one day, fix IGR". `ops/HALT_c4.md` was written in the prod clone at 23:47 ET; the runner's `halts_for` reads it for c4 and nothing for cef [V]
- source: `docs/JOURNAL.md` @ `f296969` (2026-11-03, 22:17–23:50 ET); `results/ops/C4_DRY_RUN_CHECKLIST_2026-10-29.md` @ `f296969` step 5
- supports: §4, §5
- status: open. The fix makes C4's fetch keep one price basis with its NAVs, plus a fetch-time step guard, then a release; the halt is cleared after a clean decide

### E-2026-11-03-90 · cef paper book, 2026-11-03: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-03
- figures:
  - verify verdict PASS; orders sent 6, filled 6 [S]
  - 17:30 ET snapshot equity change 813.19 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L 793.28 USD [S]
  - fills vs official close 16.67 bp (+ = worse) [S]
  - TCA notional-weighted slippage 16.67 bp, fill rate 1.0000 of shares [S]
  - shadow book 864.14 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:b5e46b822424`; `results/report/data/live/cef/verify.csv` @ `pull:b5e46b822424`; `results/report/data/live/cef/tca.csv` @ `pull:b5e46b822424`
- supports: §4
- status: current

### E-2026-11-04-10 · Correction: a merge interleaved E-2026-11-03-35..39, and E-39/41/43/44 failed the log's format; restored from the clean commits, no figure changed
- kind: correction
- era: ALPACA
- date: 2026-11-04
- figures:
  - none (a structural repair: the merge of #49 into #50's branch, b66179f, joined conflict hunks so that E-2026-11-03-35..39 each carried another entry's body, and E-37 had two source blocks; `scripts/report/evidence_log.validate` found 12 problems on main f296969, and CI does not run it)
- source: `results/report/EVIDENCE_LOG.md` @ `f296969` (corrupted); restored from `results/report/EVIDENCE_LOG.md` @ `37806f7` for E-35..37 and E-42 (main before #50 merged, the merge's first parent), @ `fde513b` for E-38..41 and E-2026-11-03-90, and @ `699a15b` for E-43..44
- supports: §5
- status: current. Each header has its own body again, with the text as first written. E-39, -41, -43 and -44 have their format fixed: kind `finding`/`live-plan` became `result`, the provenance tags moved to the end of each figure, and sources now cite `path` @ `commit`. No figure changed. Found by 2027-ae

### E-2026-11-04-11 · Release: release-20261104-1 (C4 fetch keeps one price basis with its NAVs; fetch-time basis-step guard; repair-basis) installed, and IGR's stored history repaired
- kind: release
- era: ALPACA
- date: 2026-11-04
- figures:
  - tag release-20261104-1 = 509b3ff (PR #53 merged b24af5e; release-check GO with conditions); the core unchanged, armed at ×1.30 [V]
  - IGR ruling signed by the team lead on 2026-11-04: ex-date 2026-09-08, factor 1/3, to_nav_basis [V]
  - repair-basis on the VM's C4 panel: 87 IGR rows 2026-05-04..2026-09-04, close_before/close_after = 3.0 on every row, and close_after identical to the seed's raw close on all 87 (max difference 0.0) [V]
  - IGR premium 2026-05-04..09-04 after the repair: median +0.64%, min −1.96%, max +3.17% (about +200% before) [V]
  - a direct `fetch_daily --data-book c4 --require-asof 2026-11-03`: exit 0, with the line "BASIS IGR 2026-05-04..2026-09-04: 87 fetched pre-split row(s) ... put on the NAV's" and no BASIS-STEP [V]
- source: `scripts/cef/data_books.py` @ `509b3ff`; `results/cef/c4/c4_fetch_split_rulings_2026-11-03.json` @ `509b3ff`; the VM's repair log `data/cef_c4/basis_repair_log.csv` (not tracked), read-only
- supports: §1, §4, §5
- status: current. A pre-repair backup is at `quantt_state/c4/_backup_20261104_pre_repair/`

### E-2026-11-04-12 · C4's 2026-11-04 plan re-decided on the repaired panel and approved by sha; the unsent corrupt plan retired
- kind: result
- era: ALPACA
- date: 2026-11-04
- figures:
  - the retired plan (decided 22:00 on 11-03, never sent: no STARTED, send.json or orders.jsonl; at Alpaca 0 positions, 0 open and 0 closed orders) moved to `quantt_state/c4/_retired/2026-11-04_igr_basis/` [V]
  - re-decided at the 09:30 slot: 15 orders, gross 1.284× against the 1.90 cap, net +0.001×, opening_session True, first_session CLEAR, no refusals; plan_sha 17ddda95fe06df1de726cd3fec0ab99efaada7bdc4eb62682fbe489d17e67ee5 [V]
  - IGR: z −2.65, w +0.1152, buy 1,019, against the retired plan's z −0.79, w +0.0588, buy 520; the same 15 names, the others re-scaled [V]
  - approved by sha at 09:36 ET (C4 was armed without AUTO_ARMED until then); AUTO_ARMED restored at 09:36 for later sessions; the send window is 15:52–15:58 [V]
- source: `scripts/cef/fetch_daily.py` @ `509b3ff`; the VM's `quantt_state/c4/2026-11-04/plan.json` and APPROVED (not tracked), read-only
- supports: §1, §4
- status: current

### E-2026-11-04-90 · cef paper book, 2026-11-04: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-04
- figures:
  - verify verdict PASS; orders sent 11, filled 11 [S]
  - 17:30 ET snapshot equity change -69.91 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv not in this pull [U]
  - auction-marked P&L -232.04 USD [S]
  - fills vs official close 18.30 bp (+ = worse) [S]
  - TCA notional-weighted slippage 18.30 bp, fill rate 1.0000 of shares [S]
  - shadow book -249.75 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:c3fef52e05e2`; `results/report/data/live/cef/verify.csv` @ `pull:c3fef52e05e2`; `results/report/data/live/cef/tca.csv` @ `pull:c3fef52e05e2`
- supports: §4
- status: current

### E-2026-11-04-13 · Both books traded on 2026-11-04: the core's first ×1.30 session and C4's first session ever, both verify PASS
- kind: live-pnl
- era: ALPACA
- date: 2026-11-04
- figures:
  - core: 11 of 11 orders filled; verify PASS; snapshot 17:30 ET −$69.91, auction-marked −$232.04 (gross); fill against the auction +18.3bp (worse); official EOD pending at verify [V]
  - C4: 15 of 15 orders filled (sha 17ddda95… approved at 09:36); verify PASS; snapshot 17:30 ET −$89.10, auction-marked −$8.60 (gross); fill against the auction +0.7bp; official EOD pending at verify [V]
- source: `results/report/data/live/cef/verify.csv` @ `8fd35ee` (the core, pull:c3fef52e05e2); C4's pull `pull:98c1901d5803` (its verify.out.log; C4's automated ingest is PENDING because C4 writes no distribution_scores.csv yet)
- supports: §4
- status: current

### E-2026-11-04-14 · Correction to E-2026-11-03-43: the core's "gross 1.025× → 1.797×" was the sleeve's target gross, not the book after the trades
- kind: correction
- era: ALPACA
- date: 2026-11-04
- figures:
  - E-43 summed |target shares × close| over every name. Names inside their band are not traded to target, so that is the target gross. 11-04's 11 orders totalled about $51.2k, so gross after them could not exceed about 1.54× [V]
  - the core's book at the 11-05 decide (after 11-04's fills): 1.174× NAV, the measured figure [V]
- source: `docs/JOURNAL.md` @ `718b699` (11-04 entry); `results/report/EVIDENCE_LOG.md` @ `718b699` (E-2026-11-03-43, as written)
- supports: §1, §4
- status: current. E-43's other figures stand. C4's 1.267× in E-43 was an opening session, where every name trades to target, so it is unaffected. The same error was in the 11-03 report to the team lead and is corrected there

### E-2026-11-04-15 · C4's 11-05 decide is deferred on KYN's late NAV (the missing-NAV hold, by design); the IGR fix holds through a nightly fetch
- kind: result
- era: ALPACA
- date: 2026-11-04
- figures:
  - C4 22:00 decide REFUSED (data): "NAV not dated 2026-11-04 for KYN (2026-11-03)", deferred to a later slot; from the final check (14:30 ET) KYN is held at its current shares and the other names decide; refresh exit 4 (INCOMPLETE), not 7 [V]
  - checklist step 5 after the 11-04 fetch: IGR premium 05-04..09-04 median +0.64%, min −1.96%, max +3.17%, unchanged; 0 seed-window closes moved beyond 0.5% [V]
  - 20 collect flags, all borrow-snapshot changes in 10 funds (e.g. HPS, JRS, STK and TY no longer shortable, RNP now shortable); none of C4's eight held shorts is among them [V]
  - the core's 11-05 plan: decided, 6 orders, the book 1.174× before, pre-flight ok, missing NAV none, drawdown UNMEASURED (the D−1 row, E-2026-11-03-41) [V]
- source: C4's pull `pull:98c1901d5803`; `scripts/cef/fetch_daily.py` @ `509b3ff`
- supports: §4, §5
- status: current

### E-2026-11-03-91 · c4 paper book, 2026-11-03: FAIL, did not trade
- kind: live-pnl
- era: ALPACA
- date: 2026-11-03
- figures:
  - verify verdict FAIL; orders sent 0, filled 0 [S]
  - 17:30 ET snapshot equity change 0.00 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change 0.00 USD (Alpaca portfolio history 1D, the P&L of record) [S]
  - auction-marked P&L 0.00 USD [S]
  - distribution-adjusted P&L UNMEASURED: distribution_scores.csv not in this pull [U]
  - shadow book 0.00 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/c4/scores.csv` @ `pull:98c1901d5803`; `results/report/data/live/c4/verify.csv` @ `pull:98c1901d5803`; `results/report/data/live/c4/tca.csv` @ `pull:98c1901d5803`
- supports: §4
- status: current

### E-2026-11-04-91 · c4 paper book, 2026-11-04: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-04
- figures:
  - verify verdict PASS; orders sent 15, filled 15 [S]
  - 17:30 ET snapshot equity change -89.10 USD (gross; a snapshot, not the P&L of record) [S]
  - official EOD equity change UNMEASURED: eod_equity.csv in this pull has no change_usd for 2026-11-04 [U]
  - auction-marked P&L -8.60 USD [S]
  - fills vs official close 0.66 bp (+ = worse) [S]
  - TCA notional-weighted slippage 0.66 bp, fill rate 1.0000 of shares [S]
  - distribution-adjusted P&L UNMEASURED: distribution_scores.csv not in this pull [U]
  - shadow book 0.00 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/c4/scores.csv` @ `pull:98c1901d5803`; `results/report/data/live/c4/verify.csv` @ `pull:98c1901d5803`; `results/report/data/live/c4/tca.csv` @ `pull:98c1901d5803`
- supports: §4
- status: current

### E-2026-11-05-20 · Correction to E-2026-11-03-90: its official EOD figure was UNMEASURED because eod_equity.csv had no point for 11-03 yet, not because the file was missing from the pull
- kind: correction
- era: ALPACA
- date: 2026-11-05
- figures:
  - E-2026-11-03-90 reads "official EOD equity change UNMEASURED: eod_equity.csv not in this pull"; its pull b5e46b822424 carried eod_equity.csv (pulls.csv lists it) [S]
  - that file's last point was 2026-11-02 (change 178.55 USD), so it held none for 2026-11-03 [S]
  - snapshot_live now writes "eod_equity.csv in this pull has no change_usd for <D>" in that case, and "not in this pull" only when the file is absent [S]
- source: `results/report/data/live/cef/pulls.csv` @ `718b699`; `results/report/data/live/cef/eod_equity.csv` @ `718b699`; `scripts/report/snapshot_live.py` @ `f579eb1`
- supports: §4
- status: supersedes the stated reason in E-2026-11-03-90's EOD figure only; the figure was UNMEASURED either way and its other figures stand. The earlier cef live-day entries (pull 24d55dcbfe1b) are right: that pull did not carry eod_equity.csv

### E-2026-11-05-21 · Method: snapshot_live ingests a C4 pull without distribution_scores.csv and names the distribution-adjusted P&L UNMEASURED; a core pull must still carry the file
- kind: method
- era: ALPACA
- date: 2026-11-05
- figures:
  - none (a method change. C4's verify scores a session's distributions two sessions late, so its first pulls carry no distribution_scores.csv, and the core's rule refused them. Optional for C4 only: no distribution table is written, and each live-day entry says "distribution-adjusted P&L UNMEASURED: distribution_scores.csv not in this pull"; never a zero. The first ingest under it is C4's pull 98c1901d5803: E-2026-11-03-91 and E-2026-11-04-91. C4's equity is figure F06_live_equity_c4)
- source: `scripts/report/snapshot_live.py` @ `264d00b`; `scripts/report/tests/test_snapshot_live.py` @ `264d00b`; `results/report/data/live/c4/pulls.csv` @ `905fb00`
- supports: §4, §5
- status: current

### E-2026-11-05-22 · Correction to E-2026-11-04-90: its official EOD figure was UNMEASURED because eod_equity.csv had no point for 11-04 yet, not because the file was missing from the pull
- kind: correction
- era: ALPACA
- date: 2026-11-05
- figures:
  - E-2026-11-04-90 reads "official EOD equity change UNMEASURED: eod_equity.csv not in this pull"; its pull c3fef52e05e2 carried eod_equity.csv (pulls.csv lists it) [S]
  - that file's last point was 2026-11-03 (change 793.10 USD), so it held none for 2026-11-04 [S]
  - snapshot_live now writes "eod_equity.csv in this pull has no change_usd for <D>" in that case, and "not in this pull" only when the file is absent [S]
- source: `results/report/data/live/cef/pulls.csv` @ `837408c`; `results/report/data/live/cef/eod_equity.csv` @ `837408c`; `scripts/report/snapshot_live.py` @ `f579eb1`
- supports: §4
- status: supersedes the stated reason in E-2026-11-04-90's EOD figure only; the figure was UNMEASURED either way and its other figures stand (the same defect as E-2026-11-03-90, corrected by E-2026-11-05-20)

### E-2026-11-05-30 · The core's paper fill cost is the quoted half-spread (half a cent a share); no send time inside the window narrows it, and none of it carries over to a live MOC fill
- kind: result
- era: ALPACA
- date: 2026-11-05
- figures:
  - core, 21 late_market sessions 2026-09-30..11-04, 142 orders, 376 fills: B (fill vs the official closing print) 7.14bp pooled; day mean 8.62bp, t 3.20 [V]
  - of which paid vs the mid at send 5.90bp (day t 26.66) = quoted half-spread 5.98bp + fill vs touch −0.08bp; drift send → print C2 −1.24bp (day t −1.02) [V]
  - every late_market fill of both books (427) printed at the touch; 89.7% of core notional traded at a one-cent spread; paid $0.00538 a share [V]
  - fill vs the decide-time estimate 31.52bp, of which decide close → mid at send 25.62bp (day t 2.81; open → send 20.81bp) [V]
  - B ties to verify.csv fill_vs_auction_bp on 17 of 17 days, max difference 0.05bp [V]
  - quoted half-spread, core 13 names × 21 sessions: 8.98bp at 15:50:00, 5.98–6.15bp from 15:51:00 to 15:59:30 [V]
  - post at the passive touch, cross the rest at 15:58:00: B 4.12bp, −2.18bp against actual (day t −1.93) [V]
  - core turnover 62.14 turns/yr (2026-09-29..11-04) and 66.25 (from 10-07); paper B at that turnover 4.44–4.73% of NAV a year [V]
  - core orders as a share of the day's primary closing cross: median 6.2%, notional-weighted median 15.2%, p90 35.9% [V]
  - C4, one session (2026-11-04, opening build): B 0.66bp, spread paid 10.66bp; C4's 15 names quote a mean 10.55bp half-spread at 15:52 over 21 sessions [V]
- source: `results/cef/EXEC_COST_STUDY_2026-11-05.md` @ `137ea8e`; `results/cef/exec_cost_2026-11-05/aggregates_2026-11-05.json` @ `137ea8e`; `results/cef/exec_cost_2026-11-05/exec_cost.py` @ `137ea8e`
- supports: §4, §3
- status: current (report only, zero trials; 21 sessions and one C4 session, so no cell or counterfactual is a tested effect; candidates proposed, none adopted)

### E-2026-11-05-40 · Method: the band width re-derived from the measured paper cost lands at 4.55% (core) and 4.07% (C4); the draft recommends adopting neither, and CEF stays 55
- kind: method
- era: ALPACA
- date: 2026-11-05
- figures:
  - core: the cube-root law at the measured paper cost 7.14bp, sigma_w 0.06134/day and phi_w 0.95807 (half-life 16.2d) on the fit's active pairs 2013-06-24..2022-12-30, gives h* 4.55% in unit weights (0.045 as written); the cost's 95% interval 3.00-14.24bp gives 3.41-5.72%; live 4.8% [V]
  - C4 (v5 blend): c = 7.14bp x quoted-spread ratio 1.741 = 12.43bp; sigma_w 0.04880, phi_w 0.93624; h* 4.07% (0.040 as written) [V]
  - plateau on the fit, the accounts' books (core x1.30 flatten, C4 x1.26): both derived widths pass the declared paired test (argmax minus h*, HAC p 0.20 core, 0.14 C4); grid argmaxes 1.6% (core) and 6.4% (C4) named and not chosen [V]
  - core 0.045 minus 0.048: net at 7.14bp +0.0385pp/yr, Newey-West t 1.34 (lag 21) against the bar sqrt(2 ln 56) = 2.837; turnover +3.3% [V]
  - C4 h* minus live at 12.43bp: -0.058 Sharpe, HAC p 0.038 on total return (unadjusted), p 0.15 price only [V]
  - the 2026-09-06 sigma_w (0.04083) is not reproduced: the 17-name fit gives 0.06050 under this definition, with phi_w 0.95246 against 0.95280 [V]
- source: `results/cef/PREREG_DRAFT_BAND_COST_2026-11-05.md` @ `bb1c237`; `results/cef/band_cost_2026-11-05/band_cost_2026-11-05.json` @ `bb1c237`; `results/cef/band_cost_2026-11-05/crosscheck_2026-11-05.txt` @ `bb1c237`; `results/cef/band_cost_2026-11-05/band_cost.py` @ `d06ed06`
- supports: §3, §6
- status: current (a DRAFT pre-registration, not approved; zero trials; fit only, no 2023+ figure computed; the cost inputs are from the unmerged execution-cost study, PR #58 at 2476a16)

### E-2026-11-05-41 · Ruling: the band stays 4.8% on both books (the re-derivation at the measured cost is CLOSED at zero trials, CEF stays 55), and post-then-cross is "not now"
- kind: ruling
- era: ALPACA
- date: 2026-11-05
- figures:
  - the band: "Accept: keep 4.8%, close" (team lead, relayed by the coordinating session). Both books keep band_width 0.048; zero trials; CEF stays 55; a CLOSED row BAND-COST in docs/RESEARCH_STATE.md [S]
  - follow-ups ruled with it: C4's band is re-measured on its own fill cost after 21 sessions, no earlier than 2026-12-03; the band is re-derived on a measured live auction impact before any real capital [S]
  - post-then-cross on paper (the execution study's candidate 1): "Not now"; not built; re-test after 60+ sessions of fills [S]
  - what was ruled on: derived h* 4.55% (core, at 7.14bp) and 4.07% (C4, at 12.43bp); the core's 0.045 minus 0.048 nets +0.0385pp/yr at NW t 1.34 against the bar 2.837 at N = 56 (E-2026-11-05-40) [V]
- source: `results/cef/BAND_COST_REDERIVATION_2026-11-05.md` @ `3668da1`; `docs/SYSTEM.md` @ `3668da1`; `docs/RESEARCH_STATE.md` @ `3668da1`; `results/cef/EXEC_COST_STUDY_2026-11-05.md` @ `1f44bbf` (PR #58's merge to main; byte-identical to 2476a16, which the analysis read)
- supports: §2, §3, §6
- status: current; closes the draft pre-registration of E-2026-11-05-40 (that entry stands as the record of the analysis; its note was renamed from PREREG_DRAFT_BAND_COST_2026-11-05.md)

### E-2026-11-05-90 · cef paper book, 2026-11-05: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-05
- figures:
  - verify verdict PASS; orders sent 5, filled 5 [S]
  - 17:30 ET snapshot equity change 22.75 USD (gross; a snapshot, not the P&L of record) [U]
  - official EOD equity change -83.72 USD (Alpaca portfolio history 1D, the P&L of record) [U]
  - auction-marked P&L -83.31 USD [S]
  - snapshot and EOD disagree; the record is the EOD history (docs/SYSTEM.md §5, 2026-10-19) [U]
  - fills vs official close 10.20 bp (+ = worse) [S]
  - TCA notional-weighted slippage 10.20 bp, fill rate 1.0000 of shares [S]
  - shadow book 109.44 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:ae2279000743`; `results/report/data/live/cef/verify.csv` @ `pull:ae2279000743`; `results/report/data/live/cef/tca.csv` @ `pull:ae2279000743`
- supports: §4
- status: current

### E-2026-11-06-90 · cef paper book, 2026-11-06: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-06
- figures:
  - verify verdict PASS; orders sent 13, filled 13 [S]
  - 17:30 ET snapshot equity change -308.14 USD (gross; a snapshot, not the P&L of record) [U]
  - official EOD equity change -266.98 USD (Alpaca portfolio history 1D, the P&L of record) [U]
  - auction-marked P&L -266.09 USD [S]
  - snapshot and EOD disagree; the record is the EOD history (docs/SYSTEM.md §5, 2026-10-19) [U]
  - fills vs official close 7.20 bp (+ = worse) [S]
  - TCA notional-weighted slippage 7.20 bp, fill rate 1.0000 of shares [S]
  - shadow book -283.69 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/cef/scores.csv` @ `pull:ae2279000743`; `results/report/data/live/cef/verify.csv` @ `pull:ae2279000743`; `results/report/data/live/cef/tca.csv` @ `pull:ae2279000743`
- supports: §4
- status: current

### E-2026-11-05-91 · c4 paper book, 2026-11-05: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-05
- figures:
  - verify verdict PASS; orders sent 2, filled 2 [S]
  - 17:30 ET snapshot equity change 1278.00 USD (gross; a snapshot, not the P&L of record) [U]
  - official EOD equity change 1243.68 USD (Alpaca portfolio history 1D, the P&L of record) [U]
  - auction-marked P&L 1244.07 USD [S]
  - snapshot and EOD disagree; the record is the EOD history (docs/SYSTEM.md §5, 2026-10-19) [U]
  - fills vs official close 18.04 bp (+ = worse) [S]
  - TCA notional-weighted slippage 18.04 bp, fill rate 1.0000 of shares [S]
  - shadow book 1279.07 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/c4/scores.csv` @ `pull:56ee16669d9a`; `results/report/data/live/c4/verify.csv` @ `pull:56ee16669d9a`; `results/report/data/live/c4/tca.csv` @ `pull:56ee16669d9a`
- supports: §4
- status: current

### E-2026-11-06-91 · c4 paper book, 2026-11-06: PASS, traded
- kind: live-pnl
- era: ALPACA
- date: 2026-11-06
- figures:
  - verify verdict PASS; orders sent 3, filled 3 [S]
  - 17:30 ET snapshot equity change -1190.10 USD (gross; a snapshot, not the P&L of record) [U]
  - official EOD equity change -1225.93 USD (Alpaca portfolio history 1D, the P&L of record) [U]
  - auction-marked P&L -1225.80 USD [S]
  - snapshot and EOD disagree; the record is the EOD history (docs/SYSTEM.md §5, 2026-10-19) [U]
  - fills vs official close 23.38 bp (+ = worse) [S]
  - TCA notional-weighted slippage 23.38 bp, fill rate 1.0000 of shares [S]
  - shadow book -1181.63 USD (MODELLED, not broker evidence) [S]
- source: `results/report/data/live/c4/scores.csv` @ `pull:56ee16669d9a`; `results/report/data/live/c4/verify.csv` @ `pull:56ee16669d9a`; `results/report/data/live/c4/tca.csv` @ `pull:56ee16669d9a`
- supports: §4
- status: current

### E-2026-11-08-01 · Sessions 2026-11-05 and 11-06: both books verify PASS; the core's ×1.30 book reaches its cap; one send-time short skip
- kind: result
- era: ALPACA
- date: 2026-11-08
- figures:
  - official EOD change, core: 11-04 −$232.83, 11-05 −$83.72, 11-06 −$266.98; equity $99,405.98, −$594.02 since funding [V]
  - official EOD change, C4: 11-04 −$9.96, 11-05 +$1,243.68, 11-06 −$1,225.93; equity $100,007.79, +$7.79 since funding [V]
  - core 11-05: 5 of 6 planned orders sent and filled; the sixth, an MHD short, was skipped at send (shortable=False); 11-06: 13 of 13 filled [V]
  - C4 11-05: 2 of 2 filled; 11-06: 3 of 3 filled [V]
  - fill against the official close: core +10.2bp and +7.2bp; C4 +18.0bp and +23.4bp, on 2 and 3 orders [V]
  - core gross from positions and orders: 1.517× before the 11-06 plan, 1.799× after it; Alpaca's account values read 2026-11-08 give 1.827× gross and +0.176× net, with maintenance margin 0.80 of equity [V]
- source: `results/report/data/live/cef/verify.csv` @ `pull:ae2279000743`; `results/report/data/live/c4/verify.csv` @ `pull:56ee16669d9a`; the VM's plan.json and send.json records, read-only, not tracked
- supports: §4, §5
- status: current

### E-2026-11-08-02 · The plans for 2026-11-09, read before the send; C4's data checks clean
- kind: result
- era: ALPACA
- date: 2026-11-08
- figures:
  - core `cef_discount.v9.20261102`: decided, no refusals, 13 orders ($37,973 notional); the book 1.828× before and 1.784× after them against the 1.80 cap; net +0.177× to +0.055×; pre-flight ok; gate 8 bp_scale 1.0; drawdown UNMEASURED [V]
  - C4 `c4_families.v5.20261103`: decided, no refusals, 2 orders ($1,431 notional); the book 1.350× before and 1.335× after them against the 1.90 cap; net −0.089× to −0.075×; pre-flight ok [V]
  - short-opens on 11-09: core PTY and JFR, both shortable in the 11-06 borrow snapshot; C4 none [V]
  - C4 held shorts against borrow: UTF is no longer shortable (an existing short, no new short planned); the other eight are shortable [V]
  - checklist step 5 on the panel to 2026-11-06: IGR premium 05-04..09-04 median +0.64%, min −1.96%, max +3.17%; 0 seed-window closes moved beyond 0.5% [V]
- source: `results/report/data/live/c4/verify.csv` @ `pull:56ee16669d9a`; the VM's plan.json and collect reports, read-only, not tracked
- supports: §1, §4
- status: current

### E-2026-11-08-03 · Incident: the 2026-11-05 evening check ran three days late, and the VM was out of reach until the ssh firewall rule was updated
- kind: incident
- era: ALPACA
- date: 2026-11-08
- figures:
  - the check scheduled for 22:17 ET on 2026-11-05 ran on 2026-11-08, because the scheduled job lives only in an open, idle Claude session; the 11-06 plans sent unread (both passed verify) [V]
  - ssh timed out because the firewall rule no longer matched the team lead's IP; the VM was running and the book trading throughout (Alpaca: core fills on 11-05 and 11-06); the team lead updated the rule on 2026-11-08 [V]
- source: `docs/RUNBOOK.md` @ `6c6b9fd` (the IP-change procedure)
- supports: §5
- status: open. The evening check has no owner outside an open session; the VM timer in the agent-desk draft (PR #46) is the proposed fix

### E-2026-11-08-04 · Ruling: research is not pass or fail. A failed gate no longer ends an idea, the power check stops only at very low odds, holdouts can be re-opened with each look counted, and entry to the paper account is the team lead's decision on a scorecard
- kind: ruling
- era: ALPACA
- date: 2026-11-08
- figures:
  - the team lead: "not a no go no only rules, we need to be dynamic - this is too binary" [S]
  - the audit behind the re-review, 82 ideas: CORRECT KILL 29, IMPLEMENTATION 26, UNDERPOWERED 20; the 26 and the 20 are re-reviewed, best first on market reasoning [S]
  - the power check stops below P(pass) 0.10 and warns from 0.10 to 0.50; it stopped below 0.50 before (the 2026-10-27 row of `docs/SYSTEM.md` §5) [S]
- source: `results/research/DESK_METHOD_2026-10-27.md` @ `a5b94c8`; `docs/SYSTEM.md` @ `a5b94c8` (the rows it changes; the ruling itself is added in this commit)
- supports: §5
- status: current; for research agents and the research loop only. The live book's stops, real-capital admission and the analysts' process are unchanged

### E-2026-11-05-31 · Ruling: the analysts' lanes reopen as starting points, any analyst may propose a signal, and each pitches one idea to the execs at the end of November
- kind: ruling
- era: ALPACA
- date: 2026-11-05
- figures:
  - no figures; lanes recorded as FICC risk, equity risk, and cross-asset signals with the dashboard, "open ended" [S]
  - the team lead approves every test, and a trial still needs approval before any return is computed; supersedes the 2026-11-03 report-only lanes [S]
  - each analyst pitches separately, a short talk with slides, end of November; date and length to be set [S]
- source: `docs/SYSTEM.md` @ `b63253d`
- supports: §5
- status: current

### E-2026-11-04-01 · CEF trial 55's code is built dark: paper declared only on the paper endpoint, K0 restricting on the freshest EOD row, a gate-7 flatten and K0–K3 report lines; with the key absent the sleeve and the session are byte-identical to main
- kind: method
- era: ALPACA
- date: 2026-11-04
- figures:
  - base: a worktree at 0b1a2ef2b308101b3512aec24dc49a22de98c888 [S]
  - decision dates: 7018 (1998-11-18 .. 2026-10-14, --dates all); books flat and held; 14036 (date, book) target lists per variant [S]
  - new:absent vs base:absent: 14036 of 14036 (date, book) pickles byte-identical [S]
  - new:flatten vs base:absent: 14036 of 14036 (date, book) pickles byte-identical [S]
  - new:hold vs base:hold: 14036 of 14036 (date, book) pickles byte-identical [S]
  - new:te4 vs base:absent on (date, book) with >= min_names eligible: 3716 of 3716 byte-identical with meta['cef_thin'] removed [S]
  - thin (date, book): 10320; reduced build ran on 3416; below the floor (FLAT) 6904; with holds 0 [S]
  - VERDICT: NO-OP PROVED (every comparison byte-identical) [S]
- source: `results/cef/te4_impl/sleeve_noop_diff_output_2026-11-04-headf3ad29f-main0b1a2ef.txt` @ `e4953e4`; `quantt/session/tests/test_trade_eligible_noop.py` @ `29ba857`; `quantt/session/run.py` @ `dbe46f3`; `quantt/session/drawdown.py` @ `f3ad29f`; `src/deploy/sleeves/cef_discount.py` @ `f3ad29f`
- supports: §1, §5
- status: current (the key is not set; it trades only from its activation commit)

### E-2026-11-04-02 · Ruling: te4's K0 reads the freshest EOD row it has, the as-of's own when it is there, else the previous session's
- kind: ruling
- era: ALPACA
- date: 2026-11-04
- figures:
  - none (a ruling: "K0 reads the as-of's own row when it is there (labelled 0 sessions stale), whatever it reads; a bad row reads UNMEASURED. Only when D's row has not landed does it read D−1's (labelled one session stale)"; team lead, 2026-11-04)
- source: `results/cef/PREREG_THIN_TRADE_ELIGIBLE_2026-11-03.md` @ `dbe46f3`; `quantt/session/run.py` @ `dbe46f3`
- supports: §5
- status: current (refines E-2026-11-03-42: at the 22:00 decide nothing changes)

### E-2026-11-08-22 · CEF trial 55's stop lines after the owner's review: a reduced decision counts only if its targets were sent and filled, K3's run length is a required spec key, and missing sessions blank only the stops whose window holds them
- kind: method
- era: ALPACA
- date: 2026-11-08
- figures:
  - VERDICT: NO-OP PROVED (every comparison byte-identical), base 718b6996d87cf9a5ef83873f4fae4f82272def18, new 44808edda54d87dab321746b4be58cc00f413afc [S]
  - the compose.py re-run at `--k3-run-sessions 3` matches the drafting day's record apart from the stamp and the recorded run length [S]
  - "Sent, nothing filled": a SENT where every order in `final` ended with 0 shares filled, canceled, expired or rejected, and `not_final` is empty; never a FAIL [S]
- source: `results/cef/te4_impl/sleeve_noop_diff_output_2026-11-05-head44808ed-main718b699.txt` @ `30bcac5`; `results/cef/prereg_thin_te4/compose_output_2026-11-05.txt` @ `a126324`; `docs/RUNNER.md` @ `702b5de`; `quantt/session/drawdown.py` @ `702b5de`; `src/deploy/tests/test_thin_k3_run_provenance.py` @ `03d978b`
- supports: §1, §5
- status: current (the key is not set; it trades only from its activation commit)

### E-2026-11-08-20 · Correction: Alpaca paper does charge SEC and CAT regulatory fees, so CLAUDE.md landmine 1 and the paper rows of docs/REFERENCES.md are corrected
- kind: correction
- era: ALPACA
- date: 2026-11-08
- figures:
  - "GET /v2/account/activities/FEE lists 37 REG (SEC) and CAT rows, summing to −6.16" [V]
  - released by the team lead on 2026-11-08, after being held on 2026-11-02; Alpaca's page still says regulatory fees are not simulated, and the quotes of it are kept with a dated note [S]
- source: `results/cef/LIVE_ATTRIBUTION_2026-11-02.md` @ `32d9961`; `CLAUDE.md` @ `55dc94e`; `docs/REFERENCES.md` @ `55dc94e`
- supports: §4
- status: supersedes E-2026-11-02-08 (its deferral); corrects the landmine text quoted in E-2026-11-03-30

### E-2026-11-08-21 · Ruling: the exposure readout keeps 0 lags and the MUNI headline after the current-window lag sensitivity was put to the team lead
- kind: ruling
- era: ALPACA
- date: 2026-11-08
- figures:
  - none (a ruling: "on 2026-11-08 the team lead ruled: keep L = 0 and the MUNI headline"; it answers the question left open in E-2026-11-03-36)
- source: `scripts/cef/exposure_readout.py` @ `55dc94e`
- supports: §5
- status: current

### E-2026-11-08-23 · Rulings on CEF trial 55: the code ships dark, and the in-place edit of the approved pre-registration's compose commands is accepted
- kind: ruling
- era: ALPACA
- date: 2026-11-08
- figures:
  - none (rulings: "The implementation (PR #55) merges with the key absent, so the book keeps today's flatten rule"; the in-place edit carries a dated note and changes no figure; team lead, 2026-11-08)
- source: `results/cef/PREREG_THIN_TRADE_ELIGIBLE_2026-11-03.md` @ `ca80123`
- supports: §2, §5
- status: current

### E-2026-11-08-05 · Rulings: a VM timer owns the nightly check, with push on fired stops; single-name size is measured, not capped; the corporate-action gate goes back to halt after a fix; HALVE/KILL's read is fixed, report-only
- kind: ruling
- era: ALPACA
- date: 2026-11-08
- figures:
  - none (rulings by the team lead: "VM timer, push on stops", "Measure it, change nothing", "Start the fix", "Fix the read, stay report-only")
- source: `docs/SYSTEM.md` @ `a5b94c8` (the section is added by this commit, on top of that main)
- supports: §1, §5
- status: current. The builds are in progress on branches `nightly-checks` and `ca-isin-fix`; the HALVE/KILL read follows PR #55

### E-2026-11-09-01 · Ruling: the mission. Scope is open, paper trading is the test, research is judged gross with no cost model, and pre-registration, the trial counters, the holdout ceremony and alpha-only are dropped; prod releases go back to the team lead alone
- kind: ruling
- era: ALPACA
- date: 2026-11-09
- figures:
  - none (a ruling: the team lead's written brief, kept verbatim as `docs/MISSION.md`, and three answers given interactively: "Team lead only" on prod releases, "Drop it" on alpha-only, "Rewrite to master.md §2" on `CLAUDE.md`'s research rules)
- source: `docs/SYSTEM.md` @ `3595ec8` (the section "Team lead, 2026-11-09" is added by this commit, on top of that main); `docs/MISSION.md` @ `3595ec8` (added by this commit)
- supports: §1, §5
- status: current. Supersedes E-2026-11-08-04 (2026-11-08) where the two differ: re-tests and holdout looks are no longer counted, and entry to paper is the agent's own through a paper/shadow path whose design the team lead approves once. `docs/RESEARCH_STATE.md`'s counters are frozen

### E-2026-11-09-02 · Method: the idea ledger replaces the trial counters, and is backfilled with every idea tested before 2026-11-09; 13 of them had a measured positive gross effect and were stopped by a cost, factor-exposure or deflated-bar gate
- kind: method
- era: ALPACA
- date: 2026-11-09
- figures:
  - 13 backfilled ideas with a measured positive gross effect stopped by a retired gate (a count of the ledger's rows, the author's reading of each) [S]
  - month-end Treasury extension (XASSET-X3): gross Sharpe 1.04, NW t 4.94, 2002-09 to 2022-12 [S]
- source: `results/IDEA_LEDGER.md` @ `3595ec8` (added by this commit); `docs/RESEARCH_STATE.md` @ `3595ec8`; `results/mission/PHASE0_2026-11-09.md` @ `3595ec8` (added by this commit)
- supports: §3, §5
- status: current

### E-2026-11-09-03 · Ruling: the shadow-book runner's design is approved once; it runs on the VM as a separate user, is marked on Alpaca's auction prints with a yfinance check, and simulates each book at $1M; the analysts keep their process
- kind: ruling
- era: ALPACA
- date: 2026-11-09
- figures:
  - none (a ruling: "Approve", "VM, separate user and clone", "Alpaca auction prints + yfinance check", "$1M per book", "Keep TEAM.md process", "Shadow books first", "I run the free fetchers")
- source: `docs/SYSTEM.md` @ `d98fa5e` (the rows are added by this commit); `results/mission/SHADOW_RUNNER_DESIGN_2026-11-09.md` @ `d98fa5e` (added by this commit)
- supports: §1, §5
- status: current. The engine is built in `shadow/` with tests; no book is running, and the VM install is the team lead's

### E-2026-11-09-04 · Method: the shadow engine decides on truncated panels, writes each decision once, scores only decisions written before 13:00 New York on the fill session, and reproduces the harness's shift(2) P&L on synthetic data
- kind: method
- era: ALPACA
- date: 2026-11-09
- figures:
  - none (code and tests on synthetic data: a claim about the code, not the market)
- source: `shadow/engine.py` @ `d98fa5e` (added by this commit); `shadow/tests/test_engine.py` @ `d98fa5e` (added by this commit)
- supports: §5
- status: current

### E-2026-11-09-05 · Method: the agent layer is rebuilt for the mission: six seats and seven commands, the pre-registration skill and the event census removed, and the research loop reduced to a stub that stops
- kind: method
- era: ALPACA
- date: 2026-11-09
- figures:
  - none (agent, skill, workflow and rule files; no return computed)
- source: `.claude/README.md` @ `d98fa5e` (rewritten by this commit); `CLAUDE.md` @ `d98fa5e` (its desk section is rewritten by this commit)
- supports: §5
- status: current. Three scripts still cite the removed pre-registration skill in comments, and `scripts/research/harness.py` `report()` still returns cost columns: both are left for the next change to those files

### E-2026-11-09-06 · Ruling and result: the shadow runner reads data with the core account's key, and its auction-print reader returned every print asked for, each equal to yfinance's close
- kind: ruling
- era: ALPACA
- date: 2026-11-09
- figures:
  - 88 of 88 closing-auction prints returned (8 symbols: SPY IEF PDI PTY QQQ JFR HYG TLT; 11 sessions, 2026-10-26 to 2026-11-09) [S]
  - 0 of 88 differ from yfinance's unadjusted close (maximum absolute difference 0.00bp) [S]
  - NYSE Arca maps to SIP code P, official close at condition M (measured on SPY, 2026-11-06) [S]
- source: `results/mission/SHADOW_RUNNER_DESIGN_2026-11-09.md` @ `d98fa5e` (the amendment is added by this commit); `docs/SYSTEM.md` @ `d98fa5e` (the row is added by this commit); `shadow/sources.py` @ `d98fa5e`
- supports: §4, §5
- status: current. Supersedes the "otherwise empty paper account" part of E-2026-11-09-03 (2026-11-09). One run from the laptop, not independently repeated

### E-2026-11-10-01 · Result: month-end Treasury demand (long IEF over the last three sessions of a month) earns a gross Sharpe of 1.07 over 2002-09 to 2026-10-09, in both halves and all five eras, and goes on shadow
- kind: result
- era: ALPACA
- date: 2026-11-10
- figures:
  - gross Sharpe 1.07, t 5.26, 2.63%/yr at 2.45% vol, 6,064 sessions of which 861 in the window; shift(2), unit weight, no cost modelled; panel to 2026-10-09 [S]
  - early half (to 2014-09-19) Sharpe 1.01; late half 1.15 [S]
  - eras: 2002–08 1.04; 2009–15 0.97; 2016–19 1.76; 2020–22 1.08; 2023 to 2026-10-09 0.88 [S]
  - control, IEF on every other session: Sharpe 0.10, t 0.49 [S]
  - position against IEF's 2026 median daily dollar volume: 0.14% at $1M, 0.68% at $5M, 1.35% at $10M [S]
- source: `results/ideas/2026-11-10_month_end_treasury.md` @ `e36ee83` (added by this commit); `results/ideas/month_end_treasury/results.json` @ `e36ee83` (added by this commit)
- supports: §3, §4
- status: current. One run, not independently re-derived. The shadow book `month_end_ief` starts 2026-11-10; its figures will be SIMULATED

### E-2026-11-10-02 · Release: the shadow-book runner is installed on the VM beside prod, as its own user following the branch shadow; its first run exited 0 and its timer is enabled
- kind: release
- era: ALPACA
- date: 2026-11-10
- figures:
  - installed 11:12:14 to 11:12:36 New York (22 seconds), between prod's 11:10 and 11:30 jobs [S]
  - the first run exited 0 on code `29a7006` and printed "month_end_ief: starts 2026-11-10; as-of 2026-11-09 is before it" [S]
  - the next timer firing is 2026-11-10 18:50 New York [S]
  - a first attempt at 10:12 stopped at its first step (`useradd: group shadow exists`) and created nothing [S]
- source: `docs/RUNBOOK.md` @ `29a7006` (section 8.10; its install note is added by this commit); `shadow/deploy/install_shadow_vm.sh` @ `29a7006`
- supports: §5
- status: current. Not a prod release: no tag, and prod's units, clone and state were not touched. The figures are from the install's own output, read once over ssh and not stored in the repository

### E-2026-11-10-03 · Result: the equity turn of the month is set aside as a sleeve, because SPY on every other session scores the same Sharpe
- kind: result
- era: ALPACA
- date: 2026-11-10
- figures:
  - window (last session of a month and the next three), long SPY: gross Sharpe 0.48, t 2.78, 1993-02-05 to 2026-11-09, 8,498 sessions of which 1,605 active; shift(2), no cost modelled [S]
  - halves 0.47 and 0.49 [S]
  - control, SPY on every other session: Sharpe 0.48, t 2.80 [S]
  - mean return per active day: 7.9bp in the window against 4.0bp outside it [S]
- source: `results/ideas/2026-11-10_turn_of_month_eq.md` @ `852a0ab` (added by this commit); `results/ideas/turn_of_month_eq/results.json` @ `852a0ab` (added by this commit)
- supports: §3
- status: current. One run, not independently re-derived

### E-2026-11-10-04 · Result: the Treasury auction concession is present but modest, a third of it is the month-end trade, and it is flat since 2023; explored, not promoted
- kind: result
- era: ALPACA
- date: 2026-11-10
- figures:
  - short IEF or TLT over the two sessions before a 7-, 10-, 20- or 30-year auction and long the two after: gross Sharpe 0.57, t 2.77, 2002-08-14 to 2026-07-22; 482 IEF and 291 TLT auctions; shift(2), no cost modelled [S]
  - halves 0.59 and 0.57; placebo dates ten sessions later 0.03 [S]
  - with the last three sessions of each month removed: Sharpe 0.39, t 1.89 [S]
  - 2023-01-03 to 2026-07-22: Sharpe −0.02 over 890 sessions; 2020–22: 1.40 [S]
  - announcement dates are not in the panel, so the four-session notice the rule needs is unverified [U]
- source: `results/ideas/2026-11-10_ust_auction_cycle.md` @ `852a0ab` (added by this commit); `results/ideas/ust_auction_cycle/results.json` @ `852a0ab` (added by this commit)
- supports: §3
- status: current. One run, not independently re-derived

### E-2026-11-10-05 · Result: short-term reversal within industry on the 1,500 largest US stocks earns a gross Sharpe of 0.96 over 2000 to 2025, mostly in high-volatility sessions, and clears Explore
- kind: result
- era: ALPACA
- date: 2026-11-10
- figures:
  - gross Sharpe 0.96, t 4.90, 6.84%/yr at 7.10% vol, 2000-01-12 to 2025-12-31, 6,532 sessions, about 1,430 names a day; shift(2), unit gross, no cost modelled [S]
  - early half 1.26; late half 0.67; 2016–19 −0.13 [S]
  - control, the signal 21 sessions stale: Sharpe 0.04; without the industry step: 0.79 [S]
  - sessions with market volatility above its median: Sharpe 1.35 (12.36%/yr); below: 0.32 (1.35%/yr) [S]
  - turnover 160.1 times a year; beta to the equal-weighted market 0.081 [S]
  - at $10M, the median position is 0.005% of the stock's 21-session average dollar volume and the 95th percentile 0.058% (2024–25) [S]
- source: `results/ideas/2026-11-10_st_reversal_wide.md` @ `852a0ab` (added by this commit); `results/ideas/st_reversal_wide/results.json` @ `852a0ab` (added by this commit)
- supports: §3
- status: current. The reproducer was run three times with identical output; not independently re-derived. Not on shadow: no live equity panel exists

### E-2026-11-10-06 · Incident: numexpr corrupted the first wide-universe run's weights on the laptop, differently on each run; it is now off for every Explore script
- kind: incident
- era: ALPACA
- date: 2026-11-10
- figures:
  - the frame was 6,539 sessions by 6,882 stocks, about 45 million cells, above numexpr's one-million-cell threshold [S]
  - one call of the same function returned 0 non-finite weights and the next returned some, on identical inputs [S]
- source: `scripts/research/explore.py` @ `852a0ab` (the option and its comment are added by this commit); `scripts/events/numexpr_fault.py` @ `852a0ab`
- supports: §5
- status: current. No result was recorded from a corrupted run: the harness refused the infinite weight. `CLAUDE.md` landmine 11 is added by this commit

### E-2026-11-10-07 · Result: across every closed-end fund on CRSP, a fund falls about 30bp against other funds in the three sessions after its ex-date; the pre-specified book has a gross Sharpe of 4.18 and is not a stale-price artifact
- kind: result
- era: ALPACA
- date: 2026-11-10
- figures:
  - short for three sessions after the ex-date, long the other eligible funds: gross Sharpe 4.18, t 21.25, 17.85%/yr at 4.27% vol, 2000-02-15 to 2025-12-29; 73,741 eligible ex-dates; shift(2); no cost and no borrow modelled [S]
  - halves 3.68 and 4.78; eras 4.19, 4.71, 5.53, 4.90, 4.80 [S]
  - event funds less the eligible universe: X+1 −15.5bp, X+2 −8.7bp, X+3 −6.2bp; X−3 to X−1 +5.8, +6.8, +9.0bp [S]
  - the ex-day price drop averages 90.8bp against a distribution of 83.8bp; no eligible ex-date had zero volume [S]
  - three-session drop by average daily dollar volume: −27.9bp at $0.5–2M, −32.1bp at $2–5M, −44.9bp above $5M [S]
  - variant, not pre-specified: long the three sessions before, short the three after: Sharpe 4.72 [S]
  - at $5M the median short is 1.9% of the fund's average daily volume and the 95th percentile 15.9% (2024–25) [S]
- source: `results/ideas/2026-11-10_cef_exdate_drift.md` @ `852a0ab` (added by this commit); `results/ideas/cef_exdate_drift/results.json` @ `852a0ab` (added by this commit)
- supports: §3, §4
- status: current. One run of the reproducer and one of the robustness checks; not independently re-derived. The by-liquidity and trading-volume checks were run in the session and their figures are in the card, not in a stored file

### E-2026-11-10-08 · Method: the two ex-date shadow books start on 91 funds, with declared ex-dates stored by the day they were first seen
- kind: method
- era: ALPACA
- date: 2026-11-10
- figures:
  - 91 funds in the universe, built from files already in the repository; 91 of 91 returned prices [S]
  - 76 of the 91 had a future ex-date listed in Alpaca's corporate-actions feed on 2026-11-10 [S]
  - on 2026-11-09, 82 funds were eligible and 6 were in their post-ex window; the pre-specified book would hold 76 long and 6 short [S]
- source: `results/ideas/2026-11-10_cef_exdate_drift.md` @ `852a0ab` (its "On shadow" section is added by this commit); `shadow/signals/cef_exdate.py` @ `852a0ab` (added by this commit); `shadow/fetch/exdates.py` @ `852a0ab` (added by this commit)
- supports: §4, §5
- status: current. The counts are from one live run of the fetchers on the laptop, not stored in the repository. Every figure these books produce will be SIMULATED

### E-2026-11-09-40 · Nightly report-only data QA and risk checks built on VM timers; thresholds derived on fit data with recall as measured
- kind: method
- era: ALPACA
- date: 2026-11-09
- figures:
  - budget 1 flag per book per week jointly, 0.2/wk per free-threshold check; fit 2005-01-01..2022-12-31 (Q6 from 2013), deployed names only, sealed names and 2023+ not read for any rate; sum of check rates core 0.683/wk, C4 0.653/wk [V]
  - Q2 z core 6.5 (0.192/wk), C4 10.0 (0.177/wk); recall on C4's 9 DG-L3 masks 9/9 (7 episodes); the core has no positive in its 13 names [V]
  - Q3 delta core 0 (0.110 new runs/wk), C4 1 (0.087/wk); recall not measurable and 0 by construction on the gate's one-row stale copies [V]
  - Q4 tolerance ln(1.15), 0.000/wk core, 0.004/wk C4; IGR's step of 2026-09-08 flagged (close x2.88, NAV x2.99); BTO, NXG, EMO 0/3 (no panel step), TYG not in C4's 74 [V]
  - Q5 (first night past the line) line core 22% (0.181/wk), C4 27% (0.189/wk); BME 2021-06-28 +75.6% flagged; the design's 50pp line runs 0.053/wk core, 0.004/wk C4 [V]
  - Q6 margin core 2.5% (0.200/wk), recall 13/22 thin-episode starts; C4 13% (0.196/wk), recall not measurable [V]
  - peak memory measured on the laptop's panels: data_qa 151 MB core, 220 MB C4; risk_daily 102 MB; units set MemoryMax=450M; not yet measured on the VM [V]
- source: `results/ops/DATA_QA_CALIBRATION_2026-11-08.md` @ `86a0c08`
- supports: §5
- status: built, PR open, not merged or installed; the ACT push needs the team lead's two vault secrets (docs/RUNBOOK.md 8.11); drawdown read marked for follow-up on PR #55

### E-2026-11-09-60 · CEF trial 55's three pre-activation fixes from the owner's release-check: late_market only, a plan the buying-power fit emptied is not sent, and the drift guard compares the K-line values
- kind: method
- era: ALPACA
- date: 2026-11-09
- figures:
  - "`thin_rule_for` refuses, at session start, any execution mode but `late_market`" [S]
  - "a reduced plan the buying-power fit scaled to nothing (`bp_scale` orders_in > 0, orders_out 0) is not sent" [S]
  - "A spec value may be the compose value rounded, at 3 decimals or more; any other difference fails the activation commit" [S]
- source: `docs/RUNNER.md` @ `5eb8bf5`; `quantt/session/run.py` @ `5eb8bf5`; `quantt/session/drawdown.py` @ `5eb8bf5`; `src/deploy/tests/test_thin_k3_run_provenance.py` @ `5eb8bf5`
- supports: §5
- status: current (the key is not set; it trades only from its activation commit)

### E-2026-11-10-51 · Method and ruling: an independent review of CEF trial 55's pre-activation fixes found the activation guard blind to the band, the gross ceiling and min_names; on the team lead's ruling all three findings are fixed before the merge
- kind: method
- era: ALPACA
- date: 2026-11-10
- figures:
  - none (a review and a fix: the guard now holds the spec's band_width, max_gross_stress and min_names to the compose run's recorded band, cap and min_names, beside m and floor; an empty plan beside a `bp_scale` record that run.py cannot write, or beside STARTED, reads UNMEASURED instead of sent; three stale passages of drawdown.py's rule are corrected. The team lead ruled on 2026-11-10: "Fix all three, then merge". Nothing here runs while no spec sets `below_min_names = "trade_eligible"`)
- source: `src/deploy/tests/test_thin_k3_run_provenance.py` @ `0c5d747` (fixed by this commit); `quantt/session/drawdown.py` @ `0c5d747` (fixed by this commit); `results/cef/prereg_thin_te4/compose.py` @ `0c5d747`
- supports: §5
- status: current

### E-2026-11-10-09 · Incident: the broker client and the probe followed HTTP redirects with the Alpaca key headers attached; both now refuse any redirect, with tests on requests' own redirect code
- kind: incident
- era: ALPACA
- date: 2026-11-10
- figures:
  - 3 calls in the run package carried the key headers and followed redirects: the client's GET, the client's order POST and the probe's GET; 2 research scripts borrowed the same sessions [S]
  - on an unprotected session, each of 301, 302, 303, 307 and 308 delivered both key headers to the second host, in a test on a recording transport with fake keys [S]
  - 22 of the new tests fail against the client and probe as they stood on main [S]
- source: `quantt/broker/alpaca.py` @ `89bf145` (`refuse_redirects` is added by this commit); `quantt/tests/test_alpaca_redirects.py` @ `89bf145` (added by this commit)
- supports: §5
- status: current. Found by another session's review of its report reader and passed on at the team lead's request; no evidence that a redirect was ever served. The fix is in the repository only: prod runs it after the team lead's next release

### E-2026-11-09-50 · Rulings: a daily VM report for both paper books, the P&L attribution and factor readout; C4's factors are equity, term, credit and preferred with equity as headline; report only, read through the broker key with read-only code
- kind: ruling
- era: ALPACA
- date: 2026-11-09
- figures:
  - none (rulings: the job covers the core and C4; C4's factor set is EQUITY=SPY (headline), TERM=IEF, CREDIT=HYG, PREFERRED=PFF with a by-family split; C4 uses the core's method, a lag rule declared in a commit before any C4 price is read; a review-line breach is reported and sends nothing; the account is read with the book's own key from the secret service, by code with no path to an order; the report shows the latest session and the total since the first trade)
- source: `scripts/ops/pnl_report.py` @ `6387362`; `scripts/cef/exposure_readout.py` @ `6387362`; `docs/RUNBOOK.md` @ `6387362`
- supports: §4, §5
- status: current

### E-2026-11-09-51 · Result: C4's declared lag rule, run on public prices one minute after it was committed, gives L = 2, so C4's factor betas sum lags 0 to 2
- kind: result
- era: ALPACA
- date: 2026-11-09
- figures:
  - lag counts of 288 pairs, lag 0 to 3: 254, 128, 83, 41; T = max lead count = 65 (at lead 13); first lag not above T: 3; so L = 2 [S]
  - names in the pair set 72 of 74 (NPFD 242 and RLTY 195 usable rows, under the 252 required) [S]
  - fit era 2010-01-05..2022-12-30, 3271 sessions, cut before any shift; nothing dated 2023 or later read [S]
- source: `results/cef/C4_LAG_RULE_RESULT_2026-11-09.txt` @ `e72e1b7`; rule declared in `scripts/cef/exposure_readout.py` @ `d37a86d`
- supports: §5
- status: current

### E-2026-11-10-50 · Method: the daily P&L report job is built and reviewed, not installed. Two reviews found 11 defects and all are fixed: C4's NAVs were read at the wrong symbol for 15 funds, and a redirect could have carried the read key to another host
- kind: method
- era: ALPACA
- date: 2026-11-10
- figures:
  - 15 of C4's 74 funds use a NAV symbol other than the core's X<ticker>X rule, and yfinance returned no rows at the X-rule symbol for any of the 15 [V]
- source: `scripts/cef/live_attribution.py` @ `c8bf828`; `scripts/ops/alpaca_read.py` @ `2bf1d4d`; `scripts/ops/pnl_report.py` @ `60dee01`
- supports: §4, §5
- status: built on branch reports-attribution, no PR yet (it opens after PR #65 merges); not installed; the reader has never read a live account

### E-2026-11-10-52 · Rulings on the daily report job: the review line carries each book's sizing multiplier, an unreconciled report fails its run, and a late price makes the factor block partial, not unmeasured
- kind: ruling
- era: ALPACA
- date: 2026-11-10
- figures:
  - none (rulings, put to the team lead on 2026-11-10 after the build's review: the factor review line is REVIEW_FRACTION x vol_target_annual x sizing_multiplier, from each book's own spec, because the account holds the multiplier times the unit book (this changes the core's readout as well); a report whose rebuild does not reconcile to Alpaca's official equity exits 5 after writing its files; a held name with no same-day price is left out and named, and the factor block reads PARTIAL with the missing share of gross; NAV timing at 20:30 is accepted as built; C4 keeps L = 2; the runner client's redirect finding goes to the code's owner (PR #79))
- source: `scripts/cef/exposure_readout.py` @ `774fd52`; `scripts/ops/pnl_report.py` @ `5c42757`; `scripts/ops/pnl_report.py` @ `2cd374f`; `scripts/ops/risk_daily.py` @ `2cd374f`
- supports: §4, §5
- status: current

### E-2026-11-11-50 · Ruling and method: both specs' sizing-multiplier notes now name the report job's factor readout among their readers; no value and no spec id changed, and C4's three sha-pinned artifacts were regenerated and match except their spec sha256 and run-time fields
- kind: method
- era: ALPACA
- date: 2026-11-11
- figures:
  - none (a note edit: one line in each spec, `json.load` equal on every other key; spec ids stay cef_discount.v9.20261102 and c4_families.v5.20261103. The team lead ruled on 2026-11-11: edit both notes, regenerate C4's pinned artifacts, do not bump the id. Regenerated on the same panels, cut at 2022-12-30: the C4 paper benchmark and trial 54's activation measures differ from the committed ones only in the spec sha256 and run-time fields; the H11 series is byte-identical. Two tests that hash spec content were re-pinned: the trial-54 frozen-block hash, and the core's combine no-op input hash, which had turned a pass into a skip)
- source: `ops/specs/cef_discount.frozen.json` @ `73c213e`; `ops/specs/c4_families.frozen.json` @ `73c213e`; `results/cef/c4/c4_paper_benchmark_2026-11-03.json` @ `73c213e`; `results/cef/prereg_c4_level/activation_measures_2026-11-03.json` @ `73c213e`
- supports: §1, §5
- status: current

### E-2026-11-11-51 · Method: an independent review of the report job's later changes found four low-severity defects, all fixed: a book flat at the close now reads FLAT, and a name left out only on an earlier date no longer holds the block at WATCH
- kind: method
- era: ALPACA
- date: 2026-11-11
- figures:
  - none (a review and its fixes. On a day the book holds nothing at the as-of close the factor block reads FLAT, with no exposure and no flag, and risk_daily reads INFO; before, it showed the previous close's exposure with status OK, and a flat close with an earlier exclusion raised. PARTIAL and WATCH now follow the as-of close only, and earlier exclusions become a named history note. The installer's --reports help names the pnl units and their key services. The team lead ruled on 2026-11-11: fix all four, then merge, and keep the PARTIAL flags as ruled, with no cap on the missing share)
- source: `scripts/ops/pnl_report.py` @ `9839a14`; `scripts/ops/risk_daily.py` @ `9839a14`; `quantt/deploy/install_vm.py` @ `bbd5c09`; `scripts/cef/exposure_readout.py` @ `d7a0f85`
- supports: §4, §5
- status: current

### E-2026-11-12-50 · Ruling and method: the report job never reads a book as flat from an unreconciled rebuild, and the risk check confirms every flat reading against the account's own positions record
- kind: method
- era: ALPACA
- date: 2026-11-12
- figures:
  - none (a second review of the report job's fixes, and the team lead's ruling of 2026-11-11 to add both checks. A flat reading needs a reconciled rebuild, or the factor block is UNMEASURED. risk_daily compares each flat reading with that session's account.json, which the collector writes after the close: an empty record gives INFO, any position gives WATCH, and a missing or other-session record gives UNMEASURED. On a flat night a bug or a lookahead failure in the history read now ends as on a held night, instead of reading calm. Every cumulative factor P&L line names the sessions it covers. The session on which the whole book goes flat is not yet in the factor P&L; the team lead chose a follow-up PR for it. No figure changed)
- source: `scripts/ops/pnl_report.py` @ `bf98dec`; `scripts/ops/risk_daily.py` @ `bf98dec`; `scripts/ops/pnl_report.py` @ `d498c4f`; `scripts/ops/pnl_report.py` @ `d2f3e19`
- supports: §4, §5
- status: current

### E-2026-11-12-51 · Ruling: the report job merges after its third review; three older gaps it found go, with the flat-session factor P&L gap, into one reviewed follow-up before any install
- kind: ruling
- era: ALPACA
- date: 2026-11-12
- figures:
  - none (a ruling. The third review found the new commits correct with no figure moved, and three gaps older than them: a held night's factor exposure is never checked against the account's positions; a late end-of-day point can show the previous close's reading as INFO without marking it stale; a split in any fund ever held leaves the factor block UNMEASURED every night after. The team lead ruled on 2026-11-12: merge now, and fix these three and the flat-session factor P&L gap in one reviewed follow-up PR before any install. Also on 2026-11-12: a flat night with yfinance down stays UNMEASURED, like a held night)
- source: `scripts/ops/pnl_report.py` @ `d2f3e19`; `scripts/ops/risk_daily.py` @ `bf98dec`; `scripts/cef/exposure_readout.py` @ `d2f3e19`
- supports: §5
- status: current

### E-2026-11-11-01 · Result: earnings drift on the 1,500 largest US stocks is present but small; the pre-specified book has a gross Sharpe of 0.21 and is not promoted
- kind: result
- era: ALPACA
- date: 2026-11-11
- figures:
  - long the top tenth and short the bottom tenth by IBES surprise score for 40 sessions after a quarterly release: gross Sharpe 0.21, t 1.09, 1.20%/yr at 5.59% vol, 2000-03-03 to 2025-12-31; 255,475 releases; shift(2); no cost modelled [S]
  - halves 0.12 and 0.34; eras 1.12, −0.14, 0.20, 0.67, 0.50 [S]
  - controls: the surprise 126 sessions late −0.16; ranks 1 to 500 only 0.33; ranks 501 to 1,500 only 0.13 [S]
  - turnover 39 times a year; beta to the equal-weighted market 0.01 [S]
  - event time, top less bottom tenth, market-adjusted, t+2 to t+41: 56.8bp sorted on the surprise score, 105.7bp sorted on the two-session announcement move; 141,703 releases [S]
  - variant, not pre-specified, sorted on the announcement move: Sharpe 0.73 held 40 sessions (0.88 to 2012, 0.55 from 2013), 0.52 held 20 sessions [S]
- source: `results/ideas/2026-11-11_pead_wide.md` @ `8c8bfe5`; `results/ideas/pead_wide/results.json` @ `8c8bfe5`
- supports: §3, §4
- status: current. One run of each reproducer; not independently re-derived. The event-time table and the variant are printed by `results/ideas/pead_wide/event_time.py` and stored only in the card

### E-2026-11-11-02 · Ruling: the desk is event-driven and special situations as well as systematic, in any asset class, and every idea hunt looks for niche verticals there
- kind: ruling
- era: ALPACA
- date: 2026-11-11
- figures:
  - none (a ruling)
- source: `docs/SYSTEM.md` @ `e02abb1` (§5, the 2026-11-11 block); `docs/MISSION.md` @ `e02abb1` (§5, the block dated 2026-11-11); `.claude/skills/hunt/SKILL.md` @ `e02abb1`
- supports: §2, §5
- status: current. The team lead's instruction in the session of 2026-11-11. It adds to the 2026-11-09 ruling (E-2026-11-09-01) and changes nothing else in it. The seed list in `docs/MISSION.md` is hypotheses; none is tested

### E-2026-11-11-03 · Result: the fall after the ex-date is also in partnership and trust units (gross Sharpe 3.03), weakly in REITs, and absent in ETFs and large common stocks
- kind: result
- era: ALPACA
- date: 2026-11-11
- figures:
  - units (CRSP share type UG), the closed-end fund test unchanged: gross Sharpe 3.03, t 15.40, 32.26%/yr at 10.65% vol, 2000-02-15 to 2025-12-29; 9,044 eligible ex-dates on 242 units; shift(2); no cost and no borrow modelled [S]
  - units: halves 3.34 and 2.77; eras 3.16, 3.39, 2.77, 3.08, 2.10; placebo events ten sessions later −0.02 [S]
  - units, event names less the group: X−3..X−1 +44.2bp, X+1..X+3 −85.2bp [S]
  - units, dating check: on the ex-date the price falls 203.5bp against a mean distribution of 176.8bp, slope 1.18 on the distribution's size; the X+1 slope is 0.14; one eligible ex-date had no volume [S]
  - units, X+1..X+3 by average daily dollar volume: −106.7bp at $0.5–2M, −81.7bp at $2–10M, −61.4bp above $10M [S]
  - REITs: Sharpe 0.91, t 4.62, halves 1.00 and 0.81, −0.45 in 2023–25; X+1..X+3 −13.2bp on 13,050 ex-dates [S]
  - ETFs: Sharpe 0.28 with the placebo at 0.34; the 1,500 largest common stocks: −0.02 [S]
- source: `results/ideas/2026-11-11_exdate_other_wrappers.md` @ `fc6bc2b`; `results/ideas/exdate_other_wrappers/results.json` @ `fc6bc2b`
- supports: §3, §4
- status: current. One run of the reproducer; not independently re-derived. The dating and liquidity checks were run in the session and their figures are in the card, not in a stored file. Borrow, capacity and the live list of units are unmeasured

### E-2026-11-11-04 · Method: two ex-date shadow books start on 48 partnership and trust units, on a list rebuilt from the public exchange directory
- kind: method
- era: ALPACA
- date: 2026-11-11
- figures:
  - 294 listed names pass the name rule; 294 are tradable at Alpaca; 48 paid a cash distribution in the 400 days to 2026-11-11 [S]
  - 34 of the 48 were shortable at Alpaca on 2026-11-11, all 34 easy to borrow [S]
  - the list holds 46 of the 51 CRSP units with an ex-date since 2025-06 (local check against the R2 mirror) [S]
  - first fetch: prices for 48 of 48 symbols; 30 ex-dates, 11 units with a future ex-date listed [S]
  - both books' decisions for 2026-11-11 were flat (no ex-date on 11-10 to 11-12), from a local run too late to be scored [S]
- source: `shadow/universes/build_units_v1.py` @ `90960fd`; `shadow/universes/units_v1.csv` @ `90960fd`; `shadow/books/units_exdate_after.json` @ `90960fd`; `shadow/books/units_exdate_before_after.json` @ `90960fd`; `docs/REFERENCES.md` @ `90960fd` (§12sd)
- supports: §4, §5
- status: current. Shadow books under the 2026-11-09 one-time approval (E-2026-11-09-03); SIMULATED, $1M each, no borrow modelled. The VM's first run of them is unconfirmed: ssh from the laptop timed out on 2026-11-11

### E-2026-11-12-01 · Result: clustered insider buying has no effect in the 2,000 largest US stocks (gross Sharpe 0.05) and is set aside there
- kind: result
- era: ALPACA
- date: 2026-11-12
- figures:
  - long each cluster stock for 21 sessions against the other eligible stocks: gross Sharpe 0.05, t 0.21, 0.30%/yr at 6.48% vol, 2006-02-08 to 2025-12-31; shift(2); no cost modelled [S]
  - halves 0.23 and −0.14; eras 0.30, 0.15, 0.95, −0.69, −0.41 [S]
  - controls: the events 126 sessions late −0.33; the worst tenth by one-month return with no insider data 0.16; correlation of the book with that control 0.25; held 60 sessions −0.11 [S]
  - 14,421 clean clusters (the 2026-10-19 census rule); 3,725 (26%) are in the panel on their date; about 14 cluster stocks held a day; 18% of sessions flat [S]
- source: `results/ideas/2026-11-12_insider_clusters.md` @ `f103660`; `results/ideas/insider_clusters/results.json` @ `f103660`
- supports: §3, §4
- status: current. One run of the reproducer; not independently re-derived. The cluster file was built on 2026-10-19 by `scripts/events/ssx/ssx_ins_insider_census.py` and was not rebuilt for this test. Stocks below the 2,000th by market value are untested

### E-2026-11-12-02 · Result: ex-dates were declared in advance for 99% of closed-end fund and unit distributions, so the ex-date tests' timing assumption holds
- kind: result
- era: ALPACA
- date: 2026-11-12
- figures:
  - closed-end funds: 143,200 ordinary distributions since 2000; 99.2% declared at least one day before the ex-date, 99.0% at least three; median gap 11 days; 0.7% with no declaration date [S]
  - units: 12,987 ordinary distributions; 98.9% at least one day before, 98.2% at least three; median gap 9 days; 0.9% with no declaration date [S]
- source: `results/ideas/2026-11-10_cef_exdate_drift.md` @ `70a35dc`; `results/ideas/2026-11-11_exdate_other_wrappers.md` @ `70a35dc`
- supports: §3
- status: current. One query of CRSP `stkdistributions` on the R2 mirror in the session; the query is not stored as a script. Gaps are calendar days. Closes the [U] on declaration dates in E-2026-11-10-07 for the short-after book; the week's notice the long-before leg needs is covered by the median, and its tail is unmeasured

### E-2026-11-12-03 · Result: agreed all-cash US mergers earn a modest premium (raw Sharpe 0.71, 0.48 over bills, on a universe corrected after the first run); the event-time spread of the October design is absent
- kind: result
- era: ALPACA
- date: 2026-11-12
- figures:
  - pre-specified universe, one-step all-cash 'Merger' deals, long every live target: raw Sharpe 0.50, t 2.53, 4.48%/yr at 9.02% vol, 2000-02-01 to 2025-12-31; 2.62%/yr and Sharpe 0.29 over 3-month bills; maximum drawdown −42.5% on summed daily returns; 1,529 deals held; shift(2); no cost modelled [S]
  - friendly deals only, chosen after the first run: raw Sharpe 0.71, t 3.63, halves 0.71 and 0.73; 3.73%/yr and Sharpe 0.48 over bills; maximum drawdown −23.4%; beta to SPY 0.17; alpha 2.38%/yr, Newey-West t 2.19; 1,366 deals held, 18 live a day at the median [S]
  - of 1,529 eligible deals 155 are marked unsolicited or hostile and 148 of those were withdrawn; friendly deals were withdrawn 8.3% of the time [S]
  - event-time (hazard) book: raw Sharpe 0.04 as pre-specified and 0.06 on friendly deals; the tender-offer control was invested on 1% of sessions and is unmeasured [S]
  - announcement dating: targets rise 23.7% on SDC's date and 6.9% on the next session, then 0.03%; the first return earned is three sessions after SDC's date [S]
  - CRSP's new-format delisting row equals the legacy delisting return within 1bp on 98.3% of 2,137 merger delistings [S]
  - cross-check on the desk's EDGAR list, 2001-01-31 to 2010-03-31, entered after the first proxy: raw Sharpe 0.36 at 19.6% vol, beta 0.69; the SDC friendly book over the same sessions 0.61; daily correlation 0.48; 1,595 later deals left out for want of a first-proxy date [S]
  - independent review: friendly premium re-derived at 0.713 raw and 0.478 over bills; weights rebuilt on data cut at 14 dates matched exactly; one more session of delay gives 0.717 [S]
- source: `results/ideas/2026-11-12_merger_arb.md` @ `3c1d68f`; `results/ideas/merger_arb/results.json` @ `3c1d68f`; `results/ideas/merger_arb/crosscheck_edgar.json` @ `3c1d68f`; `docs/REFERENCES.md` @ `3c1d68f` (§12ma)
- supports: §3, §4
- status: current. The premium figures were re-derived by a separate reviewer agent in the session; the reviewer's own script is not stored. The friendly filter is not pre-specified. The staging selects on SDC's final status (830 rumour, seeking-buyer and intent rows left out), whose effect is unmeasured. Stock deals, costs and borrow are untested. Not on shadow: there is no live deal list with break dates yet

### E-2026-11-12-04 · Result: a newly spun-off company falls about 3% against small companies in its first week and other new listings do not; a short over its sessions 3 to 5 has a gross Sharpe of 0.96, not pre-specified
- kind: result
- era: ALPACA
- date: 2026-11-12
- figures:
  - 387 new spin-offs (CRSP code SECSO, the distributed company a US common share first listed within 10 days of the ex-date), ex-dates 2000 to 2025; 26 already-listed children left out [S]
  - return less IWM over life sessions 2–5: −3.2% (t −4.6 by start month); 6–20 +1.8% (t 1.9); 21–63 +1.5% (t 1.7); the control, 5,725 other new listings: −0.3% over sessions 2–5 [S]
  - pre-specified book, long from life session 21 to 252 against IWM: gross Sharpe 0.49, t 2.46, halves 0.67 and 0.28; eras 0.46, 0.50, −0.12, −0.34, 1.96; the parents' book −0.01 and the other new listings' −0.33 [S]
  - not pre-specified, windows read from the session profile: short over sessions 3–5 at 10% of the book a name against IWM: gross Sharpe 0.96, t 4.84, 3.18%/yr at 3.31% vol, halves 1.07 and 0.88, eras 1.31, 0.35, 1.25, 1.58, 0.50; 336 names; invested on 12% of sessions [S]
  - not pre-specified: long over sessions 7–63: 0.47, t 2.36; both together 0.80, t 4.03 [S]
  - independent review: on the 336 traded names the sessions 3–5 fall is 2.45% (t −4.5), 2.31% winsorised; the ten best names are 41% of the first-week book's P&L and without them the Sharpe is 0.64; using only companies whose first row is the ex-date gives 0.97; a window of sessions 6–8 gives 0.14; beta to IWM 0.006 [S]
- source: `results/ideas/2026-11-12_spinoffs.md` @ `549de39`; `results/ideas/spinoffs/results.json` @ `549de39`
- supports: §3, §4
- status: current. Figures re-derived by a separate reviewer agent in the session; the reviewer's scripts and the liquidity and era splits quoted in the card are not stored in the repository. The event books' windows were chosen after seeing the profile. No cost or borrow is modelled, and whether a share can be borrowed on its second day of trading is unknown. Not on shadow: no live spin-off reader yet

### E-2026-11-14-01 · Method: a spin-off first-week shadow book starts on a first-seen reader of Alpaca's feed; the nightly marks step now follows changing names; four units' closing prints were on the Texas Stock Exchange
- kind: method
- era: ALPACA
- date: 2026-11-14
- figures:
  - Alpaca's feed: 215 spin-off rows with process dates 2023-01-01 to 2026-11-14, none later; process date equals the ex-date at the median and is 10 days later at the 75th percentile [S]
  - of 6 rows with process dates in the 30 days to 2026-11-14: 3 contingent value rights, 1 already listed share, 1 back-filled, 1 new common share [S]
  - replay on that one share (MSGR, first regular-way session 2026-10-27, $69.6M traded): the rule holds it on 10-27, 10-28 and 10-29; over sessions 3 to 5 the trade would have lost about 1.7% of the book (Yahoo closes; a replay, not a record) [S]
  - ET, SUN, SUNC and USAC: no closing print under NYSE on any of 6 sessions (2026-11-06 to 11-13); a print under the Texas Stock Exchange equal to Yahoo's close on 2026-11-13 (19.40, 65.23, 66.00, 25.14) [S]
  - a full nightly cycle on the laptop against the real sources, twice: six books loaded, five decided for 2026-11-13, 109 symbols marked, the four units' gaps filled on the second run after the mapping [S]
- source: `shadow/signals/spinoff.py` @ `fcfccd3`; `shadow/fetch/spinoffs.py` @ `fcfccd3`; `shadow/books/spinoff_first_week.json` @ `fcfccd3`; `shadow/nightly.py` @ `fcfccd3`; `shadow/sources.py` @ `fcfccd3`; `docs/REFERENCES.md` @ `fcfccd3` (§12so)
- supports: §4, §5
- status: current. A shadow book under the 2026-11-09 one-time approval (E-2026-11-09-03); SIMULATED, $1M, no borrow modelled. The probe of the feed and the print-by-exchange check were run in the session and are not stored as scripts. The VM has been unreachable from the laptop since 2026-11-10, so no shadow run there has been read and the units books' sessions from 2026-11-11 until this commit reaches the VM are expected to be UNMEASURED

### E-2026-11-14-02 · Method: Alpaca stamps a half day's end-of-day point at 17:00 New York, and the client's fixed 20:00 rule would have stopped the official P&L from 2026-11-27; the rule is now the session's close plus four hours
- kind: method
- era: ALPACA
- date: 2026-11-14
- figures:
  - 754 daily points read on the cef paper account (`period=3A`, last 2026-11-13): 747 sessions with a 16:00 calendar close, all stamped 20:00:00 New York; 7 sessions with a 13:00 close, all stamped 17:00:00 [V]
  - the 7 half days: 2023-11-24, 2024-07-03, 2024-11-29, 2024-12-24, 2025-07-03, 2025-11-28, 2025-12-24; the first five are before funding (equity 0), the last two carry equity [V]
  - with the new rule the client reads 2023-11-13 to 2026-11-13 on the live endpoint: 292 funded points, 2025-09-18 to 2026-11-13, two of them at 17:00 [V]
  - eight of the new and changed tests fail on `8eb9ce1`, the old rule; the half-day stamp was found by a peer session's read-only GET on 2026-11-14 and re-measured here [V]
  - none for the effect on 2026-11-27 (from the code, not run: every point is checked before the window is applied, so the collector's EOD step would raise on each run once the half-day point is served, and verify would show the official P&L as PENDING)
- source: `quantt/broker/alpaca.py` @ `6814c2e`; `quantt/tests/test_alpaca_client.py` @ `6814c2e`; `docs/REFERENCES.md` @ `6814c2e`
- supports: §5
- status: current (an independent review found no material defect; its one low finding, a calendar date served twice, now raises. Not measured: whether a half day's point is final at 17:00, so the 2026-11-27 evening figure should be compared with the next day's re-read. Not released: prod runs the old rule until the team lead installs a release with this change; the report job's reader `scripts/ops/alpaca_read.py` still has the 20:00 rule and is the peer's follow-up PR)

### E-2026-11-14-50 · Result: Alpaca stamps a half day's end-of-day point four hours after its 13:00 close, at 17:00 New York, and the core paper account holds no row of any of the nine corporate-action activity types paper accepts
- kind: result
- era: ALPACA
- date: 2026-11-14
- figures:
  - cef paper, `period=3A`, 754 points: all 747 sessions with a 16:00 calendar close stamped 20:00:00 New York; all 7 with a 13:00 close stamped 17:00:00 (2023-11-24, 2024-07-03, 2024-11-29, 2024-12-24, 2025-07-03, 2025-11-28, 2025-12-24; the last two funded) [V]
  - cef paper account activities, read 2026-11-14: each of the nine types SPLIT, CIL, MA, NC, SC, SPIN, REO, REORG and JNLS returned 0 rows; SSP and SSO answered HTTP 422 [S]
- source: `scripts/ops/alpaca_read.py` @ `fa84045` (the half-day stamps); `scripts/ops/alpaca_read.py` @ `8dfe3eb` (the activity types)
- supports: §4, §5
- status: current

### E-2026-11-14-51 · Rulings: splits leave a fund out of the factor block, named; corporate actions are narrowed and handled from the account's own records; the half-day stamp is fixed in the runner's client by its owner and in the report's reader here
- kind: ruling
- era: ALPACA
- date: 2026-11-14
- figures:
  - none (rulings, 2026-11-14: a fund that split is left out and named on the dates the split can touch, with the PARTIAL rules (option A); the attribution's corporate-action refusal is narrowed to a fund held into an event that changes the holder's share count, never an acquirer, with the rebuild from the account's own activity rows, never the market feed, and an unprocessed paper split shown on its own labelled phantom line beside the official P&L; an unreconciled held night keeps its factor figures, labelled UNRECONCILED; the runner owner fixes AlpacaClient's half-day stamp rule in its own PR before 2026-11-27, and the report's reader copies its rule exactly; the report's follow-up PR is reviewed and merged before any install)
- source: `scripts/cef/live_attribution.py` @ `8dfe3eb`; `scripts/cef/exposure_readout.py` @ `5984cd2`; `scripts/ops/alpaca_read.py` @ `fa84045`
- supports: §4, §5
- status: superseded in part by E-2026-11-15-53 (2026-11-15): the rebuild from the account's own activity rows was not kept; any such row now stops the report, named

### E-2026-11-14-52 · Method: the report job's follow-up is built: account cross-checks on every factor reading, no stale reading shown as current, the flat-entry session counted in factor P&L, splits scoped, half-day stamps read, corporate actions narrowed and handled
- kind: method
- era: ALPACA
- date: 2026-11-14
- figures:
  - none (six fixes from the third review of PR #82 and the corporate-action investigation, each with tests that fail on the code before it. No attribution figure moved in any earlier scenario; the factor P&L changed only by the added flat-entry term; one scenario that refused before now attributes, because its fund was flat into the split. Research mode's readout output is byte-identical to before except the factor P&L rows the flat-entry fix adds on sessions where the book goes flat)
- source: `scripts/ops/pnl_report.py` @ `92c90f7`; `scripts/ops/risk_daily.py` @ `459fc73`; `scripts/cef/exposure_readout.py` @ `3743ad9`; `scripts/cef/exposure_readout.py` @ `5984cd2`; `scripts/ops/alpaca_read.py` @ `fa84045`; `scripts/cef/live_attribution.py` @ `8dfe3eb`
- supports: §4, §5
- status: built on branch reports-followup, under review; not installed; superseded in part by E-2026-11-15-53 (2026-11-15): corporate actions are narrowed, and an account corporate-action row stops the report rather than being handled

### E-2026-11-15-01 · Incident: the VM's shadow runner was read for the first time since 2026-11-10; every run since the 2026-11-12 evening ended non-zero because four units had no closing print, as expected, and one run stopped on an exchange name the map did not have
- kind: incident
- era: ALPACA
- date: 2026-11-15
- figures:
  - 6 runs from 2026-11-12 18:50 to 2026-11-14 07:20 ET, all on code `508bf6c`: five ended with exit 3 and one (2026-11-13 07:20) with exit 1 [V]
  - the five books decided for 2026-11-12 and 2026-11-13 and were marked for both sessions; the marks step reported 12 (session, symbol) pairs with no primary print after 2026-11-12 and 16 after 2026-11-13 [V]
  - the exit-1 run stopped with UnmappedExchange: Alpaca's asset record for ET named the exchange 'TXSE'; the same record read 'NYSE' on 2026-11-14 and 2026-11-15 from the laptop [V]
  - 12 active assets carry exchange 'TXSE' on 2026-11-15; the 11 with a Yahoo price each have a closing print under the Texas Stock Exchange code on 2026-11-13 equal to Yahoo's close to the cent, and none under the NYSE or Nasdaq codes [V]
  - none for the fix on the VM (the mapping commits `fcfccd3` and this one were pushed after the last run; the next run is 2026-11-16 18:50 ET)
- source: `shadow/sources.py` @ `db57aa7`; `shadow/tests/test_sources_exchange.py` @ `db57aa7`
- supports: §5
- status: current. The log files were printed by the team lead's own command (the agent's read as the service user was refused by the permission check); the state directory, scoreboard and marks_gaps.csv on the VM have not been read. The venue check was run in the session and is not stored as a script

### E-2026-11-15-02 · Result: a common stock gains between a special dividend's announcement and its ex-date; gross Sharpe 1.10 against IWM, 0.62 in names trading $5M a day; a shadow book is built and not yet running
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - 3,601 special cash dividends on common shares with ex-dates 2000-06-01 to 2025-12-31 (CRSP on R2, prices to 2025-12-31); 64 have no declaration date and are left out [V]
  - pre-specified WAIT book (long from the session after the news is public to the close before the ex-date, 10% a name against IWM, yield 1% or more): 1,654 events, gross Sharpe 1.10 (t 5.57), halves 0.78 / 1.36, eras 0.67, 1.09, 1.76, 2.23, 0.64; the same book on ordinary dividends 0.59 [V]
  - pre-specified AFTER book (short X+1 to X+3): 0.63 (t 3.21), halves 0.64 / 0.64, −0.20 in 2023–25, placebo ten sessions later 0.06. EXDAY book: 0.56, with the ordinary-dividend control at 1.11 [V]
  - checks not pre-specified: WAIT alpha 6.9% a year (t 5.85) with betas to IWM and SPY of −0.07 and 0.05; 0.98 without its ten best events; 0.62 (t 3.15) on dollar volume of $5M or more and 0.49 (t 2.46) on $20M or more; the same names over windows moved 60, 40 and 20 sessions earlier 0.66, 0.68, 1.02, and later −0.14, 0.03, −0.14 [V]
  - Alpaca's feed on 2026-11-15: 67 special cash-dividend rows not marked foreign, 47 with a future ex-date; 22 companies pass the shadow book's type filter with an ex-date three or more sessions ahead, 12 of them yielding 1% or more [V]
  - none for the feed's lag after an announcement (every row was already listed when the reader first ran)
- source: `results/ideas/special_dividends/explore.py` @ `77d6119`; `results/ideas/special_dividends/checks.py` @ `77d6119`; `scripts/research/stage_crsp_special_divs.py` @ `77d6119`; `shadow/signals/specdiv.py` @ `77d6119`; `shadow/fetch/specdivs.py` @ `77d6119`; `docs/REFERENCES.md` @ `77d6119` (§12sv)
- supports: §4, §5
- status: current. Gross, no costs, no borrow, dividend tax not modelled. The shadow book is SIMULATED, $1M, under the 2026-11-09 one-time approval (E-2026-11-09-03), and is a local commit: it does not run until the commit reaches the remote `shadow` branch. An independent review on 2026-11-15 re-derived WAIT at 1.10 (t 5.57) from its own code and found no lookahead; it corrected two readings in the card: the windows moved earlier are 0.63, 0.57 and 0.69 once announcement sessions are removed (not 0.66, 0.68, 1.02), and a start 1 to 3 sessions late gives 0.89 to 0.98. Those figures are the reviewer's and are not stored as a script. AFTER and EXDAY were not re-derived

### E-2026-11-15-03 · Result: the fall at an IPO lock-up expiry is in the data but the textbook three-session short has earned nothing since 2016; the selling now comes in the four sessions before the date
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - 2,823 US IPOs with a lock-up date on SDC matched to a CRSP common share, IPO dates 2000-01-24 to 2025-12-16, prices to 2025-12-31; 1,670 eligible events [V]
  - pre-specified book (short L−1 to L+1 against IWM, 10% a name): gross Sharpe 0.56 (t 2.82); halves 1.29 / 0.19; eras 1.04, 0.85, −0.04, 0.37, −0.21; the window moved 30 sessions earlier −0.00 and later −0.16 [V]
  - event-time profile against IWM: −32bp on L−4, −24bp on L−2, −32bp on L−1, −37bp on L, +3bp on L+1 [V]
  - per event, not pre-specified: L−1 to L+1 −1.40% in 2000–08, −0.61% in 2009–15, then +0.09%, −0.18%, +0.33%; L−4 to L −1.21% over the whole sample (t −4.4 by month) and −1.59%, −0.94%, −1.98%, −0.43%, −1.31% by era [V]
- source: `results/ideas/ipo_lockups/explore.py` @ `b94c91f`; `results/ideas/ipo_lockups/checks.py` @ `b94c91f`; `scripts/research/stage_sdc_ipo_lockups.py` @ `b94c91f`; `docs/REFERENCES.md` @ `b94c91f` (§12lk)
- supports: §4
- status: current. Gross, no costs, no borrow; a revival of K5, dropped 2026-10-19 on a borrow count. Not promoted: the earlier window was chosen on this sample. Not independently reviewed

### E-2026-11-15-04 · Result: a reverse-split share keeps falling for a month (gross short Sharpe 1.02), and Alpaca lends 4 of the 32 names the book would hold today
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - 3,375 reverse splits on common shares on CRSP, ex-dates 2000-01-03 to 2025-12-31, prices to 2025-12-31; 1,260 eligible at the close of the ex-date (price ≥ $2, 21-session dollar volume ≥ $500,000) [V]
  - pre-specified book (short X+2 to X+21 against IWM, 10% a name): gross Sharpe 1.02 (t 5.18), 25.1% a year on 24.5% volatility, worst drawdown −49%; halves 0.76 / 1.28; eras 1.08, 0.97, 1.81, 0.51, 1.55; 0.95 (t 4.79) on names trading $5M a day [V]
  - controls: forward splits on the same rule 0.47; the same reverse splits 60 sessions later 0.45 and earlier 0.63; the book less the mean of those two 0.50 (t 2.53, not pre-specified) [V]
  - per event over 20 sessions, short less IWM: mean +9.1%, median +7.8%, 64% positive; worst −714% of the position; Sharpe 0.80 without the ten best events [V]
  - the pre-specified wait book (declaration to ex-date) had 114 tradable events: 0.27 (t 1.37); CRSP's declaration date is a median of one session before the ex-date [V]
  - borrow at Alpaca read 2026-11-15: of 32 feed rows with an ex-date in the last 30 days passing the same floors, 4 shortable (one a closed-end fund); of the 8 trading $5M a day, 0; true on that date only [V]
- source: `results/ideas/reverse_splits/explore.py` @ `21fceb3`; `results/ideas/reverse_splits/checks.py` @ `21fceb3`; `results/ideas/reverse_splits/borrow_now.py` @ `21fceb3`; `scripts/research/stage_crsp_reverse_splits.py` @ `21fceb3`; `docs/REFERENCES.md` @ `21fceb3` (§12rs)
- supports: §4
- status: current. Gross, no costs, no borrow fee. A revival of G1, closed 2026-10-15 on a borrow count with no return read; set aside again as a short at Alpaca, now with the return known and the borrow read on the names held. No shadow book built. Not independently reviewed

### E-2026-11-15-05 · Result: the recovery after a follow-on share offering was about 0.7% in five sessions before 2013 and has faded; the later short shows nothing
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - 13,491 US public follow-ons on SDC matched to a CRSP common share, issue dates 2000-01-05 to 2025-12-31, prices to 2025-12-31; 10,409 eligible at the close of the session after the issue date [V]
  - pre-specified long (D+3 to D+7 against IWM, 10% a name): gross Sharpe 0.71 (t 3.57); halves 1.56 / 0.26; eras 1.34, 1.30, 0.17, 0.10, 0.15; the window 30 sessions later 0.04; 0.15 on names trading $5M a day [V]
  - pre-specified short (D+8 to D+47): 0.07 (t 0.34); negative in four of five eras [V]
  - named cut: launched before the issue date 1.00 (t 5.1), on it −0.30 (t −1.5) [V]
  - not pre-specified: the launched-before book by era 2.09, 1.56, 1.02, 0.46, 1.00, with the median event at +0.69% in 2000–07 and 0.00% and +0.03% in 2018–22 and 2023–25; events launched one session before pricing 0.67 (t 3.37), positive in all five eras [V]
- source: `results/ideas/follow_ons/explore.py` @ `c24c1fc`; `results/ideas/follow_ons/checks.py` @ `c24c1fc`; `scripts/research/stage_sdc_follow_ons.py` @ `c24c1fc`; `docs/REFERENCES.md` @ `c24c1fc` (§12fo)
- supports: §4
- status: current. Gross, no costs. The first return read on catalogue card K6. Not promoted; no shadow book. Not independently reviewed

### E-2026-11-15-06 · Correction to E-2026-11-15-02: the special-dividend wait book is 0.89 to 0.98 once a dating exposure is removed, and about zero in 2023–25
- kind: correction
- era: ALPACA
- date: 2026-11-15
- figures:
  - 60 sampled events from 2019 on, checked against 8-K acceptance times on EDGAR: first 8-K naming the dividend by the close of CRSP's declaration date 7, by the close of the next session 15, later 12, none found 26; none before CRSP's date [V]
  - of the 12 later ones, 10 were public before the book's fill and 2 were not (THG, NREF): 2 of 34 checked events [V]
  - the book decided 1, 2 and 3 sessions later, eligibility re-read: gross Sharpe 0.93 (t 4.71), 0.98 (t 4.96), 0.89 (t 4.50) against 1.10 as first reported [V]
  - by era, decided at D1 / one / two / three sessions later: 2000–07 0.42 / 0.52 / 0.62 / 0.47; 2008–12 1.18 / 1.07 / 0.99 / 1.02; 2013–17 1.69 / 1.74 / 1.69 / 1.79; 2018–22 1.95 / 1.66 / 1.71 / 1.36; 2023–25 0.64 / −0.13 / 0.05 / 0.26 [V]
- source: `results/ideas/special_dividends/edgar_dates.py` @ `f8f26c0`; `results/ideas/special_dividends/checks.py` @ `f8f26c0`; `results/ideas/2026-11-15_special_dividends.md` @ `f8f26c0`
- supports: §4
- status: current. Corrects the headline of E-2026-11-15-02 (1.10, and 0.64 in 2023–25). An 8-K can follow a press release, so the count of late events is an upper bound; foreign filers and REITs in the sample were not checked. The shadow book enters on the feed's first listing and is unaffected

### E-2026-11-15-07 · Result: no drift after a dividend initiation or resumption once the news is two sessions old
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - 1,625 initiations and resumptions on CRSP common shares (no cash dividend in the prior 730 days), ex-dates 2000-01-27 to 2025-12-30, prices to 2025-12-31; 1,123 eligible [V]
  - pre-specified long (D1+3 to D1+62 against IWM, 10% a name): gross Sharpe 0.31 (t 1.57); halves 0.54 / 0.08; eras 0.49, 0.34, −0.19, 0.77, −0.31 [V]
  - controls: the same events 120 sessions later 0.36 (t 1.82); 60 sessions earlier 1.45 (t 7.34) [V]
  - per event against IWM: +1.34% in the ten sessions before D1, +1.66% in the ten from D1, then 0.2% to 0.4% a block [V]
- source: `results/ideas/div_initiations/explore.py` @ `ee428e5`; `scripts/research/stage_crsp_div_initiations.py` @ `ee428e5`
- supports: §4
- status: current. Gross, no costs. Set aside: the later-window control equals the book. Not independently reviewed

### E-2026-11-15-08 · Result: buying the issuer three sessions after a convertible issue is 0.67 gross, positive in every era and on liquid names, and small per event
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - 3,337 SDC convertible issues matched to a CRSP common share, issue dates 2000-01-13 to 2025-12-23, prices to 2025-12-31; 2,840 eligible [V]
  - the follow-on rule unchanged (long D+3 to D+7 against IWM, 10% a name): gross Sharpe 0.67 (t 3.39); halves 0.77 / 0.59; eras 0.81, 0.24, 1.04, 0.36, 0.62; the window 30 sessions later −0.10; 0.68 on names trading $5M a day and 0.49 on $20M [V]
  - issued 2011–22 (seen by E2 in October) 0.33; issued outside those years 0.59 (t 3.0) [V]
  - not pre-specified: alpha 4.5% a year (t 3.30); per event +0.44% mean and +0.26% median; 0.42 without the ten best events; the hold begun one and two sessions later 0.45 and 0.56 [V]
- source: `results/ideas/convert_issuance/explore.py` @ `40d1c60`; `results/ideas/convert_issuance/checks.py` @ `40d1c60`; `scripts/research/stage_sdc_convertibles.py` @ `40d1c60`; `results/ideas/follow_ons/explore.py` @ `40d1c60`
- supports: §4
- status: current. Gross, no costs. A re-run of E2 on a longer, differently dated list. Not on shadow: no live list of pricings. Not independently reviewed

### E-2026-11-15-09 · Result: dated from the first news headline, the convertible rebound is not confirmed (0.29, t 0.96, 392 events); Alpaca's news feed names 73% of 2025's issues
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - a headline containing "convertible" exists on Alpaca's news feed for 430 of 1,286 SDC issues of 2015–2025: 8% to 30% a year through 2022, 46% in 2023, 69% in 2024, 73% in 2025; 118 of 119 first headlines in 2025 came outside trading hours [V]
  - the first session opening after the headline equals SDC's issue date for 218 events, is one session later for 110 and one earlier for 64 [V]
  - long from two sessions after that session, five sessions, against IWM: gross Sharpe 0.29 (t 0.96) on 392 events; −0.30 in 2015–22 and 1.02 in 2023–25; filled at that session's own close 0.20 (t 0.67) [V]
- source: `results/ideas/convert_issuance/news_dating.py` @ `0b47e1d`; `results/ideas/convert_issuance/headline_dated.py` @ `0b47e1d`; `results/ideas/2026-11-15_convert_issuance.md` @ `0b47e1d`
- supports: §4
- status: current. A second look at the events of E-2026-11-15-08 with other dates, not a new sample; the headline-covered events are a non-random third. Gross, no costs. Not independently reviewed

### E-2026-11-15-10 · Result: the special-dividend wait still works in small names (1.23 gross on $100k–$5M a day, 1.54 in 2023–25) and has stopped in large ones
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - the corrected book (decided one session late) by 21-session dollar volume at the decision: $100k–$1M 1.12 (478 events); $1M–$5M 0.58 (486); $5M and over 0.51 (967) with −0.35 in 2023–25; $100k–$5M 1.23 (t 6.22, 964 events), eras 0.92, 0.61, 1.53, 1.78, 1.54 [V]
  - the $100k–$5M book two and three sessions late: 1.19 and 0.90; window moved 20, 40, 60 sessions later −0.18, 0.01, −0.13; without ten best events 0.99; beta to IWM −0.04 [V]
  - ordinary dividends of the same companies in the same band: 1.00 on 17,606 events (0.32 in 2023–25); per session held 4bp against the special's 19bp [V]
  - by yield inside the band: 0.37 (1–2%), 0.64 (2–5%), 1.04 (5% and over) [V]
- source: `results/ideas/special_dividends/checks.py` @ `bfce4dc`; `results/ideas/2026-11-15_special_dividends.md` @ `bfce4dc`; `shadow/signals/specdiv.py` @ `bfce4dc`; `shadow/books/specdiv_wait_small.json` @ `bfce4dc`
- supports: §4
- status: current. Not pre-specified: the size cut was made after the result, at the team lead's request for small-capital ideas. Gross; closing prices; bid-ask spread in thin names unmeasured. A second shadow book, `specdiv_wait_small`, is the forward test

### E-2026-11-15-11 · Result: short-term reversal is stronger in stocks ranked 1,501–4,000 (1.18 gross) than in the top 1,500 (0.96), and since 2013 all of it is on the short side
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - the `st_reversal_wide` rule unchanged on rank 1,501–4,000, price ≥ $5, $500k a day, CRSP to 2025-12-31: both sides gross Sharpe 1.18 (t 6.00), halves 2.09 / 0.93; signal 21 sessions stale 0.30; turnover 164 a year [V]
  - long leg against IWM 0.52 (t 2.63), halves 1.13 / −0.02, −1.26 in 2023–25; short leg against IWM 0.90 (t 4.56), halves 1.05 / 0.99 [V]
  - rank 1,501–2,500 1.19 and 2,501–4,000 1.24; median position 0.01% of a day's volume at $1M [V]
- source: `results/ideas/st_reversal_small/explore.py` @ `bfce4dc`; `results/ideas/st_reversal_wide/explore.py` @ `bfce4dc`; `scripts/research/stage_crsp_equities.py` @ `bfce4dc`
- supports: §4
- status: current. Gross, no costs, no borrow. Not promoted: the leg that needs no borrow has earned nothing since 2013. Not independently reviewed

### E-2026-11-15-12 · Result: the follow-on rebound held in small issuers through 2022 (1.00 gross on $100k–$5M a day) after stopping in large ones in 2013; 2023–25 is unclear
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - the pre-specified rebound book by 21-session dollar volume at the decision: $100k–$5M 1.00 (t 5.03, 3,285 events), eras 1.50, 1.02, 1.58, 1.53, 0.59; begun one session later 0.94; $5M and over 0.15 with −0.07, −0.88, −0.24 in the three eras since 2013 [V]
  - median event in the $100k–$5M band by era: +0.37%, +0.21%, +0.52%, +1.11%, −0.53% [V]
- source: `results/ideas/follow_ons/checks.py` @ `28ac8f3`; `results/ideas/2026-11-15_follow_ons.md` @ `28ac8f3`
- supports: §4
- status: current. Not pre-specified (a size cut made after E-2026-11-15-05). Gross, closing prices, spread unmeasured. No shadow book: no live list of offerings

### E-2026-11-15-13 · Result: the small-name special-dividend book survives the quoted spread (ask-to-bid +1.21% per event against +1.72% gross)
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - CRSP closing bid and ask on the book's own trades, $100k–$5M a day, 959 of 964 events quoted: spread at the entry close median 0.27%, mean 0.57%, 90th percentile 1.25% [V]
  - per event against IWM, bought at the closing ask and sold at the closing bid: mean +1.21%, median +0.48%, 55% positive, against +1.72% and +0.97% at closing prices [V]
  - the same by era: +0.92%, +0.21%, +1.71%, +1.88%, +2.24% (medians +0.19%, −0.41%, +1.40%, +1.03%, +1.00%) [V]
  - by band: $100k–$1M spread median 0.58%, ask-to-bid +1.74% (median +0.54%); $1M–$5M 0.14%, +0.68% (+0.40%); $5M and over 0.05%, +0.60% (+0.36%) [V]
- source: `results/ideas/special_dividends/checks.py` @ `d03e025`; `scripts/research/stage_crsp_special_divs.py` @ `d03e025`; `results/ideas/2026-11-15_special_dividends.md` @ `d03e025`
- supports: §4
- status: current. A real-money view, labelled and kept apart from the gross result; an upper bound on one round trip's quoted cost, not an estimate of fills. Depth at the quote is unmeasured

### E-2026-11-15-14 · Result: merger targets too small for arbitrage funds pay a wider spread per deal and make a worse book (0.32 over bills)
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - friendly all-cash deals, target priced $2+ and trading $100k to under $1M a day, CRSP to 2025-12-31: 541 deals (21 a year), 14.4% withdrawn; per deal +3.84% mean and +2.53% median over a median 60 sessions; 5th percentile −13.4% [V]
  - the book (equal weights, flat under five live deals): Sharpe over bills 0.32 (t 1.65), halves 0.82 / −0.15, −0.52 in 2023–25, flat on 52% of sessions [V]
  - the same rules on $5 and $1M or more: 1,865 deals, 6.5% withdrawn, +1.77% mean and +1.48% median per deal, 0.71 over bills (t 3.61); on $2 and $1M–$5M: 542 deals, 0.58 [V]
- source: `results/ideas/merger_arb/micro.py` @ `45148ea`; `results/ideas/merger_arb/explore.py` @ `45148ea`; `results/ideas/2026-11-12_merger_arb.md` @ `45148ea`
- supports: §4
- status: current. The band was fixed before its returns were read. Gross, no costs; spread not staged. Set aside

### E-2026-11-15-15 · Result: earnings drift in stocks ranked 1,501–4,000 is 1.27 gross on the long side alone against IWM, positive in every era; independently re-derived
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - universe and rule fixed before any return was read: rank 1,501–4,000, price ≥ $5, $500k a day; the `pead_wide` rule on the IBES surprise score, 40 sessions, shift(2); CRSP to 2025-12-31, 291,872 releases [V]
  - both sides gross Sharpe 1.30 (t 6.60), halves 1.29 / 1.33, signal 126 sessions late 0.41 [V]
  - long leg against IWM 1.27 (t 6.42), 12.8% a year on 10.1% volatility, halves 1.45 / 1.06, eras 1.65, 1.18, 1.40, 0.54, 1.50, late control 0.27; short leg 0.33 (t 1.68) [V]
  - the announcement-move sort, pre-specified as the second sort: 0.59, −0.06 since 2013, late control 0.68 [V]
  - independent review: long leg re-derived at 1.26 (t 6.39), identical on 6,435 of 6,437 days; no lookahead found; delay 1, 2, 5, 10, 20 sessions gives 1.12, 0.99, 0.77, 0.59, 0.36 [S]
  - stored checks, not pre-specified: 1.37 less its own universe; 1.12 with every release known the session after its date; 0.68 (t 3.41) sorted on surprise over consensus with that timing; stock-side cost of 5 / 15 / 30bp per unit traded gives 1.06 / 0.65 / 0.03 [V]
- source: `results/ideas/pead_small/explore.py` @ `525d299`; `results/ideas/pead_small/checks.py` @ `525d299`; `results/ideas/pead_wide/explore.py` @ `525d299`; `scripts/research/stage_ibes_surprises.py` @ `525d299`; `results/ideas/2026-11-15_pead_small.md` @ `525d299`
- supports: §4
- status: current. Gross; the cost figures are a labelled real-money view. The IBES consensus construction and CRSP's delisting row could not be checked at source by the reviewer. Not on shadow

### E-2026-11-15-16 · Result: the core paper book is flat on a near-worst NAV draw while its signal earned; an ETF hedge of the NAV part lowers the backtest Sharpe
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - `cef` paper account, Alpaca end-of-day equity: $100,000.00 to $99,902.79 over 34 sessions to 2026-11-13, 7.3% annualised volatility [V]
  - rebuilt from fills (sums to −$87 against −$97): hold +$522, of which NAV part −$3,164 and discount part +$3,685; fills −$609 (6.5bp on $931,022 traded); the two muni funds' NAV part −$3,350 [V]
  - backtest of the frozen spec, 2013-01 to 2026-10-14, gross: book Sharpe 1.00 (t 4.20), discount part 1.02, NAV part −0.09 (t −0.40) with 15% of the variance and correlation −0.22 with the discount part [V]
  - ETF hedge fixed before any hedged return was read (MUB, HYG, BKLN; 5-session NAV betas over 252 sessions to t−1): every group 0.93, muni only 0.94, no MUB short 0.94; volatility unchanged (5.71% to 5.73%); lower than unhedged in 2016–19, 2020–22 and 2023–26 [V]
  - 34-session windows in the backtest at 1.3× sizing: NAV part mean −0.03%, worst −3.52%, 0.4% of windows below the live −3.16%; discount part mean +1.34%, 82% of windows below the live +3.69%; book mean +1.31%, 30% of windows below the live −0.10% [V]
- source: `results/ideas/core_nav_hedge/explore.py` @ `e59f4d3`; `results/ideas/core_nav_hedge/live_split.py` @ `e59f4d3`; `results/ideas/2026-11-15_core_nav_hedge.md` @ `e59f4d3`
- supports: §4
- status: current. Gross, no costs. The live split uses Yahoo closes and NAVs and does not rebuild fees or unbooked distributions; panels end 2026-10-14, so the live window is outside the backtest. Hedge set aside; not independently reviewed

### E-2026-11-15-17 · Result: newly converted savings banks earn thrift beta in their first year, 0.32 against seasoned thrifts and negative since 2016; the niche hunt's 32 ideas are logged
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - niche hunt, six scouts and three skeptics on public sources: 32 ideas; skeptics' verdicts 5 test first, 9 worth a test, 15 weak, 3 dead [S]
  - thrift conversions, rule fixed before any return was read: 147 new CRSP listings with SIC 6035/6036 and a first close of $8 to $16, 1995-02-14 to 2025-05-02, prices to 2025-12-31; days 6 to 250, 10% a name [V]
  - first year less the equal-weighted seasoned-thrift return: Sharpe 0.32 (t 1.79), halves 0.56 / −0.08, eras 0.21, 0.94, 0.09, −0.29; less IWM from 2000-05: 0.36 (t 1.81); unhedged 1.10 [V]
  - per event, days 6 to 250 less seasoned thrifts: mean +3.0%, median −1.9%, 45% positive (t 1.13); the 17 listed 2016–25: −6.9% (t −1.89) [V]
  - control, days 251 to 630 less seasoned thrifts: −8.2% per event (t −3.27); book −0.12 [V]
  - median dollar volume on days 6 to 60 $165,038; median closing spread on day 5 0.60% [V]
- source: `results/ideas/thrift_conversions/explore.py` @ `7da05ab`; `scripts/research/stage_crsp_thrift_listings.py` @ `7da05ab`; `results/ideas/2026-11-15_thrift_conversions.md` @ `7da05ab`; `results/ideas/2026-11-15_niche_hunt.md` @ `7da05ab`; `results/ideas/niche_hunt/hunt.json` @ `7da05ab`
- supports: §4
- status: current. Gross, no costs. Second-step conversions could not be separated in CRSP. The hunt's figures are the scouts' and skeptics', not re-read here. Set aside

### E-2026-11-15-18 · Kill: a recent share offering does not spoil a small-stock earnings-drift long
- kind: kill
- era: ALPACA
- date: 2026-11-15
- figures:
  - rule fixed before the filtered return was read: drop from the long tenth any stock that priced an SDC follow-on in the 90 days strictly before the decision; CRSP to 2025-12-31 [V]
  - long leg against IWM as fixed 1.27 (t 6.42); flagged names removed 1.24 (t 6.26); removed only when primary shares were sold 1.25 (t 6.34) [V]
  - 2.9% of long name-days are flagged; the filtered leg less the unfiltered one −0.22% a year (t −0.94); flagged names alone 0.34 (t 1.72), 10.8% a year on 31.7% volatility [V]
- source: `results/ideas/pead_small/issuance_filter.py` @ `4919bfd`; `results/ideas/2026-11-15_pead_small.md` @ `4919bfd`
- supports: §4
- status: current. Gross. A second look at a sample already read; proposed by the niche hunt. Closed

### E-2026-11-15-19 · Method: the small-stock earnings-drift book is on shadow, on a free earnings feed checked against the licensed one
- kind: method
- era: ALPACA
- date: 2026-11-15
- figures:
  - Yahoo's earnings calendar by day against IBES on five 2025 release days: 1,443 of 1,524 releases found; rank correlation of the surprise 0.80 on 1,276; sign agrees on 87%; top tenths among ranks 1,501–4,000 share 44 of 64 names [V]
  - first fetch, 76 days back: 3,699 rows listed, 1,791 stored as small US companies with a complete result; 1,455 live signals on 2026-11-13 and 96 names in the long tenth; 2 min 59 s [V]
  - the book runs the version the backtest scored 0.68 (t 3.41) on licensed figures, not the 1.27 version (E-2026-11-15-15) [S]
- source: `shadow/fetch/earnings.py` @ `afd24b9`; `shadow/signals/pead.py` @ `afd24b9`; `shadow/books/pead_small_long.json` @ `afd24b9`; `shadow/tests/test_pead.py` @ `afd24b9`; `docs/REFERENCES.md` @ `afd24b9`; `results/ideas/2026-11-15_pead_small.md` @ `afd24b9`
- supports: §4
- status: current. Simulated book, starts 2026-11-17 once the VM's shadow clone has this commit. The IBES comparison was run in the session and is not stored as a script. Size is a dollar limit, not a rank; foreign listings are not removed

### E-2026-11-15-50 · Ruling and method: the corporate-action handling is fixed properly after its review: one phantom per split, the account's own rows rebased in a corp line of their own, and late rows closing the open phantom
- kind: method
- era: ALPACA
- date: 2026-11-15
- figures:
  - none (a review of the report follow-up found three ways the new corporate-action handling could show confidently wrong side figures while still reconciling; the account-row paths do not run today, the account having no such rows, but the phantom path runs on paper's first unprocessed split of a held fund. The team lead ruled on 2026-11-14 to fix all three properly rather than refuse: a split the feed lists twice is one event, and records disagreeing on the ratio raise; a position the account's rows move is rebased in its own corp component, so hold and fill stay true and every session still reconciles to the cent; rows posting within ten sessions after the event close the open phantom with a labelled reversal, and the cumulative phantom carries the later moves on the extra shares, intended to equal what is still inside the official P&L (ruled 2026-11-15); that holds only until the account trades the fund, corrected by E-2026-11-15-51. The risk check also refuses a held reading whose two session fields disagree. With no corporate action, the attribution's output is byte-identical to before)
- source: `scripts/cef/live_attribution.py` @ `adf42b2`; `scripts/cef/live_attribution.py` @ `813676a`; `scripts/ops/risk_daily.py` @ `5d9bcdf`
- supports: §4, §5
- status: superseded in part by E-2026-11-15-53 (2026-11-15): the corp component and the late-row tie-back were removed; the one-event-per-split dedupe stands

### E-2026-11-15-51 · Ruling and method: a paper split's phantom freezes at the first trade in the fund, and the account's own corporate-action rows are applied for every fund a record names, checked against the split ratio
- kind: method
- era: ALPACA
- date: 2026-11-15
- figures:
  - none (a second review of the report follow-up found the phantom kept adding the extra shares' daily moves after the runner had traded them away, so it drifted from what is in the official P&L. The team lead ruled on 2026-11-15: it freezes on the first session the account trades the fund, labelled crystallised; it then equals an independent simulation of a processed account exactly in the six tested cases, with one named gap, when paper applies the split late to an already re-sized count. Also ruled: the account's rows are applied for any fund a corporate-action record names, in any role, with late cash in lieu tied to its split; a new share count that contradicts the split ratio stops the attribution, named (rounded toward zero, which for a short is unverified); a second record of an already-handled split stops it, naming both. A method choice beyond the brief: a session whose account rows do not net to zero at their own prices values every row at the close, which two of the tested cases need to reconcile. With no corporate action the attribution's output is byte-identical to before, except one gap line on a cache without corp_activities.json)
- source: `scripts/cef/live_attribution.py` @ `891aea3`; `scripts/cef/live_attribution.py` @ `1a7a1a9`; `scripts/cef/live_attribution.py` @ `6b68fe9`
- supports: §4, §5
- status: superseded in part by E-2026-11-15-53 (2026-11-15): the account-row handling it describes was removed; the phantom's freeze at the first trade stands; and superseded in part by E-2026-11-15-54 (2026-11-15): every crystallised phantom is labelled approximate

### E-2026-11-15-52 · Method: the report job's reader reads the half-day end-of-day stamp by the same rule as the runner's client, held equal by test
- kind: method
- era: ALPACA
- date: 2026-11-15
- figures:
  - none (after PR #83 merged the client's rule (E-2026-11-14-02), the reader's own copy, close plus four hours from the calendar, is held equal to it on half days and on full days, and both refuse each wrong stamp with the same message. This updates E-2026-11-14-02's note that the reader still had the 20:00 rule, once this branch merges)
- source: `scripts/ops/alpaca_read.py` @ `f550da3`; `scripts/ops/tests/test_alpaca_read.py` @ `f550da3`
- supports: §5
- status: built on branch reports-followup, under review; not installed

### E-2026-11-15-53 · Ruling: the report stops, naming the row, whenever the account records a corporate-action row, until one has been seen; the paper-split phantom stays, labelled approximate where it cannot be exact
- kind: ruling
- era: ALPACA
- date: 2026-11-15
- figures:
  - none (a third review found four more defects in the code that applied the account's own corporate-action rows, a path paper has never exercised and whose row format is undocumented; each review round had fixed the last and found new ones. The team lead ruled on 2026-11-15 to simplify: any such row on or before the as-of stops the attribution, naming each row, and the job exits 4; no code applies one. Kept: the narrowed trigger, the paper-split phantom with its freeze at the first trade, one event per split, and the refusal of a second record of a handled split. The phantom is labelled approximate, with the reason, when the crystallising session has fills on both sides or the split leaves a fraction of a share. With no corporate action the attribution's output is byte-identical to before, except one gap line on a cache without corp_activities.json)
- source: `scripts/cef/live_attribution.py` @ `82ff173`; `scripts/cef/live_attribution.py` @ `bcc3446`; `scripts/ops/pnl_report.py` @ `bcc3446`
- supports: §4, §5
- status: built on branch reports-followup, under review; not installed; supersedes the account-row parts of E-2026-11-15-50 and E-2026-11-15-51; superseded in part by E-2026-11-15-54 (2026-11-15): every crystallised phantom is labelled approximate

### E-2026-11-15-54 · Ruling: a paper split's phantom, once frozen by a trade, is always labelled approximate, because the runner's no-trade band means a correctly processed account need not have traded to the same position
- kind: ruling
- era: ALPACA
- date: 2026-11-15
- figures:
  - none (a review found the frozen phantom's claim to equal official equity minus a processed account rested on both ending at the same position after the trade; the live sleeve trades only outside its no-trade band and only to the band's edge, sizing on equity that carries the phantom, so the true gap keeps moving after the trade. The team lead ruled on 2026-11-15: every frozen phantom is labelled approximate, naming the band, and nothing calls it exact; the figure is unchanged. An open phantom, before any trade, stays unlabelled unless the split leaves a fraction of a share. Also fixed in the same round: the stop checks the job's own as-of and names every row, and a research run on data cached before the stop existed says it did not run)
- source: `scripts/cef/live_attribution.py` @ `aead2da`; `scripts/ops/pnl_report.py` @ `aead2da`; `scripts/cef/live_attribution.py` @ `fa0c2a0`; `scripts/ops/pnl_report.py` @ `fa0c2a0`; `scripts/cef/live_attribution.py` @ `e14f79b`
- supports: §4, §5
- status: built on branch reports-followup, under review; not installed

### E-2026-11-15-55 · Ruling: the release check runs on 49b99db now; C4's corporate-action rows are read by the installed report job's first run, not by a separate script; the team lead restores the VM's ssh access
- kind: ruling
- era: ALPACA
- date: 2026-11-15
- figures:
  - none (the team lead ruled on 2026-11-15, about 20:15 New York, after PR #84 merged: (1) run the read-only release check on 49b99db tonight; (2) C4's account corporate-action rows, on which the P&L report job stops (exit 4, naming each row), are read by starting C4's report unit once by hand after the release and the `--reports` install, with no separate script and no key handling outside the existing units; (3) `ssh quantt-vm` timed out from the laptop at 20:10 New York, so `ops.prod_state` showed the VM UNMEASURED, and the team lead restores access, after which prod_state is re-run before any install)
- source: `docs/RUNBOOK.md` @ `49b99db` (8.12); `scripts/ops/pnl_report.py` @ `49b99db`
- supports: §5
- status: current

### E-2026-11-15-56 · Result: the release check on 49b99db (main after PR #84) is GO to tag; the install waits until the VM is measured
- kind: result
- era: ALPACA
- date: 2026-11-15
- figures:
  - PR #84 merged by the team lead at 20:10 New York (merge commit 49b99db); E-2026-11-14-50 to -52 and E-2026-11-15-50 to -54, whose status reads "on branch reports-followup", are on main from that merge and installed nowhere [V]
  - release-20261104-1..49b99db: 235 commits (`git rev-list --count`) [V]
  - `python3 -m pytest` exit 0, 4559 passed, 2 skipped; the real-panel replay skipped on the laptop's stale `data/cef`, its synthetic version ran [S]
  - `ops.doc_audit --check` 0 DRIFT, 2 NOTE, neither on the order path; `ops.orient` exit 0 at 49b99db with nothing uncommitted [S]
  - the DRY_RUN=1 preview exited 4 (PREVIEW); the laptop's panels end 2026-10-15 (closes) and 2026-10-14 (NAV), so the data gate refused all 13 names and no order list was built: the te4 runner path is covered by its unit tests only [S]
  - quant-reviewer and execution-engineer each covered the whole range and found no order-path defect; the only spec change is `_sizing_multiplier_note` text, `ops/books/` is unchanged, and no spec sets `below_min_names = "trade_eligible"`, so the te4 path is dormant [S]
  - the first run was NO-GO only because the execution-engineer seat, added on main in the desk rebuild, was not in the running session's agent registry, so that review never ran; it was re-run by a general agent told to act as `.claude/agents/execution-engineer.md` at 49b99db, read-only, with the other stages' results reused [V]
  - the preview's corporate-action check, in report mode on both books, showed two rows with no symbol as BLOCKING for every held name (a partial call processed 2026-11-12, a reorganisation effective 2026-11-16); report mode refuses nothing. Open PR #68 (the bond-ISIN and CUSIP fix) is the standing work on rows of this kind [S]
- source: `.claude/workflows/release-check.js` @ `49b99db`; `docs/RUNBOOK.md` @ `49b99db` (8.6, 8.9, 8.11, 8.12); `ops/books/cef_discount_book.json` @ `49b99db`; `ops/books/c4_families_book.json` @ `49b99db`
- supports: §1, §5
- status: current. Not tagged, released or installed; the tag and the install are the team lead's. Before the install: prod_state must measure the VM, because a re-install without `--armed` disarms; `quantt/session/run.py` changed, so RUNBOOK 8.6 step 2's replay applies; C4's timers are disabled before the core's install and C4 is re-installed after it (8.9); the alert push needs `alert-smtp-user` and `alert-smtp-pass` in the vault (8.11)

### E-2026-11-16-01 · Method: a paper runner for the event sleeves is built and reviewed; it is not installed or armed
- kind: method
- era: ALPACA
- date: 2026-11-16
- figures:
  - team lead's ruling of 2026-11-15: build and test a runner that trades chosen shadow books in one separate Alpaca paper account; the team lead installs and arms it [V]
  - an independent review of the order phase found no path that sends an order it must not, four book-keeping defects and four notes; all eight are fixed, each with a test that fails without the fix [S]
  - read from Alpaca on 2026-11-16, GET only: a single-asset lookup returns easy_to_borrow and borrow_status (IWM, MHD, PDI); a daily-bar request with start equal to end returns that day's bar, stamped 05:00Z [V]
  - the shadow runner writes decisions at 18:50 and 20:50 on the as-of day and 07:20 on the trading day, before the runner's 09:30 New York cut-off [V]
- source: `quantt/sleeves/run.py` @ `5b9ec56`; `quantt/sleeves/net.py` @ `5b9ec56`; `quantt/sleeves/ledger.py` @ `5b9ec56`; `quantt/sleeves/inputs.py` @ `5b9ec56`; `quantt/sleeves/prices.py` @ `5b9ec56`; `quantt/sleeves/tests/test_run.py` @ `5b9ec56`; `ops/sleeves/events_sleeves.json` @ `5b9ec56`
- supports: §4
- status: current. Paper only. Never run against a broker: the command-line entry and key loading are untested. No systemd units exist for it yet. Every value in the book file is a proposal for the team lead

### E-2026-11-16-02 · Ruling: the event sleeves trade in a new $100,000 paper account, seven books at $15,000 each, gross to 1.5x
- kind: ruling
- era: ALPACA
- date: 2026-11-16
- figures:
  - team lead, by question prompt: "New $100k paper account (Recommended)" and "Equal, gross up to 1.5x (Recommended)" [V]
  - books: specdiv_wait_small, specdiv_wait, cef_exdate_after, cef_exdate_before_after, units_exdate_after, units_exdate_before_after, pead_small_long [V]
  - derived from the ruling and awaiting confirmation at install: minimum order $25, largest name $35,000, at most 300 orders, sent from 20 to 2 minutes before the close; the core's send budget fits 346 orders in that window [V]
- source: `ops/sleeves/events_sleeves.json` @ `369a8bb`; `quantt/sleeves/tests/test_run.py` @ `369a8bb`; `quantt/sleeves/deploy/install_events_vm.sh` @ `369a8bb`; `quantt/sleeves/deploy/README.md` @ `369a8bb`
- supports: §4
- status: current. Nothing is installed or armed; the installer has passed a shell syntax check only and has never run. Supersedes "shadow books first" (2026-11-09) for these seven books

### E-2026-11-16-03 · Ruling: the events paper account is $1,000,000, $100,000 a book; the core stays at $100,000
- kind: ruling
- era: ALPACA
- date: 2026-11-16
- figures:
  - team lead, by question prompt: "$1M, $100k per book (Recommended)", the small-name special-dividend book at $25,000; and "Leave the core at $100k (Recommended)" [V]
  - the sleeves cannot share the core's account: each runner requires every position in its account to be its own, and the ex-date books hold the core's funds [V]
  - re-derived limits awaiting confirmation at install: minimum order $100, largest name $190,000 (IWM hedges three books for up to $162,500), 300 orders, 20 to 2 minutes before the close [V]
  - Alpaca's paper-trading page: a paper account starts at $100k and can be reset to an arbitrary amount; the largest amount is not stated [S]
- source: `ops/sleeves/events_sleeves.json` @ `ef8b93a`; `quantt/sleeves/tests/test_run.py` @ `ef8b93a`; `quantt/sleeves/deploy/README.md` @ `ef8b93a`; `docs/REFERENCES.md` @ `ef8b93a`
- supports: §4
- status: current. Supersedes the $15,000-a-book sizing of E-2026-11-16-02; the gross cap of 1.5x stands. Nothing is installed or armed

### E-2026-11-16-04 · Kill: the antidumping-decision calendar has too few listed small petitioners to test
- kind: kill
- era: ALPACA
- date: 2026-11-16
- figures:
  - USITC investigations file, fetched 2026-11-16: 4,446 records; 76 preliminary-phase antidumping or countervailing cases started 2021–2025 name a petitioner (10, 7, 12, 27, 20 by year); none does before 2021 [V]
  - 11 of the 76 name a company matched by name to a CRSP common stock; 7 one with a median market value under $5bn in 2021–25 (0, 0, 3, 1, 3 by year), against a gate of about 8 a year set before the count [V]
  - 184 distinct petitioner names, led by a union and by coalitions whose members the file does not list [V]
- source: `results/ideas/2026-11-15_niche_hunt.md` @ `1713155`; `results/ideas/niche_hunt/hunt.json` @ `1713155`
- supports: §4
- status: current. Counts only; no return read. The name match is rough and the count was made in the session, not stored as a script. Coalition member lists would reopen it

### E-2026-11-16-05 · Kill: patent import cases at the trade commission give about four small listed complainants a year
- kind: kill
- era: ALPACA
- date: 2026-11-16
- figures:
  - USITC investigations file, fetched 2026-11-16: 1,390 violation-phase (section 337) investigations; matched to CRSP issuer names valid on the event date, 2009–2025 [V]
  - institutions with a matched complainant 165, of which 71 under $5bn at the event (1 to 10 a year); judges' merit rulings for those small complainants 21 violation and 16 no violation [V]
  - matched respondents: 448 institutions, 136 under $5bn [V]
- source: `results/ideas/usitc_337/stage.py` @ `c8a31de`; `results/ideas/2026-11-15_niche_hunt.md` @ `c8a31de`
- supports: §4
- status: current. Counts only; no return read. Exact match on the reduced company name, so subsidiaries filing under their own names are missed

### E-2026-11-16-06 · Result: companies priced below net cash earn 0.75 against IWM, but nothing over cash-rich peers once they must be tradable
- kind: result
- era: ALPACA
- date: 2026-11-16
- figures:
  - rule fixed before any return was read: latest reported Compustat quarter, cash less all debt at or above market value; non-financial, $1, $10M, $100k a day; equal weights monthly against IWM; CRSP to 2025-12-31 [V]
  - BELOW against IWM: Sharpe 0.75 (t 3.77), 19.0% a year on 25.4% volatility, halves 1.00 / 0.57, eras 0.80, 1.04, 0.35, −0.01, 1.33; worst drawdown −83% [V]
  - control (net cash half to one times market value) 0.45; BELOW less the control 0.51 (t 2.56), halves 0.70 / 0.37 [V]
  - not pre-specified: on price $2 and $500k a day 0.28 (t 1.42) and −0.02 less its control; lists three months late 0.52; non-drug companies less their control 0.00 [V]
  - per name-month against IWM, 9,369: mean +1.9%, median −2.1%, 44% positive, best +1,211% [V]
- source: `results/ideas/net_cash/explore.py` @ `e872349`; `results/ideas/net_cash/checks.py` @ `e872349`; `scripts/research/stage_comp_net_cash.py` @ `e872349`; `results/ideas/2026-11-16_net_cash.md` @ `e872349`
- supports: §4
- status: current. Gross. The harness's constant weights rebalance daily at closing prices, which flatters shares this thin; not rescored at the quote. Not promoted; not independently reviewed

### E-2026-11-18-01 · Release: release-20261116-1 is installed on the VM for both books, armed as measured, with the report jobs; a C4 or reports install refuses while the shadow runner's unit files are on disk
- kind: release
- era: ALPACA
- date: 2026-11-18
- figures:
  - tag release-20261116-1 = 49b99db (annotated, pushed by the team lead on 2026-11-16); installed by the team lead on 2026-11-18 between about 10:14 and 10:19 New York, one wrapper step at a time, outside every send window [S]
  - before the install the VM measured: core ARMED at release-20261104-1 (DRY_RUN=0, AUTO_ARMED present); C4 DRY_RUN=0, AUTO_ARMED present; no halt file; no job running [V]
  - replay of the core's day records through the new runner (RUNBOOK 8.6 step 2, `ops.replay_exposure`): 90 runs replayed, 31 skipped; gate 8 refused 24 then, 0 now [S]
  - core install: 24 steps, units written with DRY_RUN=0, three timers read back active; C4 install: 20 steps, DRY_RUN=0, three timers read back active; reports install: 23 steps, six report timers read back active (pnl 20:30/20:35, dataqa 21:45/21:50, risk 22:15/22:20) [S]
  - after the install `ops.prod_state` measured: clone at release-20261116-1, core ARMED, newest plan 2026-11-18 decided, 10 orders, not yet sent [V]
  - the C4 install and the reports install each REFUSED on first try: "unit file /etc/systemd/system/quantt-shadow-secret.service is no unit any book installs" (and the same for quantt-shadow.service and quantt-shadow.timer). The shadow runner was installed on 2026-11-10, after the last C4 install on 2026-11-04, so this was the first meeting. The core's install does not run that scan and passed [S]
  - the way round it, twice: the three shadow unit files were moved to a holding directory outside systemd's search path, the install was run, and the files were moved back with a daemon-reload; after each restore the shadow timer and key service read enabled and active and the next firing was still 18:50 [S]
  - C4's P&L report, started once by hand (team lead's ruling, E-2026-11-15-55): unit exit 0, overall OK, as-of 2026-11-17; every session reconciles to the cent (largest residual 0.01); cumulative official from the first trade (2026-11-04, 10 sessions) -360.50 USD; no corporate-action row named; the distribution line is UNMEASURED on 17 name-days for 2026-11-17 because the second source's panel was not yet current, and is retried on a later run [S]
  - the VM's ssh rule was opened to any source address the same morning at the team lead's request ("make it reachable from any ip"); the VM accepts key logins only (a login with no key returned "Permission denied (publickey)") [V]
- source: `docs/RUNBOOK.md` @ `49b99db` (8.6, 8.9, 8.10, 8.11, 8.12); `quantt/deploy/install_vm.py` @ `49b99db` (`dormant_overrides`, `scan_units`); the install's own output, read once in the session and not stored in the repository
- supports: §1, §5
- status: current. Open: (1) `install_vm.py`'s scan does not know the shadow runner's three unit names, so every C4 or reports install needs the park-and-restore until it does; (2) the vault has no `alert-smtp-user` / `alert-smtp-pass`, so a fired stop is recorded as not delivered; (3) the ssh rule is open to any address until `nsg_ip.sh` narrows it

### E-2026-11-18-02 · Result: the installer's unit scan now knows the shadow runner's three unit names, so a C4 or reports install no longer refuses beside it
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - `install_vm.dormant_overrides` treats `quantt-shadow-secret.service`, `quantt-shadow.service` and `quantt-shadow.timer` (`SHADOW_UNIT_FILES`) as known, as it already did the report units; the installer still never writes, starts or stops them [V]
  - three new tests: a C4 install and a `--reports` install each go through with the three files on disk, leave them byte-identical, and still refuse a stray `quantt-shadow-extra.service`; the names are pinned to what `shadow/deploy/install_shadow_vm.sh` writes [V]
  - with only the scan line reverted, the C4 test and the reports test both fail on the refusal seen on the VM ("is no unit any book installs") [V]
- source: `quantt/deploy/install_vm.py` @ `6087ab5` (`SHADOW_UNIT_FILES`, `dormant_overrides`); `quantt/deploy/tests/test_install_vm_books.py` @ `6087ab5`; `quantt/deploy/tests/test_install_vm_reports.py` @ `6087ab5`; `docs/RUNBOOK.md` @ `6087ab5` (8.10)
- supports: §5
- status: current, not released. Until a release carries it, a C4 or reports install on the VM needs the park-and-restore in RUNBOOK 8.10. The event sleeves' installer (branch mission-work, `quantt-events-*` units) is not covered and must register its names when it reaches main

### E-2026-11-18-03 · Result: CEFConnect serves its block page to the laptop as well as the VM, so the core's NAV cross-check still has no second source; the nightly data QA now flags that every night with the day count
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the core collector's log on the VM carried "nav_crosscheck: second source unavailable (cefconnect: JSONDecodeError)" on 821 lines, the first dated 2026-10-29; `docs/JOURNAL.md` dates the refusals from 2026-10-21 [S]
  - the same request from the laptop on 2026-11-18 at about 15:24 UTC (PDI, `scripts/cef/fetch_daily.py` `_cefconnect_navs`): HTTP 200, `text/html`, 17,298 bytes, titled "Your request was blocked"; not an Azure-only block and no sign the endpoint moved [S]
  - recording the outage as a status and calling the day COMPLETE was the team lead's ruling of 2026-10-29 (E-2026-10-29-08), not an unnoticed failure; what was missing is any report that named it [V]
  - `scripts/ops/data_qa.py` gains Q9: it reads the collector's `report.json` for the as-of day and FLAGs a cross-check that was unavailable or did not complete, with the count of consecutive trading days and the first day ("at least N" when an earlier report is missing); UNMEASURED, never OK, when there is no report; NOT_RUN for C4, which has no second source by ruling. No threshold was chosen: it flags from the first night [V]
  - seven new tests in `scripts/ops/tests/test_data_qa.py`, all failing against `8cac532`'s `data_qa.py`; nothing on the live path changed (collector, session and fetcher untouched) [S]
- source: `scripts/ops/data_qa.py` @ `4098634` (`q9_second_source`); `scripts/ops/tests/test_data_qa.py` @ `4098634`; `docs/DATA.md` @ `4098634`; `docs/REFERENCES.md` @ `4098634` (today's row); `results/ops/NAV_SOURCE_WORKAROUND_2026-10-19.md` @ `8cac532` (the shortlist of replacement sources)
- supports: §1, §5
- status: current, not released. The book still decides on one NAV source (Yahoo). The replacement second source is the team lead's choice from the 2026-10-19 shortlist; changing how the fetcher looks to the site is ruled out there. Not determined: whether the 21:45 QA job always finds the 21:40 collect's report for the as-of day (if not, Q9 says UNMEASURED and names the file)

### E-2026-11-18-04 · Ruling: the event sleeves are sized by equal risk per family and start at a quarter size on a ladder; a shadow book is promoted after ten clean sessions; no combined risk budget yet
- kind: ruling
- era: ALPACA
- date: 2026-11-18
- figures:
  - backtest daily correlations between sleeves of different families are within ±0.06 (11 series; core against C4 0.02 over 3,145 sessions, 2013-06-25 to 2025-12-23); within a family the variants are one bet: CEF ex-date pair 0.70, units pair 0.65, special-dividend pair 0.49; from the portfolio-manager run of 2026-11-18, gross; panels: core to 2026-10-14, CRSP event panels to 2025-12-31 [S]
  - live, core against C4 official daily P&L: +0.16 over 10 sessions (2026-11-04 to 11-17), 95% interval -0.52 to +0.72: no information yet [S]
  - the seven event sleeves at the 2026-11-16 sizes ($100,000 each, $25,000 for the small-name book): the units ex-date pair is 68.3% of the account's backtest risk, earnings drift 16.6%, CEF ex-date 10.5%, special dividends 4.6%; covariance of the seven series, 2000-06-01 to 2025-12-23, 6,430 sessions [V]
  - equal risk per family on the same $625,000, the small-name book kept at $25,000 and the $81,000 that frees left unallocated: cef_exdate_after $132,000, cef_exdate_before_after $97,000, units_exdate_after $52,000, units_exdate_before_after $36,000, specdiv_wait $105,000, specdiv_wait_small $25,000, pead_small_long $96,000 [V]
  - three schemes on 2014-06-25 to 2025-12-23: equal risk beats equal dollars by +0.59 to +1.22 of Sharpe on all 11 series and +0.22 to +0.70 without the four ex-date books (90% block-bootstrap intervals); a shrunk mean-variance scheme is within noise of equal risk. The portfolio Sharpes themselves (5 to 6 with the ex-date books, about 3 without) are gross backtests leaning on unreviewed ex-date results and are not forecasts [S]
  - the team lead's answers: sizing "Equal risk per family"; combined budget "No combined budget yet"; promotion "10 clean sessions + ladder"; build order "Runner PR, then report" [V]
  - `ops/sleeves/events_sleeves.json` now holds each sleeve at a quarter of its full size (every sleeve has zero live sessions), with `min_order_usd` 25 and `max_name_usd` 50,000 re-derived for that stage; the pinning test was edited with it [V]
- source: `ops/sleeves/events_sleeves.json` @ `b5b5687`; `quantt/sleeves/tests/test_run.py` @ `b5b5687`; `docs/SYSTEM.md` @ `b5b5687` (section 5, the block dated 2026-11-16 and 2026-11-18); the allocation scripts and per-sleeve series are outside the repository in `~/quantt_research/pm_alloc_2026-11-18/`
- supports: §5
- status: current. The events runner is not installed and has never run against a broker. The allocation analysis was one run by one agent and has not been independently re-derived; the C4 series in it is the trial-52 series, not the deployed blend

### E-2026-11-18-05 · Result: a thin ETF's gap to its liquid twin closes before a next-close fill; killed, and the review agrees
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: a thin ETF's gap to its most-correlated liquid twin, traded back for 5 sessions; data: every CRSP fund/ETF, 6,933 with dead ones (2025-12-31) [S]
  - last-trade prices 0.32 (t 1.55); mid quotes 0.48 (t 2.35); one more session's wait 0.09; 29,439 events [S]
  - independent adversarial review, which re-ran the scripts: kill holds; without the 10 best days 0.24 [S]
- source: `results/ideas/2026-11-16_etf_twins.md` @ `a9f6c44`; `results/ideas/etf_twins/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE (killed): the gap closes before a next-close fill. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-06 · Result: share-class spreads revert (0.89 gross) but the average trade is smaller than the quoted spread; not promoted
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: spread reversion between two share classes of one company, 245 pairs; data: CRSP daily with delisted (2025-12-31) [S]
  - gross Sharpe 0.89 (t 4.54), every era positive, both controls flat; +28.5bp a trade against a 28.9bp two-leg quoted spread [S]
  - independent adversarial review, which re-ran the scripts: holds; at fill-day closing quotes the mean trade is −40bp [S]
- source: `results/ideas/2026-11-16_dual_class_pairs.md` @ `a9f6c44`; `results/ideas/dual_class_pairs/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. EXPLORE, not promoted: smaller than the spread; reopens on closing-auction fill data or a borrow reading. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-07 · Result: S&P SmallCap 600 deletions do not beat matched controls at month-end entry; set aside with a 3-session lead
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: rebound in S&P SmallCap 600 deletions and give-back in additions after the effective date; data: CRSP daily; change list (2025-12-31) [S]
  - deletions vs IWM 20 sessions 0.19 (t 0.80), no better than matched controls [S]
  - independent adversarial review, which re-ran the scripts: holds; lead, picked after looking: a 3-session rebound on the 160 deletions datable to the rebalance Friday [S]
- source: `results/ideas/2026-11-16_sp600_changes.md` @ `a9f6c44`; `results/ideas/sp600_changes/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE; reopens as one pre-specified 3-session rule. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-08 · Result: the leveraged-ETF give-back happens on the next session before a next-close fill; set aside, with an open-fill lead found in review
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: fade the underlying after days when leveraged ETFs' forced closing trade was large against its volume; data: CRSP daily, 373 leveraged funds identified by rule (2025-12-31) [S]
  - next-close fills: sector/index book 0.09 (t 0.37); the give-back is at t+1 (+11.3bp, t 5.56), before the fill [S]
  - independent adversarial review, which re-ran the scripts: weaker than claimed; open-to-close on t+1 scores 1.49 (t 6.5) gross at 154× turnover, found after the fact [S]
- source: `results/ideas/2026-11-16_levered_etf_reversal.md` @ `a9f6c44`; `results/ideas/levered_etf_reversal/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE under next-close fills; reopens as a pre-specified next-open rule scored on opening quotes. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-09 · Result: nothing is left of a thin ETF's stale close at the desk's fill; killed
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: drift left after a thin ETF's stale close, filled at the next close; data: every CRSP fund/ETF (2025-12-31) [S]
  - main book 0.18 (t 0.92); +3.1bp per event against a 28bp median spread; controls flat [S]
  - independent adversarial review, which re-ran the scripts: kill holds; a residual on mids in the fastest cells earns about 1.2bp per unit traded against a 14bp half spread [S]
- source: `results/ideas/2026-11-16_thin_etf_catchup.md` @ `a9f6c44`; `results/ideas/thin_etf_catchup/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE (killed). Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-10 · Result: predicted crossings of the Russell 2000's bottom edge earn nothing over their controls; set aside
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: stocks crossing between the Russell 2000 and the microcap zone, predicted from market-value ranks; data: CRSP daily (2025-10-31) [S]
  - additions vs IWM 0.10; deletions less additions 20 sessions +1.8% a year (t 1.19), 60 sessions +4.0% (t 1.41), 2009 alone +54%; controls match [S]
  - independent adversarial review, which re-ran the scripts: holds [S]
- source: `results/ideas/2026-11-16_russell_micro_boundary.md` @ `a9f6c44`; `results/ideas/russell_micro_boundary/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE; reopens on FTSE Russell's published add/delete lists. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-11 · Result: closed-end funds keep falling after a distribution cut; the raise drift is weaker than first claimed
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: a CEF's regular distribution cut (rebound) or raise (drift) as a dated event, 20 and 60 sessions; data: every CRSP closed-end fund with dead ones (2025-12-31) [S]
  - cuts keep falling: book −0.94 (t −4.78), −85bp per event over 20 sessions (t −5.49, n 2,224), every era; raises +0.80 (t 4.08), +83bp per event (n 1,097), taxable funds only [S]
  - independent adversarial review, which re-ran the scripts: raises weaker than claimed, +25bp (t 1.2) dated from the ex-date and −15bp in 2024–25 [S]
- source: `results/ideas/2026-11-16_cef_dist_changes.md` @ `a9f6c44`; `results/ideas/cef_dist_changes/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. EXPLORE: long-after-a-cut killed; the cut list is a candidate filter for the core book (untested); raises need a timed live feed. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-12 · Result: closed-end funds fall about 2.5% through a rights offering's subscription period; the long after expiry does not beat its control
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: a CEF's fall through a rights offering's subscription period and its recovery after expiry; data: CRSP distributions and daily (2025-12-31), 130 eligible events [S]
  - long after expiry 60 sessions 0.39 (t 1.99), no better than the same funds a year earlier; the fall is the result: −252bp over the subscription period (t −6.4) [S]
  - independent adversarial review, which re-ran the scripts: holds; earning the fall needs a short, and at 10% borrow the short book falls from 0.71 to 0.45 [S]
- source: `results/ideas/2026-11-16_cef_rights_offerings.md` @ `a9f6c44`; `results/ideas/cef_rights_offerings/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. EXPLORE: reopens on borrow measured inside the window. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-13 · Result: dated term trusts earn the bill rate into termination and nothing over it; set aside
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: dated term CEFs converging to NAV into their termination date; data: CRSP names and daily (2025-12-31), 38 events in 31 years [S]
  - long only 0.60 (t 3.33) but 0.06 less the CEF market and +0.05% per event less SHY: the return is the bill rate [S]
  - independent adversarial review, which re-ran the scripts: null holds; the liquidating payment was missing from the panel and adding it does not change the answer [S]
- source: `results/ideas/2026-11-16_cef_term_trusts.md` @ `a9f6c44`; `results/ideas/cef_term_trusts/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE; reopens with point-in-time NAVs from EDGAR. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-14 · Result: the January rebound in the year's worst closed-end funds is not there; set aside
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: the year's worst fifth of CEFs bought in mid-December for the January rebound; data: CRSP CEF panel (2025-12-31), 25 seasons [S]
  - worst fifth less all funds +0.50% a season (t 0.97, 14 of 25); small-cap stocks under the same rule +0.91% [S]
  - independent adversarial review, which re-ran the scripts: null holds [S]
- source: `results/ideas/2026-11-16_cef_tax_loss_january.md` @ `a9f6c44`; `results/ideas/cef_tax_loss_january/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-15 · Result: a small pay-date bump exists in closed-end funds but the reinvestment mechanism's own tests fail; explore
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: the reinvestment plan agent's buying around a CEF's payment date; data: CRSP distributions and daily (2025-12-31), 72,439 events [S]
  - book 1.66 (t 8.41) at 71× turnover; +9.1bp per event (t 3.68); the mechanism's own tests fail (discount less premium funds −0.05) [S]
  - independent adversarial review, which re-ran the scripts: weaker than claimed; about +28bp over P−1..P since T+1 settlement, against a 19bp spread [S]
- source: `results/ideas/2026-11-16_cef_drip_paydate.md` @ `a9f6c44`; `results/ideas/cef_drip_paydate/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. EXPLORE: reopens as one settlement-aligned rule run forward. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-16 · Result: unit trusts' forced selling of closed-end funds into a termination date, and the rebound after, survive an adversarial review; promising
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: forced selling of CEFs by unit trusts into their mandatory termination date, and the rebound after; data: EDGAR 487 filings (First Trust, a one-in-three sample) and CRSP daily (2025-12-31), 24,623 events [S]
  - T−9..T −39.9bp (t −9.8); T+1..T+10 +33.2bp (t 7.8); pre-specified T+2..T+11 +14.9bp (t 3.7); dose-response by sale share; controls score nothing [S]
  - independent adversarial review, which re-ran the scripts: could not break it; the T-close entry was chosen after seeing the profile, and a day late keeps 13bp [S]
- source: `results/ideas/2026-11-16_uit_cef_flows.md` @ `a9f6c44`; `results/ideas/uit_cef_flows/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. PROMISING (EXPLORE, cleared): next a pre-specified T-close rule and a shadow book. Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-17 · Result: a soft group cap on the core book is no better than a plain size cut; set aside
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule, fixed before any return was read except where the card says otherwise: a soft cap on each group's net position in the core book, on the canonical harness; data: the desk's CEF panels (2026-10-14) [S]
  - uncapped 1.15 (t 4.20); a 25% flat cap 1.13 at lower gross; no cap beats a plain size cut [S]
  - independent adversarial review, which re-ran the scripts: holds; the muni evidence is one episode in 2026 [S]
- source: `results/ideas/2026-11-16_core_group_cap.md` @ `a9f6c44`; `results/ideas/core_group_cap/explore.py` @ `a9f6c44`; `results/IDEA_LEDGER.md` @ `a9f6c44`
- supports: §4
- status: current. SET ASIDE: no cap (team lead, 2026-11-18, leaves the core uncapped). Gross. The builder's run was cut off on 2026-11-16 and completed on 2026-11-18 by a second agent holding the written rule; figures are the agents' reports, not re-derived by the desk lead. The reviewer's own scripts were scratch files and are not in the repository

### E-2026-11-18-20 · Method: two unit-trust termination shadow books are written, on a rule fixed before any 2026 price was read and a calendar of 271 trusts built from every First Trust and Guggenheim prospectus since 2023-07
- kind: method
- era: ALPACA
- date: 2026-11-18
- figures:
  - the rule as written: a closed-end fund held by a terminating First Trust or Guggenheim closed-end trust, price $2 or more and 21-session dollar volume $100,000 or more read 10 sessions before T; decided after the close of T−1, bought at the close of T, sold at the close of T+3; long only; weights in proportion to the number of trusts, adding to 1, no fund above 10% [S]
  - the second book keeps events whose estimated sale is 5% or more of the fund's dollar volume over T−18..T−10, size from 24F-2NT notices filed more than 30 days before T [S]
  - forms 487 of the two sponsors filed 2023-07-01 to 2026-11-17: 2,374; read in full (15 or more mentions of "closed-end"): 426; trusts parsed 605; closed-end trusts 334; in the calendar (terminating 2026-01-02 to 2028-11-13) 271, First Trust 204 and Guggenheim 67; 6,876 trust-fund rows, 6,249 fund-events on 307 funds [V]
  - unparsed and listed by accession number: 7 trusts, all Guggenheim's Flaherty & Crumrine Preferred Portfolio; forms 24F-2NT parsed: 269, for 206 of 241 registrants [V]
  - the prospectus's own "CLOSED-END FUNDS" heading against the research's CRSP rule, on the 384 trusts the idea's crawl parsed from filings since 2023-07-01: the same answer on all 384 (195 closed-end, 189 not); local check on licensed rows, not stored [V]
  - terminations from 2026-11-19 to 2027-11-18: 101 trusts (First Trust 78, Guggenheim 23) on 64 dates, 2,276 fund-events on 249 funds; trusts by month from November 2026: 2, 12, 10, 7, 6, 11, 7, 9, 5, 5, 8, 12, 7 [V]
  - decisions in the next 252 sessions that hold anything: 151, median 30 funds, none under ten funds, so the 10% cap does not bind on the all-events book [V]
  - first price fetch (Yahoo, 2026-11-18, after the rule was committed): 153 of 167 funds near a termination date have prices to 2026-11-17; the 14 without cannot be held [V]
  - the first termination date ahead is 2026-11-20 (one trust, 30 funds, 29 with prices): decided 2026-11-19, bought at that close, if the commit is on the shadow branch by then [V]
- source: `shadow/signals/uit_termination.py` @ `96b05ff`; `shadow/universes/build_uit_terminations_v1.py` @ `96b05ff`; `shadow/universes/uit_terminations_v1.csv` @ `96b05ff`; `shadow/books/uit_termination.json` @ `96b05ff`; `shadow/books/uit_termination_big_sale.json` @ `96b05ff`; `results/ideas/2026-11-16_uit_cef_flows.md` @ `96b05ff`; `docs/REFERENCES.md` @ `96b05ff` (§12ut)
- supports: §4, §5
- status: current. SIMULATED books, not evidence of what trading earns; committed locally on branch shadow-uit, not pushed and not on the VM. The nightly run itself was not run on the laptop (it needs the Alpaca data key); the price fetch and both signal functions were run on real prices, weights only, no return read. The 98 trusts that terminated between 2026-01-02 and 2026-11-18 are the out-of-sample year and have not been scored

### E-2026-11-18-21 · A read-only promotion and ladder report for the event sleeves; the book file now states each sleeve's full size and family; three of the ladder's tests cannot be measured yet
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - `quantt/sleeves/promote.py` (`python3 -m quantt.sleeves.promote --shadow-state <dir> --events-state <dir>`) counts both rules of E-2026-11-18-04 from the two state directories and prints the one-line edit of the book file that is due; exit 0 agree, 30 a change is due, 31 unmeasured, 32 refused. It imports the standard library and `config.py` only and names no call that writes a file, which a test checks from source [V]
  - a clean session, as implemented and for the team lead to confirm: one row of the shadow book's `scores.csv` whose status is SCORED or FLAT and whose filling decision (`decisions/<prev>.json`) was written before 13:00 New York on that session; eligible when the latest 10 rows are all clean. A flat day with an on-time decision counts; the engine also writes FLAT when no on-time decision exists, so the status alone is not used [V]
  - the book file gains two required keys per sleeve, `full_capital_usd` and `family`: 132,000, 97,000, 52,000, 36,000, 105,000, 25,000 and 96,000 dollars in four families, the figures of E-2026-11-18-04; `capital_usd` is unchanged and is still the only size the runner trades (`run.py`, `net.py` and `ledger.py` are untouched) [V]
  - the report refuses, naming the sleeve, a `capital_usd` that is not its full size x 0.25, 0.5 or 1; all 7 sleeves in the released file read as a quarter [V]
  - not measurable, and reported as UNMEASURED: the 20-to-59 stage ("if fills track the shadow book" has no written definition; the report prints paper and shadow P&L on the same sessions and their difference, with no pass or fail) and the stage from 60 sessions (no sigma is recorded for any sleeve, and `sleeve_scores.csv` does not record the capital each session traded at) [V]
  - run on the laptop on 2026-11-18 against the copy of the VM's 2026-11-17 scoreboard, which holds no state files, and no events state: all 7 shadow records and all 7 sleeve verdicts UNMEASURED, each naming the missing path, exit 31. The report has not been run against real state [V]
  - on that 2026-11-17 scoreboard the most sessions any shadow book had was 5 (scored plus flat), so no book can have had 10 clean sessions then; whether each was on time cannot be read from a scoreboard [S]
  - `.claude/skills/paper/SKILL.md` told agents to refuse "anything under `quantt/`" for a new sleeve; it now refuses a new account, a book config under `ops/books/` and a scheduler entry, and sends a sleeve in the events account through the report and a one-file PR [V]
- source: `quantt/sleeves/promote.py` @ `99cbae4`; `quantt/sleeves/tests/test_promote.py` @ `99cbae4`; `quantt/sleeves/config.py` @ `99cbae4`; `ops/sleeves/events_sleeves.json` @ `99cbae4`; `quantt/sleeves/deploy/README.md` @ `99cbae4` ("Promotion and the ladder"); `.claude/skills/paper/SKILL.md` @ `99cbae4`
- supports: §5
- status: current, on branch `sleeve-promotion`, not merged and not released. Open for the team lead: whether a flat day with an on-time decision is a clean session; what "fills track the shadow book" means; which sigma the 60-session test uses (the backtest volatilities in `_note_sleeves` are the only candidate on record) and at what capital; whether a sleeve that has traded is demoted by a later unclean shadow day (the report does not)

### E-2026-11-18-22 · Result: a hold-off after a distribution cut lowers the return of both live closed-end-fund books; no change to either
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - asked because E-2026-11-18-11 found funds keep falling after a cut, and a discount-reversion book might buy that; tested on the canonical harness with that card's event definition, rule fixed before any return was read: no new long, or flat, for 20 or 60 sessions after the cut is known [S]
  - events: 38 cuts on 10 of the core's 13 funds since 2013-06-25 (2.9 a year, none after 2023-03-02); 235 cuts on 58 of the C4 z book's 74 funds since 2005 (10.9 a year); panels end core 2026-10-14, families 2026-10-09, CRSP events 2025-12-31 [S]
  - the books do buy: position change from K-3 to K+5 is +4.1% of capital on the core (t 2.3) and +0.8% on C4 (t 3.5), against about zero at unchanged declarations; book P&L in the cut fund per event is +11bp and +17bp of capital at 20 and 60 sessions on the core (t 0.7, 0.8) [S]
  - against the unchanged book, gross Sharpe: core 1.15, no new long 1.04 (20) and 0.91 (60, -140bp a year, t -2.2), flat 1.11 and 1.08; C4 1.34, no new long 1.34 and 1.24, flat 1.32 and 1.25; turnover moves 3.2% at most [S]
  - placebo dates, 200 draws each: no variant beats them; no new long on the core is worse than 98.5% to 100% of draws; the 60-session rules are negative in every era with events on both books [S]
- source: `results/ideas/2026-11-18_core_dist_cut_filter.md` @ `c85dd8e`; `results/ideas/core_dist_cut_filter/explore.py` @ `c85dd8e`; `results/IDEA_LEDGER.md` @ `c85dd8e`
- supports: §4
- status: current. Set aside: no spec change. One agent's run, not independently reviewed. Not done: the deployed C4 blend (only the z book could be driven), C4 on total returns, cuts after 2025-12-31

### E-2026-11-18-23 · Result: the shadow runner's nightly loop now contains one book's exception, so a faulty book cannot leave the books after it without a decision
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - before: `engine.decide` turned a book's own Unmeasured into a status, but any other exception from a signal left `nightly.run`'s loop, and every later book got no decision that night [V]
  - now the broken book is printed with its exception, the run exits 3 as it does for UNMEASURED, nothing is decided for that book, and the remaining books decide; one new test, which fails on `b2df5e5` [V]
  - made the same day two unit-trust books joined the branch, taking the list to eleven books [V]
- source: `shadow/nightly.py` @ `9c4409c`; `shadow/tests/test_nightly.py` @ `9c4409c`
- supports: §5
- status: current. On branch mission-work; reaches the VM's shadow runner when the branch `shadow` is next pushed

### E-2026-11-18-24 · Ruling: a clean session is any on-time day, ten in a row; fills track means paper within twice the modelled fill cost; the 60-session sigma is each sleeve's backtest volatility. Neither ladder test can be decided yet: the capital a sleeve traded at each session is not recorded
- kind: ruling
- era: ALPACA
- date: 2026-11-18
- figures:
  - the team lead's answers to the three points E-2026-11-18-21 left open: clean session "Any on-time day, ten in a row"; fills track "Paper within 2x modelled gap"; sigma "Each sleeve's backtest vol", scaled to the capital the sleeve traded at [V]
  - the clean-session rule is what the report already counted; only its wording changed, from a reading to be confirmed to a ruling [V]
  - the book file gains a required key per sleeve, `backtest_vol_annual`: 0.042, 0.057, 0.107, 0.154, 0.053, 0.053 and 0.117 for cef_exdate_after, cef_exdate_before_after, units_exdate_after, units_exdate_before_after, specdiv_wait, specdiv_wait_small and pead_small_long: gross backtest daily volatility annualised, 2000-06-01 to 2025-12-23, the allocation run of E-2026-11-18-04, copied from the percentages already in `_note_sleeves` and not re-derived [S]
  - sigma x sqrt(T) in dollars is computed as backtest_vol_annual / sqrt(252) x the root of the summed squares of the capital traded at on each position session; full above -1 of these, stopped below -2, a half between (`sigma_verdict`, tested; for 60 sessions at 10,000 dollars and 10% a year the band is 487.95 dollars, a synthetic check of the arithmetic) [V]
  - fills track is computed as: shortfall = shadow P&L less paper P&L over every session from the sleeve's first position on that both measured; allowance = 2 x modelled_fill_cost_bp / 10,000 x the dollars the sleeve traded on them, read from the bookings in each session's `verify.json`, fills and crosses alike; pass if the shortfall is no more than the allowance (`track_verdict`, tested) [V]
  - `modelled_fill_cost_bp` is an optional per-sleeve key, absent for all 7 sleeves: the shadow engine assumes no cost and no idea card or shadow book file records a modelled cost in a form a program can read; absent is reported as UNMEASURED and never read as zero [V]
  - what the cards would support, for the team lead to set: special dividends, measured closing spread, median 0.27% for the small-name band (100,000 to 5,000,000 dollars a day), 0.14% at 1,000,000 to 5,000,000 and 0.05% above; earnings drift, the 5 / 15 / 30bp grid only; closed-end fund ex-date, "the same order as a round trip through a closed-end fund's spread" against 20 to 30bp an event, no measurement; units, nothing [S]
  - neither verdict can be reached from what the runner records: `sleeve_scores.csv` has no per-session capital column and `plan.json` holds share targets, not the capital they were sized from. Both stay UNMEASURED naming that column, with or without the cost key; the report shows a labelled what-if at today's `capital_usd` for the fills-track test only. `run.py` was not changed [V]
- source: `quantt/sleeves/promote.py` @ `beefe1f`; `quantt/sleeves/tests/test_promote.py` @ `beefe1f`; `quantt/sleeves/config.py` @ `beefe1f`; `ops/sleeves/events_sleeves.json` @ `beefe1f`; `quantt/sleeves/deploy/README.md` @ `beefe1f` (open items, and the table of what each card supports); `docs/SYSTEM.md` @ `beefe1f` (section 5, the block dated 2026-11-16 and 2026-11-18)
- supports: §5
- status: current, on branch `sleeve-promotion`, not merged and not released. Open: a per-session `capital_usd` column in `sleeve_scores.csv`, a change to the order path that needs its own PR and release before the first sleeve reaches 20 position sessions; the team lead's `modelled_fill_cost_bp` for each sleeve; whether a cross inside the account counts as dollars traded (the report counts it); the backtest volatilities are from one unreviewed run

### E-2026-11-18-25 · Method: `ops.prod_state` and `ops.orient` read every book on the VM (C4 beside the core) in the one ssh call
- kind: method
- era: ALPACA
- date: 2026-11-18
- figures:
  - the team lead asked on 2026-11-18, about 10:15 New York: "make the c4 reachable as easily as everything else". Until then `ops.prod_state` read the core only; C4's newest figure in reach of the laptop was the repo's copy, last row 2026-11-06 ($100,007.79), seven sessions old [V]
  - the core's remote script is byte-identical to main's at 8cac532 (compared in the session; `TestOtherBooks` pins it); each other book in `install_vm.VM_BOOKS` adds its own script with keys prefixed `<book>.` to the same call [V]
  - first read, 2026-11-18 about 10:18 New York, from `quantt-vm:/home/quantt/quantt_state/c4/eod_equity.csv`: C4 official cumulative -$360.50 over 35 sessions, the 2026-09-29 close ($100,000.00) to the 2026-11-17 close ($99,639.50); high-water mark $101,233.72 at the 2026-11-05 close [V]
  - the same read for the core: -$204.54 over 36 sessions, to $99,795.46 at the 2026-11-17 close; the same figures as Alpaca's end-of-day history fetched directly on the laptop that morning [V]
  - a defect found and fixed in the same change: `_systemd_scheduled` read every book against the core's session timer, so an armed C4 printed "whether the scheduler fires it is UNMEASURED" [V]
  - `python3 -m pytest ops/tests` exit 0 [V]
- source: `ops/prod_state.py` @ `dd5a885`; `ops/orient.py` @ `dd5a885`; `ops/tests/test_prod_state.py` @ `dd5a885`; `ops/tests/test_orient.py` @ `dd5a885` (branch `ops-prod-state-books`)
- supports: §5
- status: on branch `ops-prod-state-books`, committed locally, not pushed, not merged, installed nowhere (the reader runs on the laptop; nothing on the VM changes)

### E-2026-11-18-26 · Result: why the two paper books are below $100,000 at the 2026-11-17 close, and why C4 sends few orders
- kind: result
- era: ALPACA
- date: 2026-11-18
- figures:
  - core, attributed from Alpaca's own records read on 2026-11-18 (568 fills from `/v2/account/activities/FILL`, raw daily SIP closes from `/v2/stocks/bars`): holding P&L +$592.57, fills against the same day's close -$785.10, CAT fees -$12.01 (61 FEE rows), total -$204.54, equal to the official end-of-day record to the cent [V]
  - core, the holding P&L by side: positions held long -$2,199.52, positions held short +$2,792.09; the equal-weight return of the 13 names from the 2026-09-29 close was negative in the 2026-11-02 to 2026-11-17 window (-2.73%) [V]
  - core, by name: the two municipal funds lost $3,105.68 between them (short from 2026-09-30 while they rose, covered 2026-11-03 and 2026-11-04, long from 2026-11-06 while they fell, flat on 2026-11-16); the other eleven names made +$2,913.15 [V]
  - core, by window: +$1,476.76 to the 2026-10-12 peak; -$2,688.21 from 2026-10-13 to 2026-10-19; +$235.47 to 2026-10-30; +$783.45 from 2026-11-02 to 2026-11-17 [V]
  - core, execution: $1,096,900 traded in 36 sessions, every fill between 15:50 and 15:59 New York; -$785.10 against the close is 7.2bp of traded notional [V]
  - Alpaca paper DID charge fees on this account: 61 CAT fee rows, $12.01. `CLAUDE.md` landmine 1 says paper charges no regulatory fees [V: docs]; the account's activity record disagrees, and the record is what was measured [V]
  - C4, official: -$360.50 at the 2026-11-17 close, eleven trading sessions from 2026-11-03. Not attributed by name: its account keys and plan are on the VM only [V]
  - distributions paper never paid or charged (dist-adjusted minus auction-marked, sessions where both exist): core +$49.32 over 28 sessions to 2026-11-13; C4 +$328.07 over 9 sessions to 2026-11-13 [V]
  - C4's plan for 2026-11-18, by the new `plan shape` reading: 74 names, of which 49 `illiquid` (under the spec's `min_adv_usd`), 7 `no discount today` (NAV-repeat mask), 1 below the minimum weight, and 17 held (7 long, 10 short), all 17 `band hold`; 0 orders; gross $122,196.86 = 1.23x the plan's equity [V]
  - the core's plan for the same day: 13 names, 12 re-targeted (`cef discount`), none on a band hold, 10 orders; gross $166,226.76 = 1.67x [V]
- source: `ops/prod_state.py` @ `8c87afd` (`plan_shape`, branch `ops-prod-state-books`); the attribution script is session scratch, not in the repo; Alpaca paper account `cef`, read-only, 2026-11-18
- supports: §5
- status: current as measured on 2026-11-18. A result about 36 sessions of one account; not a test of the strategy

### E-2026-11-18-27 · Ruling and result: the close is modelled for the investor view; at the closing-auction print the core is +$592.57 and C4 -$237.79 to the 2026-11-17 close
- kind: ruling
- era: ALPACA
- date: 2026-11-18
- figures:
  - the team lead, 2026-11-18: "on a real account we would get close, so we should model closing for showing investors" [V]
  - the measure is the runner's own `auction_hold_pnl_usd` (`quantt/session/score.py` (b), first term): the book held into the close, marked official auction print to auction print, as if every fill had printed in the auction. MODELLED, gross: no borrow, no distributions, no fees, no allowance for our orders moving the auction. The official record stays Alpaca's end-of-day history (team lead 2026-10-19) [V]
  - core, 36 sessions from the 2026-09-29 close: modelled +$592.57 against official -$204.54. Annualised sd of the modelled daily P&L on $100,000: 7.13% [V]
  - the core's score file on the VM has no row for 2026-09-30, 10-01, 10-02 and 10-06 (the laptop ran those sessions); those four days are from raw SIP daily closes and the account's fills, read on 2026-11-18. On the 32 sessions the runner scored, that second method gives -$143.74 and the runner -$143.74, with no daily difference above $0.005 [V]
  - C4, 11 sessions from 2026-11-03: modelled -$237.79 against official -$360.50 [V]
  - the two accounts together, each on $100,000: modelled +$354.78 against official -$565.04 (a sum of two books' dollars, shown for scale; the books are separate accounts) [V]
  - NOT in the modelled figure: the distributions paper never paid (measured, to 2026-11-13: core +$49.32, C4 +$328.07, E-2026-11-18-26) and the borrow a live account pays on its shorts (unmeasured) [V]
  - `ops.orient` PNL now prints an `at-close` column and a "modelled at the close" line per book, with the official sum on the same sessions beside it; scores.csv is read whole for that sum [V]
- source: `ops/orient.py` @ `9d49a98` (`close_model`); `ops/prod_state.py` @ `9d49a98` (`PNL_FILES`; branch `ops-prod-state-books`); `quantt-vm:/home/quantt/quantt_state/{cef,c4}/scores.csv` and `eod_equity.csv`, read 2026-11-18
- supports: §5
- status: current. 36 and 11 sessions: a description of what happened, not evidence of an edge

### E-2026-11-18-28 · Rulings and results: the investor headline is the net modelled view (core +$506.21); the core's gross cap is why its band never holds; C4's volume filter measured; the shadow books join the reader
- kind: ruling
- era: ALPACA
- date: 2026-11-18
- figures:
  - the team lead, 2026-11-18, by question: the investor headline is the NET modelled view (closing-auction fills, plus the distributions paper never paid, minus a fetched borrow cost); the core's churn is investigated before any change; C4's volume filter is measured and nothing changes; the VM's ssh rule stays open to any address as it is; C4's by-name attribution comes from one read-only script the team lead runs; the shadow books join the reader; PR #87 is merged after this round [V]
  - core, 36 sessions to the 2026-11-17 close: modelled close +$592.57, distributions +$49.33, borrow -$135.68, NET +$506.21 against official -$204.54. Annualised sd of the net daily P&L on $100,000: 6.64% [V]
  - the distributions figure: 24 cash dividends on held names, +$1,526.82 received on longs and -$1,477.50 paid on shorts, from Alpaca's corporate-actions endpoint and the position at the close before each ex-date. The runner's own figure on the 29 sessions both cover is +$49.32, the same five days to the cent [V]
  - the borrow figure: each close's short market value x 1.02 x fee rate / 360 x calendar days (the formula in `docs/REFERENCES.md` 12l), at IBKR's indicative fee rates in the public shortstock file stamped `#BOF|2026.11.18|17:16:53`, between 0.45% and 2.13% a year on the 13 names, 1.41% blended on an average short book of $66,144. TODAY'S rates applied to every day back to 2026-09-29: no fee history covers the period (the repo's FEE_RATE panel ends 2026-09-09). The file as fetched is verified; the rates on the earlier days are not [U]
  - under Alpaca's own live fee schedule (easy-to-borrow free, `docs/REFERENCES.md` 12l) the borrow is $0 on easy-to-borrow names and the net is +$641.90 before any hard-to-borrow fee, which Alpaca does not publish per name. The schedule is verified; the hard-to-borrow cost is not [U]
  - why the core's band holds nothing: the sleeve turns every band HOLD into a trade on any day its gross cap scales the book (`src/deploy/sleeves/cef_discount.py`, "THE BAND'S HOLDS BECOME TRADES WHEN THIS BINDS"). The core's plan for 2026-11-18 carries the cap's mark on all 13 names; C4's carries it on none [V]
  - consistent with it: $558,927 traded in the 24 sessions to 2026-10-30 and $537,973 in the 12 from 2026-11-02, when the sizing multiplier went to 1.13 and then 1.30; fills against the close cost -$308.71 in the first window and -$476.39 in the second [V]
  - C4's volume filter, by the sleeve's own rule (mean of close x volume over 63 sessions) on Alpaca SIP daily bars to 2026-11-17: 19 of 74 names at or above the spec's $3.0M; 33 at $2.0M; 45 at $1.5M; 58 at $1.0M; 66 at $0.5M. Median $1.91M. The runner's own plan for 2026-11-18, on its own panel, passes 25 (74 less 49 `illiquid`). The two counts are from different volume sources and are both reported; the runner's is what the book trades on [V]
  - a $10,000 position (10% of C4's equity) is under 1% of a day's volume on 58 of the 74 names and at most 6.4% on the thinnest [V]
  - shadow books, first read through `ops.prod_state` (SIMULATED, each on its own $1,000,000 notional, sums over SCORED sessions to 2026-11-17): cef_exdate_after -$8,419.64 price-only (-$3,249.44 total return, 4 scored); cef_exdate_before_after +$68.04 (4); units_exdate_after +$21,200.13 (+$24,480.85 total return, 2); units_exdate_before_after +$7,978.98 (1); month_end_ief and spinoff_first_week flat on every session so far [V]
- source: `ops/prod_state.py` @ `fc0232b` (`plan_shape`, `SHADOW_SCRIPT`); `ops/orient.py` @ `fc0232b` (branch `ops-prod-state-books`); `src/deploy/sleeves/cef_discount.py` @ `fc0232b`; `https://www.interactivebrokers.com/shortstock/usa.txt`, fetched 2026-11-18; Alpaca paper account `cef`, read-only; the attribution and net-view scripts are session scratch, not in the repo
- supports: §5
- status: current. C4's net view and by-name attribution wait on the team lead's run of the read-only VM script. One to four scored sessions say nothing about a shadow book

### E-2026-11-19-01 · Ruling: the events runner records the capital each sleeve was sized from, each sleeve has a modelled fill cost, and only market fills earn the allowance; both ladder tests are now computed
- kind: ruling
- era: ALPACA
- date: 2026-11-19
- figures:
  - the team lead's answers: the capital column "Yes, add it now"; the modelled cost "Card figures where measured, 15bp elsewhere"; netted trades "No, only real fills" [V]
  - runner: PLAN writes each sleeve's `capital_usd` (the config value its targets were sized from) into `plan.json`, inside `record_sha`; VERIFY copies it to a new last column of `sleeve_scores.csv`; an empty cell for the book row and for a sleeve the plan did not list. Nothing in planning, netting, the gates, the send or the ledger changed. Two new tests fail on `4ad01d0` [V]
  - book file: `modelled_fill_cost_bp` 13.5 for specdiv_wait_small and 7 for specdiv_wait, half the closing spreads measured on their card (0.27% and 0.14%); 15 for the other five, an assumption [S]
  - report: the shadow book's P&L is put in the sleeve's dollars session by session with the capital carried into that session; the allowance is 2 x the modelled cost on market fills only; 20 to 59 position sessions now end in PASS (a half) or FAIL (a quarter) and 60 on in full, half or stopped. On synthetic state: a $125 shortfall on $12,500 of fills passes at 50bp and fails at 49bp; a sleeve whose trades were all crossed fails at any cost; at $20,000 and 10% a year over 60 sessions the band is $975.90 [V]
  - an empty capital cell, a missing booked `verify.json` or a shadow decision with no notional leaves the verdict UNMEASURED, naming the date or file; nothing is read from today's book file in its place [V]
- source: `quantt/sleeves/run.py` @ `ea26621` (`SCORES_COLUMNS`, `score_rows`); `quantt/sleeves/promote.py` @ `ea26621`; `ops/sleeves/events_sleeves.json` @ `ea26621`; `docs/SYSTEM.md` @ `ea26621` (section 5); `results/ideas/2026-11-15_special_dividends.md` @ `ea26621`
- supports: §5
- status: current, not released; the events runner has never been installed, so no score file exists yet. The 15bp figures are an assumption to be replaced by each sleeve's own paper fills against the closing print. The promotion agent's run was cut off by a usage limit after it had written the runner's two tests; the rest was written and tested in the main session

### E-2026-11-19-02 · Ruling: the P&L and risk reports move to the morning after the session, because Alpaca publishes the end-of-day point in the small hours and the evening runs reported the day before
- kind: ruling
- era: ALPACA
- date: 2026-11-19
- figures:
  - first night of the report jobs on release-20261116-1 (2026-11-18): all six ran and exited 0; both pnl reports were titled "READ AT THE CLOSE OF 2026-11-17, NOT 2026-11-18", status PARTIAL, and both risk reports' drawdown blocks read UNMEASURED on the 2026-11-17 row [V]
  - when the point arrives: the core collector's run failed at 03:10 New York and the next finished at 03:40 on 2026-11-19, and `eod_equity.csv`'s read time is 08:40 UTC (03:40 New York) on the rows for 2026-11-16, -17 and -18: three nights, no exception [V]
  - the same wait is why each collector unit shows failed from the 17:10 run to the 03:10 run every night, about twenty times [V]
  - official P&L for 2026-11-18, read on 2026-11-19: core +77.39 USD to 99,872.85; C4 -550.40 USD to 99,089.10 [V]
  - the team lead's answer: "Move both to ~05:15-05:50 ET" [V]
  - built: pnl at 05:15 (core) and 05:20 (C4), risk at 05:45 and 05:50, Tuesday to Saturday; data QA unchanged at 21:45 and 21:50 on session days. The reports already choose the previous session before 16:45, so no report script's logic changed. The morning kinds have their own timer template; the installer's value check was not widened [V]
- source: `quantt/deploy/install_vm.py` @ `5092b4b` (`REPORT_SCHEDULE`, `REPORT_WEEKDAYS`); `quantt/deploy/templates/systemd/quantt-report-morning.timer.tmpl` @ `5092b4b`; `quantt/deploy/tests/test_install_vm_reports.py` @ `5092b4b`; `docs/RUNBOOK.md` @ `5092b4b` (8.11, 8.12)
- supports: §1, §5
- status: current, not released: the VM still runs the evening times until the next release is installed with `--reports`. Alpaca documents no publication time; three nights is the whole evidence, and a later point would show in the report's title as it did on 2026-11-18. Many notes inside `pnl_report.py` and `risk_daily.py` still describe the 20:30 and 22:15 runs they were written for

### E-2026-11-19-03 · Result: the VM was rebooted for its pending kernel and libc updates; both books came back armed exactly as before, and that night's decide was waiting on late NAVs before and after
- kind: result
- era: ALPACA
- date: 2026-11-19
- figures:
  - the team lead's ruling by question prompt on 2026-11-19: reboot "Tonight after 22:30 ET"; the agent runs VM upkeep itself [V]
  - before, read 22:47 to 23:00 New York: up 42 days; `/var/run/reboot-required` present since 2026-11-14 (libc6, linux-image 7.0.0-1014 and 7.0.0-1017); clone at release-20261119-1; no systemd job running; core and C4 each DRY_RUN=0 with AUTO_ARMED present; 13 quantt timers enabled [V]
  - the reboot was sent at 23:01:00 New York, 40 seconds after the 23:00 decide slot ended; ssh answered again by 23:01:28 on kernel 7.0.0-1017-azure [V]
  - after, read 23:01:34: systemd state `running` with no failed unit; all 13 timers waiting again (collect 23:10, session 23:30, P&L 05:15 and 05:20, risk 05:45 and 05:50, shadow 07:20); the core, C4 and shadow key services active with their key files present (existence only, never read); core and C4 each DRY_RUN=0 with AUTO_ARMED present; `/var/run/reboot-required` gone; `python3 -m ops.prod_state` measures both books ARMED at release-20261119-1 [V]
  - the session for 2026-11-20 was not decided for either book before or after: the decide slots of 22:00, 22:30 and 23:00 each exited 11 on the missing-NAV hold, the core for 4 of 13 funds (BIT, DSL, PDI, PDO) and C4 for 24 funds whose newest NAV was dated 2026-11-18; each book's `plan.json` (status refused) and `runs` folder were unchanged by the reboot [V]
  - Yahoo's chart feed, fetched from the laptop at 22:50 New York, had no 2026-11-19 value for XBITX, XDSLX, XPDIX or XPDOX, so the lateness is at the source [V]
  - the core's eleven sessions before this one were each decided at 22:00 the evening before [V]
- source: `docs/RUNBOOK.md` @ `d4d80cb` (section 8); `quantt/session/run.py` @ `f1ba445` (exit 11 is REFUSED); the readings are ssh output of this session, not in the repo
- supports: §5
- status: current. Whether the 2026-11-20 session was decided later that night or held the late funds at their shares from the final check is not measured here. The alert-settings unit, the one failed unit before the reboot, had not run again when the after reading was taken

### E-2026-11-19-04 · Ruling: the ten-session rule is waived for the seven event sleeves; they trade in a third paper account the team lead opens; the core's cap and the risk target are backtested before any change
- kind: ruling
- era: ALPACA
- date: 2026-11-19
- figures:
  - the team lead's answers, by question prompt: the ten clean sessions "waive it, i think deploying is better and we can adjust as eneded"; the events account "Try a third paper account (Recommended)"; the core's cap "Backtest the options first (Recommended)"; the risk target "Measure first, then decide (Recommended)"; the open pull requests "I take over everything" [V]
  - shadow sessions at the 2026-11-18 close, scored plus flat: cef_exdate_after 6, cef_exdate_before_after 6, units_exdate_after 5, units_exdate_before_after 5, pead_small_long 1, specdiv_wait 1, specdiv_wait_small 1; none had ten [V]
  - the core's plan for 2026-11-19 carries the gross cap's mark on all 13 names with a scale factor of 0.8207: the signal asked for about 2.19x gross (1.80 / 0.8207) and the cap took it to 1.80x. The multiplier is 1.30, so about 1.07 of it is delivered (1.30 x 0.8207) [V]
  - the combiner refuses a budgeted sleeve whose spec sets `sizing_multiplier` or `level_signal`; the core's spec sets the first and C4's sets both, so C4 cannot be netted into the core's account as deployed [V]
  - the live path on main is the installed tag's: `git diff release-20261116-1 origin/main -- quantt src ops/specs ops/books` is empty at bf0446a [V]
  - no code changes with the waiver: all seven sleeves are already `enabled` at a quarter of their full size in the book file, and the promotion report is read-only [V]
- source: `docs/SYSTEM.md` @ `4f5eb83` (section 5, the block dated 2026-11-19, added in the commit that carries this entry); `ops/sleeves/events_sleeves.json` @ `4f5eb83`; `quantt/session/combine.py` @ `4f5eb83`; `ops/prod_state.py` @ `4f5eb83`
- supports: §5
- status: current. Nothing is installed or armed for the events book: it waits on the account and its two vault secrets (the team lead), a release that holds `quantt/sleeves/`, and its installer's first run

### E-2026-11-19-05 · Result: a stale-NAV gate that needs no second source costs more than the stale NAVs do; the core's gate stays in report mode
- kind: result
- era: ALPACA
- date: 2026-11-19
- figures:
  - the VM's 38 core plans: the stale-NAV gate runs in `report` mode on every one; no name was held and no decide deferred; from 2026-10-21 to 2026-11-19 (21 plans) every CEFConnect read was an error and 111 of 273 name-days had a NAV dated D equal to the cent to the previous NAV [V]
  - on the desk's panel (NAV to 2026-10-14) 18.8% of name-days repeat genuinely, so about 21.8% of name-days are assumed stale; an inference from two shares, not a count of confirmed stale rows [V]
  - canonical harness, 2013-06-25 to 2026-10-14, gross: every NAV current 1.15 (t 4.20); 21.8% of name-days stale at random 1.108 (5th to 95th percentile of 200 draws 0.984 to 1.208), 7.41% a year against 7.60%; every NAV a session old 1.03 [V]
  - the hold rule: no trade on a genuine repeat alone 1.07; stale and genuine repeats both held 0.990 (0.910 to 1.075); against deciding on stale NAVs -0.118 of Sharpe (-0.239 to +0.008) and -0.70% a year (-1.39% to +0.05%) [V]
  - the team lead had chosen "gate without a second source"; the measured answer is that the only such rule, holding, loses about 0.7% a year to remove a cost of about 0.2% [V]
- source: `results/ideas/2026-11-19_nav_stale_gate.md` @ `1f27318`; `results/ideas/nav_stale_gate/explore.py` @ `1f27318`; `quantt/session/nav_gate.py` @ `1f27318`
- supports: §1, §4
- status: current. Set aside: nothing built, no spec change. Staleness is drawn at random; if stale copies sit on large NAV moves the cost is higher. One run, not independently reviewed

### E-2026-11-19-06 · Result: stale NAV copies on the core's funds are ordinary lateness, not big-move days; a quarter of fund-days are decided on one, at about 0.26% a year
- kind: result
- era: ALPACA
- date: 2026-11-19
- figures:
  - asked by the team lead ("Test the caveat first") after E-2026-11-19-05, which drew stale days at random [V]
  - 325 fund-days checked by the VM's gate (as-of 2026-10-14 to 2026-11-18) against Yahoo's NAV for the same dates fetched on 2026-11-19: 81 confirmed stale copies (24.9%), 45 genuine repeats (13.8%), 199 fresh; 3 non-repeats were also revised later [V]
  - true one-session NAV move, mean and median absolute: fresh 37.0bp and 23.9bp; confirmed stale 30.9bp and 23.7bp; within the same session stale less fresh is -0.45bp (t -0.12, 21 sessions); of the largest tenth of moves 21% were stale against 25% overall [V]
  - the cost with stale days drawn by the measured share in each move quintile, 200 draws on the canonical harness to 2026-10-14: Sharpe 1.097 (0.976 to 1.185) and 7.34% a year against 1.152 and 7.60% with every NAV current [V]
- source: `results/ideas/nav_stale_gate/checks.py` @ `1cd5351`; `results/ideas/2026-11-19_nav_stale_gate.md` @ `1cd5351`; `scripts/cef/fetch_daily.py` @ `1cd5351` (the X<TICKER>X NAV symbol the check fetches)
- supports: §1, §4
- status: current. E-2026-11-19-05's conclusion stands: no hold gate. A confirmed stale copy is a lower bound (a row Yahoo never corrected looks genuine); 21 sessions; one run, not independently reviewed. The VM's check rows and the fetched NAVs are outside the repository in `~/quantt_research/nav_stale_gate/`

### E-2026-11-19-07 · Result: one read-only page now shows every paper account together; on its first run the two accounts are down 1,038 USD combined
- kind: result
- era: ALPACA
- date: 2026-11-19
- figures:
  - built at the team lead's choice ("P&L and risk by book, one page"): `python3 -m ops.daily_page` reads, over one ssh call, each account's `eod_equity.csv` and newest risk report and the shadow scoreboard; no broker call, no key, no order code (a test pins the remote script to cat, test and ls, and the module's imports) [V]
  - first run, 2026-11-19: core official equity 99,872.85 USD at the 2026-11-18 close (+77.39 that session, -127.15 over 37 sessions, 1.58% below its high-water mark of 2026-10-12); C4 99,089.10 USD (-550.40, -910.90 over 36 sessions, 2.12% below its mark of 2026-11-05) [V]
  - the two accounts summed over the 36 sessions both have an official row for: 198,961.95 USD, -473.01 on 2026-11-18, -1,038.03 to date, 1.25% below the combined high-water mark of 2026-10-12 [V]
  - both risk reports read WATCH; neither names an ACT line; each could not measure its attribution, factor-exposure and stops blocks that night (the first two for the timing reason of E-2026-11-19-02) [V]
  - thirteen tests on synthetic replies: an account a session behind is named and the combined line stops there; an unreadable file is UNMEASURED for that book only; a malformed equity file is refused by name [V]
- source: `ops/daily_page.py` @ `d4d80cb`; `ops/tests/test_daily_page.py` @ `d4d80cb`; `docs/RUNBOOK.md` @ `d4d80cb` (8.6)
- supports: §1, §5
- status: current. It runs from the laptop on demand; nothing schedules it. The page holds no limit of its own, and the combined drawdown is judged against nothing: there is no combined risk budget (team lead, 2026-11-18). Combined factor exposure is not in this version

### E-2026-11-19-08 · Rulings and results: the core's cap stays as it is after a backtest of four variants; an all-equal-z session holds and says so; the review of the installed release found no order-path defect; the events waiver is a key in the book file
- kind: ruling
- era: ALPACA
- date: 2026-11-19
- figures:
  - the team lead's answers, by question prompt: the core's cap "Leave it as it is (Recommended)"; the vol fallback "Stop and name it (Recommended)", then, once the replay showed when it fires, "Hold, but say so (Recommended)"; the release steps "You prepare, I run them (Recommended)"; pushing the integration branch "Yes, push it (Recommended)" [V]
  - an independent read-only review of the live path at release-20261116-1 (the sleeve, decide and score read in full; run, gate, verify, collect and dist_score in part): no defect that double-sends, sizes on a wrong denominator or mis-states P&L. Confirmed by running code: with `min_trade_usd` 0 a cap-scaled day orders every held name. Latent: `max_nav_age_bd` cannot fire under the band; the vol scalar's `else 1.0`; `ops/books/*.json` `limits.*` are read by no code [S]
  - the cap backtest, canonical harness (`band_frontier.build_targets`, `band_gross_capped`, `evaluate`, shift(2)), price-only gross, 2013-06-25 to 2026-10-14, panels to 2026-10-14: deployed (x1.30, cap 1.80) 6.85% a year, vol 5.36%, Sharpe 1.28, turnover 31.7; band after the cap 6.32%, 5.30%, 1.19, 26.1; cap 2.00 6.91%, 5.53%, 1.25; cap 2.20 6.99%, 5.67%, 1.23; x1.00 5.41%; x1.13 6.03%; no cap 7.04% [S]
  - the same run at 5 / 15 / 30bp a trade, the real-money view: deployed 5.26 / 2.09 / -2.67; band after the cap 5.02 / 2.41 / -1.50. The ranking flips between 5bp and 15bp [S]
  - its reproduction check on the fit-cut panel (to 2022-12-30) against `results/cef/prereg_voltarget/flatten_exact_output_2026-11-02.txt`: x1.30 3.78% / 0.81 / 8.39% max drawdown / 1.343 gross when held, against the recorded 3.78% / 0.805 / 8.39% / 1.343 [S]
  - in the backtest the cap binds on 30.7% of held days over the whole period and 50.8% from 2023; over the panel's last 60 full sessions the target gross x 1.30 has a median of 2.23 and is above 1.80 on 98.3% of them [S]
  - the real-panel replay of the changed sleeve, the core's spec, 750 sessions (2023-10-18 to 2026-10-14): no session raises; the trailing vol is positive on all 749 sessions that reach it (minimum 0.0159); the 750th, 2025-04-07, is the explicit hold (every eligible z at -4.00 on 7 names) [V]
  - on that day, from a held book of five names, the released sleeve and the changed one return the same five share counts; from a flat book on an opening session the released sleeve returns seven SHORT targets with NaN weights and the changed one opens nothing [V]
  - `ops/sleeves/events_sleeves.json` gains `promotion_waived: true` on all seven sleeves (optional, may only be true, read by `promote.py` only); `capital_usd`, `enabled` and every limit are unchanged [V]
  - the vault holds secrets named `alpaca-events-key-id` and `alpaca-events-secret-key`, both enabled (names and the enabled flag read on 2026-11-19; no value read; whether the keys authenticate and the account's balance are not measured) [V]
- source: `src/deploy/sleeves/cef_discount.py` @ `860d5f3` (the cap block as reviewed; the change is in the commit that carries this entry); `scripts/cef/band_frontier.py` @ `860d5f3`; `quantt/sleeves/config.py` @ `860d5f3`; `quantt/sleeves/promote.py` @ `860d5f3`; `ops/sleeves/events_sleeves.json` @ `860d5f3`; `docs/SYSTEM.md` @ `860d5f3` (section 5, 2026-11-19); the backtest, review and replay scripts are session scratch, not in the repo
- supports: §5
- status: current, on branch `events-runner-main`, not merged, tagged or installed. The backtest and the review are each one run by one agent, not independently re-derived. The C4 spec was not replayed (its panel is not on the laptop); its level-signal path already raised on a vol with no ratio

### E-2026-11-19-09 · Ruling: the unit-trust termination book is the events account's eighth sleeve at a quarter size; the events runner has one dry session before it is armed; the release goes on 2026-11-19 for the core and C4
- kind: ruling
- era: ALPACA
- date: 2026-11-19
- figures:
  - the team lead's answers, by question prompt in this session: the eighth sleeve "Yes, add it (Recommended)" (the other session's prompt: "Yes, at a quarter size"); release timing "This afternoon, before 15:25 ET"; the first arming "One dry session first (Recommended)" [V]
  - `ops/sleeves/events_sleeves.json` gains `uit_termination`: family `unit_trust_terminations`, `full_capital_usd` 139,000, `capital_usd` 34,750, `backtest_vol_annual` 0.081, `modelled_fill_cost_bp` 15, `promotion_waived` true. The eight sleeves' `capital_usd` sum to $170,500 [V]
  - the full size is the other session's derivation, not re-derived here: one family's risk unit 96,000 x 0.117 = 11,232 dollars a year, over the book's 8.07% annual volatility on the 225 sessions 2025-12-29 to 2026-11-18 [S]
  - the rule's out-of-sample result is E-2026-11-19-20; this entry adds nothing to it [S]
  - `quantt/sleeves/deploy/install_events_vm.sh` stops if a listed book has no `decisions` directory under the shadow state; the other session reports `uit_termination`'s first shadow decision is the 18:50 New York run of 2026-11-19, so the events install cannot pass before it [S]
- source: `ops/sleeves/events_sleeves.json` @ `f4a5aad` (the sleeve is in the commit that carries this entry); `quantt/sleeves/tests/test_run.py` @ `f4a5aad`; `quantt/sleeves/deploy/install_events_vm.sh` @ `f4a5aad`; `shadow/books/uit_termination.json` @ `f4a5aad`; `docs/SYSTEM.md` @ `f4a5aad` (section 5, 2026-11-19)
- supports: §5
- status: current, on branch `events-runner-main`; not merged, tagged or installed

### E-2026-11-19-10 · Release: release-20261119-1 is installed on the VM for the core, C4 and the report jobs, both books armed as measured; the events runner is in the tag and not installed
- kind: release
- era: ALPACA
- date: 2026-11-19
- figures:
  - the team lead, 2026-11-19, on the prepared steps: "Can you runt htose i dont want too". This session then ran the admin merge of PR #89 (merge commit f1ba445, CI passed on 8eb1bb9), the tag and the VM install [V]
  - `release-20261119-1` = f1ba445; its files equal the tested head 8eb1bb9 (`git diff --quiet`), on which `python3 -m pytest` exited 0 and `ops.doc_audit --check` gave 0 DRIFT [V]
  - before the install (12:37 New York): clone at release-20261116-1; core and C4 each DRY_RUN=0 loaded and AUTO_ARMED present; no HALT file; no job running [V]
  - `ops.replay_exposure` on the core's day records copied from the VM, through the tag's code: 92 runs replayed, 31 skipped, gate 8 refused 24 then and 0 now [V]
  - the install, 13:01 to 13:04 New York: C4's timers disabled and the core's stopped; the core's dry run did not refuse (the installed installer checks the clone out at the new tag itself, so no separate checkout step was run); core `--apply --enable --armed`; C4 `--book c4 --apply --enable --armed` beside the shadow runner's unit files with no park step; `--reports --apply --enable`. Every installer run exited 0 and read its timers back as active [V]
  - after (13:04, `ops.prod_state` from the tag): clone at release-20261119-1; core ARMED and C4 ARMED (DRY_RUN=0 loaded, AUTO_ARMED present, session, verify and collect timers active and enabled); the core's plan for 2026-11-19 decided with 13 orders and C4's with 2, neither sent yet; `quantt-shadow.timer` active and enabled [V]
  - the report timers after: data QA Mon-Fri 21:45 and 21:50; P&L Tue-Sat 05:15 and 05:20; risk Tue-Sat 05:45 and 05:50. The four P&L and risk jobs each ran once at 13:02:22, when their timers were started, and exited 0; they are read-only [V]
  - `quantt-reports-secret.service` is failed: the vault has no `alert-smtp-user` or `alert-smtp-pass`, as the installer warned and as before this release [V]
  - no `quantt-events-*` unit exists. The events installer stops on a listed book with no shadow decisions directory, and `uit_termination`'s first decision is the 18:50 run of 2026-11-19 [S]
- source: `quantt/deploy/install_vm.py` @ `f1ba445`; `src/deploy/sleeves/cef_discount.py` @ `f1ba445`; `ops/sleeves/events_sleeves.json` @ `f1ba445`; `docs/RUNBOOK.md` @ `f1ba445` (8.6, 8.9, 8.11); the wrapper `vmrelease_1119.sh` is local and untracked
- supports: §1, §5
- status: current. The release check was this session's own read of the change list and one independent read-only review of the installed tag (E-2026-11-19-08); no multi-agent release check was run. C4's spec was not replayed on its own panel. The events book is installed next, with DRY_RUN=1, for one dry session before the team lead arms it

### E-2026-11-19-20 · Result: the unit-trust termination rule holds out of sample on 2026, a year its data never held
- kind: result
- era: ALPACA
- date: 2026-11-19
- figures:
  - the rule was committed at `96b05ff` (2026-11-18) before any 2026 price was fetched; the idea's data ended 2025-12-31; the measures were written in the script before any 2026 return was read [V]
  - sample: all 64 termination sessions from 2026-01-02 to 2026-11-12 in the committed calendar (112 trusts), 2,142 eligible fund-events on 228 funds, eligibility by the committed signal itself; Yahoo total returns to 2026-11-18; 38 of 272 calendar funds have no price and are excluded [V]
  - T+1..T+3 less control funds, one observation a session: mean +42.6bp, median +34.8bp, 86% of sessions positive, t 6.28; less PCEF +43.5bp (t 6.56); halves +50.2bp and +35.0bp; every month positive; in sample it was +33bp with 77% of sessions positive [V]
  - T+1 alone +33.3bp (t 8.41); the selling window T-9..T -32.6bp (t -1.44); the same trade a day late +12.6bp (t 1.99) [V]
  - not pre-specified, added after the first run: the same funds 20 sessions later -6.0bp (t -0.96); 30 sessions earlier +41.3bp in the mean and -3.4bp in the median (t 1.03); the trade without its ten best sessions +24.8bp [V]
  - the committed long-only books over the period, 151 of 225 sessions invested: all events +25.6%, big sales only +28.1%; raw T+1..T+3 was +59.1bp, so about 16bp of the raw return was the market [V]
- source: `results/ideas/uit_cef_flows/oos_2026.py` @ `a4a5ccb`; `results/ideas/2026-11-16_uit_cef_flows.md` @ `a4a5ccb`; `shadow/signals/uit_termination.py` @ `a4a5ccb`; `shadow/universes/uit_terminations_v1.csv` @ `a4a5ccb`
- supports: §4
- status: current. Gross; no closing quotes, so whether an order gets the termination session's closing price is not shown and remains the open condition; survivors only where Yahoo has no price; the control is the calendar's own funds outside their windows; one run, not independently reviewed. The id skips to -20 because the peer session takes -08 onward

### E-2026-11-20-10 · Release: the events book's runner is installed on the VM with every order switched off; its first plan is 212 orders on an account that holds $100,000, not the $1,000,000 ruled
- kind: release
- era: ALPACA
- date: 2026-11-20
- figures:
  - the team lead, 2026-11-20: "Do the next steps in full now". This session ran the install; nothing was armed [V]
  - under release-20261119-1 both books passed their first session: core 2026-11-19 PASS, 13 orders, 13 filled; C4 PASS, 2 orders, 2 filled (`ops.prod_state`, 11:37 New York on 2026-11-20) [V]
  - before the install: clone at release-20261119-1; no `quantt-events-*` unit; all eight listed shadow books had a decisions directory (1 file for `uit_termination`, dated 2026-11-19); no job running [V]
  - the VM had no `acl` package, and the installer refuses without `setfacl` and `getfacl`. `acl` 2.3.2-1build1.1 alone was installed at 11:42 New York (0 upgraded, 1 newly installed), with no book job running before or after and no change in the failed-unit list. `quantt/deploy/vm/bootstrap.sh` now lists it [V]
  - `install_events_vm.sh --vault <the VM's vault>` exited 0: a read-only ACL for user `quantt` on the eight decisions directories, tested both ways; `/home/quantt/quantt_state/events` (0700); one key service and a service and timer for plan, send and verify, every unit with DRY_RUN=1; no AUTO_ARMED [V]
  - the key service fetched `ALPACA_EVENTS_KEY_ID` and `ALPACA_EVENTS_SECRET_KEY` (names only are logged) and the plan read the account, so the keys authenticate [V]
  - the first scheduled PLAN, 11:45 New York, exit 6 PLANNED, the same `plan_sha` as the hand preview a minute earlier (59fdf5b27b6d): as-of 2026-11-19; all eight sleeves decided, none stale; 212 orders, 202 buys for $84,754 and 10 sells for $51,985, of which the IWM hedge is a short of 146 shares, $38,576; gross after $136,739, 1.37x the account's equity against a limit of 1.5x; send window 15:40 to 15:58 [V]
  - the account's equity as the runner read it: $100,000.00. The ruling of 2026-11-16 is a $1,000,000 account; the eight sleeves' quarter sizes sum to $170,500. The runner sized the plan inside its 1.5x limit with a scale factor of 1.0000, so nothing was cut, but the account is a tenth of the size ruled [V]
  - `cef_exdate_after` names two blocked short legs (EMO, SCD) and scales its long side by 0.8188 to stay balanced [V]
- source: `quantt/sleeves/deploy/install_events_vm.sh` @ `f1ba445`; `quantt/sleeves/run.py` @ `f1ba445`; `ops/sleeves/events_sleeves.json` @ `f1ba445`; `quantt/deploy/vm/bootstrap.sh` @ `f1ba445` (the `acl` line is in the commit that carries this entry); the wrapper `vmevents.sh` is local and untracked
- supports: §1, §5
- status: current. NOT ARMED: the 2026-11-20 session is the dry session the team lead asked for (SEND will stop on DRY_RUN, VERIFY at 17:35). Open for the team lead: reset the account to $1,000,000 or keep it at $100,000; then arming, which is theirs

### E-2026-11-20-11 · Result and rulings: C4's loss by fund, and its net modelled view (-$110.35 to 2026-11-19); the events account stays at $100,000; arming waits for the team lead's go on Monday's list
- kind: result
- era: ALPACA
- date: 2026-11-20
- figures:
  - the team lead's answers, by question prompt, 2026-11-20: the account "Keep $100,000 for now (Recommended)"; arming "Show me Monday's list, I say go (Recommended)"; alerts "Skip alerts for now (Recommended)" [V]
  - C4, from the VM's own `scores.csv` (13 rows, 2026-11-03 to 2026-11-19, the runner's per-symbol auction-marked P&L; no unmeasured symbol-day): -$600.99 = holding -$477.80 + fills against the auction -$123.19; the official end-of-day record is -$603.21 ($99,396.79 at the 2026-11-19 close) [V]
  - by the side held at the start of each day: long positions -$4,384.12, short positions +$3,841.35 [V]
  - by family: equity sector -$602.15, preferred -$202.53, covered call -$79.83, domestic equity +$132.22, multi-asset +$151.30. Seventeen funds have traded; the worst five lost $3,979.32 between them and the best five made $2,964.07 [V]
  - distributions paper never paid, the runner's `distribution_scores.csv`, 11 sessions to 2026-11-17: +$395.45; no row yet for 2026-11-18 and -19 [V]
  - borrow on C4's shorts at IBKR's indicative rates in the file stamped 2026-11-18 (0.43% to 1.58% a year on its ten shorted funds, 0.91% blended), on each plan's holdings and closes, as-of 2026-11-03 to 2026-11-19: -$28.00. Current rates applied backwards, as for the core (E-2026-11-18-28) [U]
  - C4's net modelled view to 2026-11-19: -$477.80 + $395.45 - $28.00 = -$110.35, against -$603.21 official [V]
- source: `quantt/session/score.py` @ `00b1cd1`; `quantt/session/dist_score.py` @ `00b1cd1`; `docs/SYSTEM.md` @ `00b1cd1` (section 5, the 2026-11-20 rows are in the commit that carries this entry); the VM's `quantt_state/c4` score files and plans, copied read-only on 2026-11-20; the attribution script is session scratch
- supports: §5
- status: current. Thirteen sessions: a description of what happened, not evidence about the strategy


### E-2026-11-20-12 · Incident: the events book's first evening check failed on a refused price read; the request now ends twenty minutes in the past
- kind: incident
- era: ALPACA
- date: 2026-11-20
- figures:
  - the dry session, read from the VM at 17:42 ET on 2026-11-20: PLAN exit 6 (planned) at 15:20; SEND exit 10 at 15:46, refused twice (DRY_RUN is 1; not armed), no order sent; VERIFY exit 1 at 17:35 on HTTP 403 "subscription does not permit querying recent SIP data" from `/v2/stocks/bars`. No AUTO_ARMED file; the account holds no position [V]
  - the cause, measured the same evening with the core account's keys, GET only, 17:43 ET, for the 2026-11-20 daily bar of IWM and EIM: `end=2026-11-20` refused (403); `end` 14 minutes ago refused (403); `end` 16 minutes ago served; no `end` served; the day before with `end` as its date served. A date-only `end` is the end of that day, inside the 15 minutes the plan withholds [V]
  - the bars served at 17:43 ET: IWM 256.61, EIM 8.76 [V]
  - the fix: a same-day read ends at the caller's clock minus 20 minutes; a read of a day that has not closed (before 16:20 ET) raises and makes no request; a past day is asked for by its date, as before. The core and C4 do not use this module [V]
  - measured again on 2026-11-22, GET only: for 2026-11-19 and 2026-11-20, eight symbols, `end` as the date, as 21:00Z and as 22:15Z returned the same close and volume; IWM 256.61 and EIM 8.76 for 2026-11-20 were unchanged from the 17:43 ET read [V]
  - not measured: whether a daily bar is ever revised after the evening it is first served, beyond those two symbols on that one day [U]
  - the same read showed the core and C4 collectors "failed" with exit 5 (incomplete) at 17:10 and 17:40 ET; the same exit is in the journal every evening checked (2026-11-10, -18, -19) and clears by the morning. Both books' sessions passed on 2026-11-20: 13 of 13 and 2 of 2 orders filled [V]
- source: `quantt/sleeves/prices.py` @ `17c7823` (the fix is in the commit that carries this entry); `quantt/sleeves/tests/test_run.py` @ `17c7823`; the VM's unit results and the events book's logs, read on 2026-11-20; the probe script is session scratch
- supports: §5
- status: current. The fix is not on the VM until the next release is installed

### E-2026-11-22-01 · Release: release-20261122-1 installed on the VM; the three books are as they were
- kind: release
- era: ALPACA
- date: 2026-11-22
- figures:
  - `release-20261122-1` is main at `70e1228`. Against `release-20261119-1`, outside documents and research, it changes `quantt/sleeves/prices.py`, `quantt/sleeves/run.py`, their tests, `quantt/deploy/vm/bootstrap.sh` and one README: the events book's same-day close read (E-2026-11-20-12). No file of the core's or C4's order path differs [V]
  - before tagging: the full suite and the document audit passed on the tested tree (`e9be427`, identical in content to `70e1228`); the diff was reviewed by a second reader, which found no defect and asked for three boundary tests, since added [V]
  - installed Sunday 2026-11-22, 11:42 to about 11:50 ET, market closed: timers stopped, core applied armed, C4 applied armed, report jobs re-applied, events units re-installed. Read back afterwards: clone at `release-20261122-1`; core and C4 DRY_RUN=0 with AUTO_ARMED present, as before; every events unit DRY_RUN=1 with no AUTO_ARMED; no job running [V]
  - not yet seen: the events book's VERIFY passing on the VM with the new read. Its first run is 17:35 ET on 2026-11-23 [U]
- source: `quantt/sleeves/prices.py` @ `70e1228`; `quantt/deploy/install_vm.py` @ `70e1228`; the VM's installer output and `ops/prod_state.py` @ `70e1228` read on 2026-11-22
- supports: §5
- status: current

### E-2026-11-22-02 · Ruling and incident: one fund-day with two official closes stalled C4's collector and the shadow marks; the later print stands when the daily bar agrees
- kind: ruling
- era: ALPACA
- date: 2026-11-22
- figures:
  - found on 2026-11-22 while reading the VM after the install: C4's collector had ended "incomplete" on every run for data day 2026-11-20 since that evening (86 lines in its data log against 21 or 22 for each of the five days before), and the shadow books' nightly job had failed three times (2026-11-20 18:54 and 20:54, 2026-11-21 07:24 ET). One cause: `AmbiguousAuctionPrint` for SCD [V]
  - Alpaca's auction record for SCD on 2026-11-20, GET only: NYSE condition M at 14.348 (1,400 shares, 16:00:02 ET) and again at 14.28 (300 shares, 16:10:00 ET); NYSE Arca M 14.348, Nasdaq M 14.18. The raw SIP daily bar closes at 14.28 [V]
  - what it did not touch: both live books passed on 2026-11-20 (13 of 13 and 2 of 2 orders filled); the shadow books' decisions for 2026-11-20 were written before the marks step failed; C4's order path reads no official-close file [V]
  - the team lead's answers, by question prompt, 2026-11-22: the close for that fund-day "$14.28, the later print (Recommended)"; the standing rule "Take the later print if the daily bar agrees" [V]
  - the rule in code, run on the real feed for 2026-11-20: SCD 14.28 with 14.348 named as superseded; USA, one print, 5.40, unchanged [V]
  - still to do when this entry was written: a release carrying the rule, and the same client change on the `shadow` branch, which keeps its own copy of the client [U]
- source: `quantt/broker/alpaca.py` @ `70e1228` (the rule is in the commit that carries this entry); `quantt/collect/collect.py` @ `70e1228`; `docs/SYSTEM.md` @ `70e1228` (section 5, the 2026-11-22 row is in the commit that carries this entry); the VM's `quantt_state/c4` data log and report and the shadow job's log, read on 2026-11-22
- supports: §5
- status: current

### E-2026-11-22-03 · Release: release-20261122-2 installed; C4's stuck data day, the shadow marks and the events book's Friday check all cleared
- kind: release
- era: ALPACA
- date: 2026-11-22
- figures:
  - `release-20261122-2` is main at `a624e13`. Against `release-20261122-1`, outside documents, it changes `quantt/broker/alpaca.py` (the two-prices rule of E-2026-11-22-02, inside `closing_auction_prints` and one new helper), `quantt/collect/collect.py` (the flag, carried across retries) and their tests. Before tagging: full suite and document audit passed on the tested tree; a second reader found no defect in the rule and one in the flag (lost on a retry), fixed with a test that fails without it [V]
  - installed Sunday 2026-11-22 from 12:42 ET, market closed. Read back: clone at `release-20261122-2`; core and C4 DRY_RUN=0 with AUTO_ARMED present, as before; every events unit DRY_RUN=1, no AUTO_ARMED [V]
  - C4's collector at 13:10 ET: "2026-11-20 DATA COMPLETE flags=63 gaps=0"; the day's report carries `two_primary_prints_later_used` for SCD, price 14.28, superseded 14.348 [V]
  - the shadow books' job, started once by hand at about 13:13 ET on the `shadow` branch at `a8e944e` (the other session's port of the client change): exit 0 at 13:17 ET, one new marked session for each book read back [V]
  - the events book's check for 2026-11-20, re-run by hand with `--date` (PLAN refuses while an earlier session is unbooked): "2026-11-20 PASS events no trade: send ended DRY; 0 symbol(s) filled, 0 booking(s); ledger booked to 2026-11-20" [V]
  - not yet seen: the events book's same-evening VERIFY on the new read (first run 17:35 ET, 2026-11-23); whether the daily bar already carries a later print by 16:45 to 17:30 ET the same evening (measured only two days after); a correction printed after 16:30 ET is outside the auction query's window and would not be seen [U]
  - units left failed on the VM: `quantt-reports-secret.service` only, by the team lead's choice of 2026-11-20 [V]
- source: `quantt/broker/alpaca.py` @ `a624e13`; `quantt/collect/collect.py` @ `a624e13`; `quantt/sleeves/run.py` @ `a624e13`; the VM's installer output, C4 data log and report, shadow log and events verify line, read on 2026-11-22
- supports: §5
- status: current

### E-2026-11-22-04 · Ruling: the standard for a clean platform and for real money is written; research carries on; real capital still waits for a broker
- kind: ruling
- era: ALPACA
- date: 2026-11-22
- figures:
  - the team lead, 2026-11-22: the infrastructure and the strategy "are very disorganized and not done at the proper standard we need it to be done, we cant deploy capital on this infrastructure" [V]
  - measured that day on the team lead's laptop: the main dev folder on branch `research-alpha-leakage`, 841 commits behind `origin/main`, 148 uncommitted files, with an untracked `CLAUDE.md` 179 changed lines from main's; 199 local branches, 102 remote branches and 143 worktrees, read with `git log`, `git status`, `git branch` and `git worktree list` [V]
  - measured on `origin/main` a624e13: 681 commits from 2026-10-22, 132 merge commits from 2026-11-01; Python lines by top folder `scripts` 127,532, `quantt` 47,121, `src` 11,632, `ops` 8,989, `shadow` 5,023; `docs/SYSTEM.md` §5 holds 41 ruling sections in 654 lines; CI runs the tests and `ops.doc_audit` only; read with `git log`, `git ls-tree` and `wc -l`, and from `.github/workflows/checks.yml` [V]
  - the team lead's answers, by question prompt: keep research as it is; everything on the desk; draft the standard first; save the dev folder and switch it to main after release-20261122-2 is installed; dashboard and logs for alerts; HALVE/KILL act on real money; a combined risk budget before real capital; agent review is enough; broker-neutral, the 2026-10-28 wait stands; types, coverage floor and import boundary in CI; a rehearsed recovery procedure; the daily acknowledgement not ruled ("we arnt deploying capital anytime soon"); then keep the draft's three proposals (monthly stop rehearsal, the 14-day branch rule, the go-live variant count), run the audit, push this standard as a pull request, switch the dev folder [V]
  - external sources read through a fetch agent: SEC 15c3-5, FINRA 15-09, EU 2017/589 (RTS 6), FIA 2024, the SEC's Knight Capital order, Bailey and López de Prado 2014, Bailey et al. 2014, AIMA's DDQ topics. None binds the desk [S]
  - what it does not change: no book, spec, gate or schedule; nothing on the VM [V]
- source: `docs/SYSTEM.md` @ `a624e13` and `.github/workflows/checks.yml` @ `a624e13` (the base measured); `docs/STANDARD.md`, `docs/REFERENCES.md` §12st and the §5 standard ruling are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-22-05 · Result: the first audit against the standard's Part A finds 1 of 45 checks passing; the events book's orders can be changed by an unreviewed push to the `shadow` branch
- kind: result
- era: ALPACA
- date: 2026-11-22
- figures:
  - 45 checks audited (A5.3, the deferred daily acknowledgement, names no measurer): auditors' verdicts 1 PASS, 24 PARTIAL, 19 GAP, 1 NOT MEASURABLE; the five verifiers agreed with all 45 [S]
  - read strictly by `docs/STANDARD.md` §0.3, where a missing measurer counts as a gap: 1 PASS, 17 PARTIAL, 27 GAP [S]
  - the one PASS is A3.4: shadow books never transmit an order [S]
  - every verifier confirmed it: the events runner trades decision files written by the VM's shadow clone, which checks out the head of `shadow` before every run, and whose identity can read every secret in the vault [V]
  - read from the GitHub API at 16:20 ET: `shadow` is not protected; the two rulesets cover the default branch and the release, spec and provenance tags; six accounts can push, four of them admins; `origin/shadow` a8e944e is 4 commits ahead of `main` and 87 behind [V]
  - the events units are `DRY_RUN=1`, so the exposure is latent until the events book is armed [S]
  - 34 ranked work orders, carried as `docs/ROADMAP.md` Phase 7; 18 findings outside the checks [S]
  - method: five auditors and five verifiers, read-only, workflow run `wf_039a7231-1cb`, 732 tool calls; its first run stopped at the account's usage limit at 14:05 ET and was re-run from the start [V]
  - what it does not change: no book, spec, gate, schedule or GitHub setting; nothing on the VM [V]
- source: `docs/STANDARD.md` @ `877320c` (the standard audited); `shadow/deploy/nightly.sh` @ `07532f2`; `quantt/sleeves/inputs.py` @ `07532f2`; `shadow/deploy/install_shadow_vm.sh` @ `07532f2`; `results/ops/STANDARD_AUDIT_2026-11-22.md` and `results/ops/standard_audit_2026-11-22.json` are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-23-01 · Ruling: after the first standard audit, `shadow` gets a ruleset, the events book arms on Monday as planned, and one rule says who runs a release
- kind: ruling
- era: ALPACA
- date: 2026-11-23
- figures:
  - none (a ruling). Through question prompts: "Protect it now" (a ruleset on `shadow` like main's); "Arm Monday, build them next" (work orders 7.2 to 7.5 come first in the build); "Agents release; arming is yours" (an agent in the team lead's session merges, tags and installs; arming, disarming and any order only on the team lead's go after the list is shown). The last supersedes the two 2026-11-19 rows on who runs releases and the 2026-11-02 standing authority still written in `docs/RUNBOOK.md` §8.6
  - the ruleset "shadow: only the team lead updates it" (update, deletion and non-fast-forward blocked; the team lead's account bypasses), created through the GitHub API and read back active at 11:48 ET. The repository then held three rulesets: `main`, the protected tags, and `shadow` [V]
- source: `docs/SYSTEM.md` @ `05ca236` (the 2026-11-19 rows superseded) and `results/ops/STANDARD_AUDIT_2026-11-22.md` @ `05ca236`; the §5 rows, `CLAUDE.md` order-path rule 1, `docs/RUNBOOK.md` §8.6 and `docs/TEAM.md` are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-23-02 · Release: the events book is armed for its first session: send unit DRY_RUN=0 and the 2026-11-23 plan approved by its sha, on the team lead's go after the list was shown
- kind: release
- era: ALPACA
- date: 2026-11-23
- figures:
  - the plan for 2026-11-23 (as of 2026-11-20), `plan_sha` dff7c3783eaff1b2ea5237ae3ba40ddd3a973aa3e0c015df7e63f09854bf12ad: 219 orders, 210 buys of $89,643 and 9 sells of $56,956 estimated; gross after $146,599.30 against the limit of 1.5 × the $100,000.00 equity; eight sleeves decided, two holding nothing; window 15:40 to 15:58 ET [V]
  - before the go: the 12:00 ET preview printed the same sha with no "WOULD REFUSE AT SEND" line; the ledger held no shares in any of the eight sleeves (booked to 2026-11-20); no events or global halt file; the clone at `release-20261122-2`; the day's plan runs from 09:45 to 12:15 ET all printed the same sha [V]
  - the team lead's answer to the question naming the sha, the order count, the two sides' totals and the window: "Go" [V]
  - read back at 14:11 ET: `quantt-events-send` DRY_RUN=0, `quantt-events-plan` and `quantt-events-verify` DRY_RUN=1; `APPROVED` for that sha with 219 orders; AUTO_ARMED absent; the next send timer 15:41 ET; the 12:46 ET send run "before the send window ... nothing read, nothing written", exit 5 [V]
  - not yet seen: whether the send passes every gate in the window, what fills, and the 17:35 ET VERIFY. AUTO_ARMED waits for that VERIFY to pass and the team lead's word [U]
- source: `quantt/sleeves/run.py` @ `07532f2` (the approve and send rules); `quantt/sleeves/deploy/README.md` @ `07532f2` (the first-day checklist); the VM's events plan log, preview, ledger, unit environment and APPROVED file, read on 2026-11-23
- supports: §1, §5
- status: current

### E-2026-11-23-10 · Ruling: a public investor site served from the VM at event-driven.quantt.ca, built on Lucy's dashboard, with every active book's live paper results
- kind: ruling
- era: ALPACA
- date: 2026-11-23
- figures:
  - none (a ruling). Through question prompts and messages: the dashboard is a "website all can see", served from the VM, at `event-driven.quantt.ca`; Lucy's PR #62 is built on in a new PR with her commits kept; snapshots stay on the VM ("VM only"), superseding 2026-10-26's repository route; an agent installs it after the release check
  - the content asked for: team overview with full names, bios and LinkedIn; the in-depth deck "with the same tweaks that were applied to make Event Driven Trading"; "our library (all literary sources)"; "anything any R&D website would have"; "connected to our live P&L and live updates ... presentable to VC / investors"; contact `simon.jarvis@queensu.ca`; quantt.ca is "just inspiration" [V]
  - the site's statistics reproduce `ops/orient.py` PNL on the VM's records of 2026-11-20 to the cent: core cumulative -$632.20, high-water $101,474.24 (2026-10-12), drawdown -2.08%, volatility 6.97%; C4 +$1,958.13, volatility 9.07%; the two accounts combined $201,325.93, +$1,325.95 on $199,999.98 over 38 common sessions [V]
- source: `dashboard/README.md` @ `87728af` (the 2026-10-26 repository route it supersedes) and `ops/orient.py` @ `87728af` (the PNL figures it reproduces); `dashboard/` (export.py, metrics.py, build.py, site.py), `dashboard/tests/test_metrics.py` (parity with `ops.orient.official_pnl`), `docs/SYSTEM.md` §5 "the public site" and `docs/RUNBOOK.md` §8.13 are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-23-03 · Incident: the events book's first armed send hit Alpaca's rate limit; 46 of 219 orders went, 173 were answered HTTP 429, and the book holds a partial, unhedged position
- kind: incident
- era: ALPACA
- date: 2026-11-23
- figures:
  - the send at 15:41 ET on plan dff7c378…12ad: 46 orders sent and all 46 fully filled; 173 answered HTTP 429 "rate limit exceeded" ("too many requests" for the last few) and booked as rejections, the index hedge among them; exit 20 FAIL [V]
  - the later send runs that day refused (exit 11): a set had already started, the projected gross was over 1.5 × live equity, and positions had moved since the plan. Read at 15:54 ET by a second session as well: gross held $22,664.71, live equity $99,958.06 [V]
  - cause: before its first order the send read every symbol's asset flags (219 GETs), then sent each order as a clock read and a POST, none of it paced, against Alpaca's "200 requests per minute, per account" [S: the support page cited in `quantt/broker/alpaca.py`]. GETs retry on 429 in the client; a POST never does, by design (the doubled-book rule). The core and C4 send a few dozen orders and never reached the limit [V]
  - what it did not do: no order was doubled, nothing was sent outside the window, and the runner refused every retry that day [V]
  - the team lead, through question prompts: "Disarm until the fix ships" (send unit DRY_RUN=1 again at 16:57 ET, read back); "Hold them" (the 46 positions); "Build it now and release" [V]
  - the fix: the client paces the trading host (a burst of 40, then 150 a minute), and a 429 to an order is waited out and the id read before any resend; tests that fail against the old code [V]
- source: `quantt/session/run.py` @ `87728af` (`_transmit`: a 4xx is a rejection, never retried); `quantt/broker/alpaca.py` @ `87728af` (`GET_BACKOFF_S` and the rate-limit note); the VM's events send log and unit environment, read on 2026-11-23; the fix is in the commit that carries this entry
- supports: §1, §5
- status: current

### E-2026-11-23-04 · Ruling: the branch clean-up goes ahead with the caches kept; AUTO_ARMED for the events book only on a passing VERIFY
- kind: ruling
- era: ALPACA
- date: 2026-11-23
- figures:
  - none (a ruling). "Go, keep the caches" on the list of 116 worktrees, 147 local and 88 GitHub branches, each fully merged into `main`; "Yes, if VERIFY passes" for AUTO_ARMED (not created: the session's send failed, E-2026-11-23-03)
  - applied at 15:52 to 15:53 ET with no skips: 116 worktrees removed after their ignored files (research caches and one-off wrappers, 35 GB) were moved to a folder outside the repository; 147 local and 88 GitHub branches deleted; 185 `archive/*` tags kept on the laptop and not pushed. The inventory afterwards: 55 local branches (10 with no reason, each holding commits not on main), 28 worktrees, 16 GitHub branches [V]
- source: `ops/branch_inventory.py` @ `87728af` (the inventory, read before and after); `docs/STANDARD.md` @ `87728af` (A1.2)
- supports: §5
- status: current

### E-2026-11-23-11 · Release: release-20261123-1, the public site, installed in its own clone on the VM; the trading clone and every book's arming unchanged
- kind: release
- era: ALPACA
- date: 2026-11-23
- figures:
  - release check on 83a7b14: GO with conditions. pytest exit 0, doc_audit 0 DRIFT in 95 checks, orient exit 0, preview exit 4 (nothing sent); quant-reviewer and execution-engineer found no defect on the order path (in quantt/ only install_vm.py's SITE_UNIT_FILES and its test changed). Its follow-ups (the .gitignore the merge had indented, the installer's unguarded daemon-reload, one empty change_usd failing the whole build, the combined figure's start date) are fixed in PR #101 [V]
  - merged as exactly 83a7b14 through PR #102 (`--admin --match-head-commit`), origin/main's tree equal to 83a7b14; tagged release-20261123-1 on merge commit 1f93b56 [V]
  - VM, 19:05 to 19:07 ET: no quantt job queued or running and NeedDaemonReload=no on all 39 quantt unit files before the install; caddy 2.6.2 from Ubuntu's archive; the site clone at release-20261123-1; first build published; quantt-site.timer active (every 30 minutes at :20 and :50) [V]
  - read back after: the trading clone still at release-20261122-2, cef DRY_RUN=0 and AUTO_ARMED present, as before [V]
  - live over HTTPS on the VM's own name: every page 200, an unknown path 404, the Content-Security-Policy, HSTS and frame headers sent; the performance page built 19:06 ET shows the 2026-11-23 after-close reading beside the official history to 2026-11-20 [V]
- source: `dashboard/deploy/install_site_vm.sh` @ `83a7b14`; `docs/RUNBOOK.md` §8.13 @ `83a7b14`; the release check's verdict (workflow run wf_22fe6f40-95c) and the install's read-back, 2026-11-23
- supports: §5
- status: current

### E-2026-11-23-12 · Ruling: the public site without the slideshow, the team first, quantt.ca's photographs and logo, served at event-driven.quantt.ca by a read-only Cloudflare Worker
- kind: ruling
- era: ALPACA
- date: 2026-11-23
- figures:
  - none (a ruling). Through messages after release-20261123-1: the address is `event-driven.quantt.ca`, "running on a cloudflare worker called quantt-event-driven", which "deploys [our] repository ... all needs to be run on main"; "use the same pictures on the quant site"; "include the quant logo too"; "a higher resolution image in the back"; it looked "not professionally made and ... not well organized"; "take out the slideshow and make the team the first thing"; on the team page "the 2nd photo (the one in the middle) ... should be taken out"; the footer "is organized bad" [V]
  - done: the strategy page, its 63 slide images and the deck PDF removed; Team first in the menu and the overview's first section; quantt.ca's photographs at 2400 px and its logo; serif headlines over Inter on a 12-column grid; the footer in three columns. The Worker (PR #103, merged as 3247a23) is a read-only caching proxy to the VM: GET and HEAD only, the target host fixed to the variable ORIGIN, off-site redirects refused, a 503 page when the VM is down; its config sits in `dashboard/` so the build installs no Python [V]
  - the release check's review findings fixed: the overview's combined P&L names the books it sums and is withheld when a book is unmeasured; the site installer's guard runs before caddy's package can reload systemd, refuses on a unit file changed on disk (NeedDaemonReload) and on a failed systemctl query, and its two `enable` calls pass `--no-reload` [V]
  - not yet done: Cloudflare's build of `main` has failed on every commit so far (6d2786ba at the repository root; 3247a23 not yet read), so `event-driven.quantt.ca` does not serve the site yet [V]
- source: `dashboard/worker/index.js` @ `3247a23` and `dashboard/wrangler.jsonc` @ `3247a23` (the Worker, PR #103); `dashboard/site.py` @ `3858e67` (the redesign, no slideshow, the team first); the combined figure's label, the installer's guard and `docs/SYSTEM.md` §5 "the public site" are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-23-05 · Release: release-20261123-2 paces the Alpaca trading host and waits out a 429 before any resend; installed for the core and C4 armed, and the events book armed with AUTO_ARMED
- kind: release
- era: ALPACA
- date: 2026-11-23
- figures:
  - `release-20261123-2` is df7f6fc (PR #100, merged to main as b1f2279), and it contains release-20261123-1. Three release checks: NO-GO on 81e1071 (a 429 path left an order with no terminal event, so the events VERIFY would not book the day); NO-GO on 4cf8431 (it did not contain release-20261123-1); NO-GO on 93021c8 (the fourth 429 was not looked up; a banner test read the real repository); GO on df7f6fc: pytest exit 0 (5077 passed, 2 skipped), doc_audit 0 DRIFT, two reviewers with no order-path defect [V]
  - the replay through the tagged code (RUNBOOK §8.6 step 2): 97 runs replayed, none refused now [V]
  - that evening's events VERIFY for 2026-11-23: FAIL (the partial send), no problems, ledger booked to 2026-11-23, 46 symbols filled, 63 bookings [V]
  - installed 21:41 to 21:42 ET: the core and C4 `--armed` (DRY_RUN=0 and AUTO_ARMED as before, timers read back active); the events installer re-run with `--keep-state`; then, on "AUTO_ARMED now", the events send unit DRY_RUN=0 and AUTO_ARMED created; no HALT. ops.prod_state read back: the VM ARMED at release-20261123-2 for the core and C4; the site clone left at release-20261123-1 [V]
  - not yet seen: the events book's first paced send (2026-11-24, 15:40 to 15:58 ET) [U]
  - follow-ups from the release check, not blockers: about 226 paced asset reads now come before gate 4, so a set above about 290 orders is refused even at 15:41, and the 15:46 retry holds about 201 (fails closed, nothing sent in part); a non-429 4xx on a resend is booked `rejected` where the safer reading is ambiguous; from the release check of df7f6fc [S]
- source: `quantt/broker/alpaca.py` @ `df7f6fc`; `quantt/session/run.py` @ `df7f6fc`; `quantt/sleeves/run.py` @ `df7f6fc`; the VM's installer output, events VERIFY and `ops.prod_state`, read on 2026-11-23
- supports: §1, §5
- status: current

### E-2026-11-23-13 · Release, incident and ruling: release-20261123-3 put the redesigned site on the VM; the event book's rejected order ids were on the public performance page from 19:06 ET; the site shows aggregates only from the next release
- kind: release
- era: ALPACA
- date: 2026-11-23
- figures:
  - release-20261123-3 on 4ecc202, the merge of PR #101 (`--admin --match-head-commit` 76c477a; the merge's tree equal to 76c477a's). Since release-20261123-2 it changes only `dashboard/`, documents and this log [V]
  - VM, 22:35 ET: the site clone moved from release-20261123-1 to release-20261123-3 and is clean; quantt-site.service built and published (`current` -> builds/20261124T033501756816Z); the timer active (every 30 minutes at :20 and :50); caddy active. The units' text is unchanged, so the installer was not re-run [V]
  - read back after: the trading clone still at release-20261123-2; cef and c4 AUTO_ARMED present; cef DRY_RUN=0 [V]
  - the release check (workflow run wf_f8af21e8-8df) returned GO on 76c477a, the same tree as the tag. The tag was pushed at 22:34 ET, before the verdict, on the team lead's "we need it deployed"; the verdict covers it [V]
  - Cloudflare's Workers Builds of 4ecc202 failed, as on every commit before it, so `event-driven.quantt.ca` still answers with Cloudflare's default page. The site owner is fixing the build settings [V]
  - incident: the event book's 2026-11-23 verify (written 17:35 ET) lists its 173 rejected orders by client order id in `reason` and `problems`; every site build from the first (19:06 ET) carried that list on the performance page, at the VM's own address only. `dashboard/README.md` §2 forbids order ids on the site. The exporter now withholds them ("order ids withheld") and `find_private` refuses a snapshot that still carries one; on a copy of tonight's records the built pages hold none [V]
  - the release check's three findings, fixed in the same change: the overview's combined P&L states its window (29 Sep to 20 Nov 2026), a new book is dated by its first send (the oldest STARTED record: 23 Nov 2026 for the event book; 20 Nov was a dry run), and each Sharpe ratio shows its session count [V]
  - correction to E-2026-11-23-11: its "the combined figure's start date" was fixed on the performance page in PR #101; the overview's headline figure gains it here [V]
  - ruling, through a question prompt after the other session counted order ids in nearly every per-day record of every book: the public site shows **"Aggregates only"**. Snapshot 0.3 reduces each session to counts and dollar exposure and copies no symbol, share count, order line or note text; `find_private` refuses a snapshot with a per-name key. On a copy of tonight's records, none of the 219 symbols held or traded and no order id appears on any built page [V]
- source: `dashboard/deploy/install_site_vm.sh` @ `4ecc202`; `dashboard/export.py` @ `4ecc202` (`scrub`, which kept order ids); the VM's site journal, `/srv/quantt-site` and the event book's verify.json, read 2026-11-23 22:35 to 22:50 ET; the withholding, the privacy pattern and the three fixes are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-23-14 · Release: release-20261123-4, the public site in aggregates only, on the VM; event-driven.quantt.ca serving through the Worker
- kind: release
- era: ALPACA
- date: 2026-11-23
- figures:
  - release check (workflow run wf_87329e9e-eca) GO on ed56ade: pytest 5097 passed and 2 skipped, doc_audit 0 DRIFT, orient exit 0 with prod the VM and core and C4 armed, preview exit 4; no order-path file in the range [V]
  - merged as 4c75294 (PR #105, `--admin --match-head-commit` ed56ade; the merge's tree equal to ed56ade's) and tagged release-20261123-4 after the verdict [V]
  - VM, 23:29 ET: the site clone moved from release-20261123-3 to release-20261123-4 and is clean; the build published; no client order id on any page. The trading clone still at release-20261123-2; cef and c4 AUTO_ARMED present [V]
  - `event-driven.quantt.ca` answers 200 on every page through the Worker since Cloudflare's build of 4ecc202 succeeded (04:06 UTC); an unknown path is answered `no-store` by the Worker. Every cached answer reached browsers as `max-age=14400`, the zone's Browser Cache TTL, so a returning visitor could see figures four hours old; the Worker now sends `no-cache` with 304 revalidation (the commit that carries this entry) [V]
  - the review's site findings fixed in the same commit: exposure is not measured when any position has no close (it was summed over the priced names only); a core FAIL's unmeasured items are counted as notes; the two exposure rows are labelled by their source [V]
  - ruled after release-20261123-4 and done in the same commit: quantt.ca's headshots, team cards with name and LinkedIn only, Toronto night photographs on the team and library pages (Andrew Gosine, CC0; Ken Lund, CC BY-SA 2.0; credited), a GitHub link in the header, and the performance page rebuilt as a tearsheet (team lead, 2026-11-23 and 2026-11-24) [V]
- source: `dashboard/export.py` @ `4c75294` (exposure over the priced names, notes from `problems` only); `dashboard/worker/index.js` @ `4c75294` (the edge lifetime sent to browsers); the VM's site journal and `/srv/quantt-site`, read 2026-11-23 23:29 ET; response headers of `event-driven.quantt.ca`, read 2026-11-24 04:25 UTC; the fixes, the photographs and the tearsheet are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-01 · Release: release-20261123-5 put the performance tearsheet, the headshots and the Worker's browser caching live; the edge then paired new pages with the previous stylesheet for up to an hour
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - PR #106 merged as b5c9913 (`--admin --match-head-commit` b8ee07e; the merge's tree equal to b8ee07e's) and tagged release-20261123-5 at 23:59 ET on the team lead's "all the new made stuff", before the release check's last reviewer returned. Its pytest, doc_audit, orient and preview steps had passed and its execution review found no order-path change [V]
  - VM: the site clone moved from release-20261123-4 to release-20261123-5 and is clean; the build published; no client order id on any page; the trading clone still at release-20261123-2, cef and c4 AUTO_ARMED present [V]
  - Cloudflare's build of b5c9913 succeeded; every page answered `cache-control: no-cache` and a conditional request for the stylesheet answered 304 [V]
  - the edge still held the previous stylesheet (age 2469 s of its 3600 s), so for up to an hour the new pages were served with the old styles. The stylesheet and script URLs now carry their content hash (`?v=`, dashboard/layout.py `asset_version`) and the Worker keys /static/ on it, so a page always gets its own release's styles (the commit that carries this entry) [V]
  - ruled after the release and done in the same commit: daytime photographs of Toronto under cloud on the team and library pages (Dlsz, CC BY-SA 4.0; Gregory Karastergios, CC0; credited), and the research and library pages reorganised (team lead, 2026-11-24) [V]
- source: `dashboard/layout.py` @ `b5c9913` (fixed stylesheet URL); `dashboard/worker/index.js` @ `b5c9913` (cache key without `v`); response headers of `event-driven.quantt.ca`, read 2026-11-24 00:02 ET; the VM's site journal, read 2026-11-23 23:59 ET; the versioning, the photographs and the two pages are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-02 · Release and ruling: release-20261124-1 on the VM; the performance page becomes one portfolio line over the books, each from its first traded session, with the event book included
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-1 on 89c145d (PR #107 merged `--admin --match-head-commit` b803b9e, trees equal), after the release check's pytest, doc_audit, orient and preview steps passed on b803b9e; the VM's site clone moved from release-20261123-5 and the build published; `event-driven.quantt.ca` served the page with the stylesheet of the same content hash. The trading clone still at release-20261123-2, cef and c4 AUTO_ARMED present [V]
  - the release check of b8ee07e (wf_df1960fd-7e8) cleared the code; its quant review found C4's statistics counted 25 sessions in which the account held nothing (in the VM's STARTED records, read 2026-11-24, C4's first is 2026-11-04; its account was funded 2026-09-29) [V]
  - ruled, through messages: one portfolio line that splits into the books, the analysis an institutional investor reads, the event book included automatically, the page kept current [V]
  - on the VM's records read 2026-11-24 00:30 ET: portfolio from 29 Sep 2026, 39 sessions, +0.66%, P&L +$1,325.93 (cef −$632.20 + C4 +$1,958.13, the figures E-2026-11-23-10 reproduced from orient), annualised volatility 7.90%, Sharpe 0.57, Sortino 0.82, maximum drawdown −2.65%, one-day 95% VaR 0.77% and expected shortfall 1.01%; C4 13 sessions from 4 Nov 2026, so its ratios are not shown; the event book joins on 23 Nov 2026 from its after-close reading [V]
- source: `dashboard/metrics.py` @ `89c145d` (statistics over each account's funded rows); the VM's `quantt_state/{cef,c4,events}` STARTED, eod_equity.csv and verify.json, read 2026-11-24; `dashboard/build.py` `portfolio`, `metrics.composite` and `metrics.profile` are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-03 · Release: release-20261124-2 put the portfolio page live; the event book's record now refuses a skipped session, and an unreadable book is named and left out instead of hiding the portfolio
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release check (workflow run wf_56e06952-0a7) on 904bd35: pytest 5113 passed and 2 skipped, doc_audit 0 DRIFT, orient exit 0, preview exit 4; no order-path file in the range. Merged as 0c03c96 (PR #108, trees equal) and tagged release-20261124-2 after its checks passed, before its reviewers returned; their verdict, GO, covers it [V]
  - VM, 01:4x ET: the site clone moved from release-20261124-1 to release-20261124-2 and is clean; the build published; the performance page reads "Return since 29 Sep 2026 (+$1,326)"; no client order id on any page. Cloudflare's build of 0c03c96 succeeded and `event-driven.quantt.ca` serves the same page and stylesheet hash. The trading clone still at release-20261123-2; cef and c4 AUTO_ARMED present [V]
  - the reviewers' site findings, fixed in the commit that carries this entry: a traded session without verify.json was skipped, understating the event book's P&L (the reviewer's probe: +$500 shown for +$1,500); an unreadable record withheld the whole portfolio until repaired by hand; metrics.py still said every figure matched orient. The record now refuses a missing reading or a `last_equity` that is not the previous reading's equity, the newest unverified sessions count as pending, and an unreadable book is left out and named above the figures and in the overview's label [V]
  - outside the site, from the same check, for the team lead: the cef plan for 2026-11-24 carries a pre-flight WARNING (worst-day shock $1,220.47); a worthless_removal corporate action with no symbol (3d567376-eccf-458b-977d-49469e51f0f7) is read as touching every held cef name, BLOCKING in report mode, so nothing is refused; the newest Alpaca probe snapshot is 40 days old (from the release check's preview and orient, not re-read here) [S]
- source: `dashboard/export.py` @ `0c03c96` (`after_close` read only the days with a verify.json); `dashboard/build.py` @ `0c03c96` (`portfolio_section` withheld on any unreadable book); the VM's site journal and `/srv/quantt-site`, read 2026-11-24 01:4x ET; the fixes are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-04 · Release: release-20261124-3 on the VM; the event book's sessions are now dated by their plans, and every portfolio figure names a book left out
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-3 on 6a50403 (PR #109 merged `--admin --match-head-commit` 455eff4, trees equal), tagged after the release check's pytest, doc_audit, orient and preview steps passed on 455eff4; its reviewers then returned GO (workflow run wf_c19c6252-09b). The VM's site clone moved to it and the build published; Cloudflare's build of 6a50403 succeeded. The trading clone still at release-20261123-2, cef and c4 AUTO_ARMED present [V]
  - the reviewers' site findings, fixed in the commit that carries this entry: the missing-session check compared equity to $1 or 0.1%, which on a $1M account lets a $1,000 session through; it now requires each session's plan to have been decided on the previous reading's session (plan.json `asof`). The overview's P&L figure and chart now name a book left out, and a page with every book unreadable says why instead of "no traded session yet" [V]
  - on the VM's event records (2026-11-20, 2026-11-23): plan `asof` 2026-11-19 and 2026-11-20; the record reads 100,000.00 then 99,970.14 (−$29.86), as before [V]
- source: `dashboard/export.py` @ `6a50403` (the equity tolerance); `dashboard/site.py` @ `6a50403`; the VM's `quantt_state/events/<day>/plan.json` and verify.json, read 2026-11-24; the fixes are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-05 · Release: release-20261124-4 on the VM; the event book's P&L on the site becomes the move between its readings, so after-hours drift can no longer distort it
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-4 on 591f4db (PR #110 merged `--admin --match-head-commit` 0a4852b, trees equal), tagged after the release check's pytest, doc_audit, orient and preview steps passed on 0a4852b; its reviewers then returned GO (workflow run wf_48248878-36b). The VM's site clone moved to it and the build published; Cloudflare's build of 591f4db succeeded; the performance page reads "Return since 29 Sep 2026 (+$1,326)" on both addresses. The trading clone still at release-20261123-2, cef and c4 AUTO_ARMED present [V]
  - the quant review's finding, fixed in the commit that carries this entry: the event book's record summed Alpaca's `change_usd`, which runs from the official close, while its readings are taken after the close, so the drift between a reading and the next close fell out of the sum (the reviewer's probe: +$700 shown, +$200 moved). Each session's P&L is now the change between consecutive readings, which sums to the account's move exactly; the plan-date check still catches a missing session. On the VM's records the one traded session reads −$29.86, as before [V]
  - the all-unreadable page no longer says "the portfolio below is the other books only" over no portfolio [V]
- source: `dashboard/export.py` @ `591f4db` (`after_close` took `change_usd` from verify); the VM's site journal and `/srv/quantt-site`, read 2026-11-24 ~03:00 ET; the fix is in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-06 · Release: release-20261124-5 on the VM; with the 2026-11-23 official figures the portfolio read +0.06% time-weighted beside −$472, so the page names the return time-weighted and shows the P&L apart
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-5 on 5c947c4 (PR #111 merged `--admin --match-head-commit` 596ba7f, trees equal), tagged after the release check's pytest, doc_audit, orient and preview steps passed on 596ba7f. The VM's site clone moved to it and the build published. The trading clone still at release-20261123-2, cef and c4 AUTO_ARMED present [V]
  - the 2026-11-23 official end-of-day rows had landed: cef +$485.25 (equity $99,853.05), C4 −$2,253.57 ($99,704.56); the event book's after-close reading −$29.86. The session's −$1,798.18 takes the portfolio's P&L from +$1,325.93 to −$472.25; by book cef −$146.95, C4 −$295.44, events −$29.86, which the page's contribution table shows [V]
  - the portfolio's time-weighted return over the same 40 sessions is +0.06%: its gains came while one book traded and most of its losses on 2026-11-23, when three did, on about three times the capital. Both figures are right; the page showed them as "+0.06% (−$472)". The commit that carries this entry names the return time-weighted everywhere, shows the P&L as its own figure, and explains the difference in the method note [V]
- source: the VM's `quantt_state/{cef,c4}/eod_equity.csv` and the page built by release-20261124-5, read 2026-11-24 ~04:00 ET; `dashboard/build.py` @ `5c947c4` (the combined label); the labelling is in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-07 · Release: release-20261124-6 on the VM; the event book's session P&L now reads the same in its tile, its row and its record
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-6 on 13eb3a0 (PR #112 merged `--admin --match-head-commit` a62bce4, trees equal), tagged after the release check's pytest, doc_audit, orient and preview steps passed on a62bce4. The VM's site clone moved to it; the build published; Cloudflare's build of 13eb3a0 succeeded; both addresses read "+0.06% Time-weighted return since 29 Sep 2026" and "−$472 P&L since 29 Sep 2026" as separate figures. The trading clone still at release-20261123-2, cef and c4 AUTO_ARMED present [V]
  - the quant review of 596ba7f (workflow run wf_0e0e23f4-c81) found the event book's "That session" tile and its Latest session row still taking Alpaca's `change_usd` while its record takes the move between readings; they would first disagree at its second verified session, 2026-11-24. Fixed in the commit that carries this entry: one function gives a session's P&L to every figure (official, else the after-close record, else the reading). Its EXPORTER_SPEC row and the metrics docstring now say how the after-close record's change is made; the empty-portfolio message names every book and why [V]
- source: `dashboard/build.py` @ `13eb3a0` (`book_section` and `latest_sessions` read `equity_snapshot.change_usd`); the VM's site journal and both addresses, read 2026-11-24 ~04:40 ET; the fix is in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-08 · Release: release-20261124-7 on the VM; the release checks of release-20261124-6 and -7 returned GO, and the event book's tile caption is corrected
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-7 on a4385db (PR #113 merged `--admin --match-head-commit` 8daa34a, trees equal), tagged after its release check's pytest, doc_audit, orient and preview steps passed; its reviewers then returned GO (workflow run wf_989a2eb5-e7d). The VM's site clone moved to it and the build published; Cloudflare's build of a4385db succeeded. The trading clone still at release-20261123-2, cef and c4 AUTO_ARMED present [V]
  - the release check of a62bce4, the content of release-20261124-6 (workflow run wf_f5f1f7ac-3d5), passed every check and found nothing in review [V]
  - the one finding on 8daa34a, fixed in the commit that carries this entry: the event book's tile still carried the caption "account snapshot at verify (not the P&L of record)" under a session P&L now taken from the after-close record. The caption now says what each figure is [V]
- source: `dashboard/build.py` @ `a4385db` (`book_section` printed `equity_snapshot.kind`); the VM's site journal, read 2026-11-24 ~05:00 ET; the caption is in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-09-61 · Four row-level CRSP tables and the R2 inventories leave the repository and are git-ignored
- kind: incident
- era: ALPACA
- date: 2026-11-09
- figures:
  - none (a repository clean-up asked for by the team lead; no figure)
- source: `.gitignore` @ `3595ec8` (the block is added by this commit, on top of that main)
- supports: §5
- status: current

### E-2026-11-09-62 · Rulings on the repository's public exposure: secret scanning and push protection on, the halt alert's address moves to config, the admin list stays as it is
- kind: ruling
- era: ALPACA
- date: 2026-11-09
- figures:
  - none (rulings by the team lead: "Turn both on", "Gmail in ops/halt.py", "Keep all four")
- source: `.gitignore` @ `3595ec8` (the section is added by this commit, on top of that main)
- supports: §5
- status: current. The address change is PR #73

### E-2026-11-24-09 · Pull request #70 brought up to date, and a fifth CRSP-derived table joins it: the C4 families names table
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - none (the team lead's go, by question prompt: "Update it now"; no figure)
- source: `.gitignore` @ `b5c9913` (the `names_*.csv` line and its comment are added by the commit that carries this entry, on top of that main); `results/cef/cef_families/names_2026-10-12.csv` @ `b5c9913` (its columns include `current_shrcds`, `crsp_first`, `crsp_last` and `crsp_trade_rows` per fund)
- supports: §5
- status: current. E-2026-11-09-61 and -62 are this pull request's entries of 2026-11-09, renumbered on the merge because main had since used -01 and -02. The files leave the tree from this merge on; they stay in git history until the history rewrite, which is the team lead's to push

### E-2026-11-24-10 · The team's data/ copy in R2 for the analysts is merged (pull request #3): the team lead confirmed the analysts still need it
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - none (the team lead's answer by question prompt, "Yes, update it", to whether the analysts still need the R2 copy; no figure)
- source: `scripts/data/team_data.py` @ `56c2dd0`; `docs/SYSTEM.md` §5 "Sharing the desk's data" @ `b5c9913` (the row is added by the commit that carries this entry)
- supports: §5
- status: current. Ruled 2026-10-26, unmerged until now. On the merge, boto3 moved from requirements.txt to requirements-research.txt so the VM's trading venv is not rebuilt for a research package. The copy is as fresh as the team lead's last push (`team_data.py status` says when)

### E-2026-11-08-30 · The corporate-action gate's bond-ISIN misread is fixed on a branch: 58 of the 208 unreadable-party rows are bonds and leave the gate; the other 150 stay unresolved, two of the team lead's three rows among them
- kind: result
- era: ALPACA
- date: 2026-11-08
- figures:
  - over process dates 2025-11-01..2028-11-08 (feed read 2026-11-08, 3,638 rows) 208 rows had a party value the parser read as missing; 58 are US ISINs of bonds (57 partial calls, one reorganization), 148 a 9-character CUSIP-format value, 2 an exchange-suffixed code, 0 null or empty [V]
  - the fix classifies only the 58 as bonds: no other event changes (`saw` aside), the 24 malformed-row records are the same [V]
  - all 88 CUSIPs of the 87 funds carry numeric issue codes (84 `10`, 3 `20`, one `87`), so an alphabetic issue code cannot be a share of one of them [V]
  - a flat book would be refused on 17 of 23 sessions 2026-10-01..11-02 before the fix and 15 of 23 after it, and on 4 of 5 sessions 2026-11-03..11-09 before and after (feed as read 2026-11-08) [V]
  - db0847b7 (an Office Properties 8.375% 2029 Reg S bond) is resolved by the fix; e34ddd44 (SNTI CVRs, 816CVR021) and 6abeb209 (JAGX Series R conversion, 47010C847) stay unresolved; none of the three can be one of the funds [V]
  - the 25 new tests of `quantt/session/tests/test_ca_isin.py` fail on `a5b94c8`; the pins of what must not change also fail against a naive fix that classifies any 12-character string as a bond [V]
- source: `results/ops/CA_UNRESOLVED_ROWS_2026-11-08.md` @ `95d429c`; `quantt/broker/alpaca.py` @ `95d429c`; `results/ops/ca_unresolved_2026-11-08/measure.py` @ `95d429c`
- supports: §1, §5
- status: open. Fix unreleased; both books stay in report until the team lead's rulings and a release. A CUSIP-format party needs its own ruling before halt returns

### E-2026-11-09-30 · Team lead: "Build a check against our CUSIPs" and "Accept all three"; the corporate-action CUSIP check is built on a branch, not released
- kind: ruling
- era: ALPACA
- date: 2026-11-09
- figures:
  - rulings: "Build a check against our CUSIPs"; "Accept all three" (db0847b7 no action; e34ddd44 and 6abeb209 acked with `ca-ack`, both books, at the return to `halt`), relayed by the coordinating session [S]
  - the CUSIP table reads PROVED for both books over a 731-day lookback: 13 funds and 13 CUSIPs for the core, 74 funds and 75 CUSIPs for C4; IGR's old and new CUSIPs are both held [V]
  - `halt` over 2026-10-01..11-09 (28 sessions, the table as read 2026-11-09), before any fix, ISIN fix alone, with this check: flat book 21, 19, 0 of 28; the core as actually held 25, 25, 5 of 28 [V]
  - the core's 5 sessions are 10-01 to 10-07, on two worthless removals with `NOEA:XETR` and `NOEA:XTER` as party, dated 2026-09-28, the only rows still unresolved in the read [V]
  - C4 as held: 0 blocking on 11-04 and 11-05 (recorded), 0 on 11-06 and 11-09 (upper bound on 11-05's windows; C4's account keys are not on this machine) [V]
  - the 25 new tests of `quantt/session/tests/test_ca_cusip_table.py` fail on `0153db3` and on `935d1e3` [V]
- source: `results/ops/CA_UNRESOLVED_ROWS_2026-11-08.md` @ `d8f1c70`; `docs/SYSTEM.md` @ `d8f1c70`; `quantt/broker/alpaca.py` @ `d8f1c70`; `results/ops/ca_unresolved_2026-11-08/measure.py` @ `d8f1c70`
- supports: §1, §5
- status: open. Built on `ca-isin-fix`, unreleased; both books stay in report until reviewed and released, with `mode` and its two pins changed in that release

### E-2026-11-09-31 · Team lead: the corporate-action gate goes back to halt in tonight's release, and the two acks are dropped unless needed
- kind: ruling
- era: ALPACA
- date: 2026-11-09
- figures:
  - rulings: "Halt in tonight's release"; the acks for e34ddd44 and 6abeb209 "Drop them unless needed", answered directly [V]
  - `corporate_actions.mode` is `halt` in both book files from `1aab61d` [V]
  - with the gate's `"mode": "halt"` mapped back to `"report"`, all 50 fields of the core's synthetic session pin and all 12 of C4's equal the earlier pins byte for byte: against a clear feed halt and report trade the same [V]
  - on the real panels the core's pin moved only in `book`, `plan_json`, `run_record` and `send_json` [V]
- source: `ops/books/cef_discount_book.json` @ `1aab61d`; `ops/books/c4_families_book.json` @ `1aab61d`; `quantt/session/tests/test_panels_noop.py` @ `a822c44`; `src/deploy/tests/test_level_signal.py` @ `a822c44`; `docs/SYSTEM.md` @ `a822c44`
- supports: §1, §5
- status: open. Installs only on release-check GO, after the 2026-11-09 verify; cut from `ca-isin-fix`, so te4's dark code is not in it

### E-2026-11-09-32 · The release-check on dd2c084 returned NO-GO: four defects in the CUSIP table, fixed and re-measured
- kind: result
- era: ALPACA
- date: 2026-11-09
- figures:
  - NO-GO on `dd2c084`: a renamed fund's old CUSIP was not held, so a row quoting only it was proved foreign; an unreadable field on a CUSIP row raised out of the read; a list-valued party on another lookback row turned the table off; a repeated page token made 1,000 GETs. All reproduced on a fake session [V]
  - 12 new tests in `quantt/session/tests/test_ca_cusip_table.py` fail on `dd2c084` and pass on `4a3cf51` [V]
  - re-measured at `4a3cf51`: table PROVED, core 13 funds and 13 CUSIPs, C4 74 funds and 75 CUSIPs, unchanged, so no fund of ours carries a rename the table had missed [V]
  - `halt` over 2026-10-01..11-09 (28 sessions, the table as read that evening): flat 0 of 28, the core as held 5 of 28, 10-01 to 10-07 [V]
  - the real table read took 1.22 s (core) and 1.61 s (C4) from the laptop; not measured on the VM [V]
  - one fund row with no CUSIP keeps the table unproved until the row leaves the 731-day lookback; no such row exists today [V]
- source: `quantt/broker/alpaca.py` @ `4a3cf51`; `quantt/session/tests/test_ca_cusip_table.py` @ `4a3cf51`; `results/ops/ca_unresolved_2026-11-08/measure.py` @ `4a3cf51`
- supports: §1, §5
- status: open. A new release-check is needed on the fixed commit, with the preview run on current panels

### E-2026-11-24-11 · The team lead's rulings on the seven old pull requests: the corporate-action fix ships in report, "block later"; four merged or closed; #70 and #3 updated
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - none (rulings by question prompt: "Fix first, block later", "Go on all four", "Update it now", "Yes, update it", "Check each, then propose", the clean-up "Go", and "make sure all our sleeves are live on the vm and armed")
- source: `docs/SYSTEM.md` §5 "Team lead, 2026-11-24 — the old pull requests and the corporate-action gate" @ `c42686d` (the block is added by the commit that carries this entry); `ops/books/cef_discount_book.json` and `ops/books/c4_families_book.json` @ `c42686d` (`corporate_actions.mode` "report", unchanged by #68)
- supports: §5
- status: supersedes the 2026-11-09 ruling "Halt in tonight's release" (E-2026-11-09-31), which never shipped. #68 now carries the bond-ISIN fix and the CUSIP check with both books in report. E-2026-11-09-32's measurement (a flat book under `halt` refused 0 of 28 sessions over 2026-10-01..11-09, the core as held 5 of 28) is what blocking would have cost then; the team lead decides on `halt` after reading what the gate would have refused under report

### E-2026-11-24-12 · Correction: the C4 families names table stays tracked; untracking it broke 15 C4 tests, and the release check of 22cfa9b said NO-GO
- kind: correction
- era: ALPACA
- date: 2026-11-24
- figures:
  - release check of `22cfa9b`: pytest exit 1, 15 errors, all in `scripts/cef/tests/test_c4_paper_benchmark.py`, all `FileNotFoundError` on `results/cef/cef_families/names_2026-10-12.csv` [S]
  - doc_audit 0 DRIFT, 2 NOTE, 95 checks; orient and the DRY_RUN=1 cef preview as expected; both reviewers found no order-path defect in `report` [S]
- source: the release-check workflow's result, 2026-11-24 (run in a fresh worktree at `22cfa9b`); `.gitignore` @ `22cfa9b` (the `names_*.csv` line this entry's commit removes); `scripts/cef/c4_feasibility.py` @ `22cfa9b` (`NAMES_CSV`, also read by `scripts/cef/c4_families.py`, `scripts/data/fetch_alpaca_split_bars.py` and `scripts/data/stage_crsp_cef_families.py`)
- supports: §5
- status: supersedes the names-table part of E-2026-11-24-09. The table is restored byte for byte from `release-20261124-8`. Why the merge's own tests passed: `git rm --cached` left the file on disk in the worktree that ran them, so only a fresh checkout showed the fault. Splitting off its CRSP columns is `docs/ROADMAP.md` 7.37; the review's two other findings are 7.38 (the CUSIP table's shape checks, before any `halt`) and 7.39 (a deadline for the table's reads at the send)

### E-2026-11-24-13 · Release: release-20261124-13 carries the corporate-action fix with both books' gates in report; installed for the core and C4 armed, the events book untouched and armed
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - `release-20261124-13` is 8674d2a: main after PRs #73, #23, #46, #70, #3, #68 and #116. Two release checks: NO-GO on 22cfa9b (15 C4 tests read a table #70's update had untracked; E-2026-11-24-12), GO on 8674d2a (pytest exit 0 with no failure or error in a fresh worktree; doc_audit 0 DRIFT; both reviewers covered release-20261124-8..8674d2a and found no order-path defect in `report`) [S]
  - nothing under `quantt/deploy/`, `quantt/sleeves/`, `ops/sleeves/` or `requirements.txt` changed since release-20261123-2, so no venv step and no events install [V]
  - the replay through the tagged code (RUNBOOK §8.6 step 2): 98 runs replayed, none refused now [V]
  - installed 16:04 to 16:05 ET, after the day's sends, moved forward from 17:52 because the repository may go private (installs read the tag anonymously): a read-only precheck first (the VM saw the tag on origin at 8674d2a, no job running), then the core and C4 `--armed` (DRY_RUN=0 and AUTO_ARMED as before, timers read back active and enabled); `install_events_vm.sh` not run, the events send unit still DRY_RUN=0 with AUTO_ARMED. ops.prod_state read back: the VM ARMED at release-20261124-13 for the core and C4 [V]
  - the tags release-20261124-1 to -12 and -14 to -16 are the public site's (its own clone); -13 is this release [V]
  - follow-ups from the release checks, not blockers in `report`: docs/ROADMAP.md 7.37 (the names table's CRSP columns), 7.38 (the CUSIP table's shape checks, before any `halt`), 7.39 (a deadline for the CUSIP table's reads at the send) [S]
- source: `quantt/broker/alpaca.py` @ `8674d2a`; `quantt/session/corp_actions.py` @ `8674d2a`; `ops/books/cef_discount_book.json` and `ops/books/c4_families_book.json` @ `8674d2a` (`corporate_actions.mode` "report"); the VM's installer output and `ops.prod_state`, read on 2026-11-24
- supports: §1, §5
- status: current. `halt` for either book waits for the team lead's ruling (E-2026-11-24-11)

### E-2026-11-24-25 · Ruling: the repository goes private once the VM reads it with deploy keys; the installer accepts the ssh spelling first
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - GitHub traffic API, 2026-11-24: 1,276 clones from 338 sources in 14 days; CI, the VM and laptops are among them [S]
- source: `quantt/deploy/install_vm.py` @ `8674d2a` (the exact-https origin check this entry's commit widens to `ORIGIN_URLS`, `clone_origin`); `docs/RUNBOOK.md` @ `8674d2a` (8.13's https set-url, which this commit moves to ssh and follows with 8.14); `docs/SYSTEM.md` §5 "Team lead, 2026-11-24 — a private repository" and four tests in `quantt/deploy/tests/`, which fail against `8674d2a`, all added in this entry's commit
- supports: §5
- status: current. The team lead's reason: "i just dont want people copying our stratgey". The order: the installer change ships in a release while the repository is public, then deploy keys for `quantt` and `quantt-shadow`, set-url to ssh in the three VM clones, then the switch, confirmed with the team lead just before. Already done: the team lead's fork `simonjarviss/CreditTrading` made private, and GitHub taken off the site (`release-20261124-16`, site session). Waiting on: an org owner turning on private forking for the analysts

### E-2026-11-24-27 · Release: release-20261124-17 lets the VM installer read the repository over ssh; installed for the core and C4 armed, the events book untouched and armed
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - `release-20261124-17` is 428d588 (PR #118, merged as d11bc26 after origin/main was merged in and the `checks` workflow passed on the new head 7190f49). The release check said GO on 428d588: pytest exit 0 ("5204 passed, 2 skipped"); doc_audit 0 DRIFT, 2 NOTE; orient exit 0; preview DRY_RUN=1 exit 4 on this laptop's stale panels (not a code fault); both reviewers covered release-20261124-13..428d588 and found no order-path defect. A first attempt lost its connection to the API and returned nothing [S]
  - changed since release-20261124-13, among the paths the order path runs: only `quantt/deploy/vm/bootstrap.sh`. No session, broker, sleeve, unit-template or `requirements.txt` change, so no replay, no venv step and no events install [V]
  - installed 19:11 to 19:12 ET, after the 19:00 sessions and 19:10 collectors had finished. A read-only precheck came first (the VM saw the tag on origin at 428d588). Then C4's timers were disabled and the core's stopped. The `-13` installer's dry run accepted the tag over https. Then the core and C4 were installed `--armed`: DRY_RUN=0 and AUTO_ARMED as before, timers read back active. `install_events_vm.sh` was not run. Read back by `ops.prod_state`: the VM clone at release-20261124-17, the core and C4 ARMED, the events send DRY_RUN=0 with AUTO_ARMED present [V]
  - the shadow runner exited 3 at 18:50 ET with "3 (session, symbol) pair(s) have no primary print", after writing its marks, as on 2026-11-23. Unrelated to this release [V]
  - the release check's follow-ups, none on the order path: RUNBOOK 8.14's order for a fresh VM, corrected in PR #118; `docs/ROADMAP.md` 7.40 (ssh BatchMode for the installer's git calls) and 7.41 (`install_shadow_vm.sh` over ssh) [S]
- source: `quantt/deploy/install_vm.py` @ `428d588` (`ORIGIN_URLS`, `clone_origin`); `docs/RUNBOOK.md` 8.14 @ `d11bc26`; `docs/ROADMAP.md` 7.40 and 7.41 @ `d11bc26`; the release-check workflow's result and the VM's installer output, read on 2026-11-24
- supports: §5
- status: current. The repository is still public. The switch waits on two organisation settings an owner must turn on: deploy keys (the VM's two keys exist on the VM, and GitHub refused to add them: "Deploy keys are disabled for this repository") and private forking (E-2026-11-24-25)

### E-2026-11-24-40 · Ruling: the repository stays public for now; the switch to private is withdrawn, and bootstrap clones over https again
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - none (a ruling)
- source: `docs/SYSTEM.md` §5 "Team lead, 2026-11-24 — a private repository" @ `7ce6fc1` (the "Go private" row this ruling supersedes); `quantt/deploy/vm/bootstrap.sh` @ `7ce6fc1` (the ssh `ORIGIN` this entry's commit moves back to https); `docs/RUNBOOK.md` 8.13 and 8.14 @ `7ce6fc1`
- supports: §5
- status: supersedes the "go private" part of E-2026-11-24-25. The team lead: "we are gonna keep it public for now", given after the VM install of release-20261124-17 (E-2026-11-24-27), while deploy keys and private forking still waited on an org owner. Kept from the preparation: the site without GitHub (release-20261124-16), the team lead's fork `simonjarviss/CreditTrading` private, the installer accepting both spellings (release-20261124-17, which changes nothing while every clone is on https), and an unregistered `~/.ssh/github_deploy` for each VM user. Analysts keep write access and the rulesets stay enforced. `docs/ROADMAP.md` 7.40 and 7.41 are parked

### E-2026-11-24-14 · Release: release-20261124-8 on the VM; its release check returned GO, and the event book's caption is built from what its figures are
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-8 on 84a58e7 (PR #114, head 65c0aa7). The VM's site clone is at that tag; its 11:20 ET build published, and the site answered 200 [V]
  - the release check of 65c0aa7 (workflow run wf_9227d531-0fb) passed pytest, doc_audit, orient and preview, and returned GO with one low-severity finding [V]
  - that finding, fixed in the commit that carries this entry: the event book's caption printed "None" for a session with no P&L, dropped "(not the P&L of record)" from a snapshot figure, and said an unreadable end-of-day history was "not yet collected". `reading_note` builds the caption from the figure's source and the official record's state; three tests cover the three cases and fail on 84a58e7 [V]
- source: `dashboard/build.py` @ `84a58e7` (`book_section`); the VM's site clone and site journal, read 2026-11-24 ~11:30 ET; the caption is in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-15 · Ruling: the team page opens the site, Toronto photographs on research and contact, and a shorter portfolio section
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead, 2026-11-24: "when we open the page, it should be the team page which shows first, use toronto photos for research and contact pages, the protfolio results is too many analytics" (verbatim) [V]
  - the home page is the team page; the overview is at /overview/. The research page carries Ken Lund's "Financial District, Toronto, Ontario" and the contact page Dillan Payne's "Bay Street, Toronto, March 8 2025", both CC BY-SA 2.0 on Wikimedia Commons, credited on the page [V]
  - the portfolio section keeps four headline figures, the growth chart with its by-book switch, eight key figures and the latest session's P&L; the drawdown and daily P&L charts, monthly returns, correlation, contribution, and the Sortino, Calmar, VaR, expected shortfall and daily-distribution rows are removed. Built from the VM's records exported 2026-11-24 16:46 UTC, it read +0.06% time-weighted, −$472, Sharpe 0.08 over 40 sessions and a −2.65% maximum drawdown, as on the live page [V]
- source: `dashboard/build.py` @ `7a7d118` (the portfolio section before the change); the VM's records, exported 2026-11-24 16:46 UTC; the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-16 · Ruling: the portfolio's record starts on 24 Nov 2026, the earlier record kept apart; team titles; photograph credits in the footer
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead, asked whether to restart the site's figures at 24 Nov: "we should use today as the frist day for all books , but keep the old recrods too" (verbatim) [V]
  - the team lead: "on site tke away the Photograph: Dlsz, CC BY-SA 4.0 (and same for others), add portoflio manager under me, and quantitative trading analyst under the other 3" (verbatim) [V]
  - 24 Nov 2026 is the first session on which all three books trade a full plan: the event book's 23 Nov send placed 46 of its 219 orders, and Alpaca answered HTTP 429 "rate limit exceeded" to the other 173 (the VM's events send log and send.json for 2026-11-23, read 2026-11-24 ~12:25 ET); release-20261123-2 paces the trading host and waits out a 429 [V]
  - the record before 24 Nov, from the VM's records exported 2026-11-24 16:46 UTC: portfolio 29 Sep to 23 Nov 2026, −$472, +0.06% time-weighted, Sharpe 0.08 over 40 sessions, maximum drawdown −2.65%; Fixed Income Book −$147, Equity Cross-Asset Book −$295 from 4 Nov, Event Book −$30 on 23 Nov [V]
  - the 2026-11-24 event plan, decided 12:16 ET: 205 orders, gross $146,130.56 against the $149,937 exposure limit, no check predicting a refusal at send, `DRY_RUN=0` and `AUTO_ARMED` present [V]
- source: `dashboard/build.py` @ `ee05e4c` (each book from its first send before the change); the VM's events state for 2026-11-23 and 2026-11-24; the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-17 · Ruling: a pod overview on the team page, and a performance page for investors
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead: "team page should have a brief overview of the multi strategy pod we are running (written in plain english that is easy to understand using proper industry terminolog and no weird ai endings to sentences thaat run off / are weird), and the live perfromance shouldtnt have so much data as we scroll (no one rly cares about ome of the tables that are there, this should be intended for investors / public to view how we are performaing and show our fund statistics" (verbatim) [V]
  - the team lead, while that change was being made: "it should still demonstrate the live trading , risk ect (all regular metrics) for our portoflio and books" (verbatim) [V]
  - from the VM's records exported 2026-11-24 16:46 UTC, the fund facts after the close of 23 Nov 2026 read: paper capital $299,610, 77 positions (59 long, 18 short), gross exposure 107% and net exposure +4% of capital, 10 strategies [V]
- source: `dashboard/build.py` @ `6626d0e` (each book's own session, risk, execution and strategy tables, and the simulation scoreboard); the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-18 · Ruling and release: release-20261124-9 live on the site; the pages then cut to headings and figures, the team first
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-9 on 5edb846, a site-only release, was installed in the VM's site clone at 13:18 ET. The build published, and `/` served the team page with the three analysts' titles (read through event-driven.quantt.ca). The trading clone stays at release-20261123-2, with cef, c4 and events AUTO_ARMED present. Its release check (workflow run wf_e041438c-b22) passed every mechanical step; the execution review found no order-path change; the quant review failed on a network error [V]
  - the team lead: "there is too much uncesssary writing on the website, the live performance needs a more applicable pciture, this too much writing is in headers, explanations, tables ect. the performance page is fucking awful man" and "on the team page is should be the team icutes first then the pod descritption (which needs to be organized better)" (verbatim) [V]
  - the performance page's photograph is Francisco Gonzalez's "Tickers" (CC BY 2.0, Wikimedia Commons), credited in the footer [V]
- source: `dashboard/build.py` @ `5edb846` (the performance page before the change); the VM's site clone and site journal, read 2026-11-24 ~13:20 ET; the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-19 · Ruling and release: release-20261124-10 live; the overview deleted, the performance page as charts
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-10 on b76a7f4, a site-only release, was installed in the VM's site clone at 13:41 ET on the team lead's go ("just fucking check it and get it going"), after pytest and doc_audit passed on that commit and its diff from release-20261124-9 touched only `dashboard/`, docs and the evidence log. The public pages showed the change, and the trading clone stayed at release-20261123-2 [V]
  - the team lead: "delete overview page"; "delete fund facts and sources and methods on performance page, performance should be graphs and bar charts demonstrate returns, risk and positioning"; "with tables for overall stats" (verbatim) [V]
  - from the VM's records exported 2026-11-24 16:46 UTC, positioning after the close of 23 Nov 2026 read: session P&L −$1,798 (Fixed Income +$485, Equity Cross-Asset −$2,254, Event −$30 after close); 59 long and 18 short; gross 1.07x and net +0.04x of equity [V]
- source: `dashboard/build.py` @ `b76a7f4` (fund facts, sources and method, the latest-session table) and `dashboard/site.py` @ `b76a7f4` (the overview); the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-20 · Release: release-20261124-11 live; the release check of b76a7f4 found three site wordings and gaps, fixed
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-11 on 866d5ba, site only, was installed in the VM's site clone at about 14:05 ET. The public performance page showed the positioning charts and the earlier record; /overview/ answered 404. The trading clone stayed at release-20261123-2 [V]
  - the release check of b76a7f4 (workflow run wf_03cbeb9e-719): pytest, doc_audit and orient passed; the cef preview exited 4 on this laptop's stale panels (last close 2026-10-15), as before; both reviewers covered the range and found no order-path defect [V]
  - its three site findings, fixed in the commit that carries this entry: the team page said positions are "set from the day's data", wrong for the core books, which decide one evening and send at the next close; with no portfolio, a book left out for a reason other than an unreadable record went unnamed; "Eight strategies" was written into the text instead of read from the event book's record [V]
- source: `dashboard/site.py` and `dashboard/build.py` @ `866d5ba`; the VM's site clone, read 2026-11-24 ~14:06 ET; the fixes are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-21 · Ruling and release: release-20261124-12 live; the team page's four working rules taken out
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - release-20261124-12 on 0535b46, site only, was installed in the VM's site clone at 14:28 ET. The team page read "8 strategies around scheduled corporate events", counted from the event book's record. The trading clone stayed at release-20261123-2 [V]
  - the team lead, quoting the team page's four working rules (Systematic, At the close, Reconciled daily, Tested first): "take out this shit on team page" (verbatim). The pod section keeps its line and the three book cards [V]
- source: `dashboard/site.py` @ `0535b46` (`POD_RULES`); the change is in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-22 · Ruling: the performance page drops the record before 24 Nov and its date heading; positioning in detail
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead: "on performance, delete since 24 Nov 2026"; "on performance delte: Record before 24 Nov 2026 section (this is repalced by new starting nowthat will be at the top"; "the position could also be more detailed" (verbatim) [V]
  - from the VM's records exported 2026-11-24 16:46 UTC, positioning after the close of 23 Nov 2026 read: capital $299,610; long $166,319 and short $153,647; Fixed Income Book largest position 29% and top three 70% of gross; Equity Cross-Asset Book 15% and 42%; the event book's largest strategy by capital, unit trust termination, $34,750 in 15 names [V]
- source: `dashboard/build.py` @ `4c72747` (the record before 24 Nov and the four positioning charts); the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-23 · Release and ruling: release-20261124-14 live after a tag collision; the research page under construction
- kind: release
- era: ALPACA
- date: 2026-11-24
- figures:
  - the site was meant to be tagged release-20261124-13, but the other session had already tagged its trading release there (8674d2a). The tag command failed and the install after it still ran, so the site clone built the public site once from 8674d2a; the public site served that build from about 14:55:07 to 14:56:07 ET. The site was re-tagged release-20261124-14 (2ce506c) and reinstalled at 14:55:28. The trading clone stayed at release-20261123-2. The other session confirmed that its tag was unchanged and that main's privacy check held during that minute (aggregates only) [V]
  - the team lead: "make the research tab under consturction right now" (verbatim). The research page shows "Under construction"; its content is kept behind `RESEARCH_UNDER_CONSTRUCTION` [V]
- source: `dashboard/site.py` @ `2ce506c` (the research page before the change); the VM's site builds directory (/srv/quantt-site/builds, 14:55:07 and 14:55:28 ET) and the public site's cache headers, read 2026-11-24; the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-24 · Ruling: the pod described as QUANTT's event-driven and special situations desk; a link to quantt.ca; a LinkedIn share card
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead: "in the team, when it says the pod, we are a pod under quantt, running a event driven trading and special situations desk"; "add a link to quants website from ours: https://quantt.ca"; "can u give me a thumbnail logo for linkedin for the site" (verbatim) [V]
  - the share card (static/img/og-card.png, 1200x627) and a square 800x800 logo are drawn from the site's own logo, fonts and colours; both were also saved to the team lead's Desktop [V]
- source: `dashboard/layout.py` and `dashboard/site.py` @ `04be676` (before the change); the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-26 · Ruling: no GitHub link on the site, the repository going private
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - session 2027-bc relayed the team lead's request to take every GitHub link off event-driven.quantt.ca because the repository is going private; this session folded the change into its next site release, as agreed with 2027-bc [S]
  - removed: the header's GitHub link and mark, the research page's "Read the ledger" (a link into the repository) and "Source code on GitHub" buttons, and the sentence saying the research code is public. A test fails on any page that names GitHub [V]
- source: `dashboard/layout.py` and `dashboard/site.py` @ `65d72ee` (before the change); the change is in the commit that carries this entry, with `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-32 · Ruling and site change: AUM at the top; every book in the evening portfolio; one figure per session
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead asked for "our capital at the top (or AUM)" and why only the Event Book's P&L showed; by question prompt chose "AUM" and "Join on reading" [V]
  - why: the Fixed Income and Equity Cross-Asset books counted only on Alpaca's official end-of-day history, which lands at about 05:20 New York time; the Event Book, with no official history, counts on its after-close readings. So each evening the portfolio held the Event Book alone (live page, 24 Nov 2026 18:20 ET: "−$239", "Fixed Income Book not included: its first session from 24 Nov 2026 has not closed yet") [V]
  - the after-close reading's base (equity minus change, Alpaca's `last_equity`) equals the last official close to the cent on every session read on the VM: cef and c4, 19, 20, 23 and 24 Nov 2026 [V]
  - the after-close reading differs from the official close that later replaces it: cef 20 Nov $99,531.92 against $99,367.80 (+$164.12); c4 20 Nov $101,338.99 against $101,958.13 (−$619.14); cef 23 Nov +$73.89; c4 23 Nov +$8.26 [V]
  - the team lead then: "the portfolio numbers on the site also dont match and arnt uniform, we have 2 different pnl for portfolio". The live page showed the portfolio's P&L as −$239 in the headline and key figures (the Event Book alone) and +$1,293 in the positioning's session bars (all three books). After the official figures landed, the positioning's capital would still have been the evening reading while the record used the official close; it now takes the same record [V]
  - the page built with this change from the VM's records at 23:39 UTC on 24 Nov: AUM $300,821, return +0.43% time-weighted, P&L +$1,293 (Fixed Income −$68, Equity Cross-Asset +$1,600, Event −$239), every figure for 24 Nov an after-close reading, labelled; AUM equals the positioning's portfolio capital ($300,821) and the total P&L equals the key figures and the latest session's bars (+$1,293) [V]
- source: `dashboard/build.py` @ `1a4987b` (before the change); `pending_reading`, `portfolio` and `reading_note` with their tests in `dashboard/tests/test_build.py` are in the commit that carries this entry; VM records `cef|c4/eod_equity.csv` and `<day>/reconcile.json` read 2026-11-24 ~18:35 ET; `docs/SYSTEM.md` §5
- supports: §5
- status: current

### E-2026-11-24-33 · Rulings: the after-close note off; one set of figures in every state; the team page (campus, title case, QUANTT spelled out, no Queen's logo)
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead, quoting the two lines under the portfolio's headline figures ("Fixed Income Book and Equity Cross-Asset Book, 24 Nov 2026: account reading after the close. ..." and "Event Book: account readings after each close. ..."): "delete this" [V]
  - removed: the note and the function that wrote it. The latest session's bars still mark each after-close figure "(after close)", so the provisional figures stay labelled on the page [V]
  - the team lead: "the performance tab should always be consistent numbers throughout (even when alpaca numbers replace them), always". Every figure now comes from one computation; a session the portfolio leaves out is left out of every book; the positioning's capital and P&L are the portfolio's rows, and its total is shown only when it is the portfolio's newest session with every book in it. `test_every_figure_of_the_portfolio_agrees_in_every_state` checks six states [V]
  - tonight's page from the VM's records after the change: AUM $300,821 = the positioning's portfolio capital; total P&L +$1,293 in the headline, the key figures and the latest session's bars; books −$68, +$1,600, −$239 everywhere [V]
  - the team lead: "for the team tab lets use a queen's university campus picture instead, capitalize the titles (The Team), spell out what QUANTT means, small queens logo in the corner maybe". Done: Queen's campus, first quantt.ca's Grant Hall aerial, then (team lead: "the queens logo is too blurry"; "Sharper campus photo") the Douglas Library at dusk from Wikimedia Commons, 3008 px against the aerial's 1920 px, everettjsj2, CC BY-SA 3.0, credited; the team page's line on one line ("should be 1 line its 2 lines"); title case on every page title and section heading; "Queen's University Algorithmic Network & Trading Team", as quantt.ca's page title writes it (fetched 2026-11-24) [V]
  - not done: the Queen's logo. Queen's Student Group Identification Guidelines (August 2025, fetched 2026-11-24): "Student groups are not permitted to use Queen's University trademarked logos, graphics, or any extracted element from these logos/graphics in their logo or communications" [V]
- source: `dashboard/build.py` @ `89bc849` (before the change, `reading_note`, `positioning`); the change is in the commit that carries this entry, with `dashboard/layout.py`, `dashboard/site.py`, their tests and `docs/SYSTEM.md` §5; https://www.queensu.ca/brand-central/sites/bcwww/files/uploaded_files/Queens-University-Student-Group-Identification-Guidelines.pdf
- supports: §5
- status: current

### E-2026-11-24-70 · Ruling: this repository stays public and new research goes to the team lead's private repository; the Research tab stays under construction; a new public fork on the team lead's account
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead, on the research packs kept outside this repository (`~/Desktop/R2_export`: index rebalancing, options gamma, external data): "i want this research for myself"; by question prompt, "private repo on my personal github". Created: `simonjarviss/quantt-research`, private [V]
  - by question prompt, on this repository: "Keep public, new research private"; and on what still comes here: "Only what the VM runs". From 2026-11-24, idea cards, Explore results, research scripts, findings notes, ledger lines and research results' evidence entries go to the private repository under `desk/`; this repository takes a promoted book's config and code only. `results/IDEA_LEDGER.md` is closed to new lines after 2026-11-24 [V]
  - on the site's Research tab: "Maybe our outlook, but i want this research for myself". It stays under construction (`RESEARCH_UNDER_CONSTRUCTION` in `dashboard/site.py`, unchanged) [V]
  - "i want this repo shown on my github account repos": a public fork `simonjarviss/CreditTrading` was made from `main` at `b912a56`, main branch only (GitHub API, 2026-11-24). The earlier fork of that name, made private earlier the same day, no longer exists (the API returned 404) [V]
  - open, not ruled: whether analysts' research follows the same rule, and whether generic harness code (no results) may still come here [U]
- source: `docs/SYSTEM.md` @ `b912a56` (before the ruling); `CLAUDE.md` @ `b912a56` (before the ruling); the ruling's §5 block, the `CLAUDE.md` research rules and the ledger's closing note are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-71 · Ruling: the analysts' research stays public; generic harness code with no results stays public
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - the team lead, by question prompt, on the analysts' research (they have no access to `simonjarviss/quantt-research`): "Their research stays public". The analysts keep delivering research to this repository by pull request, with their ledger lines in `results/IDEA_LEDGER.md` [V]
  - on generic harness and library code with no results: "Public, if it shows no results (Recommended)". Study-specific scripts, notes, tables and ledger lines stay private [V]
  - these settle the two open lines of E-2026-11-24-70 [V]
- source: `docs/SYSTEM.md` @ `4ab7ab4` (before the ruling); `CLAUDE.md` @ `4ab7ab4` (before the ruling); the rows and wording are in the commit that carries this entry
- supports: §5
- status: current

### E-2026-11-24-60 · Result: the three paper books are deployed and traded cleanly on 24 Nov; the portfolio layer's sums agree with the accounts, and it leaves the events book outside the combined reads
- kind: result
- era: ALPACA
- date: 2026-11-24
- figures:
  - asked by the team lead: "make sure all our 3 sleeves are deployed porperly with no erros and overall portfolio layer is working as intended"; read 20:50 to 21:10 ET, read-only [V]
  - core: `DRY_RUN=0` + `AUTO_ARMED`, no HALT; 8 orders, 8 filled; VERIFY PASS. C4: same arming; 10 orders, 10 filled; VERIFY PASS [V]
  - events: all 8 sleeves decided on fresh shadow decisions; 205 orders sent, 0 rejected, 205 filled in full; the backup slot refused (exit 11); VERIFY PASS, ledger booked to 2026-11-24; the sleeves' ledger equals Alpaca's positions on all 222 symbols [V]
  - the events book's 1.5× gross cap binds with every sleeve at a quarter size: every sleeve scaled by 0.9586, to a gross of 1.46× equity [V]
  - HALVE/KILL (report) OK on both books, drawdown 1.60% (core) and 2.21% (C4) on the official series; `UNMEASURED` at every 22:00 decide, whose `would_on` is "refuse the decide" [V]
  - the corporate-action gate (report) reads BLOCKING on every session on both books, from Alpaca rows with no symbol; none of the rows resolves to a held name [V]
  - `ops.daily_page` sums core and C4 only; the public page's AUM $300,821 equals the three books' after-close readings summed, and its P&L +$1,293 their changes [V]
  - C4 since 2026-11-03 (15 sessions): realised vol 17.53%/yr against an effective target of 7.56%; beta to its universe's median return −0.60 (correlation −0.85); its factor report's EQUITY line at −0.440 of equity, REVIEW on 14 of 14 dates [V]
  - the vol raise's stops measured on the official series since 2026-11-03: core drawdown 1.13% (R1 10.14%), vol 5.85%/yr (R3 12.07%); C4 drawdown 2.43% (R1 10.04%), vol 17.53%/yr (R3 9.90%, judged at 60 sessions); neither due [V]
  - the team lead's rulings by question prompt the same evening: C4 "Research a fix first"; late NAVs "Measure it first"; the VM reboot "Tonight around 23:00 ET"; this record "Yes, PR to main" [V]
- source: `ops/orient.py` @ `b912a56`; `ops/daily_page.py` @ `b912a56`; `quantt/session/drawdown.py` @ `b912a56`; `results/ops/HEALTH_CHECK_2026-11-24.md` (in the commit that carries this entry); VM records read 2026-11-24 ~21:00 ET over ssh, not in the repository
- supports: §4, §5
- status: current

### E-2026-11-24-62 · Result: late NAVs at the 22:00 decide. The core decided on a NAV that later changed on 22 of 28 sessions; C4's NAV-repeat mask trimmed held funds for 39% of its dollars traded since its opening build
- kind: result
- era: ALPACA
- date: 2026-11-24
- figures:
  - core, 28 sessions with the stale-NAV gate's record (as-of 2026-10-14 to 2026-11-23): at least one late NAV on 22; 4.9 of 13 funds repeated at the decide on average; 85 of 136 repeats (62%) later replaced by a different NAV in the VM's panel [V]
  - core: size of the NAV error on the 85 late cases, median 24bp, 90th percentile 58bp, largest 131bp; $261,091 of $1,047,477 filled (25%) was in funds decided on a NAV that later changed [V]
  - C4, 15 sessions (2026-11-04 to 2026-11-24): 13.8 of 74 funds repeated at the decide on average; 148 of 207 (71%) later replaced; $48,273 of $124,550 filled after the opening build (39%) trimmed held masked funds, $26,575 of it on NAVs that later changed [V]
  - worst as-of weekday is Monday: core 7.0 repeated / 5.5 late, C4 27.3 / 18.0, on average [V]
  - on the 2026-11-24 session: the core decided 7 of 13 funds on the previous session's NAV; C4 trimmed five held funds for $23,523 of the $37,874 it filled [V]
  - not measured: when each NAV lands, and whether the later value is right (same source, no second source) [V]
- source: `quantt/session/nav_gate.py` @ `b912a56`; `src/deploy/sleeves/cef_discount.py` @ `b912a56`; `results/ops/late_nav_2026-11-24/measure.py` and `results/ops/late_nav_2026-11-24/by_session.csv`; `results/ops/HEALTH_CHECK_2026-11-24.md` §4 (all in the commit that carries this entry); VM plans, fills and NAV panels copied read-only 2026-11-24 ~21:30 ET, not in the repository
- supports: §4, §5
- status: current

### E-2026-11-24-63 · Rulings after the health check: research C4's equity tilt first; wait on repeated NAVs and decide as is at the final check; HALVE/KILL on the previous close; symbol-less corporate-action rows recorded, not blocking; the events cap to 1.6×; release after the half day
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - none (rulings, by question prompt on 2026-11-24 after E-2026-11-24-60 and -62: C4 "Research a fix first"; late NAVs "Measure it first", then "Wait on repeated NAVs" and, at the final check, "Decide on it as is"; HALVE/KILL "Previous close, labelled"; corporate-action rows with no symbol and no CUSIP "Record, don't block"; the events gross cap "Raise the cap to 1.6x instead", after Alpaca's paper docs said a paper balance cannot be changed after creation; the release "After the half day"; the reboot "Tonight around 23:00 ET"; this record "Yes, PR to main")
- source: `docs/SYSTEM.md` @ `b912a56` (§5, before the rows this commit adds); `results/ops/HEALTH_CHECK_2026-11-24.md` and `docs/SYSTEM.md` §5 "the health check of the three books" (in the commit that carries this entry); https://docs.alpaca.markets/us/docs/paper-trading (fetched 2026-11-24)
- supports: §5
- status: current

### E-2026-11-24-65 · Rulings: shadow-trade a SPY hedge on C4, in the shadow runner, with a read-only export of C4's plans; the live C4 book unchanged
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - none (rulings, by question prompt on 2026-11-24 after the C4 research ruled by E-2026-11-24-63 and its independent review: "Shadow the full hedge"; and, asked where it runs, "In the shadow runner", chosen over C4's morning P&L report and C4's runner record; the research write-up is kept in the team lead's private repository under the same evening's ruling that new research stays private)
- source: `docs/SYSTEM.md` @ `9fd8bc2` (§5, before the rows this commit adds); `docs/SYSTEM.md` §5 "the health check of the three books" (in the commit that carries this entry)
- supports: §5
- status: current

### E-2026-11-24-61 · Incident: the VM reboot ruled for about 23:00 ET did not run; the session's own scheduled step fires only while the session is idle, and it stayed busy until morning
- kind: incident
- era: ALPACA
- date: 2026-11-24
- figures:
  - the ruling: "Tonight around 23:00 ET", by question prompt on 2026-11-24; the step was a session-only scheduled job for 22:56, which runs only when the session is idle; the session was answering agents and question prompts until morning, so the job was still pending at 08:30 ET on 2026-11-25 and was cancelled then rather than reboot during a trading day [V]
  - nothing else was affected. VM read at about 08:31 ET on 2026-11-25: clone at `release-20261124-17`; up 5 days 9 hours; `/var/run/reboot-required` still present; the 2026-11-25 plans decided for the core (13 orders) and C4 (6 orders), 0 refusals each; core, C4 and the events send each `DRY_RUN=0` with `AUTO_ARMED` present, as before [V]
  - the team lead's ruling on 2026-11-25: reboot "With the weekend release" (E-2026-11-25-60) [V]
  - the lesson: a step that must happen at a time is watched from the session, not left to a session-only timer [V]
- source: `docs/SYSTEM.md` @ `61219ed` (§5, the reboot row); the VM read is ssh output of this session, not in the repository
- supports: §5
- status: current

### E-2026-11-24-67 · Rulings on the runner build: the late-NAV wait ends at 06:00, no CEFConnect under `wait`, and corporate-action rows that name nothing are INFO in data QA
- kind: ruling
- era: ALPACA
- date: 2026-11-24
- figures:
  - none (rulings, by question prompt on 2026-11-24 after the build of E-2026-11-24-63's changes showed that, with CEFConnect down, most decides would wait until 14:30: the wait's cutoff "At the first morning slot, 06:00", superseding "at the final check"; CEFConnect under `wait` "Stop reading it"; rows that name nothing in data QA "Show them as INFO". Built on branch `runner-rulings-20261124` and reviewed GO for the weekend release check)
- source: `docs/SYSTEM.md` @ `61219ed` (§5, before the rows this commit adds); `docs/SYSTEM.md` §5 "the health check of the three books" (in the commit that carries this entry)
- supports: §5
- status: current

### E-2026-11-25-60 · Rulings: the reboot moves to the weekend release; the C4 hedge books stay off the public site; the C4 study goes to the private repository with its helper inside
- kind: ruling
- era: ALPACA
- date: 2026-11-25
- figures:
  - none (rulings, by question prompt on 2026-11-25: the missed reboot (E-2026-11-24-61) "With the weekend release"; the two simulated C4 hedge books on event-driven.quantt.ca "Keep them off the site"; the C4 study "Push; helper inside the study", committed to `simonjarviss/quantt-research` under `desk/` with `neutralise_row` in the study's own script, so this repository's harness is unchanged)
- source: `docs/SYSTEM.md` @ `61219ed` (§5, before the rows this commit adds); `docs/SYSTEM.md` §5 "the health check of the three books" (in the commit that carries this entry)
- supports: §5
- status: current

### E-2026-11-25-70 · Rulings on the closing auction: rule 3 stands until a go-live proposal carries an MOC cap and a live impact test; a read-only forward record is built; no paid imbalance data
- kind: ruling
- era: ALPACA
- date: 2026-11-25
- figures:
  - none (rulings, by question prompt on 2026-11-25: real-money orders and order-path rule 3 "Decide at go-live"; the daily forward record of would-be MOC size against the closing cross "Build it"; NYSE's order-imbalance history "No, not now". The closing-auction study they follow is in `simonjarviss/quantt-research` under `desk/`, private by the 2026-11-24 ruling)
- source: `docs/SYSTEM.md` @ `c0e4692` (§5, before the block this commit adds); `docs/SYSTEM.md` §5 "the closing auction" (in the commit that carries this entry); `.claude/skills/go-live/SKILL.md` (the capacity row, in the same commit)
- supports: §5
- status: current

### E-2026-11-24-64 · Method: the four runner rulings of 2026-11-24 built for one release (late NAVs wait, HALVE/KILL on the freshest row, nameless corporate-action rows recorded, the events cap at 1.6×); with the keys absent the session is b912a56's
- kind: method
- era: ALPACA
- date: 2026-11-24
- figures:
  - the rulings are E-2026-11-24-63's, by question prompt: "Wait on repeated NAVs" and, at the final check, "Decide on it as is"; "Previous close, labelled"; "Record, don't block"; "Raise the cap to 1.6x instead" [S]
  - built as: `data.stale_nav = "wait"` in both books (the core's was `report`; C4 had none), `risk.drawdown_read = "freshest"` in both, the corporate-action reader's `names_nothing` label with no key, and `max_gross_x_equity` 1.6 in `ops/sleeves/events_sleeves.json` [V]
  - the measurements they rest on: sessions with at least one late NAV, core 22 of 28 and C4 14 of 15; "$48,273 of $124,550 filled after the opening build (39%) trimmed held masked funds"; "the plan scaled every sleeve by 0.9586, to a gross of $146,125 on $99,892 (1.46×)"; "the core's 11-24 read has one, `3d567376` (a worthless removal dated 2026-11-23), applied to all 13 held names" [S]
  - sessions with at least one NAV that repeated at the decide and never changed in the panel afterwards (`stands` > 0), on which `wait` would have decided at the 14:30 final check with CEFConnect down: core 22 of 28, C4 9 of 15; counted in this session from by_session.csv, one count, not re-derived by build_pack [U]
  - the no-op: with `data.stale_nav` absent, `report` and `on`, `risk.drawdown_read` absent, and corporate-action rows that each name a symbol or carry a CUSIP, every output of the 22:00 decide, the 14:30 final check and the armed 15:52 send (exit codes, plan.json, nav_gate.csv, run records, send.json and the orders sent) is the same bytes on b912a56's code (`git archive b912a56`, unseeded and under PYTHONHASHSEED 1) and on this tree, on three books: a synthetic 13-fund panel, a copy of the real panels through 2026-09-25 with the live spec v9, and C4's generated 74-fund panel [V]
  - every new test of the changed behaviour fails when run on b912a56's code, 2026-11-24 [V]
  - the slots: the session job fires every :00 and :30 on every day, plus 15:52, 15:55, 12:52 and 12:55 on weekdays, and C4's is the same schedule; run firing by firing on a day whose repeat never changes, the book decides once, at 14:30 (11:30 on a 13:00 close), and sends once, at 15:52 (12:52), every earlier slot waiting and none running from 01:00 to 06:00 [V]
  - what the events SEND allows at 1.6×: a plan at the cap uses 80% of equity in Reg T initial margin, and a set that does not add gross is refused by Reg T only below 80% of the planned equity (75% at 1.5×); maintenance passes while the account's measured ratio is at most 62.5% (66.7% at 1.5×); a set that adds gross is held to 1.6 × the lower of planned and live equity [V]
  - Alpaca's paper-trading docs, fetched 2026-11-24: "You cannot change the account balance after it is created, unless you reset it" [S]
- source: `results/ops/HEALTH_CHECK_2026-11-24.md` @ `08ffde8`; `results/ops/late_nav_2026-11-24/by_session.csv` @ `08ffde8`; `results/report/EVIDENCE_LOG.md` @ `9fd8bc2` (E-2026-11-24-63, branch `records-healthcheck-20261124`, PR #124); `quantt/session/nav_gate.py` @ `b912a56` (before the change); the change, `docs/RUNNER.md` "As built (2026-11-24)" and `quantt/session/tests/test_rulings_20261124_noop.py` are in the commit that carries this entry; https://docs.alpaca.markets/docs/paper-trading
- supports: §5
- status: current. On branch `runner-rulings-20261124`, committed locally, not pushed, not merged, installed nowhere; released on the VM only on the weekend of 2026-11-28/29 (E-2026-11-24-63: "After the half day"). The health check's note and E-2026-11-24-60 to -63 reach `main` with PR #124

### E-2026-11-25-61 · Method: the events paper account gets the same P&L of record as the core and C4, through the collector's own end-of-day step, and appears on prod_state, orient and the daily page
- kind: method
- era: ALPACA
- date: 2026-11-25
- figures:
  - the team lead's ruling, by question prompt on 2026-11-25: "Build now, ship Saturday" (the events account's end-of-day history as its official daily P&L, by the same code as the core's and C4's; installed with the weekend release on 2026-11-28) [S]
  - where it runs: `python3 -m quantt.collect --book events` runs only `step_eod_equity`, the core's and C4's function, into `<events state>/eod_equity.csv`; its unit `quantt-events-collect` is written by `quantt/sleeves/deploy/install_events_vm.sh`, which owns the events key file, state directory and units, at :20 and :50 from 17:20 to 08:50 New York, DRY_RUN=1; the installer now requires `--eod-from` (the account's first funded date, the team lead's to state) [V]
  - the collector: 6 new events tests fail on f1003a8's `collect.py` and pass on this one, the half-day case among them (a 2026-11-27 point stamped 17:00 New York is refused at 16:50 and written at 17:20); the core's four collector plans and C4's runs with and without its start are byte-identical to f1003a8's on the same fakes (exit codes, printed lines, client calls, subprocess commands, every file written) [V]
  - the installer: 12 tests render the collect units and run the argument parse from the script's own functions under `sh` (also run by hand under dash); all 12 fail on f1003a8's script [V]
  - the surfaces: 18 tests of `ops.prod_state`, orient PNL and `ops.daily_page`; every one fails with f1003a8's three modules; with no events record anywhere the core's and C4's readings, rendered lines, PNL blocks and daily-page sections equal f1003a8's, loaded from git; the daily page's combined section gains only the line naming events as left out [V]
  - the public site: no code change; 4 tests pin that the Event Book moves from its after-close readings to its official history once `eod_equity.csv` exists, and is left out, never put back on its readings, when that file is unreadable; 3 of them fail against a mutant exporter that never reads the events file [V]
  - not extended: `scripts/ops/pnl_report.py` (the CEF books' NAV, discount and factor attribution does not apply); HALVE and KILL for events (ROADMAP 7.4, the team lead's levels) [V]
  - `python3 -m pytest`: exit 0 on the working tree that this commit holds [V]
  - `python3 -m ops.doc_audit --check`: 0 DRIFT, 2 NOTE (both present on f1003a8, neither in a file this change touches) [V]
  - no broker call and no VM read in this work; no figure about the events account is quoted [V]
- source: `quantt/collect/collect.py` @ `f1003a8`; `quantt/sleeves/deploy/install_events_vm.sh` @ `f1003a8`; `ops/prod_state.py` @ `f1003a8`; `ops/orient.py` @ `f1003a8`; `ops/daily_page.py` @ `f1003a8`; `docs/RUNNER.md` @ `f1003a8` ("As built (2026-11-25)" and the changed files and tests are in the commit that carries this entry)
- supports: §1, §5
- status: current. Built on branch `events-pnl-of-record`, committed locally, not pushed, not merged, installed nowhere. Not live until the weekend release: the events installer must be re-run with `--eod-from`, which re-renders every events unit with DRY_RUN=1, and the team lead re-arms the send unit on a go

### E-2026-11-25-62 · Rulings and review fixes on the events P&L of record: its record starts 2026-11-20, the daily page sums all three accounts only, and the banner leaves the events reads out
- kind: ruling
- era: ALPACA
- date: 2026-11-25
- figures:
  - the team lead's rulings, by question prompt on 2026-11-25, after an independent review of 573a1a4 returned GO with should-fix items: the events installer's `--eod-from` "20 Nov 2026"; the daily page's combined line "All three only" [S]
  - why 2026-11-20: the events account's first scheduled plan, on 2026-11-20, read its equity as $100,000.00, and nothing traded before it (E-2026-11-20-10) [S]
  - the combined line sums every account over the sessions all of them share, so it restarts on the events account's first official session; one line now says so and points to each book's own section for the core and C4 record before it [V]
  - review fix 1: the SessionStart banner's 3-second ssh call passes `books=ops.prod_state.OTHER_VM_BOOKS`, so the events reads (eight remote commands, three python starts) stay out of it; orient keeps them [V]
  - review fix 2: docs/RUNBOOK.md 8.6 says a rollback past this release must first stop and remove `quantt-events-collect.service` and `.timer` by hand, because the older installers neither know nor remove them [V]
  - review fix 3: each events timer's is-enabled is read on its own; a timer whose LoadState is not-found reads "not installed yet" and hides nothing else, and no raw reading is printed; arming is still read from the send timer [V]
  - review fix 4: a book behind on the daily page names the account(s) ahead instead of "the other accounts"; the two-account wording is unchanged [V]
  - eight new or changed tests fail with 573a1a4's `ops/prod_state.py`, `ops/daily_page.py` and `.claude/hooks/book_state.py`, among them the real per-timer line run under sh against a fake systemctl; the core's and C4's no-op proofs against f1003a8 still pass [V]
  - `python3 -m pytest`: exit 0; `python3 -m ops.doc_audit --check`: 0 DRIFT [V]
- source: `ops/prod_state.py` @ `573a1a4`; `ops/daily_page.py` @ `573a1a4`; `.claude/hooks/book_state.py` @ `573a1a4`; `docs/SYSTEM.md` @ `573a1a4` (§5, the three events rows, and the changes and tests, are in the commit that carries this entry)
- supports: §5
- status: current. On branch `events-pnl-of-record`, committed locally, not pushed, not merged, installed nowhere. The `--eod-from 2026-11-20` value is written into docs/RUNBOOK.md 8.6 and quantt/sleeves/deploy/README.md for the weekend release

### E-2026-11-25-63 · Method: the events VERIFY word, PASS, WATCH or FAIL, on the morning page and in orient, as VERIFY wrote it
- kind: method
- era: ALPACA
- date: 2026-11-25
- figures:
  - the ruling it serves, relayed in the session on 2026-11-25: a day whose events buying-power fit keeps less than half the opening notional reads WATCH, "so it shows on the morning page"; the runner prints `<date> WATCH events <reason>`, exit 0, `ok` true and a `watch` list in verify.json (`quantt/sleeves/run.py` @ `a815f31`, branch `runner-rulings-20261124`, not merged) [S]
  - `ops.daily_page` now carries the events account's newest verdict line, read on the VM as the last `<date> <PASS|WATCH|FAIL> events` line of `logs/verify.out.log` (`sudo cat | grep | tail`, one line leaves the VM), and shows the word as written, in bold, with its reason; no line, a missing log or a malformed line is UNMEASURED and named [V]
  - `ops.prod_state` (orient PROD) derives the word from the newest verify.json by the runner's own rule (FAIL if not `ok`, else WATCH if `watch` holds an item, else PASS) and lists the watch items; a record with `ok` true beside a fail, or a `watch` that is not a list, is UNMEASURED; the rule agrees with `a815f31`'s `_verdict` on all six combinations, checked by executing that function from the branch's file [V]
  - before the runner branch is merged the word is PASS or FAIL and both surfaces show it unchanged; the WATCH case showed PASS on cd71c05 and that test fails there, as do the new daily-page, record and real-line tests [V]
  - the core's and C4's no-op proofs against f1003a8 (prod_state, orient, daily_page) still pass [V]
  - `python3 -m pytest`: exit 0; `python3 -m ops.doc_audit --check`: 0 DRIFT [V]
- source: `ops/daily_page.py` @ `cd71c05`; `ops/prod_state.py` @ `cd71c05`; `quantt/sleeves/run.py` @ `a815f31` (the changes and tests are in the commit that carries this entry)
- supports: §5
- status: current. On branch `events-pnl-of-record`, committed locally, not pushed, not merged, installed nowhere. Not done here: the public site's exporter reads `ok` only and shows a WATCH day as PASS (noted on `a815f31`)

### E-2026-11-25-64 · Rulings: the three paper books move to IBKR paper for MOC, all three in the team lead's existing paper account with a per-book ledger, each cut over only after ten side-by-side sessions that match or beat Alpaca
- kind: ruling
- era: ALPACA
- date: 2026-11-25
- figures:
  - core on Alpaca to the 2026-11-24 close: 34 of 38 sessions traded; 251 of 251 orders filled in full since 2026-10-07; fill against the official close, per session, median +9.22bp and mean +7.08bp; fill P&L −$816.27, hold P&L +$763.70 [S]
  - C4 on Alpaca to the 2026-11-24 close: 13 of 16 sessions traded; 55 of 55 orders filled in full; fill against the official close, per session, median +9.74bp and mean +11.63bp; fill P&L −$169.80, hold P&L +$1,127.17 [S]
  - the rulings, by question prompt on 2026-11-25, as `docs/SYSTEM.md` §5 quotes them: "Move paper books to IBKR paper"; the bar "equaly as good if not better"; "Side by side, 10 sessions"; the existing IBKR account, still open, because "we cant pay for a account"; "All three together"; "No phone"; "Start now, ship later"; then "copy all our existing logic and execution strategy for all 3 sleeves and stratgies on our ibrk account hosted on a vm (whatever we can do for free / stuednt account free)" and "get it all done locally, tested and working then host it on the vm, then push to git"; the Gateway's login "Yes, store the paper login"; and how soon a book switches, "1 clean session" (narrowing "Side by side, 10 sessions") [S]
- source: `results/ops/ibkr_paper_move_2026-11-25/baseline.csv` (in the commit that carries this entry, from local copies of the VM's verify records read 2026-11-24 evening); `docs/SYSTEM.md` @ `3dd9911` (§5, before the block this commit adds); `results/ops/IBKR_PAPER_MOVE_2026-11-25.md` and `docs/SYSTEM.md` §5 "the paper books move to IBKR paper" (in the commit that carries this entry)
- supports: §5
- status: supersedes 2026-10-28's "Where paper runs meanwhile: Alpaca paper, unchanged" (a ruling recorded in `docs/SYSTEM.md` §5, not an evidence entry)

### E-2026-11-26-60 · Release: release-20261126-1, the IBKR paper twin, installed on the VM from its own clone, NOT armed; the Alpaca books unchanged
- kind: release
- era: ALPACA
- date: 2026-11-26
- figures:
  - release-20261126-1 = 4a069fc, merged to main through PR #131 after the fifth release check (GO; the four earlier runs NO-GO, each fixed) [S]
  - installed into /home/quantt/prod/quantt-twin with its own venv; every twin job unit DRY_RUN=1, no AUTO_ARMED; the Alpaca books' clone stays at release-20261124-17 [S]
  - on the VM before the tag, in staging and again from the tag: IBC logged in to the paper account with no 2FA; send --dry on 2026-11-25's saved plans built 201 MOC orders (est. $446,569), buying power USD 2,221,931.80 against a need of $386,589.07 at IBKR's USDCAD midpoint bar of 1.42435; the paper account is CAD-based and held 2 positions from 2026-09-28, seeded once under `legacy` [S]
- source: `results/ops/IBKR_PAPER_MOVE_2026-11-25.md` @ `4a069fc`; `docs/RUNBOOK.md` §9 @ `4a069fc`
- supports: §5
- status: current

### E-2026-11-26-61 · Rulings: the IBKR twin is auto-armed from Friday 2026-11-27; the books stay side by side until the team lead rules; the weekend release moves to Sunday 16:00 with arming restored after it
- kind: ruling
- era: ALPACA
- date: 2026-11-26
- figures:
  - the rulings, by question prompt on 2026-11-26, as `docs/SYSTEM.md` §5 quotes them: "Yes, auto-arm from Friday" (shown the dry run of 2026-11-25's plans: 201 MOC orders, est. $446,569); "Keep side by side until I rule"; the release "sunday 4pm"; "Yes, restore as armed now"; "Stay armed; it refuses itself"; events capital "$170,500 (sum of its sleeves)"; the Alpaca log fix "Yes, in Sunday's release"; the shadow runner's logs and the installer's root writes through quantt-owned paths, both "Yes, in Sunday's release" [S]
- source: `docs/SYSTEM.md` @ `4a069fc` (§5, before the block this commit adds); `docs/SYSTEM.md` §5 "arming the IBKR twin, the switch, and the weekend release" (in the commit that carries this entry)
- supports: §5
- status: supersedes, for the switch, E-2026-11-25-64's "1 clean session" (narrowed: the team lead rules)

### E-2026-11-27-60 · Incident: the IBKR twin's first armed session stopped after its first order, and the events book planned nothing on 2026-11-27
- kind: incident
- era: ALPACA
- date: 2026-11-27
- figures:
  - the twin's 12:30 send: 31 MOC orders, every gate passed; the first, a new short, stayed PendingSubmit with no IBKR message or warning for the 10 s wait, so the batch stopped with 0 of 31 counted sent (exit FAIL); the 12:40 backup refused, correctly, because a set was already headed for the auction [S]
  - the twin's verify at 17:45: FAIL; 1 symbol filled, at 113.0 bp from the official close; 3 bookings; the ledger reconciled with IBKR on every symbol [S]
  - the events plan refused at every slot that day ("NetError: no usable close for <symbol>, which the plan holds"); Alpaca had that symbol's daily bar for 2026-11-25. Cause: three sleeves held it in shares summing to zero, so the plan never asked for its close, every sleeve held, and the gross cap's truncation gave a non-zero net [S]
  - the core and C4 books at Alpaca sent 13 and 1 orders as normal [S]
- source: `quantt/broker/ibkr.py` @ `64482a4` (`place_moc`: the open-order look only after a warning); `quantt/sleeves/net.py` @ `64482a4` (`apply_limits`); `quantt/sleeves/ledger.py` @ `e0c6274` (`held_symbols` docstring); `quantt/twin/tests/test_send.py` @ `e0c6274`; `quantt/sleeves/tests/test_run.py` @ `e0c6274`
- supports: §5
- status: current

### E-2026-11-29-61 · Rulings: both of Friday's failures are fixed before the Sunday release; the twin asks IBKR's open orders before stopping on an unanswered order
- kind: ruling
- era: ALPACA
- date: 2026-11-29
- figures:
  - none (a ruling): "Fix both, then release"; "Ask IBKR, then continue", as `docs/SYSTEM.md` §5 quotes them
- source: `docs/SYSTEM.md` @ `e0c6274` (§5 "Team lead, 2026-11-29 — Friday's two failures, fixed before the Sunday release")
- supports: §5
- status: supersedes, for the release hour only, E-2026-11-26-61's "sunday 4pm"

### E-2026-11-29-62 · Release: release-20261129-1 installed on the VM; the core, C4, events and twin books all armed after it
- kind: release
- era: ALPACA
- date: 2026-11-29
- figures:
  - release-20261129-1 = eb26eab, merged to main through PR #132 after a release check GO (the checks re-run with a copy of the VM's panel; the two reviews of the same commit reused), after two NO-GO checks whose findings were fixed [S]
  - the preview at the tag built the same 4-order core plan for 2026-11-30 as the VM's own, plan_sha f06f4b7a…; the replay of the VM's day records refused 0 runs now (core 104 replayed, C4 32) [S]
  - after the installs every send unit reads DRY_RUN=0 with AUTO_ARMED present (core, C4, events, twin); the VM rebooted first; the Gateway logged in by itself [S]
- source: `docs/SYSTEM.md` @ `eb26eab` (§5, the 2026-11-29 block); `quantt/deploy/install_vm.py` @ `eb26eab`
- supports: §5
- status: current

### E-2026-11-29-63 · Incident: the IBKR Gateway was down all Sunday after IBC's 03:00 exit, and the C4 shadow feed refused at its first install
- kind: incident
- era: ALPACA
- date: 2026-11-29
- figures:
  - the Gateway unit exited with status 0 at 03:00 on Sunday 2026-11-29 and, under Restart=on-failure, was not restarted until the release's reboot [S]
  - the C4 feed installer refused while the Gateway ran (it counted it as a book's job); run with the Gateway stopped, the exporter refused, correctly, because the twin's runtime folders were reachable from its unit; no feed file was written [S]
- source: `quantt/deploy/install_twin_vm.sh` @ `eb26eab` (Restart=on-failure); `scripts/ops/deploy/install_c4_shadow_feed_vm.sh` @ `eb26eab` (KEY_DIRS and the running-job check)
- supports: §5
- status: current

### E-2026-11-29-64 · Rulings: the core and C4 books stay armed through the install; the Gateway and C4 feed fixes ship tonight as release-20261129-2
- kind: ruling
- era: ALPACA
- date: 2026-11-29
- figures:
  - none (a ruling): "Yes, keep both armed"; "Fix (1) and (2) tonight", as `docs/SYSTEM.md` §5 quotes them
- source: `docs/SYSTEM.md` @ `eb26eab` (§5, the 2026-11-29 block that this commit extends)
- supports: §5
- status: current

### E-2026-11-29-65 · Release: release-20261129-2 installed on the VM; the Gateway restarts on any exit and the C4 shadow feed writes; every book still armed
- kind: release
- era: ALPACA
- date: 2026-11-29
- figures:
  - release-20261129-2 = afc68fb, merged through PR #133 after a release check GO; the order path is byte-identical to release-20261129-1 [S]
  - core and C4 re-installed with --armed on the team lead's go ("Yes, keep all armed"); the twin re-installed and its send restored to DRY_RUN=0; quantt-ibgw.service reads Restart=always; the C4 feed's first run wrote 4 files readable by the shadow user and not writable by it; 0 failed units [S]
- source: `quantt/deploy/install_twin_vm.sh` @ `afc68fb`; `scripts/ops/deploy/install_c4_shadow_feed_vm.sh` @ `afc68fb`
- supports: §5
- status: current

### E-2026-11-29-66 · Rulings: everything is fixed in release-20261129-3 with every book kept armed; the site's latest-session row reads the record; the twin looks a second time at 30 s
- kind: ruling
- era: ALPACA
- date: 2026-11-29
- figures:
  - none (a ruling): "fix it all now, we need our stratgey deployed properlu"; then "Yes, keep all armed", "Record's newest row" and "Second look at 30 s", as `docs/SYSTEM.md` §5 quotes them
- source: `docs/SYSTEM.md` @ `afc68fb` (§5, the 2026-11-29 block that this commit extends)
- supports: §5
- status: current

### E-2026-11-29-67 · Incident: the site's latest-session row showed the Event Book's last traded session beside the other books' newest, so its capital column did not sum to the AUM
- kind: incident
- era: ALPACA
- date: 2026-11-29
- figures:
  - the events book traded no session on 2026-11-27, so its newest verify day was 2026-11-25 while the other books' was 2026-11-27; the headline and key figures, read from the record, were unaffected [S]
- source: `dashboard/build.py` @ `afc68fb` (`positioning`, `session_pnl`, `session_equity`); `dashboard/export.py` @ `afc68fb` (`session_sleeves`)
- supports: §5
- status: current

### E-2026-11-29-68 · Result: C4's "z=+nan" reason line was a held fund the NAV-repeat mask took out of the day, which the band traded to its edge; the line now says so, with every target unchanged
- kind: result
- era: ALPACA
- date: 2026-11-29
- figures:
  - the fund's NAV on 2026-11-27 equalled its previous NAV row, so `nav_repeat_mask` gave it no discount that day; its target was zero and the band traded the held position to the band edge, the researched policy (M1) [S]
  - the reason text changed only: on a synthetic panel every target's side, weight and quantity is identical before and after, and `decide.plan_sha` reads the wire fields only [S]
- source: `src/deploy/sleeves/cef_discount.py` @ `afc68fb` (the weight targets' reason line); `quantt/session/decide.py` @ `afc68fb` (`plan_sha`)
- supports: §5
- status: current

### E-2026-11-30-60 · Release: release-20261129-3 installed for the twin and the site on Monday morning; the shared Alpaca clone stays at release-20261129-2
- kind: release
- era: ALPACA
- date: 2026-11-30
- figures:
  - release-20261129-3 = bf9bb7e, merged through PR #134 after a release check GO (the check of 2d358c8 was NO-GO on the twin's placement bound and is fixed in bf9bb7e) [S]
  - the twin re-installed from its own clone at 09:27 New York and its send restored to DRY_RUN=0 with AUTO_ARMED present; the live code reads SEND_PLACE_MARGIN_S 90, ACK_BUDGET_S 61, SECOND_LOOK_S 30; the Gateway logged in [S]
  - the site's clone moved from release-20261124-20 and rebuilt: the latest-session capital sums to the AUM and each book's P&L is its record's 27 Nov row; the Event Book's positions are dated 25 Nov [S]
  - the shared Alpaca clone (core, C4, events) was left at release-20261129-2 on a trading morning: its only change in this release is C4's reason text [S]
- source: `quantt/twin/config.py` @ `bf9bb7e`; `quantt/broker/ibkr.py` @ `bf9bb7e`; `dashboard/build.py` @ `bf9bb7e`
- supports: §5
- status: current

### E-2026-11-30-61 · Result: on IBKR paper an MOC order stays PendingSubmit until the close and is listed among the Gateway's open orders, so waiting 10 s per order fits only part of a day's batch; the twin now asks once a second
- kind: result
- era: ALPACA
- date: 2026-11-30
- figures:
  - the team lead's rulings, by question prompt: of four reliability steps, "Watch today's 15:30 send" and "Ack rehearsal order"; then, shown the exact list, "Yes, send these two" [S]
  - the rehearsal at 10:07 New York, on the twin's IBKR paper account, client 77, through the production `place_moc`: a 1-share MOC buy and a 1-share MOC short, both PendingSubmit for the whole 10 s with no warning, both listed among the Gateway's open orders with a permanent id at the 10 s look and counted live; both cancelled (error 202, order canceled) and 0 open orders left [V]
  - the twin's dry run for 2026-11-30: 223 MOC orders; at about 10 s an order, about 98 fit before the 15:46:30 place-by [V]
  - the fix: from 1 s the client asks the Gateway's open orders once a second until 10 s, then a last time at 30 s; the 61 s bound and never a resend are unchanged [S]
- source: `quantt/broker/ibkr.py` @ `bf9bb7e` (`place_moc`, ACK_WAIT_S); `quantt/twin/config.py` @ `bf9bb7e` (SEND_PLACE_MARGIN_S)
- supports: §5
- status: current

### E-2026-11-30-62 · Result and ruling: IBKR paper lists an MOC order at the first look, 1.0 s; the twin asks once a second and then watches the listed order for a refusal
- kind: result
- era: ALPACA
- date: 2026-11-30
- figures:
  - the team lead's rulings, by question prompt: "Rush a fix for today" (after the release check of 256e4b0 was NO-GO on a refusal arriving after the listing) and "Yes, send the 1 test order" [S]
  - one BUY 1 PCN MOC on IBKR paper at 11:23 New York (client 77), timed every 0.2 s: listed among the Gateway's open orders at the first look, 1.0 s; permanent id at 1.21 s; PendingSubmit for the whole 15 s, no message; cancelled (error 202), 0 open orders after [V]
  - the design shipped for the twin: looks once a second from 1 s to 10 s, a last look at 30 s; a listed order's status watched for a refusal, 10 s for the closing leg of a change of side and an opening short, 3 s otherwise; one placeOrder, never a resend [S]
- source: `quantt/broker/ibkr.py` @ `256e4b0` (`place_moc`, the version this fixes); `docs/SYSTEM.md` @ `256e4b0` (§5, the block this commit extends)
- supports: §5
- status: current

### E-2026-11-30-63 · Release and ruling: release-20261130-1 (7f310aa) for today's IBKR twin send; the refusal watch is counted from placement
- kind: release
- era: ALPACA
- date: 2026-11-30
- figures:
  - the release check of 7f310aa (run of 11:35 New York) was cut off at its decision step by a laptop reboot at about 12:04; its finished parts: pytest exit 0, doc audit 0 DRIFT, orient exit 0, the cef preview 4 orders matching the VM's decided plan, and two independent reviews (quant-reviewer, execution-engineer) with no blocking order-path defect [S]
  - both reviewers: the watch ends `watch_s` after placement, not after the listing, so an order listed only at the 10 s or 30 s look is not watched after its listing (the release it replaces counted such an order live at once too); one reviewer: a refused order's note says "counted live" and the last-5 message list can drop IBKR's refusal text [S]
  - the twin's dry run at 12:08 New York (release-20261129-3, nothing sent): 223 MOC orders, est. $424,518 traded, 205 buys and 18 sells; 18 orders on the 10 s watch (17 opening or added shorts, and MHD's closing leg); est. about 14 minutes from the first order, against the 15:46:30 place-by [V]
  - the team lead's rulings, by question prompt, shown that list: "Ship, keep twin armed" and "From placement; fix late case tonight" [S]
  - merged through PR #135 (merge 9746c0b); release-20261130-1 tags 7f310aa [V]
- source: `quantt/broker/ibkr.py` @ `7f310aa` (`place_moc`, REFUSAL_WATCH_S); `quantt/twin/run.py` @ `7f310aa` (`watch_for`)
- supports: §5
- status: current
### E-2026-11-30-64 · Ruling: four fixes from IBKR's own documentation join the IBKR twin's next release
- kind: ruling
- era: ALPACA
- date: 2026-11-30
- figures:
  - the team lead's ruling, by question prompt: "Confirm refusals", "Lost-connection guard", "Login check + restart" and "Sunday restart order", all four, to install after 18:00 after a release check [S]
  - why each (the research of 2026-11-30 and ib_async 2.1.0's source): ib_async sets Cancelled on the local trade for every error code outside its warning list while IBKR keeps the order, and a later orderStatus overwrites it (`wrapper.error`, `wrapper.orderStatus`) [V]; IBKR holds a short it is locating (whyHeld 'locate') [S]; the Gateway resubmits orders placed while its link is lost (1100) on reconnect [S]; IBC can leave the Gateway behind an expired-login dialog (IBC #360) [S]; IBKR expires logins Sunday 01:00 ET while IBC's ColdRestartTime is 18:00 [S]
  - built so far (local, not yet checked): place_moc confirms a Cancelled/Inactive with one look (live only on positive evidence; IBKR's 201/202/203 never overruled) and refuses to place while 1100/2110 is outstanding; the send's gate `ibkr_link` refuses before STARTED; each new behavioural test fails on 5ecf1fd [V]
- source: `quantt/broker/ibkr.py` @ `5ecf1fd` (`place_moc`, the version these change); `docs/SYSTEM.md` @ `5ecf1fd` (§5)
- supports: §5
- status: current

### E-2026-11-30-65 · Result: the IBKR twin's first clean full send, 223 of 223 MOC orders placed and counted live by 15:43:47 on release-20261130-1; every Alpaca book sent
- kind: result
- era: ALPACA
- date: 2026-11-30
- figures:
  - the twin's 15:30 send (release-20261130-1, installed 13:01 New York, armed under "Ship, keep twin armed"): 223 intents, 223 submitted, 223 placed, all accepted, 0 rejected, 0 cut off, no stop; exit 0 SENT, DONE written; the last order placed at 15:43:47 against the 15:46:30 place-by; the backup slot at 15:43:49 saw DONE and stood down (exit 5) [V]
  - ack_s per order: minimum 3.02 s, median 3.03 s, maximum 10.08 s, 18 above 5 s (the 10 s watch for opening shorts and MHD's closing leg); about 3.4 to 4.0 s per order end to end, so about 1 s of the twin's own work per order beyond ack_s (not yet measured apart) [V]
  - the send unit's memory peak 196 MB; no failed unit on the VM at 16:04 [V]
  - the Alpaca books (release-20261129-2): core sent 4 and C4 sent 2 at 15:52, both exit 0 SENT; events sent 104 of its 127 planned orders at 15:41, 0 rejected, bound by buying power (factor 0.644, opening notional kept 0.58), and its 15:46 backup slot refused as designed (exit 11) [V]
  - fills are booked by the 17:30-17:45 verifies, not here [S]
- source: `quantt/twin/run.py` @ `7f310aa` (`_transmit`); `quantt/broker/ibkr.py` @ `7f310aa` (`place_moc`)
- supports: §5
- status: current

### E-2026-11-30-66 · Release check: 7b27144 NO-GO (two ways a real IBKR refusal read as live), fixed with a test for each
- kind: release
- era: ALPACA
- date: 2026-11-30
- figures:
  - the release check of 7b27144 (all four rulings of E-2026-11-30-64, the late-listing watch, the library link): pytest exit 0, doc audit 0 DRIFT, orient exit 0, the cef preview 4 orders matching the VM's plan; NO-GO on two order-path defects both reviewers reproduced with the installed ib_async 2.1.0 [S]
  - (1) once ib_async has marked a trade Cancelled it logs no later error on it (`if not trade.isDone()`), yet emits errorEvent for it [V: wrapper.py, read today], so IBKR's own 201 after an informational code never reached the veto, and a ValidationError read as live; (2) the listing's time was read before the look, so a slow 30 s look used up the post-listing watch [S]
  - the fix: codes recorded per order id from errorEvent; IBKR's own refusal (201/202/203) or its own Cancelled (a log entry with no code) is a refusal; only a local Cancelled on a non-refusal code or a locate hold is re-examined, watched to the order's own deadline and at least 2 s more, then live only if still listed; the listing time read after the look; each new test fails on 7b27144 [V]
  - the review's other items: the login check's restart codes move from 1/2 to 41/42, away from Python's own exit codes (a rolled-back release would have restarted a healthy Gateway); the Alpaca clone must move with or before the twin (its release-20261129-2 installer does not know the three new units); a restart's check of the twin's session lock is left for later (root would open a file in a folder quantt owns) [S]
- source: `quantt/broker/ibkr.py` @ `7b27144` (`_confirm_refusal`, the version this fixes); `quantt/twin/login.py` @ `7b27144`
- supports: §5
- status: current

### E-2026-11-30-67 · Release check: 796df79 NO-GO (two more windows where a refusal read as live, and a per-order slowdown); the team lead's "Keep fixing tonight"; the twin's fills read at 17:08
- kind: release
- era: ALPACA
- date: 2026-11-30
- figures:
  - the release check of 796df79: pytest exit 0, doc audit 0 DRIFT, orient exit 0; the cef preview refused on the local panel copy (closes and NAVs to 2026-11-27 against an as-of of 2026-11-30), a failed check under the rule [S]
  - order-path findings, both reviewers reproducing on the fakes: the refusal confirmation was cut at 31 s, before a late-listed closing leg's own watch ended; a 201 or IBKR's Inactive followed by a warning read as live (ib_async sets ValidationError on any later warning); reading the listing's time after the look made every order on the 3 s watch pay the look's duration (ack_s 3.0 to 4.03 for a look of 0 to 1 s on the fakes), against the 163 s margin of 2026-11-30 [S]
  - smaller: the locate-hold overrule could never fire with the real library (ib_async logs IBKR's Inactive with no code, like a refusal); a link loss after the gate but before STARTED lost the session; stale exit-code text [S]
  - the team lead's ruling, by question prompt, shown the pattern: "Keep fixing tonight" [S]
  - the fixes: a watch that cannot finish before the last look may start is a refusal; IBKR's own refusal overrides every live reading; the post-listing watch counts from the look's start, with at least POST_LOOK_MIN_S (1 s) after a slow look returns; the locate overrule removed (a refusal with a note); the link re-checked just before STARTED; each new test fails on 796df79 [V]
  - the twin's 2026-11-30 fills read from IBKR at 17:08 New York (read-only, client 39, under the twin's session lock): 228 executions for 223 order refs, 220 filled in full and 3 in part (DPG 500 of 1,028; TPVG 500 of 861; PDO 2,700 of 3,628), none unfilled, none without a placed order; fills from 15:59:30 to 16:04:25; $406,945 filled; no commission report rows; 0 open orders after [V]
  - the twin's after-close market-data feed (16:20) failed after 41 minutes with exit 11, as on 2026-11-27; it places nothing [V]
- source: `quantt/broker/ibkr.py` @ `796df79` (`_confirm_refusal`, `place_moc`, the version this fixes); `quantt/twin/run.py` @ `796df79` (`_transmit`)
- supports: §5
- status: current

### E-2026-12-01-60 · Result and ruling: the IBKR twin's 2026-11-30 verify PASS; the team lead's switch of every paper book to IBKR from 2026-12-02, the events book's capital, and the site on IBKR's numbers
- kind: ruling
- era: ALPACA
- date: 2026-12-01
- figures:
  - the twin's verify of 2026-11-30, 17:46 New York (release-20261130-1), read at 17:50: ok true; "sent 223 MOC order(s), 222 symbol(s) filled, 262 booking(s); ledger booked to 2026-11-30; reconciled with IBKR on every symbol"; commission reports missing for all 228 executions; official closes unmapped for six symbols listed on TXSE [V]
  - its fill against the official close, + worse, one session and not like-for-like order sets: core 6.9 bp on 139,144 USD at IBKR against 12.0 bp on 37,691 USD at Alpaca; C4 12.5 bp on 81,428 USD against -12.6 bp on 1,362 USD; events 27.6 bp on 86,634 USD against -22.7 bp on 90,904 USD [V]
  - the core, C4 and events verifies of 2026-11-30 exited 0 at 17:30, 17:30 and 17:35 [V]
  - the team lead's rulings, by question prompt, 2026-11-30 evening: the site's numbers to come from IBKR, not Alpaca, and "update all docs / everything accordingly"; every paper book switched to the IBKR twin through quantt/session/switch.py (RUNBOOK 8.16), first chosen "Tue 1 Dec"; the events book's capital left to the session ("whatever most optimal is to give it"), set at 170,500 USD, the sum of its eight enabled sleeves' own capital_usd (re-measured from ops/sleeves/events_sleeves.json), so each sleeve trades its designed size, where Alpaca's 100,000 USD buying power cut the book's openings to 0.58 on 2026-11-30; the site's latest-session panel built in the same release ("Yes, same release"); and every book kept armed through the switch install ("Yes, keep all armed"), because the twin trades a book only while its own send unit is DRY_RUN=0 with AUTO_ARMED [S]
  - the arming question stayed open past 22:00, so the core and C4 decided 2026-12-01's plans at 22:00 on the Alpaca basis; on 2026-12-01 at 09:13 the team lead moved the switch to "Wed 2 Dec"; 2026-12-01 trades as 2026-11-30 did (the Alpaca books armed, the twin alongside) [S]
  - a read-only audit of the cut-over (execution-engineer, 2026-12-01 00:00-00:15): the site would show every book blocked from the first IBKR row (a new source segment has no row before its first send) unless the exporter starts the IBKR segment from a base row; the latest-session panel reads UNMEASURED until the exporter reads the twin's record; the twin's code ahead of release-20261130-1 failed two release checks, so the switch ships on its own branch from release-20261130-1 and the twin's clone stays there [S]
- source: `quantt/session/switch.py` @ `7f310aa` (`parse`, `active`); `docs/RUNBOOK.md` @ `7f310aa` (§8.16)
- supports: §5
- status: current

### E-2026-12-01-61 · Build: the site on IBKR's numbers, and every document following the switch (team lead "the site shows IBKR's numbers, not Alpaca's", "update all docs / everything accordingly")
- kind: release
- era: ALPACA
- date: 2026-12-01
- figures:
  - dashboard/export.py: a book whose sources file opens an IBKR twin segment is shown from that segment, behind a base row on the last Alpaca session (the first IBKR row's equity less its change: the ledger's value at that close); a missing first row or change reads UNMEASURED; before the first IBKR row lands the page shows the Alpaca rows, labelled; the latest session of a book at IBKR is read from the twin's verify, ledger_before and STARTED for the book's own slugs (cef, c4, events/*), aggregates only, standard library only [S]
  - tests: 15 of the 16 new site tests fail on 4443e12 for the stated reasons (every switched book blocked "no row before the first send", no base row, the session UNMEASURED); the privacy guard passes on both; two collector tests that pinned the old site behaviour now pin the ruled one, one checking the site's base row against the collector's own output [S]
  - the VM's quantt-site.service runs as quantt with ProtectHome=read-only and no InaccessiblePaths, so it reads the twin's state as it reads the books' (read 2026-12-01, without sudo) [V]
  - documents: CLAUDE.md (what trades and where, rule 3's Alpaca-only exception, landmine 12: IBKR paper does not run the auction either), README, RUNBOOK 8.16 and RUNNER (the switch in force from 2026-12-02), SYSTEM.md §0-§4 and §7, ROADMAP phase 8 (the IBKR move), ONBOARDING, INDEX, MISSION, TEAM [S]
  - known gaps on the page: the events book's capital-by-strategy chart reads sleeve_scores.csv, which stops at the switch; the Alpaca record before 2026-12-02 is labelled but not shown [S]
- source: `dashboard/export.py` @ `4443e12` (`newest_source`, `at_ibkr`, the version this replaces); `docs/RUNBOOK.md` @ `4443e12` (§8.16)
- supports: §5
- status: current

### E-2026-12-01-62 · Release check and ruling: the switch release 18cba9b GO; NYSE Arca and the Texas exchange added to the live path's official-close map before the twin's 17:45 verify
- kind: release
- era: ALPACA
- date: 2026-12-01
- figures:
  - the release check of 18cba9b (branch ibkr-switch-20261202): pytest exit 0, doc audit 0 DRIFT, orient exit 0, the cef preview 3 orders and nothing sent; both reviewers covered release-20261130-1..18cba9b; GO; inside quantt/twin and quantt/broker the diff was comment-only; every switched path is gated on the session being on or after 2026-12-02 [S]
  - its condition D1: the twin's official closes go through quantt/broker/alpaca.py ASSET_EXCHANGE_SIP_NAME, which mapped NYSE, AMEX and NASDAQ only, so IWM (ARCA; the hedge of three event sleeves) and the names Alpaca lists on TXSE had no close; the twin's slug P&L for those slugs is then null and the collector cannot write the events book's IBKR row; the 2026-12-01 record is the base of the first IBKR change and is never rewritten [S]
  - the team lead's ruling, by question prompt: "Fix now, twin by 15:20" [S]
  - the fix: ARCA -> "NYSE Arca" (SIP P) and TXSE -> "Texas Stock Exchange" (SIP F) in ASSET_EXCHANGE_SIP_NAME, the rows the shadow books measured (shadow/sources.py, 2026-11-09 and 2026-11-15); its test fails on 18cba9b with UnmappedExchange for IWM and ET [V]
  - the Alpaca books' verify reads the same map, so from this release it scores ARCA and TXSE names at their official close instead of naming them unmapped [S]
- source: `quantt/broker/alpaca.py` @ `18cba9b` (ASSET_EXCHANGE_SIP_NAME, primary_sip_code); `shadow/sources.py` @ `18cba9b` (EXTRA_EXCHANGE_SIP_NAME)
- supports: §5
- status: current

### E-2026-12-01-63 · Ruling and build: the live system frozen through 2026-12-04, one planned release after it, and a morning health board that judges outcomes; two unseen faults it found
- kind: ruling
- era: ALPACA
- date: 2026-12-01
- figures:
  - the team lead's ruling, to "freeze the live system through Friday ... ship every known gap in one planned release next week ... a morning health board": "sure" (2026-12-01, 20:37 ET); recorded in `docs/SYSTEM.md` §5 [S]
  - `ops/health_board.py` (read-only, one ssh call): per book the last session's plan, send, booking (a P&L for every slug) and EOD row, the next session's plan, arming, the Gateway and every job's last run; a job systemd calls failed is ROUTINE only by a rule that explains it from the records, KNOWN by a dated open item, else FAIL; each rule's test fails when the rule is broken (six mutations, six failures) [V]
  - its first live read, 2026-12-01 23:01 ET: of the units systemd listed as failed, the three collectors' exit 5 (DATA INCOMPLETE, the 2026-12-01 EOD point not yet out), the core and C4 sessions' exit 11 (the stale-NAV wait on the 2026-12-02 plans: AWF, DSL, JFR, PCN for the core; twelve names for C4; goes ahead from 06:00) and the events send's exit 11 at 15:47 (the 15:46 backup slot refusing a second set after the 15:41 slot sent 87 orders; the same on 2026-11-30) were explained as routine; the twin feed's two units (exit 11) KNOWN [V]
  - an unseen fault: `quantt-reports-secret.service` has exited 1 on every run since it was installed (first failure in the journal 2026-11-18 22:15 ET), because the vault has no secret `alert-smtp-user` (HTTP 404 SecretNotFound); the report alerts' SMTP settings were never written, so no report alert e-mail could have been sent since; the secret is the team lead's to add [V]
  - the 2026-12-02 core and C4 plans carry the IBKR block, sized from the twin's ledger booked through 2026-12-01: core 100,000 - 243.45 = 99,756.55 USD, C4 100,000 - 723.81 = 99,276.19 USD [V]
  - the 2026-12-01 twin verify ran on its timer: read 17:45:03 ET, ok, ledger booked [V]
  - the events decide sizes from its own as-of closes (quantt/sleeves/run.py ledger_equity), so the four null event slugs in that record do not block the 2026-12-02 events plan; they would leave the events book's first IBKR change empty at the collector (quantt/collect/collect.py _twin_change), which the repair before 12:00 prevents [S]
- source: `ops/health_board.py` @ `a9b0626`; `ops/tests/test_health_board.py` @ `a9b0626`; read-only on the VM: its units, `<state>/{cef,c4}/2026-12-02/plan.json`, `<state>/twin/2026-12-01/verify.json`, the reports-secret unit's error log
- supports: §5
- status: current

### E-2026-12-02-01 · Result: the CIO's review answered from the code and the records; four of the deck's figures were wrong, and the ex-date signal can put half a book in one fund
- kind: result
- era: ALPACA
- date: 2026-12-02
- figures:
  - the core's "13.8 times capital a year" and "14.8-day holding period" are one row of `scripts/cef/band_frontier.py` ("band 4.8% LIVE", unit book, 2005-01-03 to 2026-10-14) and agree with each other (0.811 × 252 / 13.78 = 14.8), but 39% of that sample holds nothing (fewer than six names eligible before 2013); the same book turns over 22.5x a year over 2013-06-25 to 2026-10-14, 45.4x over 2023–26 (holding period 8.6 days), 56.1x over the last 252 sessions [V, `data/cef` to 2026-10-14]; live paper 62.1–66.3x a year over 2026-09-29 to 11-04 (`results/cef/EXEC_COST_STUDY_2026-11-05.md` §5) [S]
  - the no-trade band is per fund, 0.048 of the unit book's weight, which is 6.24% of account NAV at x1.30, not "4.8% of gross exposure" as the deck says (`src/deploy/sleeves/cef_discount.py` l.1554-1567) [V]
  - the z cap of ±4 has been in the code since 1335a91 (2026-08-16) with no test behind it; |z| > 4 on 0.51% of 25,324 eligible fund-days (128), against 0.0063% for a normal distribution; harness band gross Sharpe (price returns, 2005–26) 0.90 at caps 3 and 4, 0.91 with none [V]
  - the vol target of 6% was never derived (ruled 2026-09-08 that it should be) [S `docs/SYSTEM.md` §5]; x1.30 is CEF trial 53's equal-risk rule; the 1.8 cap is floor(1 / (0.50 + 0.0426)) (the spec's notes) [S]
  - `shadow/signals/cef_exdate.py` `_book` gives each side 0.5 / its name count with no cap per fund, so a lone short is half the book; on 2026-11-20 and 2026-11-27 that one position cost −0.68% and −1.49% of `cef_exdate_after`'s $1M (HGLB +4.45% on 11-27), more than the book's whole loss from 2026-11-11 (a Yahoo rebuild of the shadow book) [V]
  - the deck's portfolio turnover of 66x gave two before/after sleeves their sibling's turnover; measured, it is 75.2x and the breakeven 19.9bp, not 23bp [V]
  - the event backtests: no artifact found in the checks run (total returns, ex-date dating, closing midquotes, shuffled-date placebos, shift(2), dead names); the combination's 15.0% / 4.09% / Sharpe 3.67 reproduces; the ex-date family is 6.9 of its 15.0 points; units ex-date's January–October 2026 Sharpe is −0.19 (the research detail is private, `desk/results/events/CIO_AUDIT_2026-12-02.md` in the private research repository) [V]
  - borrow: E-2026-10-12-03 stands (core +9.63%/yr gross, −13.11% measured IBKR borrow, −3.51% net, 2021-09-14 to 2022-12-30) [S]; IBKR's public borrow file is served again, `#BOF|2026.12.02|13:06:18`, `#EOF|20092` [V]
- source: read-only re-runs of `scripts/cef/band_frontier.py` and `scripts/research/harness.py` @ `f3816ab`; scripts kept privately with the audit; `shadow/signals/cef_exdate.py` @ `origin/shadow` `9c87554`
- supports: §5
- status: current

### E-2026-12-02-02 · Ruling: the CIO's review — cap the ex-date names, collect and report borrow, two hedge shadow books, new shadow books outside the freeze, deeper not wider
- kind: ruling
- era: ALPACA
- date: 2026-12-02
- figures:
  - the team lead's answers through question prompts: the ex-date books "Cap names, keep units"; borrow "Collect and report"; the hedge books "I build both now"; "Add all Simon's APIs": "ignore that"; the freeze "Shadow books now"; "Go deeper, not wider": "Record as a ruling"; a written reply to the CIO: "No write-up" [S]
  - in the CIO's notes "Alpaca" means IBKR (team lead, 2026-12-02) [S]
- source: `docs/SYSTEM.md` @ `fbd8ecb` §5 "Team lead, 2026-12-02 — the CIO's review"; `docs/MISSION.md` (2026-12-02 note: §4.2 superseded, §1.3 amended for borrow); `CLAUDE.md` research rules
- supports: §5
- status: current

### E-2026-12-02-03 · Build: seven new shadow books on `shadow` (the capped ex-date four, the two hedge books, the borrow collector) and the harness's net-of-borrow line on `main`; no existing book changed
- kind: release
- era: ALPACA
- date: 2026-12-02
- figures:
  - `shadow` 9c87554 → 234e601 (pushed 2026-12-02 afternoon, outside the freeze on the team lead's "Shadow books now"): `cef_exdate_after_cap`, `cef_exdate_before_after_cap`, `units_exdate_after_cap`, `units_exdate_before_after_cap` (no name above 10% of the book, sides balanced; no refresh of their own, so each decides on the panels its original has just fetched, a test asserting the file order), `core_rates_hedge` (v1 of Ryan's rule, FRED DGS2, IEF −1.0 while RISING), `specdiv_wait_beta` (each name's own IWM beta, shrunk n/(n+126) toward 1), `borrow_collect` (flat; its refresh stores IBKR's public short-stock file); every one started 2026-12-02, private, paired with its original where it has one [V]
  - existing files: `shadow/signals/cef_exdate.py` gains lines and loses none; `shadow/scoreboard.py`'s pair check compares only the panels both books read (a C4-style pair with the same panel names compares as before); no existing book file, signal function or fetcher changed; the original ex-date functions are pinned bit for bit, and `specdiv.py`, `specdivs.py` and `specdiv_wait.json` by sha256 [V]
  - full `python3 -m pytest` exit 0 on 234e601 and on `main`'s branch; deliberate breakages caught: 19 (beta), 26 (rates), 5 and 6 (borrow), the capped tests against a no-cap version [V]
  - dry runs on live data, laptop, scratch state: FRED DGS2 12,620 rows, latest 2026-11-30 = 4.74; `core_rates_hedge` decides IEF −1.0 for as-of 2026-12-02 (x +0.75 against a 67th percentile of +0.71); the history fetch 400 days in 1.1 s; IBKR's file at stamps 13:21:59 (20,095 rows) and 13:37:36 (20,087) [V]
  - `scripts/research/harness.py` now holds `borrow_charge` (moved from `band_frontier.py`, whose output is byte-identical before and after) and `report(..., fee_pct=)` / `format_report` print a labelled net-of-measured-borrow line with coverage; without a fee panel the report is unchanged [V]
  - not measured from the laptop: the VM's reach to fred.stlouisfed.org and interactivebrokers.com, its free disk for the borrow files (about 1 MB a stamp), and the shadow unit's run time with seven more books; read on the health board after the 18:50 run [U]
- source: `shadow` @ `234e601`; `scripts/research/harness.py` on this PR; `docs/ROADMAP.md` phase 9
- supports: §5
- status: current

### E-2026-12-02-04 · Ruling: the P&L record restarts at IBKR from zero on 2026-12-02, with the three books summed in orient and the daily page; Alpaca's history is the earlier record, never added
- kind: ruling
- era: ALPACA
- date: 2026-12-02
- figures:
  - the team lead, 2026-12-02 afternoon: "we should restart pnl from ibkr perspective alone"; then, by question prompt, "2 Dec, from zero" (not "2 Dec, and reset equity", not "27 Nov, twin's first session") and "Yes, in our own tools" for a portfolio total (not on the public site) [S]
  - the record before the ruling, Alpaca's end-of-day history to the 2026-12-01 close, now the earlier record: core −$599.51 over 45 sessions, C4 −$489.24 over 44, events +$319.48 over 6 (orient re-read 2026-12-02 14:40 New York) [V]
  - the twin ledger's P&L booked through 2026-12-01, which stays in each book's sizing and out of the record: core −243.45, C4 −724.92, events +745.04 USD (the health board's next-session lines, 2026-12-02 14:33 New York) [V]
  - orient, live after the change, 14:55 New York: the core's and C4's IBKR segments are open with no row yet, so both read UNMEASURED naming the restart, and the portfolio line reads UNMEASURED until the first IBKR rows land after the twin's verify [V]
  - the daily page started each IBKR record at its first row, so the first IBKR session's P&L was left out of the to-date figure and the combined line needed two IBKR sessions; it now starts from the same base as the site (`ops/tests/test_orient_ibkr_restart.py`, 16 of 18 tests fail on the old code) [V]
  - not changed, waiting for the planned release after the freeze: the VM's risk report and drawdown record start at the first IBKR row (ROADMAP 9.10) (`quantt/collect/tests/test_collect_switch.py`) [V]
- source: `ops/orient.py` @ `fbd8ecb` (the chained rule replaced); `dashboard/export.py` @ `fbd8ecb` (`newest_source`, the base rule followed); `docs/SYSTEM.md` §5 "the P&L record restarts at IBKR" on this PR
- supports: §5
- status: current

### E-2026-12-02-05 · Correction: E-2026-12-02-01, -02 and -03 failed the log's format check as merged in PR #139, and -03's "full pytest exit 0 on main's branch" was wrong; their format was fixed in place, no figure changed
- kind: correction
- era: ALPACA
- date: 2026-12-02
- figures:
  - as merged in #139 (`fbd8ecb`), `scripts/report/tests/test_evidence_log.py::test_the_repositorys_log_validates` failed on six defects: four figure lines of -01 whose closing tag carried a note (`[V, ...]`, `[S ...]`), -02's source without `path` @ `commit`, and -03's kind `build`, which the log does not have [V]
  - E-2026-12-02-03 said "full `python3 -m pytest` exit 0 on 234e601 and on `main`'s branch": on 234e601 it was true; on the main branch only `scripts/research` and `ops/tests` had been run, and the full suite failed this check; superseded by this entry [V]
  - fixed in place with the team lead's go ("Fix format + correction", 2026-12-02), against the append-only rule, because a later entry cannot make an earlier one pass the check: each note moved before a bare tag with its words unchanged, -02's source names `fbd8ecb`, -03's kind is `release` (it records the push to the branch the VM's shadow runner follows); no figure, date or claim changed [S]
  - the full suite exits 0 on this entry's branch [V]
- source: `results/report/EVIDENCE_LOG.md` @ `fbd8ecb` (the entries as merged); `scripts/report/evidence_log.py` @ `fbd8ecb` (the check)
- supports: §5
- status: supersedes -03's claim that the full suite passed on main

### E-2026-12-03-01 · Incident: the shadow runner exited 1 on its three runs after the CIO-review books were pushed, at the private scoreboard, after every decision and mark; fixed on `shadow` with the team lead's go
- kind: incident
- era: ALPACA
- date: 2026-12-03
- figures:
  - `quantt-shadow.service` exited status=1 on the runs of 2026-12-02 18:50 and 20:50 and 2026-12-03 07:20 New York, each after about 1 min 15 s of CPU (the VM's journal, read without sudo) [V]
  - cause: on their first night the four capped ex-date books and `specdiv_wait_beta` had no `scores.csv`, so `shadow/scoreboard.py` `paired()` merged a frame with no columns on "date" against the book each is paired with and raised `KeyError: 'date'`; reproduced on 234e601, and the live `nightly.err.log` ends in that traceback (read by the ops session with sudo -n) [V]
  - the crash is in `render` for `SCOREBOARD_ALL.md`, after the decide loop, the marks and the public `SCOREBOARD.md`: all seven new books decided for 2026-12-02 on the first run and the later runs found the decisions ("EXISTS"); the private page was not rewritten on any of the three runs (the ops session's read of the live `nightly.out.log`) [S]
  - not caught before the push: the scoreboard tests paired books that both had scores or neither did; the new test pairs a book with none and fails on 234e601 with the same KeyError [V]
  - fix: a book with no scores counts the other book's sessions as "not both scored"; `shadow` 234e601 → a803141, pushed 2026-12-03 about 09:50 New York on the team lead's "Push now"; `python3 -m pytest shadow` exit 0 [V]
  - the shadow runner's logs are `/var/log/quantt-shadow/nightly.{out,err}.log`; `/home/quantt-shadow/logs/` was last written 2026-11-28 (the ops session) [S]
- source: `shadow/scoreboard.py` @ `a803141`; `shadow/tests/test_scoreboard_private.py` @ `a803141`; `shadow/nightly.py` @ `234e601`
- supports: §5
- status: current (the first run on the fix is 2026-12-03 18:50; the twin's unbooked 2026-12-02, the same morning, is the ops session's incident)

### E-2026-12-03-02 · Correction: orient never restarted the events book's record at IBKR, because prod_state's events reading dropped the sources file it read; the portfolio line at IBKR now measures
- kind: correction
- era: ALPACA
- date: 2026-12-03
- figures:
  - corrects E-2026-12-02-04's build, whose "three books summed" held for the core and C4 only: `ops/prod_state.py` `events_pnl_readings` kept `eod_equity` and `book_scores` and dropped the `eod_sources` segments `pnl_tails` had read, so orient chained the events record across its move (the 2026-12-01 Alpaca close 100,319.48, then the ledger's 170,702.215) and printed the portfolio at IBKR UNMEASURED [V]
  - found when the events row of 2026-12-02 landed (the ops session started quantt-events-collect at 11:25 New York; its timer's last run, 08:50, was before the twin booked 2026-12-02 at 11:03) [S]
  - the fix carries the segments, as the core's reading does; its test fails on 7c8ad6a (no change of source seen) and passes with it [V]
  - orient from the fix, read-only, 2026-12-03 about 11:40 New York: the record at IBKR over 1 session to the 2026-12-02 close: core -80.11 USD (-0.08%, base 99,756.55), C4 +109.93 USD (+0.11%, base 99,276.19), events -542.18 USD (-0.32%, base 171,244.39); the portfolio at IBKR -512.36 USD (-0.14%) on the summed base 370,277.14 [V]
- source: `ops/prod_state.py` @ `7c8ad6a` (`events_pnl_readings`, the version this fixes); `ops/orient.py` @ `7c8ad6a` (`official_pnl`)
- supports: §5
- status: current

### E-2026-12-02-60 · Release: release-20261202-1 fixes the twin's IBKR market-data feed (the setgid bit, and a request timeout below the client's); the first full runs wrote bars
- kind: release
- era: ALPACA
- date: 2026-12-02
- figures:
  - from 2026-11-27 to 2026-12-01 every run of the feed exited 11 (its day folder left at 0750: a chmod by a user outside the folder's group cleared the setgid bit) or 20 (the client's 30 s timeout raced the feed's own 30 s) [V]
  - release-20261202-1 = a88bd82, merged through PR #140; the release check (wf_c976e799-075) was NO-GO only on its preview step, which had no copy of the twin's state; re-run by hand, the preview sized the core book from the twin's ledger; team lead "Tag + install 18:00" [S]
  - the day's folder was made by hand at 14:35 New York with the setgid bit kept, so the 16:20 run on the old code wrote its bars and manifest (exit 0): the feed's first full run [V]
  - the twin's clone was installed between 18:00 and 18:01 New York; the 19:05 run on the fix exited 3 (PARTIAL, a success status for the unit) and wrote its bars [V]
- source: `quantt/twin/feed.py` @ `a88bd82`; `ops/twin/ibkr_feed.json` @ `a88bd82`; `quantt/twin/tests/test_feed.py` @ `a88bd82`
- supports: §5
- status: current

### E-2026-12-02-61 · Incident: the first session with every book at IBKR sent and filled, then the twin could not book it: the Gateway stopped answering after the close, and a reorganization left two rows under one ticker
- kind: incident
- era: ALPACA
- date: 2026-12-02
- figures:
  - the twin sent 84 MOC orders at 15:30 New York and none was rejected; the core, C4 and events Alpaca sends stood down with exit 7 (AT_IBKR) [V]
  - the 17:45 verify and a probe at 17:48 got no answer to IBKR's positions request within the client's 30 s; the feed's 16:20 run had read the Gateway until 16:59; the Gateway's log shows no logout and no dialog since its 03:00 restart [V]
  - after the Gateway's restart at the 18:00 install, IBKR listed two rows under PBT (Permian Basin Royalty Trust's old contract and PBT Land and Minerals) and an escrow unit, PBT.ESC; Alpaca's corporate-action record e08d3698: a reorganization effective 2026-12-01, each unit into one share and one escrow unit [V]
  - the twin refuses two rows under one ticker, so no read of 2026-12-02 was saved; on 2026-12-03 IBKR returned no execution and no completed order for 2026-12-02 [V]
  - fail-safe by design: every book refused to decide for 2026-12-03 on an unbooked ledger, and the twin's send would have refused ("STARTED and are not booked") [S]
- source: `quantt/broker/ibkr.py` @ `a88bd82`; `quantt/twin/verify.py` @ `a88bd82`; `quantt/session/switch.py` @ `a88bd82`
- supports: §5
- status: current

### E-2026-12-03-60 · Release: release-20261203-1 holds a corporate action's untradable leftover apart, at exactly its recorded quantity, in the twin's send and verify
- kind: release
- era: ALPACA
- date: 2026-12-03
- figures:
  - release-20261203-1 = 556e18e, merged through PR #143; the release check (wf_c758f1a0-f16) found no defect on the order path and was NO-GO only on its preview step, which refuses while 2026-12-02 is unbooked; team lead "Waive, tag, install now" [S]
  - the four new send and verify tests fail on the old code [V]
  - installed on the twin's clone at 11:00 New York; the probe after it found the Gateway logged in, no open order and no execution [V]
  - re-run at 556e18e on the booked twin state, the core book's preview sized from the twin's ledger "booked through 2026-12-02" and refused only on the laptop's panels (closes 2026-10-15, NAVs 2026-10-14) [V]
  - follow-ups the check found: the verify's note names `ops/twin/residues.py` (the module is `quantt/twin/residues.py`); the installer's layout check does not list `ops/twin/residues.json` [S]
- source: `quantt/twin/residues.py` @ `556e18e`; `quantt/twin/run.py` @ `556e18e`; `quantt/twin/verify.py` @ `556e18e`; `quantt/twin/tests/test_residues.py` @ `556e18e`
- supports: §5
- status: current

### E-2026-12-03-61 · Correction: 2026-12-02 booked from a rebuilt read, one execution per placed order at the official close; the broker's fill prices are not known, and one order is voided
- kind: correction
- era: ALPACA
- date: 2026-12-03
- figures:
  - the rebuilt read holds 83 executions for 84 orders, each at its full quantity and priced at the primary exchange's official close of 2026-12-02; every symbol but the voided one reconciled with IBKR's positions; plan digest 0a0db0f257daa645 [V]
  - the voided order filled on the old contract, which IBKR removed overnight without converting it, so IBKR's positions show it had no effect [V]
  - the broker's fill prices for 2026-12-02 are not known: that day's fill vs close reads 0.0 bp for all three books by construction, not as a measurement [V]
  - the twin's verify booked it at 11:03 New York: PASS, 84 orders, 83 symbols filled, 96 bookings, reconciled with IBKR on every symbol; core 7/7 full, C4 3/3, events 75/76 [V]
  - the escrow units sit outside the ledger and every slug's P&L at no value; their value is unknown (team lead "Label it, value unknown") [U]
  - the verify record carries a `repairs` entry naming the rebuilt read; the twin's send was re-armed at 11:04 New York (team lead "Once 12-02 is booked") [V]
- source: `ops/rebuild_twin_read.py` @ `2a9ef7f`; `ops/tests/test_rebuild_twin_read.py` @ `2a9ef7f`; `quantt/twin/verify.py` @ `556e18e`
- supports: §5
- status: supersedes the UNBOOKED state of 2026-12-02 in E-2026-12-02-61

### E-2026-12-03-62 · Incident and release: the public site stopped building at 05:50 on an unmeasured risk report; release-20261203-2 fixes it on the site's clone only
- kind: release
- era: ALPACA
- date: 2026-12-03
- figures:
  - every site build from 05:50 to 18:20 New York exited 1: a book trading at IBKR has its nightly risk report UNMEASURED by design (it does not read the twin's ledger yet), its concentration figures are None, and the page builder raised on pct(None); the site showed 2026-12-01 all day [V]
  - release-20261203-2 = 4894a5a, merged through PR #145; team lead "Ship today"; installed on the site's clone only, from release-20261201-1, at 18:20 New York; the install's first build published and the public address served 2026-12-02 and 2026-12-03 [V]
  - the release check (wf_a89f0ccc-34e) was NO-GO only on its preview step, run at 16:21 before the twin's 17:45 verify on the laptop's stale panels; no reviewer finding was on the order path, and the range changes nothing under quantt/, src/deploy/, ops/specs/ or ops/books/ [S]
  - the preview step re-run after the verify, on a copy of prod's panels and of the twin's state: exit 4 PREVIEW, the core book sized from the twin's ledger booked through 2026-12-03, refused only on the funds' 2026-12-03 NAVs not yet published [V]
  - the trading clones did not move (the Alpaca books' clone stays at release-20261201-1, the twin's at release-20261203-1) [V]
- source: `dashboard/build.py` @ `4894a5a`; `dashboard/tests/test_build.py` @ `4894a5a`
- supports: §5
- status: current

### E-2026-12-03-63 · Result: the second session with every book at IBKR booked from the twin's own read, with the escrow units held apart at their recorded quantity
- kind: result
- era: ALPACA
- date: 2026-12-03
- figures:
  - the twin sent 66 MOC orders at 15:30 New York, every one accepted, none rejected; the escrow units were held apart and not ordered [V]
  - the 17:45 verify passed: 66 orders, 64 symbols filled, 72 bookings, ledger booked to 2026-12-03, reconciled with IBKR on every symbol [V]
  - fill vs close, the broker's reported fills against the official close: core 5/5 full, 17.1 bp; C4 1/1 full, 55.7 bp; events 58/58 full, 4.2 bp; IBKR paper fills from the quote, not the auction (landmine 12) [V]
  - IBKR sent no commission report for 68 executions, as on 2026-11-30 (E-2026-12-01-60) [V]
- source: `quantt/twin/verify.py` @ `556e18e`; `quantt/twin/residues.py` @ `556e18e`
- supports: §5
- status: current

### E-2026-12-03-64 · Ruling and build: the public site shows the record at IBKR only; the Event Book's strategies are read from the twin
- kind: ruling
- era: ALPACA
- date: 2026-12-03
- figures:
  - team lead "make our site only ibkr pnl"; asked: "Remove every mention" (of Alpaca), "Rebuild from IBKR" (the strategy chart), "Build it for after the freeze" (the reorganization screen) [S]
  - before the change the page's figures already counted only the record at IBKR from 2026-12-02; Alpaca was named in the note under Portfolio, in the footer of every page and in two method sentences, and the Event Book's "capital by strategy" was read from the Alpaca-era sleeve_scores.csv, dated 1 Dec 2026 [V]
  - the page now admits a book only when its record is the IBKR twin's (any other is left out and named), and the Event Book's strategies come from the twin's verify and ledger from its first IBKR session; the eleven new or changed tests fail on the code before it [V]
  - built from a copy of the VM's state on the evening of 2026-12-03: the same headline figures as the live page, no mention of Alpaca on any page, and the strategies sum to the Event Book's record since 2026-12-02 [V]
- source: `dashboard/build.py` @ `719409c`; `dashboard/export.py` @ `719409c`; `dashboard/tests/test_export_ibkr.py` @ `719409c`
- supports: §5
- status: current

### E-2026-12-03-65 · Result: the Event Book's first two sessions at IBKR lost on its hedges and one short through a reorganization, not on its event names
- kind: result
- era: ALPACA
- date: 2026-12-03
- figures:
  - the Event Book at IBKR, 2026-12-02 and 2026-12-03: -$862.52 on $170,500 of capital (-0.50%), after +$319.48 at Alpaca from 2026-11-20 to 2026-12-01 on about $100,000 [V]
  - split from the twin's holdings and official closes, which reproduces the twin verify's day changes to the cent: long legs -$35.55, short legs -$789.00, fills against the close -$37.97 [V]
  - by strategy since 2026-12-02: unit ex-date short after -$423.25 (its short leg -$322.79, one unit trust held short through its conversion into a company, effective 2026-12-01); fund ex-date short after -$184.81; special dividend -$132.14; earnings drift -$86.59; fund ex-date both sides -$76.83; unit ex-date both sides +$27.04; special dividend small caps +$14.06 [V]
  - the hedges: the fund strategies' single-fund shorts lost -$298.10 and the equity strategies' index shorts -$163.70 over the two sessions; after the 2026-12-03 close the book held $65,810 long against $66,660 short [V]
  - two sessions are too few to judge the book; the escrow units left by the conversion are still held short at no value, so if they have value the loss is understated [U]
- source: `quantt/twin/verify.py` @ `556e18e`; `quantt/twin/residues.py` @ `556e18e`
- supports: §5
- status: current

### E-2026-12-04-60 · Release: release-20261204-1 puts the public site on the record at IBKR only, with the Event Book's strategies read from the twin, on the site's clone only
- kind: release
- era: ALPACA
- date: 2026-12-04
- figures:
  - release-20261204-1 = e210983, merged through PR #147; installed on the site's clone only, from release-20261203-2, at 09:22 New York on 2026-12-04; the trading clones did not move (the freeze holds through Fri 4 Dec) [V]
  - the first release check (of 3bab8b8) was GO with three findings on the new strategy reader: a session the twin recorded but did not book, or a strategy that began after the record, would have left the panel UNMEASURED for good, and a ledger row without its share table read as 0 names; e210983 reads each strategy's ledger value less its base session's, as the collector derives the record, and each finding has a test that fails on 3bab8b8 [V]
  - the second release check (of e210983) was GO; no reviewer finding is on the order path, and the range changes nothing under quantt/, src/deploy/, ops/specs/, ops/books/ or shadow/ [S]
  - the served site after the install: 7 pages, none naming Alpaca; the Event Book's strategies since 2026-12-02 add up to its record, -$862.52; the portfolio's P&L over its 2 sessions at IBKR -$789 on $369,488 [V]
  - follow-ups for the planned release: the health board can read a later session's verify as D0's in the 15 minutes before 18:00 and under --date; the Positioning section would show an Alpaca session's positions for a book reverted to Alpaca (none is) [S]
- source: `dashboard/export.py` @ `e210983`; `dashboard/tests/test_export_ibkr.py` @ `e210983`
- supports: §5
- status: current

### E-2026-12-03-03 · Build: the IBKR twin hardened after 2026-12-02 (the raw read saved first, corporate actions read before booking, one name quarantined, replays) and IBKR Flex built as a second source; on branch `twin-hardening`, not installed
- kind: release
- era: ALPACA
- date: 2026-12-03
- figures:
  - the team lead's instruction, after the session's account of why the twin keeps failing at IBKR: "Yes implement these" (2026-12-03), on five items: save IBKR's raw read before any check, IBKR Flex statements as a second source, corporate actions read before booking, quarantine of one name that will not reconcile, and replay tests of the incidents already hit [S]
  - the raw read: `IBKRClient.raw_positions` and `raw_executions` keep IBKR's rows unvalidated, and the verify saves them to `<day>/ibkr_raw.json` (the open orders and account summary to `<day>/ibkr_raw_rest.json`) before the parsers `position_rows` and `executions_from_raw` judge them; a later run books from the file without asking IBKR, which returns the current day's executions only [V]
  - the quarantine (`quantt/twin/quarantine.py`): a name that does not reconcile, or that IBKR lists on two rows, is held back (its executions kept, not booked; its slugs at their holdings; out of the reconcile and the send's ledger check; no order in it) when an Alpaca corporate action names it between the ledger's last session and the day (PASS, named), or as a FAIL for a person when none does, for at most one such name; two or more unexplained names, a foreign execution, a residue at another quantity or an order still open still leave the day unbooked; released by itself when IBKR lists it on one row at the ledger's figure; while held, every slug holding it has no measured P&L, and one still held at the next booked session is a FAIL [V]
  - the replay of 2026-12-02 on the fakes (two PBT rows, the old contract's conId 10931, PBT.ESC at -119, Alpaca reorganization e08d3698): PBT held back, every other name booked, released the next session when the old row is gone (the action's dates moved to the fixture's session, effective the day before processing as in the real record; whether Alpaca lists such a row by the evening of its process date is not measured [U], and without it the name is held as unexplained, a FAIL, while the rest books); it fails on 7c8ad6a with "UnexpectedReply: two position rows for PBT", as on the evening of 2026-12-02; the first 11 quarantine and raw-read tests: 10 fail on 7c8ad6a, and the eleventh (two rows under a name not quarantined still refuse the send) passes on both by design [V]
  - the replay of 2026-11-30 (E-2026-11-30-67: split and partial fills after the close, no commission reports) passes on 7c8ad6a too: it pins behaviour that already worked; the other incidents (2026-11-27 silent first order, 2026-11-30 refusals read as live, 2026-12-01 ARCA and TXSE closes) already had tests that fail on the code they fixed [V]
  - an independent review of the build (quant-reviewer, read-only, probes on the fakes) found five defects, each fixed with a test before the commit: a held name was marked at its ticker's close (a 1:2 reverse split booked +100% of the position as PASS), so every slug holding a quarantined name now has no measured P&L and a quarantine still held at the next booked session is a FAIL; the order-reference match meant for Flex also matched API executions, so a second set carrying the twin's deterministic refs could be booked (now Flex rows only, and the test keeps it FOREIGN); the one-unexplained-name cap counted one day's names only (now every name held); rows an earlier slot saved were labelled "fresh"; flex-check did not compare the commission, the statement's dates or the query (now all three, and a Flex-booked day's commissions are UNMEASURED until one was compared) [V]
  - the morning health board's twin `quarantine` line: WATCH while a name is held back, FAIL when no corporate action explains it or its held-back fills stood [V]
  - IBKR Flex (`quantt/broker/ibkr_flex.py`, `quantt/twin/flex.py`, RUNBOOK §9.9): the request flow, the 1019 retry and the limit of one request a second and ten a minute per token are from IBKR's guides [V]; whether the Flex Web Service answers for a paper account, whether orderReference is filled there, the time zone of `dateTime`, and that `ibExecID` equals the API's execId are not documented [U], so nothing books from Flex until `flex-check` has matched a statement against a day the twin read itself; the token and query are the team lead's to create [S]
  - folded in from the ops session: the residue note's path (`quantt/twin/residues.py`, data in `ops/twin/residues.json`); the installer's layout check lists residues and quarantine [V]
  - full pytest on the branch (based on 06d471a): exit 0; doc audit 0 DRIFT; again after the rebase onto main 9d08d53 (2026-12-04, the two conflicts kept both sides): exit 0, 0 DRIFT [V]
  - not installed: the live system is frozen through 2026-12-04, and this goes in the planned release after it on the team lead's go [S]
- source: `quantt/twin/verify.py` @ `7c8ad6a` (`_read_ibkr`, the version this replaces); `quantt/broker/ibkr.py` @ `7c8ad6a` (`positions`, `executions_today`, the versions this replaces); `quantt/twin/run.py` @ `7c8ad6a` (`_send`)
- supports: §5
- status: current (branch `twin-hardening`, local)

### E-2026-12-04-01 · Build: both installers refuse a release whose book files the IBKR twin's loader cannot read; on branch `twin-hardening`, not installed
- kind: release
- era: ALPACA
- date: 2026-12-04
- figures:
  - the hazard, from the ops tab (2026-12-04): the twin reads `ops/sleeves/events_sleeves.json` and the two core book files from the books' clone, the first through `quantt.sleeves.config.load`, which refuses a top-level key it does not know; a books release adding one (the deal screen's `deal_screen`, branch `events-reorg-screen`) while the twin's clone is older would make every twin send refuse, so no book would trade [V]
  - the twin's own loader at this tree refuses a copy of the released events file with `deal_screen` added ("unknown key(s) ['deal_screen']") and reads the released one (events minimum 25.0, both core books' corporate-action mode `report`) [V]
  - `install_twin_vm.sh` check_layout runs the new twin's `python3 -m quantt.twin check-books-clone` on the books' clone; the core's `install_vm.py`, before the checkout that moves the shared clone, runs the INSTALLED twin's python and tree (read from its send unit) on the tag's copies of the three files, through `events_min_usd` and `books.ca_mode`, which every twin release since 2026-11-26 has; a refusal refuses the install, naming the key [V]
  - with no twin send unit loaded the plan is line for line the plan before (the byte-identical installer tests pass unchanged); the refusal test fails with the check disabled (the old installer checks the release out); full pytest on the branch: exit 0; doc audit 0 DRIFT [V]
  - not installed: the planned release after the freeze, on the team lead's go [S]
- source: `quantt/deploy/install_vm.py` @ `ee87c81` (`build_plan`, the version this changes); `quantt/twin/run.py` @ `ee87c81` (`events_min_usd`)
- supports: §5
- status: current (branch `twin-hardening`, local)

### E-2026-12-04-02 · Release check: f6c4a01 (the IBKR twin hardening, rebased on main 9d08d53) NO-GO; a quarantined name left its books sizing on the ledger's old count; fixed on the branch
- kind: release
- era: ALPACA
- date: 2026-12-04
- figures:
  - release check wf_8b9af32e-a12 of f6c4a01 against release-20261204-1 (8 commits): NO-GO; pytest 6146 passed, 2 skipped; doc audit 0 DRIFT; orient exit 0, as the check reported them [S]
  - both reviewers (quant-reviewer, execution-engineer) found the same defect on the order path, a regression of this build: a quarantined name's session is written `ledger_applied` true, the slugs holding it keep the ledger's count, and `switch.booked_through`, `twin.ledger_view` and both books' ledger reads did not know the quarantine, so a book holding the name was sized on equity that marks the old count at the new close; before the build the day stayed unbooked and every book refused [V]
  - the fix: every book holding a quarantined name is held. Its decide refuses (`quantt.session.switch.refuse_quarantined`, called by the core's and the events book's ledger reads), and the twin's send holds that book at its holdings (`quantt.twin.quarantine.books_holding`), so a books' clone older than the twin cannot trade on it; the books that do not hold the name trade [V]
  - four new tests fail on f6c4a01 and pass with the fix: the send holds c4 (holding a reverse-split MHD) and sends cef's PDI buy, not c4's NAD buy; the helper names each book by slug and leaves `legacy` out; the core's and the events book's decides refuse naming the name; an unreadable quarantine file refuses [V]
  - the review's second finding, two lines of `quantt/twin/verify.py`'s docstring (the Flex path "not built"; "nothing is written" with no quarantine), corrected [V]
  - the full suite caught a first version of the helper that imported the twin's books module: through switch.py it gave the P&L reports an import path to order code (scripts/ops/tests/test_report_no_order_path.py); the helper spells the slug names itself, pinned to the twin's map by a test, and an unknown slug is a named send refusal; full pytest exit 0, doc audit 0 DRIFT [V]
  - the preview step refused on the check's set-up, not the code: the run was at 16:52 ET, before the twin's 17:45 verify of 2026-12-04, and the laptop's panels end 2026-10-15; it is to be re-run after the verify on a fresh copy of the twin's state [S]
- source: `quantt/twin/verify.py` @ `f6c4a01` (the booking this corrects); `quantt/session/switch.py` @ `f6c4a01` (`booked_through`); `quantt/twin/run.py` @ `f6c4a01` (`send`)
- supports: §5
- status: current (branch `twin-hardening`, local)

### E-2026-12-04-03 · Release check: bdf576c NO-GO; a spin-off's child, which no slug holds, left the parent's book trading on a wrong equity; fixed on the branch
- kind: release
- era: ALPACA
- date: 2026-12-04
- figures:
  - release check wf_0fbfc000-21c of bdf576c against release-20261204-1, on a read-only copy of the twin's state taken after the 2026-12-04 verify (ok, booked through 2026-12-04): NO-GO; pytest exit 0; doc audit 0 DRIFT; orient exit 0; the cef preview printed the AT IBKR sizing line and stopped at the laptop's panels (closes 2026-10-15), as the check reported them [S]
  - the quant-reviewer's probe on the suite's fakes: c4 holds 30 MHD, MHD spins off SPN one for two; the verify quarantined SPN, explained by the action, but bdf576c held only books holding SPN, which none did: c4's P&L was booked as measured and the next send sent c4's NAD buy, sized on equity missing the child's value [S]
  - the fix: each quarantine entry records the other stocks the explaining actions name (`parties`), and a slug answers for a quarantined name when it holds the name or one of them (`quantt.twin.quarantine.affected`); the verify's P&L, the books' refusal and the send's hold read that one rule; a name no slug answers for holds every book, as before the build [V]
  - new tests, each failing on bdf576c: the spin-off holds c4 and leaves its P&L unmeasured while cef trades; a name no slug answers for holds every book and leaves every slug unmeasured; the books' refusals name a spin-off's child through its parent's slug; an entry without its parties is malformed; the unexplained-name cap test now strays in the epoch's legacy name, since a name no slug answers for stops every send [V]
  - full pytest on the branch with the fix: exit 0; doc audit 0 DRIFT [V]
  - the team lead, asked whether to release the quarantine with that limit or extend it first (2026-12-05): "Release as is"; the extension (a quarantine started at the verify of a session whose send refused) is a follow-up after the release, ROADMAP 9.11 [V]
  - documented, not changed (the execution-engineer's two findings): a quarantine starts and ends only at the verify of a session whose orders went, so a change IBKR shows first at a send refuses every book until a person repairs the ledger, as before the build, and a held name is not released on a day with nothing to send (quantt/twin/quarantine.py, RUNBOOK 9.7) [V]
- source: `quantt/twin/quarantine.py` @ `bdf576c` (`books_holding`, which this replaces); `quantt/twin/verify.py` @ `bdf576c` (`quarantined_pnl`); `quantt/session/switch.py` @ `bdf576c` (`refuse_quarantined`)
- supports: §5
- status: current (branch `twin-hardening`, local)

### E-2026-12-05-01 · Release check: 95651d2 NO-GO; a quarantine with held-back executions was released when IBKR came back to the ledger's figure, dropping them unbooked; fixed on the branch
- kind: release
- era: ALPACA
- date: 2026-12-05
- figures:
  - release check wf_ce322323-baa of 95651d2 against release-20261204-1: NO-GO on one quant-reviewer finding; pytest exit 0 (6154 passed, 2 skipped); doc audit 0 DRIFT; orient exit 0; the cef preview printed the AT IBKR sizing line and stopped at the laptop's panels (closes 2026-10-15); the execution-engineer GO on its lens, as the check reported them [S]
  - the finding, reproduced by the check: `quarantine.decide` released a held name whenever IBKR listed it on one row at the ledger's figure, whatever its held-back executions; bought and then folded into a reverse split, they show no change in shares while their cost was paid, so the release lifted the book's hold on equity that never paid for them [S]
  - the fix: a name is released by itself only when IBKR is back at the ledger's figure and no execution in it was held back; otherwise it stays, with a note, for a person who books or writes off the executions from that day's raw read (`quantt/twin/quarantine.py`, RUNBOOK 9.7); the 2026-12-02 PBT replay now waits for a person, since its buy-back landed on the old contract's row and its cost was paid [V]
  - in the same pass: `ops/repair_twin_slug_pnl.py` leaves a slug in `slug_pnl_unmeasured` unmeasured (its None is the quarantine's, not a missing close's), and a quarantine entry whose `since` is not a date is a named refusal [V]
  - new or changed tests, each failing on 95651d2: the PBT next session keeps PBT for a person; `decide` keeps a name with a held-back buy at the ledger's figure and releases one with none; the repair tool keeps a quarantined slug's None; a bad `since` is refused by name [V]
  - full pytest on the branch with the fix: exit 0; doc audit 0 DRIFT [V]
  - not changed, reported by the check as not blocking: a held-back fill is scored as unfilled in the fill-rate figures; a target the quarantine sets back is not named in the send record [S]
- source: `quantt/twin/quarantine.py` @ `95651d2` (`decide`, `load`); `ops/repair_twin_slug_pnl.py` @ `95651d2` (`plan_repair`)
- supports: §5
- status: current (branch `twin-hardening`, local)

### E-2026-12-21-01 · Incident: the IB Gateway's 03:00 daily restart hung at "Authenticating" twice, and the IBKR twin sent nothing on 7 of the 9 sessions from 2026-12-09 to 2026-12-18
- kind: incident
- era: ALPACA
- date: 2026-12-21
- figures:
  - the twin's verify record on the VM (`/home/quantt/quantt_state/twin/verify.log`, read 2026-12-21 over ssh): 2026-12-09, -10, -11, -15, -16, -17 and -18 each "REFUSED: [gateway] could not open an API session to 127.0.0.1:4002 as client 31: ConnectionRefusedError"; 2026-12-14 sent 241 of 261 orders before the 15:46:30 cut-off; the last full send, 2026-12-08, sent 104 MOC orders [V]
  - the Gateway's log (`/var/log/quantt-twin/ibgw.out.log`): on 2026-12-09 at 03:00:40 and on 2026-12-15 at 03:00:49 IBC's daily restart opened "Authenticating (trying for another 18 seconds)..." and logged nothing more until IBC's Sunday cold restart, "Login has not completed: exiting immediately", at 2026-12-13 18:00:00 and 2026-12-20 18:00:01; on the other days in the log the same restart reached "Login has completed" within 45 s (03:00:45 on 12-08, 03:00:42 on 12-14, 03:00:38 on 12-21) [V]
  - `quantt-ibgw.service` active since 2026-12-06 15:32:07 EST with NRestarts=0: systemd saw a live process, so `Restart=always` never fired; the probes and the 19:05 feed met the same refusal (probe.err.log, feed-evening.err.log); by the 2026-11-25 ruling "No phone" nothing else reported it, and the health board shows it only when run [V]
  - the books kept deciding and their official rows kept moving: the 2026-12-09 to 2026-12-18 P&L of record is the drift of the positions left by the sends of 2026-12-08 and 2026-12-14, not the books' intended holdings; the events book's `eod_equity.csv` has no 2026-12-17 row, so its 2026-12-18 change is blank and orient prints its record at IBKR UNMEASURED [V]
  - not established, reported for a ruling: the Gateway's cgroup at 2026-12-21 14:14 ET held 300,044,288 bytes in memory and 453,156,864 in swap, peak 546,668,544, against MemoryHigh 520M, on a VM of 944 MB with 532 MB of swap in use; whether that throttling stalls the 03:00 login is not shown [U]
  - found in the same pass, separate: the shadow runner's 07:20 run of 2026-12-21 exited 3 (FRED answered 403 to `fredgraph.csv?id=DGS2`, so `core_rates_hedge` cannot refresh; Yahoo returned no prices for 17 fund tickers in the UIT-termination set); every shadow book still decided [V]
- source: `quantt/deploy/install_twin_vm.sh` @ `7a3da30` (the Gateway unit: `Restart=always`, MemoryHigh 520M; IBC AutoRestartTime 03:00 in `quantt/deploy/ibc_config.py` @ `7a3da30`); the VM files named above, read 2026-12-21
- supports: §5
- status: current

### E-2026-12-21-02 · Ruling: a watchdog restarts the IB Gateway when its API port stays closed, built and installed tonight
- kind: ruling
- era: ALPACA
- date: 2026-12-21
- figures:
  - none (a ruling). Asked by question prompt after E-2026-12-21-01, with three choices (watchdog tonight; watchdog with the three send slots of release-20261208-1; build only): **"Watchdog tonight (Recommended)"**. The three slots stay out of this release. The alert offered with it is not built: "No phone" (2026-11-25) stands until the team lead rules on it
- source: `results/report/EVIDENCE_LOG.md` @ `7a3da30` (E-2026-12-07-01, E-2026-12-08-01: the three slots)
- supports: §5
- status: current

### E-2026-12-21-03 · Build: the IB Gateway's watchdog (`quantt/deploy/vm/ibgw_watchdog.sh`, its service and timer in the twin installer); on branch `ibgw-watchdog`, not installed
- kind: release
- era: ALPACA
- date: 2026-12-21
- figures:
  - the watchdog runs as root at 03:15, 08:45, 11:45 and 15:05 Mon-Fri and 18:20 Sunday, New York; it reads the API port's listener with `ss -ltnH` and never connects to the Gateway; it restarts `quantt-ibgw.service` only when the unit is active, its main process has run 600 s, the port is closed at 3 looks 60 s apart, it is outside 12:20-13:00, 15:20-16:00 and 17:30-18:00 on weekdays and 02:55-03:10 on any day, no `quantt-twin-*` job runs, and fewer than 3 restarts are recorded for the New York date; a unit that is not active is left alone; a failed `ss` refuses [V]
  - each verdict is a line in `/var/log/quantt-twin/ibgw-watchdog.record`; a restart that does not reopen the port within 240 s, a failed `systemctl restart`, or the day's cap with the port closed fails the unit, which the health board's JOBS section lists; no alert leaves the VM [V]
  - the twin installer copies it root-owned to `/opt/quantt-ibgw/bin`, writes, validates and enables its units, and lists them in ALL_UNITS; the books' installer's `TWIN_UNIT_FILES` names them, so a C4 or `--reports` install does not refuse beside them [V]
  - tests: `quantt/deploy/tests/test_ibgw_watchdog.py` runs the script against fake `ss`, `systemctl`, `ps`, `date` and `sleep` (the wedge restarted once and back up, still down, reopened between looks, starting, not active, every window, a running twin job, the daily cap, a failed `ss`, a neighbouring port, `--dry`, bad arguments) and reads the units; all fail on `7a3da30`, where the script does not exist [V]
- source: `quantt/deploy/install_twin_vm.sh` @ `7a3da30` (the base); the new files on branch `ibgw-watchdog`
- supports: §5
- status: current (branch `ibgw-watchdog`, local)

### E-2026-12-21-04 · Release check: 50c2f55 (the IB Gateway watchdog) NO-GO; it read the Gateway's state once and could undo a person's stop or restart a fresh Gateway mid-login, and it ignored a VNC login; fixed on the branch
- kind: release
- era: ALPACA
- date: 2026-12-21
- figures:
  - checks of 50c2f55: full pytest exit 0; doc audit 0 DRIFT; the deploy tests 104 passed in the execution-engineer's run [V]
  - both reviewers, independently: `ActiveState` and `MainPID` were read once before the two minutes of looks, then `systemctl restart`, which starts an inactive unit, ran; reproduced with stateful fakes: a stop during the looks gave RESTART then UP, and a Gateway restarted by someone else during the looks was restarted again with its old age in the record [V]
  - both reviewers: a person logging in through `quantt-ibgw-vnc.service` (RUNBOOK 9.5, where STILL-DOWN and CAP send them) would have had the Gateway, and the VNC unit that Requires= it, restarted under them [V]
  - quant-reviewer: the second window-and-job check was not pinned (deleting it left the tests green), and a failed `systemctl list-units` read as "no twin job running" [V]
  - the fix: just before restarting, the unit must still be active with the same main process (otherwise LEFT); the call is `systemctl try-restart`, which does nothing to a stopped unit; LEFT while the VNC unit is active or activating, at both checks; a failed `list-units` or VNC read refuses; the installer stops the watchdog's timer before its own Gateway restart, refuses while a watchdog run is active, and lists the watchdog before the Gateway so uninstall stops it first; the stated worst-case run is 7 min 40 s (systemd's 90 s default stop timeout counted) [V]
  - new tests, each failing on 50c2f55: a stop during the looks, a new main process during the looks, a VNC login before and during the looks, a window and a twin job that begin during the looks, a failed `list-units`, the installer's timer stop, refusal and order; `test_ibgw_watchdog.py` 47 passed on the fix [V]
  - not changed, reported as not blocking: a Gateway that listens but has lost IBKR's servers or stopped answering is not restarted (the probe reports it); a port that closes after 15:05 is not looked at until 03:15; orient's TWIN line does not list the watchdog timer; hand-run twin commands are covered only by the port being closed [S]
- source: `quantt/deploy/vm/ibgw_watchdog.sh` @ `50c2f55`; `quantt/deploy/install_twin_vm.sh` @ `50c2f55`
- supports: §5
- status: current (branch `ibgw-watchdog`, local)

### E-2026-12-22-01 · Incident: the Gateway's 03:00 restart hung at "Authenticating" a third time; the reviewed watchdog script, run once by hand, restarted it at 07:03 and the session traded
- kind: incident
- era: ALPACA
- date: 2026-12-22
- figures:
  - `/var/log/quantt-twin/ibgw.out.log`: "Authenticating (trying for another 18 seconds)..." opened at 03:00:38 and no "Login has completed" followed; at 07:01 nothing listened on 4002 [V]
  - the watchdog script at `b59765a` (the release-checked fix, not yet installed), piped to `sudo sh -s` on the VM as the repair scripts travel, nothing installed: "2026-12-22 07:03:41 RESTART port 4002 closed at 3 looks 60s apart; quantt-ibgw.service up 1351774s; restart 1 of at most 3 today" and "07:04:03 UP port 4002 open 20s after the restart"; IBC "Login has completed" at 07:04:04 [V]
  - the session of 2026-12-22: the twin sent 58 MOC orders, verify PASS, ledger booked to 2026-12-22 (cef 9/9, c4 2/2, events 42/44 full) [V]
  - the hangs so far: the 03:00 restarts of 2026-12-09, 2026-12-15 and 2026-12-22; the restart of 2026-12-23 logged in at 03:01:02 [V]
- source: `quantt/deploy/vm/ibgw_watchdog.sh` @ `b59765a`; the VM files named above, read 2026-12-22 and 2026-12-23
- supports: §5
- status: current

### E-2026-12-22-02 · Release check: b59765a (the IB Gateway watchdog, fixed) GO from both reviewers; tagged release-20261222-1
- kind: release
- era: ALPACA
- date: 2026-12-22
- figures:
  - execution-engineer: both findings fixed, no new order-path defect; the deploy tests 111 passed at b59765a, and 15 of b59765a's watchdog tests fail against 50c2f55's script and installer [V]
  - quant-reviewer: all three findings fixed, each fix proved by removing it from a scratch copy (a new test turns red); full pytest passes at b59765a; the watchdog tests also pass under /bin/dash [V]
  - nits, not blocking, addressed in text after the tag: the installer's enable_units comment overstated (a watchdog run begun between the opening check and the timer stop is not stopped, and records LEFT when the main process changes); a VNC viewer left connected keeps the watchdog standing down while the health board shows OK (RUNBOOK 9.3 now says so); a failed `systemctl show` in the installer's new check reads as "not running" (the watchdog's own re-read makes it harmless) [V]
- source: `quantt/deploy/vm/ibgw_watchdog.sh` @ `b59765a`; `quantt/deploy/install_twin_vm.sh` @ `b59765a`
- supports: §5
- status: current

### E-2026-12-23-01 · Incident: the public site has left out the Event Book since 2026-12-18; its 2026-12-18 change was empty because the twin had no official close for two held names on 2026-12-17
- kind: incident
- era: ALPACA
- date: 2026-12-23
- figures:
  - the twin's 2026-12-17 record (`prints.json` gaps): no closing-auction print with condition 'M' from the primary exchange for INGN or KROS; its `slug_pnl` is null for `events/pead_small_long` and `events/specdiv_wait`, `slug_pnl_unmeasured` empty [V]
  - `events/eod_equity.csv`: no 2026-12-17 row; 2026-12-18 equity 167185.52 with an empty change_usd; 2026-12-16 equity 166681.325 [V]
  - the site's export: "events/eod_equity.csv: 2026-12-18: an official row after the first has no change_usd"; the built performance page, 2026-12-21 21:50: "Not included: Event Book (its official history could not be read)", AUM $200,475 for two books [V]
  - a hand edit of the cell would not hold: on each data day the collector rebuilds every IBKR row from the twin's records and would write the blank back (`quantt/collect/collect.py` `_eod_by_source`) [V]
  - separately, and older: the nightly risk report's exposure block has read UNMEASURED for core and C4 since 2026-12-02 ("its holdings are the twin ledger's, which this report does not read yet"), so the site's largest-position and top-3 cells read "not measured"; the events book has no risk report [V]
- source: `quantt/collect/collect.py` @ `2f38b97`; `dashboard/export.py` @ `2f38b97`; the VM's state and site build, read 2026-12-21 and 2026-12-23
- supports: §5
- status: current

### E-2026-12-23-02 · Ruling: a session with no ledger value gives the next row a change across it ("Two-day change"); shipped tonight if the release check passes; every book kept armed through the installs
- kind: ruling
- era: ALPACA
- date: 2026-12-23
- figures:
  - "Two-day change": the 2026-12-18 change is the ledger's value at the 2026-12-18 close less its value at the 2026-12-16 close, +$504.20, labelled as covering 2026-12-17 and 2026-12-18; 2026-12-17 keeps no row [V]
  - "Tonight if it passes"; "Yes, keep all armed" (the twin send, core, C4 and events back to armed after tonight's installs) [V]
- source: `docs/SYSTEM.md` @ `2f38b97` (the base; §5 "Team lead, 2026-12-23 — a session with no ledger value" added on branch `eod-span-change`)
- supports: §5
- status: current

### E-2026-12-23-03 · Build: the collector's IBKR change runs across a session the twin left unvalued for a missing close (EOD_SPAN), replayed on the VM's records; on branch `eod-span-change`, not installed
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - `_twin_change` steps back over a previous session whose record exists and leaves a slug of the book null for a missing close only (not quarantined, every other value a finite number), never past the segment's base, and stops at a missing or unreadable record; each such row is logged once as `DATA EOD_SPAN` when written or revised, and listed every run in the step's `spans` detail; a revision of the change alone now names it in `EOD_REVISED` [V]
  - replayed locally on copies of the VM's events, core and C4 files and the twin's records 2026-11-30 to 2026-12-22: the events file changes in one cell (2026-12-18 change_usd empty -> 504.20) and logs "2026-12-18 change_usd 504.20 runs from the ledger's value at the close of 2026-12-16: 2026-12-17 had no value of its own"; core and C4 identical, nothing logged; the site's reader then reads the events record (15 rows, -$4,169.13 from the 2026-12-01 base to 2026-12-22) [V]
  - tests: five new in `quantt/collect/tests/test_collect_switch.py` (the span, the old blank filled and named, two sessions spanned, quarantine / missing record / base stay gaps, the site and the daily page read it); all five fail on `2f38b97` [V]
- source: `quantt/collect/collect.py` @ `2f38b97` (the base); the change on branch `eod-span-change`
- supports: §5
- status: current (branch `eod-span-change`, local)

### E-2026-12-23-04 · Release check: 7ff9e28 (the two-day change) NO-GO; with the Event Book readable again, the site's portfolio left out 2026-12-17 and dropped the core's and C4's P&L for it; fixed on the branch
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - quant-reviewer, finding 1: `dashboard/metrics.py` `composite` left a session out whole when an active book had no row, and `dashboard/build.py` `portfolio` filtered each book's own series to the counted sessions, so the core's and C4's 2026-12-17 changes appeared nowhere on the site once the events record was readable [V]
  - measured on the VM's snapshot with the replayed events record: the 7ff9e28 site code showed the core +$741.18 (its record +$828.73), C4 +$2,050.86 (its record +$814.33), the portfolio -$1,377.09; the fixed code shows each book's own record and the portfolio -$2,526.07; the VM's 2026-12-17 rows: cef change_usd 87.55, c4 -1236.53 [V]
  - the fix: `metrics.composite_by_book` folds a session one book has no row for into the next counted session (each book's changes since the session it was last counted on, on that row's capital), returns each book's series from the same arithmetic, and names the folded sessions; the page says "17 Dec 2026 is counted with 18 Dec 2026: Event Book has no value for it in its record, so every book's P&L from 17 Dec 2026 to 18 Dec 2026 is shown as one session" (the ruling's label) [V]
  - no-op: with nothing left out the fold is the old arithmetic exactly (a test compares floats for equality); the site built from the VM's current snapshot with 7ff9e28's and the fixed dashboard code is byte for byte the same [V]
  - finding 2 (the span's label reached no reader) answered by the page's note above; finding 3: the two guards of `_unpriced_slugs` no test pinned are pinned now, each test red with its guard removed [V]
  - execution-engineer: no order-path defect (the only order-path reader of eod_equity.csv, `quantt/session/drawdown.py` `read_series`, reads `date` and `equity`, which the change does not write); the cell fills on the first collector run on the new code after the twin's next verify [V]
- source: `dashboard/metrics.py` @ `7ff9e28`; `dashboard/build.py` @ `7ff9e28`; the fix on branch `eod-span-change`
- supports: §5
- status: current (branch `eod-span-change`, local)

### E-2026-12-23-05 · Incident: a reviewer's full test run with GIT_DIR set to the real repository committed fixtures into it, 11:48 to 11:53 ET; repaired, nothing pushed
- kind: incident
- era: ALPACA
- date: 2026-12-23
- figures:
  - the execution-engineer reviewer exported 7ff9e28 with `git archive` (no .git) and ran the suite with GIT_DIR at the main checkout's .git so the no-op proofs could read old commits; every fixture's git call in its tmp_path then acted on the real .git: commits on eod-span-change (10), HEAD switched to a fixture branch `upstream`, the index replaced, refs/remotes/origin/main moved, `[user] name = t` written to the shared config, a worktree record and a branch `wt` [V]
  - repaired at about 11:58 ET, refs only: the [user] section removed, origin fetched (origin/main 2f38b979), eod-span-change reset to 7ff9e28, HEAD and the index restored from it (status clean), the stray branches and worktree record removed; the other session (fresh-start-20261223 at 8e9bda03, authored by the team lead) verified it and reproduced the mechanism on a throwaway repository [V]
  - GitHub untouched: main 2f38b979, no stray branch or tag, no push event after 16:30Z other than the merge of PR #152 [V]
  - an older local tag `v1` (tagger t, 2026-11-03) is an earlier leak of the same kind, local only, left in place [V]
  - guard to follow, not in this release: the root conftest.py refusing to start while GIT_DIR, GIT_WORK_TREE, GIT_COMMON_DIR or GIT_INDEX_FILE is set, and test_panels_noop's docstring saying "use a clone" [V]
- source: `ops/tests/test_checkout.py` @ `7ff9e28`; the main checkout's HEAD reflog, read 2026-12-23
- supports: §5
- status: current

### E-2026-12-23-06 · Release check: 879af47 (the site's fold) NO-GO from the quant-reviewer on one finding; the positioning's portfolio bar over a folded session; fixed on the branch
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - finding 1: `positioning` took the portfolio's latest-session P&L from the newest counted session, which carries a folded one, while each book's bar is its own newest row, so on the test fixture the bars read +100, +50 and +310 beside a portfolio bar of -40; fixed: `_no_total` gives no total when the newest counted session carries a folded one, naming it, and each book whose newest change covers sessions it had no value for gets a line saying so ("Event Book: its P&L of 18 Dec 2026 covers 17 Dec 2026 and 18 Dec 2026; its record has no value for 17 Dec 2026.") [V]
  - finding 2 (low, kept as a stated limit in `metrics.composite_by_book`): a book whose base row falls inside a fold puts its base capital in the denominator for the whole span, understating the portfolio's return for it; P&L sums stay exact [V]
  - finding 3 (convention, kept as a stated limit): a folded entry counts as one observation in `metrics.profile`, so the annualising exponents run one session short per fold [V]
  - checked and right: the fold is exact with nothing left out; late starts, consecutive folds and trailing pending sessions give each book its own equity change; AUM, the charts and the key figures agree with the composite [V]
- source: `dashboard/build.py` @ `879af47`; `dashboard/metrics.py` @ `879af47`; the fix on branch `eod-span-change`
- supports: §5
- status: current (branch `eod-span-change`, local)

### E-2026-12-23-07 · Release check: release-20261222-1..03e4149 GO from both reviewers; the quant-reviewer's two label cases fixed; tonight's install order
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - quant-reviewer: GO for release-20261222-1..03e4149; positioning withholds the total over a folded session; two low label cases in the new line: a session an earlier change already carried was named again (two books unvalued on consecutive sessions), and a two-session change had no line while the sessions were still pending; fixed: the line names only sessions after the book's own previous record row, folded or pending; the test fails on 03e4149 [V]
  - with nothing folded, nine page states (the sample, the seven states of the page-level test, a plain IBKR snapshot) render the same HTML at 879af47 and 03e4149, by the quant-reviewer [V]
  - execution-engineer: no order-path defect; the code that decides, sizes or sends (quantt/twin, broker, session, sleeves, ops/twin, ops/books, ops/sleeves, ops/specs, src/deploy, scripts/cef, the unit templates) is byte-identical from release-20261206-1; the events collector runs from the books' clone (`WorkingDirectory=/home/quantt/prod/quantt-alpaca`, `-m quantt.collect`), so moving that clone is enough [V]
  - correction to E-2026-12-23-04: the 2026-12-18 cell fills on the first events collector run on the new code (17:20 when the clone has moved), which writes every row it can before it raises for the unfinished data day; not after the twin's next verify, by the execution-engineer [V]
  - install order the reviews set: the site clone first and before 17:20 (otherwise the 7ff9e28 site code publishes the core +$741.18 and C4 +$2,050.86 once the cell fills); the core and C4 between 16:31 and 17:10 (the 17:10 collect runs every step of the new data day and holds the installer); the twin after 18:00, once verify.log shows 2026-12-23 PASS (its install restarts the Gateway and rewrites twin-send with DRY_RUN=1) [V]
- source: `dashboard/build.py` @ `03e4149`; `quantt/deploy/install_events_vm.sh` @ `03e4149`; `quantt/deploy/install_prod.py` @ `03e4149`
- supports: §5
- status: current (branch `eod-span-change`, local)

### E-2026-12-23-08 · Incident: IBKR paid TY's capital gain in shares, so TY stood at 7.3443 against the ledger's 6 and the twin's reader refused the whole account; the extra is recorded and held apart
- kind: incident
- era: ALPACA
- date: 2026-12-23
- figures:
  - the twin's probes of 2026-12-23 09:00 and 12:00 ET: "PROBE FAIL: UnexpectedReply: position TY = 7.3443 is not a whole number of shares"; the probe of 2026-12-22 15:15 read TY 6; the ledger of 2026-12-22 holds TY 6 (`events/cef_exdate_after`) [V]
  - the send reads the account through the same function (`quantt/broker/ibkr.py` `position_rows`), so the 15:30 send would have refused for every book, that day and every day after (read from the code; a test reproduces it) [V]
  - cause: Tri-Continental's capital-gain distribution of $2.3050 a share, record and ex-date 2026-12-14, paid 2026-12-22, in shares unless the holder elects cash (a search summary of the fund's 8-K, exhibit 99.1, d50726dex991.htm; EDGAR refused the fetch) [S]; the twin held 17 TY from 2026-12-08 until its sale at the close of 2026-12-14; 17 x 2.3050 / 29.15 (TY's official close of 2026-12-14) = 1.3443, exactly 7.3443 - 6 [V]
  - fix: `ops/twin/residues.json` `stock_distributions` records 1.3443 under TY; `residues.positions_apart` takes it off IBKR's row before the strict reader, for the send, the verify, the probe and the Flex read; what is left must be whole shares and the ledger's; the send holds every slug at its holding in TY and does not hold the events book; any other fraction, or a changed extra, refuses as before [V]
  - tests: 14 in `quantt/twin/tests/test_residues.py` fail on f8e73f5 and pass with the fix [V]
  - not covered: `flex-check`, `ops/rebuild_twin_read.py` and the one-time epoch keep the strict reader and refuse while the extra is held; the extra's value (1.3443 shares) and TY's cash dividend ($0.3117 a share [S]) are in no slug's P&L, which is price-only (read from the code) [V]
- source: `quantt/twin/run.py` @ `f8e73f5e`; `quantt/broker/ibkr.py` @ `f8e73f5e` (the base); the fix on branch `twin-stock-distribution`; the VM's probe log, ledger and verify records, read 2026-12-23
- supports: §5
- status: current

### E-2026-12-23-09 · Release: release-20261223-1 (the two-day change and the site's fold) installed on the site's and the books' clones; every book read back armed; the Event Book back on the site
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - PR #153 admin-merged at f8e73f5e with --match-head-commit dac1f6b0; the merge was made when `gh pr checks` reported no checks, before CI had started on the head (the runbook asks for CI passed first); CI then passed on the head dac1f6b0 and on the merge f8e73f5e, and the tag was made only after both [V]
  - tag release-20261223-1 (object 3006a0c5) at dac1f6b0, on origin; the push printed "Cannot create ref due to creations being restricted" and the tag is on origin all the same [V]
  - site clone release-20261204-1 -> release-20261223-1 at 14:01 ET (its installer refused once at 14:00 while the core and C4 sessions of 14:00 ran); the first build differed from the 13:50 build only in its "Updated" line [V]
  - books' clone release-20261206-1 -> release-20261223-1 at 16:32 ET: C4's timers disabled first (the core install refuses to move the shared clone under them), the core installed --apply --enable --armed, then C4 (--eod-from 2026-09-29, from its installed collector unit) the same; read back: cef and c4 session units DRY_RUN=0, events send DRY_RUN=0 (its units not re-installed, still saying release-20261201-1), twin send DRY_RUN=0, AUTO_ARMED present for cef, c4, events and twin, every timer enabled and active [V]
  - the events collector's 17:20 run on the new code wrote 2026-12-18 change_usd 504.20 (logged EOD_REVISED "change_usd empty -> 504.20" and EOD_SPAN "runs from the ledger's value at the close of 2026-12-16: 2026-12-17 had no value of its own") and exited 5 for the unfinished day as designed; the 17:50 run completed 2026-12-23 [V]
  - the site's 17:50 build shows the Event Book and the note "17 Dec 2026 is counted with 18 Dec 2026: Event Book has no value for it in its record, so every book's P&L from 17 Dec 2026 to 18 Dec 2026 is shown as one session"; on a snapshot exported at 18:10 each book's site P&L equals the sum of its record's changes since its base: cef +887.98, c4 +3,183.74, events -4,484.29, portfolio -412.57 [V]
  - the twin's clone was not moved by this release: the watchdog waits for a tag that also holds the TY fix (PR #154, E-2026-12-23-08); release-20261223-2 (3308db1c, the merge of #154 at 22:04 ET) holds the watchdog, dac1f6b and the fix, and the twin's install at it is the TY session's; at 22:04 the twin clone was at release-20261206-1 with its send armed [V]
- source: `quantt/collect/collect.py` @ `dac1f6b`; `dashboard/build.py` @ `dac1f6b`; the VM's units, records and logs, read 2026-12-23 16:32 to 18:15 ET
- supports: §5
- status: current

### E-2026-12-23-10 · Observation: C4's 2026-12-23 change of +$2,369.41 is +$2,348.16 from a short of 192 STK whose close fell 51.32 -> 39.09 on a gap at the open; likely an ex-distribution the twin ledger does not book for a short
- kind: incident
- era: ALPACA
- date: 2026-12-23
- figures:
  - the twin's 2026-12-23 verify.json slug_pnl: c4 2,459.93 (12-22: 90.52 in the record), so the day's change is +2,369.41; split by symbol over the ledger's shares and the twin's M prints, STK (-192 shares, 51.32 -> 39.09) is +2,348.16 and the other 16 names +21.25 [V]
  - STK's 2026-12-23 bar in data/cef_c4/cef_prices.parquet: open 38.90, high 40.10, low 38.10, close 39.09, volume 209,281 (12-17 to 12-22: 70,700 to 88,000) [V]
  - that it is an ex-distribution, and its amount: unconfirmed; data/cef_c4/cef_distributions.parquet has no STK entry after 2026-10-19 (0.463), and the Alpaca corporate-actions read from the laptop returned 401 [U]
  - if it is a distribution, the short owes it on the pay date and C4's 2026-12-23 P&L of record is overstated by about that amount; STK is a Columbia fund like TY, whose capital gain IBKR paid in shares (E-2026-12-23-08), so the short's position at IBKR may change on the pay date [U]
  - passed to the session building the TY fix (PR #154) at 18:20 ET; the twin's 2026-12-23 verify FAILED for the TY read (verify.log: "[ibkr_read] UnexpectedReply: position TY = 7.3443 is not a whole number of shares"), and the twin's sends of 15:30 and 15:40 refused (status.json last_send: REFUSED, refusals ['ibkr_read'], orders 0) [V]
- source: the VM's /home/quantt/quantt_state/twin/2026-12-23/verify.json and prints.json, ledger.json, verify.log, status.json, read 2026-12-23 18:15 ET; `quantt/twin/verify.py` @ `dac1f6b`
- supports: §5
- status: current

### E-2026-12-23-11 · Release: release-20261223-2 (TY's distribution paid in shares held apart) on the twin's clone at 22:05 ET; it missed the day's send, so no order went to IBKR on 2026-12-23
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - the 15:30 and 15:40 sends refused, `ibkr_read`: "position TY = 7.3443 is not a whole number of shares"; no order went for any book; the day's P&L is the drift of the holdings of 2026-12-22 [V]
  - why it was late: CI on the corrected commit d0f0918b passed at 14:35 ET, and the command that merged the pull request returned at 22:04 ET; the reason for the delay is not known; the laptop's power log shows no sleep in that time [V]
  - release check: quant-reviewer GO and execution-engineer GO on 434c44e4 (d0f0918b changes only this log's wording); the full suite passed in CI on d0f0918b; the tag's tree equals d0f0918b's [V]
  - installed by moving the twin's clone alone from release-20261206-1: units, Gateway, `DRY_RUN=0` and AUTO_ARMED unchanged; `check-books-clone` PASS; the twin's own probe then logged in and read 191 positions; with TY's extra and PBT.ESC set aside, IBKR equals the ledger on every symbol [V]
  - rehearsed at 14:10 ET on a throwaway copy of the state: the send would have been 69 MOC orders, est. $89,815, none in TY, core and C4 holding for want of plans; that run's USDCAD bar timed out, and one of two probes after it could not connect ("executions request timed out"), so a slow Gateway can still refuse a slot [V]
  - known limits, from the reviews: an extra that changes after a send leaves the whole day unbooked until the entry is corrected; a sale of the fraction would make the day's executions unreadable (`executions_from_raw`); the Gateway watchdog (release-20261222-1) is in the tag but not installed [V]
- source: `quantt/twin/residues.py` @ `3308db1c`; the VM's twin state and logs, read 2026-12-23
- supports: §5
- status: current

### E-2026-12-23-12 · STK's $13.2298 special distribution: C4 is short 192, so its P&L of record for 2026-12-23 counts the price drop as a gain and not the distribution it owes
- kind: incident
- era: ALPACA
- date: 2026-12-23
- figures:
  - the fund's release of 2026-11-20: $13.2298 a share, record date 2026-12-02, paid 2026-12-22, ex-date 2026-12-23, due bills from the record date to the close of 2026-12-22, paid in stock unless the holder elected cash [V]
  - STK's official close 51.32 on 2026-12-22 and 39.09 on 2026-12-23 (the twin's prints, read by the other session) [S]
  - the ledger at the 2026-12-22 close: C4 -192, `events/cef_exdate_after` +3; the price move alone books +$2,348.16 on C4's short; the distribution owed on 192 shares is $2,540.12, and $39.69 is due on the 3 long [V]
  - C4's record for 2026-12-23 reads +$2,369.41; with the distribution it would be -$170.71. Since 2 Dec the record's portfolio reads -$412.59; with this one distribution booked it would be -$2,913.02. No other distribution is in either figure [V]
  - IBKR at 22:05 ET: STK -189, unchanged; how it settles a stock distribution against a short is not known, and a fractional STK would refuse every book's send again until it is recorded [U]
- source: the fund's press release (columbiathreadneedleus.com, q4_special_2026_press_release_-_seligman_premium_tech_growth_11.20.pdf), fetched 2026-12-23; the twin's `verify.json` of 2026-12-23 and ledger of 2026-12-22 on the VM; `quantt/twin/verify.py` @ `3308db1c`
- supports: §5
- status: current

### E-2026-11-20-20 · Result: a first closing-quote reading for the unit-trust rule: on one session, lifting the 15:57 ask cost about 10bp against the official close
- kind: result
- era: ALPACA
- date: 2026-11-20
- figures:
  - asked by the team lead on 2026-11-19 ("Yes, read the quotes"); no order was sent; 2026-11-20 was a termination session for one trust holding 30 municipal closed-end funds [V]
  - the Alpaca market-data tools returned 401 on every call, so no SIP or IEX quote was read; the quotes are Yahoo's public ones, with no timestamp on the bid and ask; VFL has no Yahoo data, so 29 funds are read, all 29 two-sided at each of four readings [V]
  - at 15:57 New York the quoted spread was 1 cent on 18 funds, 2 on 7 and 3 on 4: median 12.4bp, mean 16.0bp, widest 33.3bp [V]
  - the 15:57 ask less the official close: mean +10.4bp, median +11.1bp, range -23.6 to +60.8bp; the close printed inside the quote on 10 funds, below the bid on 9 and above the ask on 10; at 15:52 and 15:59:30 the mean was +10.7bp and +11.2bp [V]
  - the last trade at 15:57 less the close: mean -0.4bp, median 0.0bp, mean absolute 12.8bp; the last trade lay outside the quoted bid and ask on 11 of 29 funds, so the quotes may be delayed or from one venue [V]
  - the official closes are Yahoo's daily bars read at 17:15, all whole-cent; the 16:20 reading differed from them on 21 of 29 funds [V]
  - dollar volume on the day: thinnest DSM $650,925, median $3,453,299; a $5,000 order is 0.77% of the thinnest fund's day and a $1,000 order 0.15% [V]
  - the 29 funds' price return on the day: mean -24.8bp, median -22.8bp, 72% down; PCEF -196.8bp on Yahoo's close and previous close, not checked against a second source [S]
- source: `results/ideas/uit_cef_flows/close_reading.py` @ `6aebfc4`; `results/ideas/uit_cef_flows/close_reading_2026-11-20.json` @ `6aebfc4`; `results/ideas/2026-11-16_uit_cef_flows.md` @ `6aebfc4`
- supports: §4
- status: current. One session, 29 funds, one trust, all municipal: a reading, not a test. Untimestamped quotes of unknown venue; no closing-auction print or size was read. To be redone on Alpaca's time-stamped historical quotes for this session once its tools authenticate. The saved quotes are outside the repository in `~/quantt_research/uit_cef_flows/close_reading_2026-11-20/`

### E-2026-11-22-20 · Release note: the shadow branch's Alpaca client takes the later of two closing-auction prints when the daily bar agrees, as main does since PR #96
- kind: result
- era: ALPACA
- date: 2026-11-22
- figures:
  - the other session reports the VM's shadow nightly failed three times (2026-11-20 18:54 and 20:54, 2026-11-21 07:24 New York) on AmbiguousAuctionPrint for SCD on 2026-11-20, whose two condition-M prints are 14.348 and a later 14.28, the daily bar closing 14.28; not re-read here [S]
  - the team lead's ruling of 2026-11-22, given in the other session and recorded there as E-2026-11-22-02: "Take the later print if the daily bar agrees" [S]
  - main's change to `quantt/broker/alpaca.py` and `quantt/tests/test_alpaca_client.py` between 70e1228 and a624e13 applied to this branch without conflict: 75 and 101 lines added, 6 removed [V]
  - with the tests applied alone, 4 of the new client tests failed on this branch's old client; with the client change the client tests and the shadow tests pass [V]
  - `shadow/sources.py` is unchanged: it still catches only MissingAuctionPrint, so two prints the bar does not confirm still stop every symbol's marks for that run [V]
- source: `quantt/broker/alpaca.py` @ `d7ae72d`; `quantt/tests/test_alpaca_client.py` @ `d7ae72d`; `shadow/sources.py` @ `d7ae72d`
- supports: §5
- status: current, on branch `mission-work` and pushed to `shadow`; the VM's shadow runner follows `shadow` and takes it at its next run. Whether that run then completes for 2026-11-20 is not measured here

### E-2026-12-23-20 · Incident: the events book's promotion and stop ladder has read a file that stopped on 2026-12-01, and reported AGREE for every sleeve; fix built on a local branch, not released
- kind: incident
- era: ALPACA
- date: 2026-12-23
- figures:
  - `sleeve_scores.csv` on the VM: last written 2026-12-01 17:35, 6 sessions; the events runner's verify stands down at IBKR and nothing in `quantt/twin/` writes it [V]
  - `quantt.sleeves.promote` at `9c2f176d` on the VM's records: exit 0, AGREE for all eight sleeves, 0 to 5 position sessions each; the count could never reach the 20 of a half or the 60 of a stop [V]
  - with `--twin-state`: 1 to 16 position sessions from 2026-12-02, sleeve P&L summing to -$4,484.31 against the record's -$4,484.29; every sleeve is due a quarter, so no edit was missed [V]
  - both ledgers count price only, so a sleeve trading around ex-dates is scored without its distributions; the report now says so [V]
- source: `quantt/sleeves/promote.py` @ `9c2f176d` (before the change; 11 new tests, all failing on the old code); the VM's twin and events state read 2026-12-23
- supports: §5
- status: current; in the release for 2026-12-28

### E-2026-12-23-21 · Finding: the twin sends its smallest orders first, so a stop at the clock drops the largest; largest-first built on a local branch, not released
- kind: result
- era: ALPACA
- date: 2026-12-23
- figures:
  - 2026-12-14: 20 of 261 orders cut off, carrying 60% of the day's dollars, 6 of the core's 10 orders among them; 2026-12-07: 4 of 112, carrying 28% [V]
  - 11 order lists since 2026-11-27, stopped at 92% of the list: median 59.7% of dollars unsent now, 0.5% largest first; median largest running net $24.6k against $28.9k [V]
  - a rejected order is skipped and does not stop the batch; the clock, an exception or a missing acknowledgement does (2026-11-27, at order 1), so the smallest order now goes first as a probe [V]
- source: `quantt/twin/combine.py` @ `9c2f176d` (before the change, which adds `send_sequence`); the twin's `orders.jsonl` and `plan.json` read 2026-12-23; reviewed by an independent agent (1,500 random lists, no wrong-order defect)
- supports: §5
- status: current; in the release for 2026-12-28

### E-2026-12-23-22 · Build: the live ex-date sleeves on the capped rule, as ruled on 2026-12-02
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - `cef_exdate_after` and `cef_exdate_before_after` are switched off and their `_cap` versions switched on at the same dollars; the two units sleeves wait for ten clean shadow sessions of `units_exdate_after_cap`, which had 4 [V]
  - clean shadow sessions in a row at 2026-12-23 of the two switched on: 15 and 15 [V]
  - replayed on every session from 2026-12-03 to 12-23 with all four switched: 77 to 261 events orders, limit 300; the largest name $39.5k, limit $50k; gross at most 0.98x, limit 1.8x [V]
- source: `ops/sleeves/events_sleeves.json` @ `9c2f176d` (the file before the change)
- supports: §5
- status: current; the research basis is in the private repository

### E-2026-12-23-23 · Build: the unit-trust sleeve's size re-derived, $139,000 to $73,000 at full size, $34,750 to $18,250 at a quarter
- kind: release
- era: ALPACA
- date: 2026-12-23
- figures:
  - one family's risk unit, $11,232 a year, over the sleeve's yearly volatility of 0.1539, which was 0.081 on 225 sessions [V]
  - the book's stated capital stays $170,500, so $16,500 of it has no sleeve [V]
- source: `ops/sleeves/events_sleeves.json` @ `9c2f176d` (the file before the change)
- supports: §5
- status: current; the size was chosen by the agent on 2026-12-24, when the team lead said to decide without asking; the research basis is in the private repository

### E-2026-12-07-01 · Incident: the IBKR twin's 15:30 send was refused when the Gateway did not answer its executions request, and the 15:40 backup placed 108 of 112 orders before its placement deadline
- kind: incident
- era: ALPACA
- date: 2026-12-07
- figures:
  - the 15:30 run exited 11 (REFUSED) 34 s after its timer fired, on gate `gateway`: "could not open an API session ... ConnectionError: ['executions request timed out']"; the Gateway was logged in, and nothing else was on it (the 15:15 probe had ended at 15:15:06; neither feed unit was running) [V]
  - IBC logged no dialog, logout or reconnect between 03:00:51 on 2026-12-07 and 00:15 on 2026-12-08, so why IBKR did not answer within the client's 30 s is not known [V]
  - the 15:40 backup placed its first order at 15:40:32 and its 108th at 15:46:32, a mean of 3.3 s an order (median 3.0 s, the same pace as 2026-12-02 to 2026-12-04, when the 15:30 run sent 84, 66 and 82 orders in 4 to 5 minutes); `place_by` (15:46:30) cut the last 4: JFR's two legs (a change from 1,116 short to 542 long), a new 234-share BUI short and a 334-share BIT sale, about $21,000 at the plan's prices, in the core and events books [V]
  - verify booked what went (108 symbols filled, 142 bookings, ledger applied, nothing quarantined) and failed on the stopped send alone; the next session's plans sized from that ledger; the P&L effect of the four missed orders is not measured [V]
  - the design gap: the only backup, close - 20, leaves about 107 orders' room at that pace, and the events book alone sends about 110 a day; the same cut-off follows any day the first slot fails [V]
- source: `quantt/twin/config.py` @ `7a3da30` (SEND_SLOT_MIN, times); `quantt/twin/run.py` @ `7a3da30` (the transmit loop's cutoff); the VM's `twin/2026-12-07/orders.jsonl`, `send_1530.json` and the unit journal, read 2026-12-08
- supports: §5
- status: current

### E-2026-12-08-01 · Ruling and build: the twin's send gets three slots, close - 30, - 26 and - 20 (15:30, 15:34, 15:40); on branch `twin-backup-slot`, not installed
- kind: ruling
- era: ALPACA
- date: 2026-12-08
- figures:
  - the team lead's ruling, 2026-12-08, offered a move of the backup to 15:34 or three slots: "Three slots" [V]
  - 15:34 leaves 12.5 minutes to `place_by`: room for about 216 orders at the 2026-12-07 pace, twice an ordinary day; 15:40 stays as the last try, for a Gateway that is down longer than four minutes, and places what fits, as before [V]
  - no new way to send twice: a healthy 15:30 batch runs about five minutes, so the 15:34 firing lands inside it every day and systemd merges it into the running start job [S: systemd.timer(5); not yet observed on the VM]; were it ever not merged, the second run refuses at the Gateway session lock or the transmit lock, and every backup still refuses on STARTED, the order log and any resting order [V]
  - new test `quantt/twin/tests/test_backup_slot.py`, failing on `7a3da30` (room for 107.7 orders against the 112 due) and passing on the branch; it also pins the installer's send timer to exactly the runner's slots [V]
  - full pytest on the branch: exit 0; doc audit 0 DRIFT [V]
  - after the install, check the first session's journal: at 15:34 no second "Starting quantt-twin-send.service" while the 15:30 run is active; not yet seen [U]
- source: `quantt/twin/config.py` @ `7a3da30` (the slots as they were); `quantt/deploy/install_twin_vm.sh` @ `7a3da30` (the send timer)
- supports: §5
- status: current (branch `twin-backup-slot`, local)

### E-2026-12-08-02 · Release check: d7ca408 (the twin's three send slots) GO; tagged release-20261208-1, for the twin's clone only
- kind: release
- era: ALPACA
- date: 2026-12-08
- figures:
  - release check wf_5d213bde-49c of d7ca408 against release-20261206-1 (whose tree equals 7a3da30, the merge of PR #150): GO; pytest exit 0 (two skips); doc audit 0 DRIFT, 2 NOTE (both older and unrelated); orient exit 0; the cef preview, with a twin state copy taken at 11:30 New York before the day's send, printed the AT IBKR sizing line and stopped at the laptop's panels (closes 2026-10-15), as before [S]
  - both reviewers (quant-reviewer, execution-engineer): no sequence of the slots 15:30, 15:34 and 15:40 can send a second set (DONE idles a later run before it connects; STARTED, the order log and any resting order refuse; the clock refuses from 15:45; place_by stays 15:46:30); `test_backup_slot.py` fails on 7a3da30 and passes at d7ca408, re-run by the execution-engineer on an extracted old tree; the books' clone imports no changed module, so only the twin's clone moves [S]
  - one finding, both reviewers, text only: the comments said a backup firing during a running send is merged and starts nothing; systemd holds it back and runs it when the send ends (E-2026-12-08-03) [S]
  - the tag release-20261208-1 is on d7ca408 itself; the text correction follows it on the branch and is not in the tag [V]
- source: `quantt/twin/config.py` @ `d7ca408`; `quantt/deploy/install_twin_vm.sh` @ `d7ca408`
- supports: §5
- status: current (tag local until pushed; not installed)

### E-2026-12-08-03 · Correction: a send timer that fires during a running send is held back and runs when the send ends; it is not merged (corrects E-2026-12-08-01 and the comments since 2026-11-25)
- kind: correction
- era: ALPACA
- date: 2026-12-08
- figures:
  - supersedes E-2026-12-08-01's "systemd merges it into the running start job" and its post-install check ("no second Starting while the 15:30 run is active"); the same claim stood in `quantt/twin/config.py`, `install_twin_vm.sh`, RUNNER.md and RUNBOOK.md since the twin's final review of 2026-11-25 [V]
  - what systemd does: one unit never runs twice at once; a timer that elapses during the run fires when the run ends, at once if a calendar time passed meanwhile, as the next calendar elapse is counted from the last trigger [S: systemd.timer(5) fetched by the release check's execution-engineer, 2026-12-08]; the VM runs systemd 255 (255.4-1ubuntu8.18), read 2026-12-08 [V]
  - effect on orders: none; the late run idles on DONE (exit 5), or refuses on STARTED or on the clock from 15:45 [S]
  - the check after the install becomes: on a healthy day the send unit's journal shows the 15:30 run and then a second start as it ends, exiting 5; on a day the 15:30 run is refused before STARTED, the 15:34 run sends [V]
- source: `quantt/twin/config.py` @ `d7ca408` (the text corrected); `docs/RUNBOOK.md` @ `d7ca408`
- supports: §5
- status: current

### E-2026-12-24-50 · Ruling: an agent, `order-approver`, gives or refuses the go before a paper book is armed; the team lead is out of the loop on paper
- kind: ruling
- era: ALPACA
- date: 2026-12-24
- figures:
  - the team lead's words, in the session: "Make a agent to do that, i dont want to be in the loop, i only want to see progress and good outputs"; later the same day, about the session of 2026-12-28: "no manuel approve, full systamtoc" [V]
  - the approver built, reviewed and released none of what it approves, checks the exact order list, and records GO or NO-GO before anything is armed; a refusal stands [V]
  - unchanged: real money needs the team lead's go in the session on the full list; new accounts, credentials, spending, a source's terms, what is made public and every limit stay the team lead's [V]
  - no paper book has been armed under it yet; the first is planned for 2026-12-28 [V]
- source: `docs/SYSTEM.md` @ `28c49b3b` (the base; §5 "Team lead, 2026-12-24 — the go on the paper books" is added by this commit, with `.claude/agents/order-approver.md` and `CLAUDE.md` order-path rule 1)
- supports: §5
- status: current

### E-2026-12-24-22 · Build: the twin's send asks an unanswered read again, one bad book no longer refuses the others, and PR #151's three slots are brought onto main; the health board reports MISSED jobs; a private operator page; the public site states its P&L basis
- kind: release
- era: ALPACA
- date: 2026-12-24
- figures:
  - PR #151 (release-20261208-1, ruled 2026-12-08) had never been merged to main, and neither release-20261223-1 nor -2 holds it, so the twin's clone at release-20261223-2 has two send slots, not three [V]
  - before this change, replayed offline on the twin's test fakes: one timed-out startup request ended the slot; a zero close in the events plan refused the core and C4; a run with no plan wrote DONE and verify said PASS; an Alpaca clock that did not answer left no send record [V]
  - after it: the tests in `quantt/twin/tests/test_send_retry.py` pin each case, and that no attempt follows a STARTED or an answer such as a halt, a ledger break or the wrong account [V]
  - `ops/health_board.py` called a job that had never run, or last ran ten days before, OK; it now reads the timers and says MISSED, FAIL or UNMEASURED [V]
  - run once against the VM from the laptop, 2026-12-24 13:36 ET, with five of the new reads left out (they need the team lead's go): 36 of 36 jobs read OK with none UNMEASURED; it called one enabled timer "off" while its job was running, fixed with a test [V]
  - two independent reviews of 10c2b4e9: GO on the order path (no sequence found that sends two sets or passes a gate) with four defects, and NO-GO on the operator page for one; all seven defects fixed, each with a test [V]
  - two more independent reviews, of cc3d85d9: GO for both the order path and the install. One ran 2,996 randomised days on the test fakes, 697 of which sent: no order placed twice, none after STARTED. They found that a waiting send did not see DRY_RUN=1 set in its unit, that a held book on a quiet day read PASS "nothing to send", and that the board and the operator page could read a held order as sent; each fixed with a test, and not reviewed again yet [V]
  - ruling (team lead, 2026-12-24 14:37 ET, decision card): "VS Code's release only" for Monday 2026-12-28. PR #160 is that release; this branch waits for the next one and is to be rebuilt on it [V]
  - rebuilt on main after PR #160 (release-20261228-1): the largest-first order, the nightly login and this branch's retry pass the twin's tests together; the public site counts the event strategies that are switched on in the settings, not the slugs in the ledger [V]
  - rebuilt again on main after PR #164 (`hold_one_name` on): with that switch off, the send's and the verify's records differ from commit 9c2f176d's only by the verify's new empty `held_books`; the twin's tests pass on the merged code [V]
  - nothing is installed: the VM's code, units and arming are unchanged [V]
- source: `quantt/twin/run.py` @ `9c2f176` (the base); the change on branch `claude/project-thread-aabniq`
- supports: §5
- status: current (branch `claude/project-thread-aabniq`)

### E-2026-12-24-23 · Build: a public status page the trading machine writes about itself, so its health can be read without the laptop
- kind: release
- era: ALPACA
- date: 2026-12-24
- figures:
  - ruling (team lead, 2026-12-24 18:46 ET, decision card): "Yes, build the page", for a page with no positions, amounts or account details; the later steps (releases that install themselves) are not approved [V]
  - `ops/public_status.py` runs the health board on the VM and publishes a closed list of words, dates and release tags; tests put free text, an amount and a number in every field, and an extra field at three depths, and each is refused with the old page left in place [V]
  - a page older than 45 minutes is a fault to its reader, so a machine that is down is not read as well [V]
  - the Caddyfile was served by Caddy 2.6.2 on a test machine: `/status/` and `/status/status.json` answer from beside the builds, every other path as before [V]
  - not run on the VM: what the user `quantt` can read there without sudo is from the code and the unit files [U]
  - two independent reviews of `009aa87f`: the order path GO; the page could say "All well" above "Orders sent: No". Fixed with tests: the headline is now judged again from every word under it, a holiday refusal of the events send is routine, and the wrong-price check must be told the session it is for [V]
- source: `ops/public_status.py` @ `f82d208f` (the base); the change on branch `claude/project-thread-aabniq`
- supports: §5
- status: current (branch `claude/project-thread-aabniq`), not installed

### E-2026-12-24-51 · Release check: the release for 2026-12-28, both reviews GO, their findings fixed or recorded
- kind: release
- era: ALPACA
- date: 2026-12-24
- figures:
  - in it: the twin sends its largest orders first; a third send slot at close - 26 minutes (built 2026-12-08, `docs/SYSTEM.md` §5 left it out on 2026-12-21); two capped ex-date sleeves; the unit-trust sleeve at $73,000 full size; the promotion report on the twin's record [V]
  - two independent reviews of commit 6d4b129f on 2026-12-24: numbers and settings GO, order path GO WITH FIXES, no defect that sends a set twice or sends a wrong order; every test path passed in four parts [V]
  - fixed after them: the way back once the new slugs have traded (RUNBOOK 8.6), the site's strategy count, and research figures moved to the private repository [V]
  - accepted knowingly: an order IBKR does not acknowledge still stops the batch, and it can now be an early one, so more would be left unsent than before in that case [V]
  - decided by the agent under the team lead's instruction of 2026-12-24 to decide on the paper books without asking: the third slot, the send order and the unit-trust size [V]
- source: `quantt/twin/combine.py` @ `9c2f176d` (before the change); `quantt/twin/config.py` @ `a5a59afb`
- supports: §5
- status: current; not installed at the time of writing

### E-2026-12-24-60 · Build: the IB Gateway logs in afresh every night, and the watchdog catches one that is open but not logged in; on branch `gateway-fresh-login`, not installed
- kind: release
- era: ALPACA
- date: 2026-12-24
- figures:
  - the fault: the in-process restart at 03:00 hung on 2026-12-09, 2026-12-15 and 2026-12-22; 7 of the 8 sessions from 2026-12-09 to 2026-12-18 sent no order (E-2026-12-21-01 and `docs/SYSTEM.md` §5 say 7 of 9; there are eight sessions between those dates) [V]
  - the night now, New York: 03:03 IBC closes the Gateway (ClosedownAt), 03:08 systemd starts it with a full login (RestartSec 300), 03:23 the watchdog checks the login and restarts the unit if it failed or if the closedown did not happen, 04:23 the same again; a Gateway that did not start at all is a failed run (NOT-UP) at every slot until a run sees it up; Sunday's cold restart moves from 18:00 to 18:03 [V]
  - the Gateway must have a daily logoff or a daily restart and keeps the last one set, so dropping the old key would have kept the 03:00 restart; its own logoff is set to 03:05 AM, while it is down, which clears the restart (IBC 3.24.2 config.ini section 4 and its source, `docs/REFERENCES.md`) [V]
  - IBKR's default logoff time and its server reset hours are not used: its pages refuse automated reading, and a person has to read them by hand (`docs/REFERENCES.md`) [U]
  - the login check: one read-only API handshake in the standard library, as `quantt`, under the twin's session lock; not logged in at six looks over at least five minutes before a restart; one good answer ends the run; 19 MB and 0.15 s on the laptop against a fake Gateway, where importing the twin's own client takes 51 MB before it connects [V]
  - the watchdog's slots: 03:23, 04:23, 08:43, 11:41 and 14:53 Monday to Friday and 18:23 Sunday, from 03:15, 08:45, 11:45, 15:05 and 18:20; the longer check still ends before the next probe, and neither a run nor the restart it makes starts in the same minute as another job [V]
  - restarts: one for each slot, five a date, from one shared count of three; with logins failing until 08:50 the 11:41 run brings the Gateway back at 11:43, and until 14:50 the 14:53 run at 14:55 (port closed, simulated with a moving clock) [V]
  - connect asked for the day's executions until now: 4df8be53, titled "no order fetches at connect", had dropped the open- and completed-order requests only. The send, probe and verify ask for themselves. It is the request that refused the 15:30 send of 2026-12-07 (E-2026-12-07-01). Removed [V]
  - that request also blanked every commission: ib_async 2.1.0 writes a commission report into the first copy of a fill it holds, and the verify read the second. Asked once, the reports reach `verify.json`; shares, prices, bookings and P&L by sleeve are unchanged (made-up fills through the real library, both ways). The report-only net-liquidation residual may now start [V]
  - so "IBKR sent no commission reports" (`CLAUDE.md` landmine 12, `docs/ROADMAP.md` 8.11, E-2026-12-01-60) was never shown: the desk's own reading hid them if they came. Whether IBKR sends them is open; the first verify after the install tells [U]
  - taken from the 2026-11-30 login check (branch `sat-release-20261128`, bbe9674f, never installed): exit codes away from Python's own 1 and 2, and the session lock taken without waiting. Not taken: its order-path changes, its own units and its heavier client [V]
  - the independent review of 2835d551 said GO WITH FIXES; its items 1 to 5 and 11 are fixed here, item 6 is in the runbook, item 8 in the script's header and item 10 in `docs/SYSTEM.md` §5 [V]
  - tests: 32 of the 157 in the three test files changed for the review fail on 2835d551, among them every simulated night above with the port closed; the commission test passes there and fails on c7f25023, as the request was already gone in 2835d551 [V]
  - the row of 2026-12-21 in `docs/SYSTEM.md` §5 (the slots, and "it never connects to the Gateway") carries an amendment of this date, under "Login check + restart" (2026-11-30) [S]
  - not shown here: that the Gateway on the VM closes at 03:03 and logs in at 03:08, and why the in-process restart hangs [U]
- source: `quantt/deploy/ibc_config.py` @ `c7f25023`; `quantt/deploy/vm/ibgw_watchdog.sh` @ `c7f25023`; `quantt/broker/ibkr.py` @ `c7f25023` (each before the change)
- supports: §5
- status: current (in the release for 2026-12-28; the second review said GO on the fixes, and the full suite passed; the commits named here other than `c7f25023` were local drafts)

### E-2026-12-24-20 · Ruling: the hold rule goes on for the paper account once its order-safety review passes
- kind: ruling
- era: ALPACA
- date: 2026-12-24
- figures:
  - the team lead's words: "set hold_one_name to true on the paper account once its order-safety review passes. Record it in docs/SYSTEM.md §5 and aim to have it installed before the 29 December session." [V]
  - the condition was open when the ruling was made: the rule had passed an order-safety review with the switch off only, and one test set for turning it on had failed (an order filled twice and a payment in shares that nearly cancel would have let a book trade); a stricter measure built to answer it is in the commit under this one, and was not yet reviewed when this was written [S]
  - the change: `hold_one_name` from false to true in `ops/twin/ibkr_twin.json`, and the texts and tests that stated its value; no limit of the rule is changed [V]
  - what stays as it was with the switch on: whole shares that no announced payment explains, a difference of 35% or more of the holding, or a second difference in a name already recorded in `ops/twin/residues.json`, still stops every book [V]
  - it is not installed by this entry, and it arms nothing [V]
- source: the team lead, in the session, 2026-12-24; `ops/twin/ibkr_twin.json` @ `57471f53` and `quantt/twin/hold_one.py` @ `57471f53` (each before the change)
- supports: §5
- status: current; the review's verdict and the install get their own entry

### E-2026-12-24-52 · Release: release-20261228-1 (PR 160) on the twin's, the books' and the site's clones, 2026-12-24 19:43 to 19:45 ET, the twin's send left off
- kind: release
- era: ALPACA
- date: 2026-12-24
- figures:
  - before it: the verify of the 2026-12-24 session said PASS and booked it, 146 MOC orders, 138 symbols, 168 bookings, reconciled with IBKR on every symbol; P&L by book at the official close: core -$323.43, C4 +$297.84, events -$30.55 [V]
  - `main` 9575e373 has the tree of 28c49b3b, the commit both reviews and the full suite passed on; the tag is on it, and all three clones read back at the tag, clean [V]
  - the twin's send unit reads `DRY_RUN=1` from systemd after the install, as the team lead asked ("Leave the send off"); the switches of the three books were kept as they were, and nothing leaves without the twin [V]
  - the timers read back: sends at 12:30, 12:34, 12:40, 15:30, 15:34 and 15:40; the Gateway's watchdog at 03:23, 04:23, 08:43, 11:41 and 14:53 on weekdays and 18:23 on Sunday [V]
  - the Gateway: a full login at 19:43:49, "Auto logoff time set to 03:05 AM", shutdown planned for 03:03; the login check answered OK, and the probe ended with exit 0 [V]
  - the install waited for the 19:05 market-data job, which ran until 19:43; the installers refuse while a job runs [V]
  - not shown yet: the first night's close at 03:03 and login at 03:08, and a session on the new send times [U]
  - the shadow run of 18:50 on 29b92fc4 decided both capped ex-date sleeves for the 2026-12-24 close; 6 min 5 s, peak memory 300 MB [V]
- source: `python3 -m ops.health_board` and `python3 -m ops.orient`, 2026-12-24; the installers' output and systemd on the VM, 2026-12-24; `quantt/deploy/install_twin_vm.sh` @ `9575e373`
- supports: §5
- status: current

### E-2026-12-24-53 · Record: a private research registry was written on 2026-12-24; this is its fingerprint
- kind: method
- era: ALPACA
- date: 2026-12-24
- figures:
  - sha256 of the file: 964c17a077e67f90721a0747533b6e6e4240f88163ef0698b135ad62276e1ff7 [V]
  - why it is here: the file fixes in advance which simulated variants are compared and by which rule; its content is private, and a public commit shows that it existed before the first session it counts (2026-12-28) [V]
- source: `shasum -a 256` on the file, 2026-12-24: `registry.jsonl` @ `pull:964c17a077e6` (a private file)
- supports: §4
- status: current

### E-2026-12-25-01 · The runner refuses a book while a fund's discount stands past a one-day jump of 30 points
- kind: method
- era: ALPACA
- date: 2026-12-25
- figures:
  - the gap: with a bad value on its first evening, neither price guard of `fetch_daily` refuses C4, neither reads a NAV spike before it is rewritten, and neither runs for the core (the live guard functions on simulated bad values) [V]
  - `data.discount_jump_max` is 0.30 in both book jsons; the calibration is in the private research repository [V]
  - the first version refused a lasting bad value once and then traded on it; the independent review found it, and the guard now holds the last good session as its reference [V]
  - the second review (go, with fixes) found an error just past the limit clearing itself, and a ruling that passed any value on its date; a jump now closes only within half the limit, and a ruling names the close and the NAV it accepts [V]
  - the key absent is the runner before it, byte for byte on the pinned sessions [V]
  - not installed by this entry, and it arms nothing [V]
- source: `quantt/session/discount_jump.py` @ `32e8ccca`; `quantt/session/tests/test_discount_jump.py` @ `32e8ccca`; `docs/RUNNER.md` "As built (2026-12-25)" @ `32e8ccca`
- supports: §5
- status: proposed; an install gets its own entry, after `python3 -m quantt.session.discount_jump` has run on that machine's own panels

### E-2026-12-24-21 · Build: the way to record a distribution that IBKR pays in shares, on the day, for STK, RVT and RMT; reviewed, on local branches, not installed
- kind: release
- era: ALPACA
- date: 2026-12-24
- figures:
  - what it is for: the hold rule (E-2026-12-24-20) keeps one unexplained name from stopping every book, but not in every case; when shares arrive and a book is stopped, their count has to be recorded before that book trades again. If no book is stopped, nothing is recorded [V]
  - it exists twice, with the same command, tests and prepared terms: 61de1b49 on 7b599de2, for the release with `hold_one_name` on, and afbb870e on cf8e092c, for a return to the release with it off. Each is one commit: `docs/RUNBOOK.md` 9.10, a command that writes the record, its tests, the terms of the three payments, and one more line in the check made before the twin's clone moves. Nothing on the send's path changes [V]
  - the count is IBKR's own less the ledger's, taken by the command from outputs of the same day. It refuses a name in which nothing arrived, a second payment, whole shares that an order could have made, a cut or older output, and any day after 2027-01-08, when the ruling on the three names ends [V]
  - an agent that built none of it rebuilds the count from the machine's saved files before anything is pushed, and the day's commit is checked again before the twin is turned off. That commit stands on the tag the twin's clone is on, not on `main` [V]
  - STK is recorded only with the price the fund published, to the share. One exception, if a book is stopped and the price cannot be read: an evening without an STK order, after the last one, on which IBKR held the ledger's count; a count within the range of the closes of 2026-12-22 and 2026-12-23; and two equal reads at least 30 minutes apart. No price was found on 2026-12-24 [V]
  - times, New York: with every book stopped, start by 14:20, turn the twin off by 15:03 and on again before 15:20; with one book stopped, everything up to the tag on the day, and the move, the go and the arming the next session between 09:50 and 12:00. The minutes for GitHub, the machine and the agents are estimates [U]
  - assumed, not excluded: a second fill of a name's last order that IBKR reports only after the evening's read, up to the size of that order. The private record has to state the size, and the executions are read again the next morning [V]
  - review: four rounds on the evening of 2026-12-24 by one agent that built none of it, on c7b1719e, c7f408f9, eb440318 and 61de1b49 (each with its switch-off version); an earlier draft had its own review. The first three rounds said NO-GO because of the text of the steps, such as a push before the check, no step for the release check that the approver asks for, and a stop that left the next day unclear. Two weak checks in the command were found on the way and fixed. The fourth said GO on both commits, reading only the last text edits. The complete suite passed on both, as the author reports [S]
  - the checker's script ran once on the machine on 2026-12-24 at 22:09, read only, exit 0: from 2026-12-06 on, each evening's line adds up to the next for all three names, and the last count equals the ledger's. It prints NO ROWS SAVED for 2026-12-01 to 2026-12-04, because that file was not kept then: expected, and harmless [S]
  - not tested: the steps on the machine, GitHub's checks on the day's branch, and the work of the checker and of `order-approver` on the day [U]
- source: `docs/RUNBOOK.md` @ `7b599de2`; `ops/record_stock_distribution.py` @ `7b599de2` (both before the change); the reviewer's and the release session's reports, 2026-12-24
- supports: §5
- status: current; not installed, and used only on a day on which such a payment stops a book

### E-2026-12-25-20 · Release: the hold rule is on for the paper account (release-20261228-2, PR 164): both reviews GO, on the twin's clone since the morning of 2026-12-25, the send left off
- kind: release
- era: ALPACA
- date: 2026-12-25
- figures:
  - the team lead's condition (E-2026-12-24-20) was met before the merge: the order-safety review said GO on 7b599de2 with `hold_one_name` on, about 18:50 ET on 2026-12-24, and the operations review said GO on the same commit, with six text points and none that blocks [S]
  - what the order-safety review ran: its named cases and 500 simulated runs gave the results of the version it had passed before (37c159cd), except that a lost `STARTED` file now holds the book instead of reading as no order; in 600 other runs one kind of error passed, the known one in the next line [S]
  - what the rule can still miss: a second fill of a name's last order that IBKR shows only days later, on the same day as a payment in shares, up to the full size of that order; and if both `STARTED` and `verify.json` of a day are lost, that day's order reads as zero [S]
  - the complete test suite passed on 7b599de2 in two parts, and so did GitHub's `checks`; the separate Cloudflare build check failed, as on the earlier pull requests 153, 154, 155, 160 and 163 [V]
  - merged at 18:57 ET on 2026-12-24 as 2bd69eeb, whose tree is 7b599de2's; the tag is on 2bd69eeb [V]
  - only the twin's clone moved, from release-20261228-1, and it is clean; the books' and the site's clones stay on release-20261228-1; no unit changed and the installer was not run [S]
  - the twin's send unit reads `DRY_RUN=1` before and after the move; nothing is armed by this release [S]
  - read back on the machine: the books' clone check passes with the switch on and six announced distributions; the last order of the two names asked for is read from the session of 2026-12-24, with no unreadable day; the probe ended with exit 0, every position it compares was at the ledger's count at 09:10 ET, and the health board says that nothing is held back and the switch is on [S]
  - the dry send for the session of 2026-12-28 listed no order, because the core and C4 books still waited for late fund values and the events book decides that morning: it says nothing yet about that day's list [S]
  - the first night of the new Gateway login, open in E-2026-12-24-52: closed 03:03:00, started 03:08:12, logged in 03:08:24 ET; the login check said OK at 03:23, 04:23 and 08:43 [S]
  - in this commit, text only, the operations review's points: `docs/RUNBOOK.md` 9 (who runs the steps and who gives the go), 9.3 (a dry send on a day with no trading, Sunday 18:00 to 18:30, the installer in the list of changes, `DRY_RUN=1`) and 9.7 (what to do when a past day cannot be read); `docs/SYSTEM.md` §5 and RUNBOOK 9.7 now name four cases that still stop every book, where they and E-2026-12-24-20 named three: the fourth is a second name that nothing explains. The code already did this [V]
  - not shown yet: the rule on a real difference at IBKR, and a session sent with it on [U]
- source: `ops/twin/ibkr_twin.json` @ `7b599de2`; `quantt/twin/hold_one.py` @ `7b599de2`; the reviewers' verdicts of 2026-12-24 (a private file) and the release session's read-backs of 2026-12-25
- supports: §5
- status: current; it is the entry on the review and the install that E-2026-12-24-20 announced

### E-2026-12-28-01 · Incident: no paper order was sent on 2026-12-28; the approver had said GO for the core book, and the session that was to switch the send on was blocked by its own permissions
- kind: incident
- era: ALPACA
- date: 2026-12-28
- figures:
  - `order-approver` gave a GO at 13:03 ET for one exact list, the core book's 13 orders, on release-20261228-2, with three conditions: the send tied to that list, the send off again after the close, and no other list approved if a slot refused [V]
  - the C4 book and the events book were held all day by the hold rule: IBKR showed STK at a figure the ledger does not have, from the first reading of the day [V]
  - the recheck at 14:56 ET gave the same list, both clones clean at their tags and the Gateway logged in [V]
  - the switch-on (`DRY_RUN=0` in the twin's send unit, then the approval of that list) was tried twice at about 14:57 ET, and Claude Code's auto mode on the laptop refused it both times. It was not tried another way. The team lead was asked in the project, and no answer came before the last slot. A permission given on the laptop after the slots was not used [V]
  - the 15:30 slot built the same 13 orders and refused on `dry_run` alone; the 15:34 and 15:40 slots were idle. No `STARTED` and no `APPROVED` file exists for the day, and the 15:15 probe showed 0 open orders and 0 executions [V]
  - the evening: the twin's verify wrote FAIL, "not sent by choice (dry_run)" with STK held back. A deliberate stop alone reads PASS; the held name makes it FAIL. The ledger stays at the session of 2026-12-24, nothing is left to book, and the books' own verify jobs ended with exit 0 [V]
  - what it cost: the books' holdings are one session behind their plans. The difference in P&L is not measured [U]
  - what changes: the team lead's "From now on" (E-2026-12-28-02). The laptop's permission still has to allow the step, and the rule for it was not saved in the settings when they were read at 17:48 ET [V]
- source: `quantt/twin/run.py` @ `2bd69eeb`; the machine's records of the day, read only (the twin's `send_1530.json`, `verify.json`, the 15:15 probe); the approver's record (a private file)
- supports: §5
- status: current

### E-2026-12-28-02 · Rulings of 2026-12-28: paper sends from now on, the stricter test for STK's share payment, and earnings drift closed
- kind: ruling
- era: ALPACA
- date: 2026-12-28
- figures:
  - "From now on" (17:20 ET, a decision card): every paper session may be sent without the team lead, each only after `order-approver` has recorded a GO on that day's exact list, with the send off again after 16:00, on the IBKR paper account only, until the team lead says stop [V]
  - "Use the stricter test" (17:21 ET, a decision card): STK's distribution of December 2026 may be recorded at the price the fund's own filed plan fixes, under five conditions. The rule had been changed after two refusals, and the card said so. A checker who was not given our price confirmed it, and a separate release check said GO [V]
  - "Let’s get rid of earnings drift" (17:37 ET, project chat): `pead_small_long` closes in the paper events book, planned for the session of 2026-12-30, with 2026-12-31 and 2027-01-04 in reserve. Its record is kept. The change is not made yet: it has its own review and its own order check [V]
  - "I though I said fully be autonomous, agents and workers should answer this with data backed decisions to make more returns and alpha for the portfolio" (17:38 ET, project chat). Reading taken by the project's coordinator and its CIO, both Claude sessions, not the team lead's words: the CIO decides sizes, swaps and dates of the paper book from data. No check, limit or real-money rule changes [S]
  - state when this was written: the STK record is on pull request 176 and tag release-20261229-1, not installed; the twin's clone is on release-20261228-2 with the send off [V]
- source: the team lead's answers and messages in the project, 2026-12-28; `docs/SYSTEM.md` §5; `docs/RUNBOOK.md` @ `62b59dea`
- supports: §5
- status: current

### E-2026-12-29-01 · Ruling: no session counts on the paper books, and the reviewed changes go in together after the close of 2026-12-29
- kind: ruling
- era: ALPACA
- date: 2026-12-29
- figures:
  - three messages of the team lead in the project chat, 11:21, 11:26 and 11:30 ET, quoted in `docs/SYSTEM.md` §5 with the reading taken of them; the first is read as the CIO's note quotes it, the other two in the chat itself [S]
  - what one release holds as prepared: `pead_small_long` off; `specdiv_wait` from $26,250 to $6,560 (full size $105,000 to $26,240); the twin's send asks again when the broker is silent; the wrong-price guard at 0.30 for the core and C4 books; the crash budget's code without its settings key, so it is not in use (the diff of `4acb2034` against `62b59dea`) [V]
  - not installed when this was written [V]
- source: the project chat, 2026-12-29; `ops/sleeves/events_sleeves.json`, `ops/books/cef_discount_book.json`, `ops/books/c4_families_book.json` @ `4acb2034`
- supports: §5
- status: current

### E-2026-12-29-02 · Release record, second part of the night of 2026-12-29: unit trusts move to the big sales at $59,500 with the crash budget on, and the two units ex-date sleeves to 10% a name; not installed when written
- kind: release
- era: ALPACA
- date: 2026-12-29
- figures:
  - `uit_termination` goes off and `uit_termination_big_sale` comes on, full 119,000 and capital 59,500 USD. Why: the team lead's "Big sales only" of 2026-12-24 and the size kept on 2026-12-28 [S]
  - first buys: the close of Thursday 2026-12-31, for the sale of First Trust series 11980 (35 funds before the 5% rule), up to 59,500 USD before the crash budget's cut, sold at the close of 2027-01-06. No unit trust is bought on 2026-12-30 [S]
  - the crash budget goes on in `apply` mode for `uit_termination_big_sale` alone: it cuts new buys when the modelled March 2020 loss of the paper books would pass 6.8% of 370,500 USD. It never adds an order. The team lead accepted a modelled loss of 7.2% on paper on 2026-12-29; 6.8% stays the budget's aim and the limit for real money [S]
  - `units_exdate_after` and `units_exdate_before_after` go off and their `_cap` versions come on at the same 13,000 and 9,000 USD. Why: "Cap names, keep units", team lead, 2026-12-02 [S]
  - the first condition set for the capped units sleeves, ten clean simulated sessions, is dropped for paper by the team lead's words of 2026-12-29 (E-2026-12-29-01) [S]
  - every old name must read "flatten" and every new one "decided" on the day, and again until the old ones are empty in the ledger; otherwise the events book is not sent [S]
  - the enabled sleeves' capital becomes 151,560 of a stated 170,500 USD [V]
- source: `ops/sleeves/events_sleeves.json` @ `fe7b3a31` (before the change); the team lead's decision cards; the CIO's decisions of 2026-12-28 and 2026-12-29
- supports: §5
- status: current

### E-2026-12-29-03 · Release record, third part of the night of 2026-12-29: C4 holds AMLP against its four energy partnership funds; not installed when written
- kind: release
- era: ALPACA
- date: 2026-12-29
- figures:
  - the C4 spec moves from c4_families.v5.20261103 to v6.20261229: `partnership_hedge` (AMLP against EMO, KYN, NML and NXG, step 2% of capital) and its note, nothing else [V]
  - with the key set, the gross ceiling is applied to the target, hedge included, before the band as well as after it, so other C4 funds may be trimmed on the first day too [V]
  - why: those four funds fell together in March 2020, and the hedge lowers the paper books' modelled loss in a repeat [S]
  - a day AMLP can't be borrowed or has no official close, no partnership fund is bought and sales go ahead. A list without an AMLP order can be right: the hedge trades only when more than the step from its aim [V]
  - the condition of ten clean simulated sessions is dropped for paper by the team lead's words of 2026-12-29 (E-2026-12-29-01) [S]
  - going back: close AMLP first, then delete the key; with the key gone and AMLP held, C4 refuses to decide [V]
- source: `ops/specs/c4_families.frozen.json` @ `fe7b3a31` (before the change); the CIO's decisions of 2026-12-28 and 2026-12-29
- supports: §5
- status: current

### E-2026-12-29-04 · Release record, fourth part of the night of 2026-12-29: one fund ex-date sleeve hedged with PCEF takes the place of two; not installed when written
- kind: release
- era: ALPACA
- date: 2026-12-29
- figures:
  - `cef_exdate_after_cap` (33,000 USD) and `cef_exdate_before_after_cap` (24,250 USD) go off, and `cef_exdate_dear_pcef` comes on at 33,000 USD: it shorts only the dearest third of the funds and is hedged with one ETF, PCEF [V]
  - why: the CIO's decision of 2026-12-28, to pay for one book instead of two that trade nearly the same funds [S]
  - the PCEF order may not pass 16,500 USD, and the old sleeves' fund positions and hedges are closed in the same session [S]
  - the old names must read "flatten" and the new one "decided" on the day, and again until the old ones are empty in the ledger; otherwise the events book is not sent [S]
  - the condition of ten clean simulated sessions is dropped for paper by the team lead's words of 2026-12-29 (E-2026-12-29-01) [S]
  - the crash budget's `other_loss_usd` goes from 3,000 to 1,900 USD with it, because one fund book loses less in the modelled fall than two [S]
  - going back after it has traded is a new release with the switches reversed, never the old tag [S]
- source: `ops/sleeves/events_sleeves.json` @ `fe7b3a31` (before the change); the CIO's decisions of 2026-12-28
- supports: §5
- status: current

### E-2026-12-29-05 · Release record, fifth part of the night of 2026-12-29: special dividends moves to the version with a volume check, at the same $6,560; not installed when written
- kind: release
- era: ALPACA
- date: 2026-12-29
- figures:
  - `specdiv_wait` goes off and `specdiv_wait_median` comes on, full 26,240 and capital 6,560 USD, both unchanged. It is the same rule with one more entry test: a name is refused when its volume on an ordinary session is too thin (`shadow/signals/specdiv_median.py`). `specdiv_wait_small` and every other sleeve are untouched [V]
  - why: lower trading cost, not a better signal. No edge is proven for either version [S]
  - the two are netted, so only holdings the check refuses are sold. On 300 made-up books no other sleeve's plan changes [V]
  - its shadow book has no clean-session count: the team lead's words of 2026-12-29 drop it for paper (E-2026-12-29-01) [S]
  - `specdiv_wait` must read "flatten", and `specdiv_wait_median` "decided" with nothing in `dropped`, on the day and again until the ledger shows the old one empty; otherwise the events book is not sent. The runner stops neither fault by itself [V]
  - the crash budget's `other_loss_usd` stays 1,900 USD: the two versions lose the same in the modelled week, to within a few dollars [S]
  - going back after it has traded is a new release with the two switches reversed, never the old tag [S]
- source: `ops/sleeves/events_sleeves.json` @ `8d662024` (before the change); pull request 175 into `shadow`; the CIO's order of releases for 2026-12-29
- supports: §5
- status: current

### E-2026-12-29-06 · Release record, sixth part of the night of 2026-12-29: one small units ex-date sleeve takes the place of two; not installed when written
- kind: release
- era: ALPACA
- date: 2026-12-29
- figures:
  - `units_exdate_after_cap` (13,000 USD) and `units_exdate_before_after_cap` (9,000 USD) go off, and `units_exdate_before_after_few` comes on at 2,250 USD, full 9,000: the capped before-and-after rule in fewer, larger positions. The other 19,750 USD goes to no sleeve [V]
  - why: the CIO's decision of 2026-12-28, because the two sleeves cost more in modelled commission than they earn; the small one keeps real fills and refused shorts on record [S]
  - it adds the signal `shadow/signals/cef_exdate_few.py` and its three shadow books as pull request 173 has them at `f4b758bb`; only the units one is read by a live sleeve [V]
  - the crash budget's `other_loss_usd` goes from 1,900 to 1,150 USD with it: the units part of the modelled fall goes from 852 to 98 USD [S]
  - every old units sleeve that holds shares must read "flatten" and the new one "decided" on the day, and again until the old ones are empty in the ledger; otherwise the events book is not sent [S]
  - the condition of ten clean simulated sessions is dropped for paper by the team lead's words of 2026-12-29 (E-2026-12-29-01) [S]
  - `backtest_vol_annual` 0.0344 is the capped rule's on the 48 partnerships, 2013 to 2025, not measured on the smaller list [S]
  - the enabled sleeves' capital becomes 107,560 of a stated 170,500 USD [V]
  - going back after it has traded is a new release with the switches reversed, never the old tag [S]
- source: `ops/sleeves/events_sleeves.json` @ `fe7b3a31` (before the change); the CIO's decisions of 2026-12-28
- supports: §5
- status: current

### E-2026-12-30-01 · Team lead's ruling: the daily check refuses a paper list above 220 orders; not installed when written
- kind: ruling
- era: ALPACA
- date: 2026-12-30
- figures:
  - "Yes, 220", on a decision card at 22:54 New York. It covers the daily check of the paper twin when the machine sends on its own [V]
  - the arithmetic: 990 seconds from 15:30:00 to the last placement at 15:46:30 [V], less about 40 to start, is 4.3 seconds for each of 220 orders; an order takes about 4 (measured 2026-12-28) [S]
  - from the 15:34 start about 164 fit, and a longer list would go without its smallest orders [S]
- source: `ops/twin/ask.json` and `ops/twin/judge_packet.py` @ `fb385b61`; `docs/SYSTEM.md` §5, 2026-12-30
- supports: §5
- status: current

### E-2026-12-30-02 · Team lead's ruling: the daily check accepts an announced share payment not yet recorded; not installed when written
- kind: ruling
- era: ALPACA
- date: 2026-12-30
- figures:
  - "Accept announced payments", on a decision card at 23:31 New York: "The daily check may accept a last session whose only difference from IBKR is a share payment the fund announced, in names nothing trades. Any unexplained difference still stops the day." [V]
  - the fault: a session that holds a name back is booked and marked as failed, and the check refused every list after such a session. Found by the team lead's terminal [S]
  - it covers announced payments only. An unexplained fraction, a quarantined name, a stopped or unfinished send, or a book the payment puts out by more than 0.25% of its equity still refuses [V]
- source: `ops/twin/judge_packet.py` @ `65727fbd` (before the change); `docs/SYSTEM.md` §5, 2026-12-30
- supports: §5
- status: current

### E-2027-01-02-01 · Fault found before the install: the daily check would have refused every list for want of a price; fixed, not installed when written
- kind: incident
- era: ALPACA
- date: 2027-01-02
- figures:
  - the machine's question carried prices only for names a book's plan wants. A name the twin keeps although the plan wants none of it had none: a recorded payment in shares (TY and STK), a name held back, an exit under the minimum order (six one-share leftovers on 2026-12-31). The check counts them in the limits, so it refused [V]
  - no order was affected: nothing of it was installed. Found by the team lead's terminal on the plan of 2026-12-31 [S]
  - a name with no close anywhere still refuses [V]
  - the same review found that a name set aside with no explanation passed: the question did not say which names an announced payment explains. It does now, and only an announced payment passes [V]
  - a send killed before its record stopped the question for ten sessions, and the written way out did not reach it. A person's record of what reached IBKR now does, and excuses nothing [V]
- source: `quantt/twin/packet.py` @ `0059fc5a` (before the change)
- supports: §5
- status: current
