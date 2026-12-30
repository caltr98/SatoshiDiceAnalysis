# SatoshiDice BCH evidence

This snapshot describes the earlier capture and calibration. For the full series, use the [combined register](../register/historical-rules.csv).

This directory contains a small, reproducible evidence layer for the BCH
analysis. It is not a blockchain copy. Raw Internet Archive/API captures are
under `raw/`; all derived outputs are compressed Parquet.

## Public files

The [capture inventory](manifest.csv) identifies the original URLs, file sizes and digests. Filenames preserve the identifiers of the downloaded responses. Where the source was compressed, the public file is decoded. The original acquisition manifest records the parser result from that run, including failed lookups. The decoded copies do not change the game tables used in the paper. Published game records omit player addresses and raw draw material. The [first collection](../manifest.json) predates the December 2026 menu and game log.

## Rebuild

```bash
python scripts/capture_satoshidice_evidence.py --include-game-feeds
python scripts/capture_satoshidice_evidence.py --live-only
python scripts/derive_satoshidice_evidence.py
```

If a network run is interrupted after raw payloads have been written:

```bash
python scripts/capture_satoshidice_evidence.py --rebuild-manifest-from-raw
python scripts/derive_satoshidice_evidence.py
```

Resolve archived deposit outpoints with rotating RPC endpoints (keys stay in
the environment, never in code or output):

```bash
export ALCHEMY_BCH_RPC_URLS='url1,url2,url3,url4'
python scripts/resolve_official_game_targets.py \
  --games evidence/satoshidice/official_games.parquet \
  --output evidence/satoshidice/official_games_with_targets.parquet
python scripts/derive_satoshidice_evidence.py
```

## Materialized evidence

- `manifest.json`: retrieval URL/timestamp, Wayback digest, local SHA-256 and
  raw path.
- `rule_observations.parquet`: 132 per-target observations from eleven usable
  archived rule payloads plus the live payload.
- `official_games.parquet`: 967 distinct first-party game records recovered
  from archived public feeds.
- `official_games_with_targets.parquet`: the same 874 records with the exact
  deposit output script/address resolved; all 874 resolve to one address.
- `game_rule_observations.parquet`: 36 address/threshold combinations
  observed in those official game records.
- `bch-target-observed-intervals.parquet`: exact first and last outputs to
  each of the 11 target addresses in the pulled BCH chain, with heights,
  timestamps, transaction outpoints, source names, and output counts.
- `bch-rule-reconstruction/`: four complete historical threshold/multiplier
  tables, transition evidence, event-level mixed-block rules, policy
  observations, coverage validation, and per-address fairness plots for the
  accepted BCH wager ledger.
- `bch-fairness-wagers/`: the full-candidate outcome repair, explicit
  exclusions, first-party batch evidence, and reconstruction manifest.
- `btc-fairness-wagers/`: the event-level BTC 1.004x HMAC repair, explicit
  post-key/missing-key exclusions, and reconstruction manifest.
- `btc-address-fairness/`: 27-address BTC calibration, including the
  published-secret repair for the legacy 1.004x address and PDF/PNG plots.
- `btc-address-fairness/`: 27-address observed-versus-expected calibration,
  Poisson-binomial diagnostics, and BTC fairness plots.

Archive times are observation times. They do not prove exact activation
heights. `game_rule_observations.parquet` is intentionally labelled
`sparse_official_game_feed_observations`.

Historical BTC service, verification-key, and migration evidence is archived
under `historical-service-2014-2017/`. Its README distinguishes
chain-identified/settlement-resolved wagers from cryptographically verified
wagers and records the missing post-2014-06-19 plaintext-secret limitation.

The chain scan found 4,487,293 outputs to the 11 targets. Under the project
definition, every one of these target outputs is a BCH bet, independently
identified by transaction hash and output index. First observations
span heights 485147--486217 (7--13 September 2017). These are exact observed
chain boundaries, not a claim that the operator activated or retired a target
at that same block. The latest observations vary by target because the pulled
chain ends at height 961314 and targets are not used in every block.

## Complete first-party rule tables recovered

All tables use the site's exact `roll < threshold` comparison. The official
UI/API publishes `65535` as the chance denominator. The deterministic roll
implementation still needs to be treated as a 16-bit result domain when hash
verification is performed; the denominator and domain size must not be
silently conflated.

The September/October 2019 captures show:

- minimum: `0.01 BCH` for every target;
- maxima, in multiplier order: `0.1, 1, 2, 4, 10, 35, 50, 75, 75, 100,
  100 BCH`;
- thresholds: `65, 649, 1298, 2596, 6488, 21627, 32440, 43253, 48782,
  58982, 61790`.

The September/December 2020 captures show:

