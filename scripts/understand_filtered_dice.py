#!/usr/bin/env python3
"""First-pass data understanding for the filteredDice text export."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


SCRIPT_TYPE_LABELS = {
    0: "UNKNOWN",
    1: "P2PK",
    2: "P2PKH",
    3: "P2SH",
    4: "RETURN",
    5: "EMPTY",
    6: "P2WPKH",
    7: "P2WSH",
    8: "P2TR",
}


@dataclass
class TxInput:
    address: str
    amount: int
    prev_txid: int
    relative_pos: int


@dataclass
class TxOutput:
    address: str
    amount: int
    script_type: int


@dataclass
class TransactionRecord:
    timestamp: int
    block_height: int
    txid: int
    is_coinbase: bool
    fee: int
    size_bytes: int
    has_witness: bool
    inputs: list[TxInput]
    outputs: list[TxOutput]

    @property
    def iso_time(self) -> str:
        return datetime.fromtimestamp(self.timestamp, tz=timezone.utc).isoformat()


def parse_bool(value: str) -> bool:
    if value == "0":
        return False
    if value == "1":
        return True
    raise ValueError(f"invalid boolean flag: {value!r}")


def parse_input(chunk: str) -> TxInput:
    parts = [piece.strip() for piece in chunk.split(",")]
    if len(parts) != 4:
        raise ValueError(f"expected 4 input fields, found {len(parts)}")

    return TxInput(
        address=parts[0],
        amount=int(parts[1]),
        prev_txid=int(parts[2]),
        relative_pos=int(parts[3]),
    )


def parse_output(chunk: str) -> TxOutput:
    parts = [piece.strip() for piece in chunk.split(",")]
    if len(parts) != 3:
        raise ValueError(f"expected 3 output fields, found {len(parts)}")

    return TxOutput(
        address=parts[0],
        amount=int(parts[1]),
        script_type=int(parts[2]),
    )


def parse_transaction_line(line: str) -> TransactionRecord:
    sections = line.rstrip("\n").split(":")
    if len(sections) != 3:
        raise ValueError(f"expected 3 ':'-separated sections, found {len(sections)}")

    general_info, raw_inputs, raw_outputs = sections

    general_parts = [piece.strip() for piece in general_info.split(",")]
    if len(general_parts) != 7:
        raise ValueError(f"expected 7 general fields, found {len(general_parts)}")

    inputs = []
    if raw_inputs.strip():
        inputs = [parse_input(chunk) for chunk in raw_inputs.split(";") if chunk.strip()]

    outputs = []
    if raw_outputs.strip():
        outputs = [parse_output(chunk) for chunk in raw_outputs.split(";") if chunk.strip()]

    return TransactionRecord(
        timestamp=int(general_parts[0]),
        block_height=int(general_parts[1]),
        txid=int(general_parts[2]),
        is_coinbase=parse_bool(general_parts[3]),
        fee=int(general_parts[4]),
        size_bytes=int(general_parts[5]),
        has_witness=parse_bool(general_parts[6]),
        inputs=inputs,
        outputs=outputs,
    )


def format_sats(value: int) -> str:
    btc = value / 100_000_000
    return f"{value} sats ({btc:.8f} BTC)"


def top_items(counter: Counter, limit: int) -> list[tuple[str, int]]:
    return counter.most_common(limit)


def serialize_transaction(record: TransactionRecord) -> dict:
    payload = asdict(record)
    payload["iso_time"] = record.iso_time
    for output in payload["outputs"]:
        script_type = output["script_type"]
        output["script_type_label"] = SCRIPT_TYPE_LABELS.get(script_type, "UNRECOGNIZED")
    return payload


def summarize(path: Path, sample_size: int, max_lines: int | None, top_n: int) -> dict:
    tx_count = 0
    malformed_count = 0
    input_count = 0
    output_count = 0
    coinbase_count = 0
    witness_count = 0
    empty_input_count = 0
    empty_output_count = 0
    total_fee = 0
    total_input_amount = 0
    total_output_amount = 0
    min_block = None
    max_block = None
    min_timestamp = None
    max_timestamp = None
    script_type_counter: Counter[str] = Counter()
    dice_output_counter: Counter[str] = Counter()
    dice_input_counter: Counter[str] = Counter()
    sample_transactions: list[dict] = []
    malformed_examples: list[str] = []

    with path.open("r", encoding="ascii", errors="replace") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            if max_lines is not None and line_number > max_lines:
                break

            stripped = raw_line.strip()
            if not stripped:
                continue

            try:
                record = parse_transaction_line(stripped)
            except ValueError as exc:
                malformed_count += 1
                if len(malformed_examples) < 5:
                    malformed_examples.append(f"line {line_number}: {exc}")
                continue

            tx_count += 1
            input_count += len(record.inputs)
            output_count += len(record.outputs)
            coinbase_count += int(record.is_coinbase)
            witness_count += int(record.has_witness)
            empty_input_count += int(len(record.inputs) == 0)
            empty_output_count += int(len(record.outputs) == 0)
            total_fee += record.fee

            min_block = record.block_height if min_block is None else min(min_block, record.block_height)
            max_block = record.block_height if max_block is None else max(max_block, record.block_height)
            min_timestamp = record.timestamp if min_timestamp is None else min(min_timestamp, record.timestamp)
            max_timestamp = record.timestamp if max_timestamp is None else max(max_timestamp, record.timestamp)

            for tx_input in record.inputs:
                total_input_amount += tx_input.amount
                if tx_input.address.startswith("1dice"):
                    dice_input_counter[tx_input.address] += 1

            for tx_output in record.outputs:
                total_output_amount += tx_output.amount
                label = SCRIPT_TYPE_LABELS.get(tx_output.script_type, f"UNRECOGNIZED_{tx_output.script_type}")
                script_type_counter[label] += 1
                if tx_output.address.startswith("1dice"):
                    dice_output_counter[tx_output.address] += 1

            if len(sample_transactions) < sample_size:
                sample_transactions.append(serialize_transaction(record))

    return {
        "file": str(path),
        "max_lines": max_lines,
        "transactions_parsed": tx_count,
        "malformed_lines": malformed_count,
        "input_count": input_count,
        "output_count": output_count,
        "avg_inputs_per_tx": (input_count / tx_count) if tx_count else 0.0,
        "avg_outputs_per_tx": (output_count / tx_count) if tx_count else 0.0,
        "coinbase_transactions": coinbase_count,
        "witness_transactions": witness_count,
        "transactions_without_inputs": empty_input_count,
        "transactions_without_outputs": empty_output_count,
        "block_height_range": [min_block, max_block],
        "timestamp_range": [min_timestamp, max_timestamp],
        "timestamp_range_iso_utc": [
            datetime.fromtimestamp(min_timestamp, tz=timezone.utc).isoformat() if min_timestamp is not None else None,
            datetime.fromtimestamp(max_timestamp, tz=timezone.utc).isoformat() if max_timestamp is not None else None,
        ],
        "total_fee_sats": total_fee,
        "total_fee_btc": total_fee / 100_000_000,
        "total_input_amount_sats": total_input_amount,
        "total_output_amount_sats": total_output_amount,
        "top_script_types": top_items(script_type_counter, top_n),
        "top_1dice_inputs": top_items(dice_input_counter, top_n),
        "top_1dice_outputs": top_items(dice_output_counter, top_n),
        "malformed_examples": malformed_examples,
        "sample_transactions": sample_transactions,
    }


def print_summary(summary: dict) -> None:
    print("FilteredDice data understanding")
    print(f"File: {summary['file']}")
    if summary["max_lines"] is None:
        print("Scan mode: full file")
    else:
        print(f"Scan mode: first {summary['max_lines']} lines")

    print()
    print("Core counts")
    print(f"Transactions parsed: {summary['transactions_parsed']}")
    print(f"Malformed lines: {summary['malformed_lines']}")
    print(f"Inputs: {summary['input_count']} | Avg/tx: {summary['avg_inputs_per_tx']:.2f}")
    print(f"Outputs: {summary['output_count']} | Avg/tx: {summary['avg_outputs_per_tx']:.2f}")
    print(f"Coinbase transactions: {summary['coinbase_transactions']}")
    print(f"Witness transactions: {summary['witness_transactions']}")
    print(f"Transactions without inputs: {summary['transactions_without_inputs']}")
    print(f"Transactions without outputs: {summary['transactions_without_outputs']}")

    print()
    print("Ranges")
    print(f"Block heights: {summary['block_height_range'][0]} -> {summary['block_height_range'][1]}")
    print(
        "Timestamps UTC: "
        f"{summary['timestamp_range_iso_utc'][0]} -> {summary['timestamp_range_iso_utc'][1]}"
    )

    print()
    print("Amounts")
    print(f"Total fee: {format_sats(summary['total_fee_sats'])}")
    print(f"Total input amount: {format_sats(summary['total_input_amount_sats'])}")
    print(f"Total output amount: {format_sats(summary['total_output_amount_sats'])}")

    print()
    print("Top script types")
    for label, count in summary["top_script_types"]:
        print(f"- {label}: {count}")

    print()
    print("Top 1dice addresses in inputs")
    for address, count in summary["top_1dice_inputs"]:
        print(f"- {address}: {count}")

    print()
    print("Top 1dice addresses in outputs")
    for address, count in summary["top_1dice_outputs"]:
        print(f"- {address}: {count}")

    if summary["malformed_examples"]:
        print()
        print("Malformed examples")
        for example in summary["malformed_examples"]:
            print(f"- {example}")

    print()
    print("Sample transactions")
    for index, tx in enumerate(summary["sample_transactions"], start=1):
        print(f"Transaction #{index}")
        print(json.dumps(tx, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate and summarize the filteredDice text export."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default="filteredDice.txt",
        help="Path to the filteredDice text file. Defaults to filteredDice.txt.",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=10,
        help="How many parsed transactions to print as examples.",
    )
    parser.add_argument(
        "--max-lines",
        type=int,
        default=None,
        help="If set, scan only the first N lines.",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=10,
        help="How many top addresses/script types to print.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the full summary as JSON instead of a human-readable report.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = summarize(
        path=Path(args.path),
        sample_size=args.sample_size,
        max_lines=args.max_lines,
        top_n=args.top_n,
    )

    if args.json:
        print(json.dumps(summary, indent=2))
        return

    print_summary(summary)


if __name__ == "__main__":
    main()
