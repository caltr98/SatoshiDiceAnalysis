#!/usr/bin/env python3
"""Rewrite filteredDice tx references from numeric ids to real transaction hashes."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - optional dependency
    tqdm = None


MISSING_PREFIX = "Missing_"


def _status(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _looks_like_tx_hash(value: str) -> bool:
    return len(value) == 64 and all(ch in "0123456789abcdefABCDEF" for ch in value)


def _looks_like_numeric_id(value: str) -> bool:
    return value.isdigit()


def _parse_mapping_row(mapping_path: Path, row_number: int, row: list[str]) -> tuple[str, str] | None:
    if not row:
        return None
    if len(row) < 2:
        raise ValueError(f"{mapping_path}:{row_number}: expected at least 2 columns, found {len(row)}")

    left = row[0].strip()
    right = row[1].strip()

    if not left or not right:
        return None

    # Accept both headerless rows like "<hash>,<id>" and headered files.
    if row_number == 1 and not (
        (_looks_like_tx_hash(left) and _looks_like_numeric_id(right))
        or (_looks_like_numeric_id(left) and _looks_like_tx_hash(right))
    ):
        return None

    if _looks_like_tx_hash(left) and _looks_like_numeric_id(right):
        return right, left
    if _looks_like_numeric_id(left) and _looks_like_tx_hash(right):
        return left, right

    raise ValueError(f"{mapping_path}:{row_number}: could not infer hash/id columns from {row[:2]!r}")


def _placeholder_for_missing(value: str) -> str:
    return f"{MISSING_PREFIX}{value}"


class MappingIndex:
    def __init__(self, mapping_path: Path):
        self.mapping_path = mapping_path
        self.index_db_path = mapping_path.with_suffix(mapping_path.suffix + ".index.sqlite")
        self._lookup_cache: dict[str, str] = {}
        self._ensure_index()
        self.conn = sqlite3.connect(self.index_db_path)
        self.conn.execute("PRAGMA journal_mode=WAL;")

    def close(self) -> None:
        self.conn.close()

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM id_map").fetchone()[0]

    def lookup(self, numeric_id: str) -> str | None:
        if numeric_id in self._lookup_cache:
            return self._lookup_cache[numeric_id]

        row = self.conn.execute(
            "SELECT tx_hash FROM id_map WHERE numeric_id = ?",
            (numeric_id,),
        ).fetchone()
        if row is None:
            return None

        if len(self._lookup_cache) >= 100_000:
            self._lookup_cache.clear()
        self._lookup_cache[numeric_id] = row[0]
        return row[0]

    def _ensure_index(self) -> None:
        source_size = self.mapping_path.stat().st_size
        source_mtime = int(self.mapping_path.stat().st_mtime)

        conn = sqlite3.connect(self.index_db_path)
        conn.execute("PRAGMA journal_mode=WAL;")
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS id_map (
                numeric_id TEXT PRIMARY KEY,
                tx_hash TEXT NOT NULL
            )
            """
        )
        conn.commit()

        current_meta = dict(cur.execute("SELECT key, value FROM metadata"))
        is_current = (
            current_meta.get("source_path") == str(self.mapping_path.resolve())
            and current_meta.get("source_size") == str(source_size)
            and current_meta.get("source_mtime") == str(source_mtime)
            and cur.execute("SELECT COUNT(*) FROM id_map").fetchone()[0] > 0
        )

        if is_current:
            _status(f"reusing mapping index: {self.index_db_path}")
            conn.close()
            return

        _status(f"building mapping index from {self.mapping_path} -> {self.index_db_path}")
        cur.execute("DELETE FROM metadata")
        cur.execute("DELETE FROM id_map")
        conn.commit()

        rows_to_insert: list[tuple[str, str]] = []
        seen_rows = 0

        with self.mapping_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
            reader = csv.reader(handle)
            progress = None
            if tqdm is not None:
                progress = tqdm(
                    total=source_size,
                    unit="B",
                    unit_scale=True,
                    desc="Indexing mapping",
                    disable=False,
                    dynamic_ncols=True,
                    file=sys.stderr,
                )

            for row_number, row in enumerate(reader, start=1):
                parsed = _parse_mapping_row(self.mapping_path, row_number, row)
                if parsed is None:
                    if progress is not None:
                        progress.update(sum(len(cell) for cell in row) + max(len(row) - 1, 0) + 1)
                    continue

                rows_to_insert.append(parsed)
                seen_rows += 1
                if progress is not None:
                    progress.update(sum(len(cell) for cell in row) + max(len(row) - 1, 0) + 1)

                if len(rows_to_insert) >= 50_000:
                    cur.executemany(
                        "INSERT OR REPLACE INTO id_map (numeric_id, tx_hash) VALUES (?, ?)",
                        rows_to_insert,
                    )
                    rows_to_insert.clear()

        if rows_to_insert:
            cur.executemany(
                "INSERT OR REPLACE INTO id_map (numeric_id, tx_hash) VALUES (?, ?)",
                rows_to_insert,
            )
        if progress is not None:
            progress.close()

        if seen_rows == 0:
            conn.close()
            raise ValueError(f"no txid mappings loaded from {self.mapping_path}")

        cur.executemany(
            "INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)",
            [
                ("source_path", str(self.mapping_path.resolve())),
                ("source_size", str(source_size)),
                ("source_mtime", str(source_mtime)),
            ],
        )
        conn.commit()
        conn.close()