- minimum: `0.001 BCH` for every target;
- maxima: `0.01, 0.1, 0.2, 0.4, 1, 3.5, 5, 7.5, 7.5, 10, 10 BCH`;
- the same thresholds as 2019.

The October 2021 and live captures show the same 2020 stake limits, with
thresholds changed to:

```text
64, 635, 1271, 2542, 6356, 21189, 31784, 42379, 47796, 57789, 60541
```

These correspond, in order, to multipliers:

```text
1000, 100, 50, 25, 10, 3, 2, 1.5, 1.33, 1.10, 1.05
```

## Reconstructed earlier rule tables

The original address-specific threshold table was:

```text
64, 1024, 4096, 8192, 16384, 32678, 40960, 49152, 24576, 57344, 61440
```

In the same address order, repeated exact first-party payouts establish these
multipliers:

```text
1013.74, 63.35, 15.83, 7.91, 3.95, 1.98, 1.58, 1.31, 2.63, 1.12, 1.05
```

The early-2019 intermediate table used the modern multipliers and thresholds:

```text
65, 650, 1305, 2609, 6521, 21736, 32604, 43472, 49030, 59280, 62102
```

Targeted first-party API records recover all 11 values. The transition to the
one-percent table occurred between adjacent game IDs `549130` and `549131` on
16 April 2019. Both rules occur in block 578470 and chain position does not
reproduce server-receipt order. The reconstruction therefore uses exact
event-level observations around that transition rather than pretending a
height-only rule can represent it.

The 2021 threshold change is bracketed by game IDs `5655540` and `5655656`.
They map to blocks 697086 and 697088, with no accepted target wager in block
697087.

Of 1,653,589 accepted BCH campaign events, 1,653,587 now have one
evidence-backed rule assignment. Two later-confirmed wagers in the transient
2019 address-remapping interval have no surviving first-party game record;
their two candidate thresholds and probability bounds remain explicit in
`bch-rule-reconstruction/unresolved_event_rules.parquet`.

The reconstruction also materializes BCH calibration by address. It now reads
the repaired 1,729,770-event candidate ledger. The 1.05x address has 82,452
usable events and is no longer removed from calibration: 76,265 ordinary wins
were restored from the old inclusive +/-5% refund band. Exact payout-subset or
first-party allocation also corrected 238 batched rows at that address to
losses. The remaining 1,066 candidate exclusions are fully enumerated.

This repair does not invent early minimum-stake activation heights. Archived
policy text says below-minimum payments are ignored, so very small zero-return
target payments can still bias a service-level fairness comparison downward.
Treat current address calibration as descriptive until those policy epochs are
independently reconstructed.

## Refund and result semantics

The archived 2017 first-party rules describe the original BCH behavior:

- below-minimum transfers are ignored;
- above-maximum transfers play the maximum;
- excess is returned if the bet wins.

On 3 June 2020, the operator account `SatoshiDiceCash` publicly announced a
rule change: excess over the maximum would thereafter be returned
automatically, including on losing bets; it explicitly said losing-bet
overages had previously been kept. This creates a separate refund-policy
epoch even though the current rules-page text still resembles the older
wording. The announcement URL is:

```text
https://www.reddit.com/r/btc/comments/gw4ryd/satoshi_dice_update/
```

The current official game endpoint exposes the deposit transaction and vout,
bet threshold, roll, result/error, payout transaction, bet/payout amounts,
`overmax`, and `refunded`. The recovered older feeds expose a useful subset of
the same fields. Missing fields remain null; absence is not converted into a
zero refund or a guessed payout.

## Settlement policy

`bch_integration/bch_parquet.py` now finds a settlement only by an exact
`(deposit_txid, deposit_vout)` spend. It assigns a payout output only when:

1. the funding transaction has one resolved actor cluster;
2. the settlement has exactly one output to that actor; and
3. a batched settlement does not contain several bets for that same actor.

All other cases receive explicit ambiguity/unresolved statuses. The archived
official game subset was cross-checked directly against BCH RPC by
`scripts/resolve_official_game_targets.py`. The separate
`scripts/validate_official_bch_settlements.py` provides an optional,
partitioned full-chain cross-check.

The RPC cross-check currently finds:

- 633 of 637 operator-declared payout transactions spend the exact deposit
  outpoint;
- 4 early operator-declared payout transactions do not, so the code keeps the
  declared payout separate from the actual outpoint spender;
- 634 declared payout amounts identify one exact-valued output;
- 3 exact-spend payouts have no equal-valued output because the actual player
  output is larger than the declared base payout (for example, jackpot or
  other augmentation).

Consequently, amount equality and “official payout transaction equals exact
outpoint spender” are validation signals, not universal invariants.
