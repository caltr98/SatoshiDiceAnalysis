"""Group the private DuckDB result tables by the categories shown in Figure 4."""

import csv
from collections import defaultdict
from pathlib import Path

CHAINS = {"BTC": "Bitcoin", "BCH": "Bitcoin Cash"}
SATOSHIS = 100_000_000
FUNDING = [
    ("Earlier SatoshiDice payouts", ("direct_satoshidice_payout_recycling",), "#297c70"),
    ("Other sources and mining rewards", ("attributed_single_source_cluster", "coinbase_origin"), "#5479ae"),
    ("Unidentified or unresolved", ("unattributed_single_source_cluster", "funding_transaction_missing"), "#929daf"),
]
FUNDING_TYPE_LABELS = {
    "exchange": "Exchange", "miner": "Miner / mining pool", "service": "Service",
    "wallet_service": "Wallet service", "market": "Market", "gambling": "Gambling",
    "organization": "Organization", "software_project": "Software project", "mixing_service": "Mixing service",
}


def funding_label(kind, tags):
    if kind == "attributed_single_source_cluster":
        labels = sorted(FUNDING_TYPE_LABELS[tag] for tag in tags if tag in FUNDING_TYPE_LABELS)
        return " + ".join(labels) if labels else "Other labelled category"
    if kind == "coinbase_origin":
        return "Coinbase reward"
    return next(label for label, keys, _ in FUNDING if kind in keys)


def funding_order(label):
    if label == "Earlier SatoshiDice payouts":
        return (0, label)
    if label == "Unidentified or unresolved":
        return (2, label)
    return (1, label)


def destination_label(actor, scope, tags, raw_tags, flagged):
    if scope == "bettor_cluster":
        return "Same cluster"
    if flagged or actor in (None, "[unattributed]"):
        return "Unidentified payout recipient"
    if actor == "satoshidicecom":
        return "SatoshiDice"
    return funding_label("attributed_single_source_cluster", tags) if raw_tags else "Named service, no type"



def category(row):
    if "funding_classification" in row:
        return funding_label(row["funding_classification"], row["funding_source_categories"].split(","))
    flagged = any(row[key] == "true" for key in ("destination_cluster_quarantined", "destination_attribution_conflict"))
    tags = row["destination_categories"]
    return destination_label(row["destination_actor"], row["destination_scope"], tags.split(","), tags, flagged)


def totals(path, side):
    amounts = defaultdict(int)
    with path.open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            amounts[category(row)] += (float(row["proportional_stake_sats_heuristic"]) if side == "funding"
                                       else int(row["exact_allocable_destination_output_sats"]))
    return amounts


def rows():
    for side in ("funding", "destinations"):
        order = funding_order if side == "funding" else lambda name: (name == "Unidentified payout recipient", name)
        for chain in CHAINS:
            amounts = totals(Path(f"{chain}_{side}.csv"), side)
            yield from ((chain, side, name, amounts[name]) for name in sorted(amounts, key=order))


if __name__ == "__main__":
    with open("wager-flows.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("chain", "side", "category", "sats"))
        writer.writerows(rows())