def _remap_id(raw_value: str, mapping_index: MappingIndex, line_number: int, field_name: str) -> tuple[str, bool]:
    value = raw_value.strip()

    if not value:
        return value, False
    if _looks_like_tx_hash(value):
        return value, False
    if value.startswith(MISSING_PREFIX):
        return value, True

    tx_hash = mapping_index.lookup(value)
    if tx_hash:
        return tx_hash, False

    return _placeholder_for_missing(value), True


def _count_lines(path: Path) -> int:
    with path.open("r", encoding="ascii", errors="replace") as handle:
        return sum(1 for _ in handle)


def _load_resume_state(state_path: Path) -> dict | None:
    if not state_path.exists():
        return None
    return json.loads(state_path.read_text(encoding="utf-8"))


def _write_resume_state(state_path: Path, *, input_path: Path, output_path: Path, lines_processed: int, input_offset: int) -> None:
    state_path.write_text(
        json.dumps(
            {
                "input_path": str(input_path.resolve()),
                "output_path": str(output_path.resolve()),
                "lines_processed": lines_processed,
                "input_offset": input_offset,
            }
        ),
        encoding="utf-8",
    )


def _build_resume_plan(input_path: Path, output_path: Path, resume: bool) -> tuple[str, int, int]:
    if not resume:
        return "w", 0, 0

    if not output_path.exists():
        return "w", 0, 0

    processed_lines = _count_lines(output_path)
    if processed_lines == 0:
        return "w", 0, 0

    with input_path.open("r", encoding="ascii", errors="replace") as src:
        for _ in range(processed_lines):
            line = src.readline()
            if not line:
                break
        input_offset = src.tell()

    return "a", processed_lines, input_offset


def _rewrite_filtered_dice(
    input_path: Path,
    output_path: Path,
    mapping_index: MappingIndex,
    resume: bool,
    progress_label: str,
    state_path: Path | None = None,
) -> tuple[int, int, int, int]:
    tx_rows = 0
    txid_fields = 0
    prev_txid_fields = 0
    missing_fields = 0

    if state_path and resume:
        state = _load_resume_state(state_path)
        if state and Path(state["input_path"]) == input_path.resolve() and Path(state["output_path"]) == output_path.resolve():
            file_mode = "a" if output_path.exists() else "w"
            processed_lines = int(state.get("lines_processed", 0))
            input_offset = int(state.get("input_offset", 0))
        else:
            file_mode, processed_lines, input_offset = _build_resume_plan(input_path, output_path, resume)
    else:
        file_mode, processed_lines, input_offset = _build_resume_plan(input_path, output_path, resume)

    source_size = input_path.stat().st_size

    with input_path.open("r", encoding="ascii", errors="replace") as src, output_path.open(
        file_mode, encoding="ascii", newline=""
    ) as dst:
        if input_offset:
            src.seek(input_offset)
        current_input_offset = input_offset

        progress = None
        if tqdm is not None:
            progress = tqdm(
                total=source_size,
                initial=input_offset,
                unit="B",
                unit_scale=True,
                desc=progress_label,
                disable=False,
                dynamic_ncols=True,
            )

        for line_number, raw_line in enumerate(src, start=processed_lines + 1):
            current_input_offset += len(raw_line)
            stripped = raw_line.rstrip("\n")

            if not stripped:
                dst.write(raw_line)
                if progress is not None:
                    progress.update(len(raw_line))
                continue

            sections = stripped.split(":")
            if len(sections) != 3:
                raise ValueError(f"{input_path}:{line_number}: expected 3 ':' sections, found {len(sections)}")

            general_info, raw_inputs, raw_outputs = sections
            general_parts = [part.strip() for part in general_info.split(",")]
            if len(general_parts) != 7:
                raise ValueError(f"{input_path}:{line_number}: expected 7 general fields, found {len(general_parts)}")

            remapped_txid, txid_missing = _remap_id(general_parts[2], mapping_index, line_number, "txid")
            if remapped_txid != general_parts[2]:
                txid_fields += 1
            if txid_missing:
                missing_fields += 1
            general_parts[2] = remapped_txid

            input_chunks: list[str] = []
            if raw_inputs.strip():
                for chunk in raw_inputs.split(";"):
                    if not chunk.strip():
                        continue

                    parts = [part.strip() for part in chunk.split(",")]
                    if len(parts) != 4:
                        raise ValueError(
                            f"{input_path}:{line_number}: expected 4 input fields, found {len(parts)} in {chunk!r}"
                        )

                    remapped_prev, prev_missing = _remap_id(parts[2], mapping_index, line_number, "prev_txid")
                    if remapped_prev != parts[2]:
                        prev_txid_fields += 1
                    if prev_missing:
                        missing_fields += 1
                    parts[2] = remapped_prev
                    input_chunks.append(",".join(parts))

            output_chunks: list[str] = []
            if raw_outputs.strip():
                for chunk in raw_outputs.split(";"):
                    if not chunk.strip():
                        continue

                    parts = [part.strip() for part in chunk.split(",")]
                    if len(parts) != 3:
                        raise ValueError(
                            f"{input_path}:{line_number}: expected 3 output fields, found {len(parts)} in {chunk!r}"
                        )
                    output_chunks.append(",".join(parts))

            dst.write(",".join(general_parts))
            dst.write(":")
            dst.write(";".join(input_chunks))
            dst.write(":")
            dst.write(";".join(output_chunks))
            dst.write("\n")
            tx_rows += 1

            if progress is not None:
                progress.update(len(raw_line))

            if state_path and (tx_rows % 10000 == 0):
                _write_resume_state(
                    state_path,
                    input_path=input_path,
                    output_path=output_path,
                    lines_processed=line_number,
                    input_offset=current_input_offset,
                )

        if progress is not None:
            progress.close()

    if state_path:
        _write_resume_state(
            state_path,
            input_path=input_path,
            output_path=output_path,
            lines_processed=processed_lines + tx_rows,
            input_offset=source_size,
        )

    return tx_rows, txid_fields, prev_txid_fields, missing_fields


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Rewrite filteredDice numeric tx ids to real tx hashes using a local mapping CSV."
    )
    parser.add_argument(
        "--input",
        default="filteredDice.txt",
        help="Path to the filteredDice source file. Defaults to filteredDice.txt.",
    )
    parser.add_argument(
        "--mapping",
        default="filteredDicemapTxHash2Ids.csv",
        help="Path to the mapping CSV. Accepts either <hash,id> or <id,hash> rows.",
    )
    parser.add_argument(
        "--output",
        default="filteredDice.real_txids.txt",
        help="Destination file for the rewritten dataset. Ignored when --in-place is used.",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Replace the input file atomically after a successful rewrite.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume a previously interrupted rewrite by appending to the existing output/temp file.",
    )
    return parser


def main() -> int:
    args = _build_arg_parser().parse_args()

    input_path = Path(args.input)
    mapping_path = Path(args.mapping)

    if tqdm is None:
        _status("warning: tqdm not installed, running without progress bar")

    if not input_path.exists():
        print(f"input file not found: {input_path}", file=sys.stderr)
        return 1
    if not mapping_path.exists():
        print(f"mapping file not found: {mapping_path}", file=sys.stderr)
        return 1

    _status(f"input dataset: {input_path}")
    _status(f"mapping file: {mapping_path}")
    mapping_index = MappingIndex(mapping_path)

    try:
        if args.in_place:
            temp_output = input_path.with_name(f"{input_path.name}.remap_in_progress")
            state_path = input_path.with_name(f"{input_path.name}.remap_resume.json")

            if not args.resume:
                temp_output.unlink(missing_ok=True)
                state_path.unlink(missing_ok=True)
                _status("starting new in-place remap")
            else:
                _status("resuming in-place remap")

            rows, txids, prev_txids, missing_fields = _rewrite_filtered_dice(
                input_path,
                temp_output,
                mapping_index,
                args.resume,
                progress_label=f"Remapping {input_path.name}",
                state_path=state_path,
            )
            temp_output.replace(input_path)
            state_path.unlink(missing_ok=True)
            output_path = input_path
        else:
            output_path = Path(args.output)
            if output_path.resolve() == input_path.resolve():
                print("use --in-place to overwrite the input file safely", file=sys.stderr)
                return 1
            state_path = output_path.with_name(f"{output_path.name}.resume.json")
            if not args.resume:
                output_path.unlink(missing_ok=True)
                state_path.unlink(missing_ok=True)
                _status(f"starting new remap to {output_path}")
            else:
                _status(f"resuming remap to {output_path}")
            rows, txids, prev_txids, missing_fields = _rewrite_filtered_dice(
                input_path,
                output_path,
                mapping_index,
                args.resume,
                progress_label=f"Remapping {input_path.name}",
                state_path=state_path,
            )
            state_path.unlink(missing_ok=True)

        print(f"mapping rows indexed: {mapping_index.count()}")
        print(f"transactions written this run: {rows}")
        print(f"top-level txids remapped: {txids}")
        print(f"input prev_txids remapped: {prev_txids}")
        print(f"missing mappings replaced with '{MISSING_PREFIX}...': {missing_fields}")
        print(f"output written to: {output_path}")
        print(f"mapping index used: {mapping_index.index_db_path}")
        return 0
    finally:
        mapping_index.close()


if __name__ == "__main__":
    raise SystemExit(main())
