#!/usr/bin/env python3
"""Freeze small, reproducible SatoshiDice rule and game-record evidence.

This collector deliberately uses only public SatoshiDice endpoints and
Internet Archive CDX/replay URLs.  It does not crawl the BCH blockchain and it
never modifies either blockchain source dataset.

The archive timestamps are observations, not exact rule activation times.
Downstream code must retain that distinction until a change is anchored to a
block or to a dated first-party announcement.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
import pathlib
import time
import urllib.parse
import urllib.request
from typing import Any, Iterable


ARCHIVE = "https://web.archive.org"
SITE = "https://www.satoshidice.com"
GAME_FEEDS = {"gamelog", "recentwins", "bigwins", "rarewins"}


def fetch(url: str, attempts: int = 3) -> tuple[bytes, dict[str, str]]:
    """Fetch one public resource with bounded retry/backoff."""
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "SatoshiDiceAnalysis-evidence/1.0"},
    )
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return response.read(), dict(response.headers.items())
        except Exception as error:  # network errors vary across Python versions
            last_error = error
            if attempt + 1 < attempts:
                time.sleep(1.0 * (attempt + 1))
    assert last_error is not None
    raise last_error


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write(path: pathlib.Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def endpoint_name(original: str) -> str | None:
    path = urllib.parse.urlparse(original).path.rstrip("/")
    if not path.startswith("/api/"):
        return None
    return path.rsplit("/", 1)[-1]


def cdx_rows(url_pattern: str) -> list[dict[str, str]]:
    query = urllib.parse.urlencode(
        {
            "url": url_pattern,
            "output": "json",
            "filter": "statuscode:200",
            "fl": "timestamp,original,mimetype,digest,length",
        }
    )
    body, _headers = fetch(f"{ARCHIVE}/cdx/search/cdx?{query}")
    rows = json.loads(body)
    if not rows:
        return []
    names = rows[0]
    return [dict(zip(names, values)) for values in rows[1:]]


def replay_url(row: dict[str, str]) -> str:
    return (
        f"{ARCHIVE}/web/{row['timestamp']}id_/"
        f"{row['original']}"
    )


def json_kind(data: bytes) -> str:
    try:
        value = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "invalid_json"
    if (
        isinstance(value, dict)
        and isinstance(value.get("addresslist"), list)
        and isinstance(value.get("addresses"), dict)
    ):
        return "gamerules"
    if isinstance(value, list) and all(isinstance(item, dict) for item in value):
        return "game_feed"
    return "other_json"


def capture_rows(
    rows: Iterable[dict[str, str]],
    output: pathlib.Path,
    allowed_endpoints: set[str],
) -> list[dict[str, Any]]:
    """Capture one replay per endpoint/digest and record unusable responses."""
    captures: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    selected: list[dict[str, str]] = []
    for row in rows:
        endpoint = endpoint_name(row["original"])
        if endpoint not in allowed_endpoints:
            continue
        identity = (endpoint, row["digest"])
        if identity in seen:
            continue
        seen.add(identity)
        selected.append(row)

    def capture(row: dict[str, str]) -> dict[str, Any]:
        endpoint = endpoint_name(row["original"])
        assert endpoint is not None
        url = replay_url(row)
        item: dict[str, Any] = {
            **row,
            "endpoint": endpoint,
            "replay_url": url,
        }
        try:
            data, headers = fetch(url)
            item.update(
                {
                    "capture_sha256": sha256(data),
                    "capture_bytes": len(data),
                    "content_type": headers.get("Content-Type"),
                    "json_kind": json_kind(data),
                    "fetch_status": "ok",
                }
            )
            filename = (
                f"{row['timestamp']}-{row['digest']}-"
                f"{item['capture_sha256'][:12]}.json"
            )
            relative = pathlib.Path("raw") / endpoint / filename
            atomic_write(output / relative, data)
            item["path"] = relative.as_posix()
        except Exception as error:
            item.update(
                {
                    "fetch_status": "error",
                    "error_type": type(error).__name__,
                    "error": str(error),
                }
            )
        return item

    # Archive replay latency dominates and requests are independent. Keep the
    # worker count modest so this remains courteous and reproducible.
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        captures.extend(executor.map(capture, selected))
    return sorted(
        captures,
        key=lambda item: (item["endpoint"], item["timestamp"], item["digest"]),
    )


def capture_named_page(
    timestamp: str, path: str, output: pathlib.Path
) -> dict[str, Any]:
    original = f"https://satoshidice.com/{path}"
    url = f"{ARCHIVE}/web/{timestamp}id_/{original}"
    data, headers = fetch(url)
    digest = sha256(data)
    relative = pathlib.Path("raw") / "pages" / f"{timestamp}-{path}.html"
    atomic_write(output / relative, data)
    return {
        "timestamp": timestamp,
        "original": original,
        "replay_url": url,
        "capture_sha256": digest,
        "capture_bytes": len(data),
        "content_type": headers.get("Content-Type"),
        "path": relative.as_posix(),
        "fetch_status": "ok",
    }


def capture_live(output: pathlib.Path) -> dict[str, Any]:
    url = f"{SITE}/api/gamerules"
    data, headers = fetch(url)
    digest = sha256(data)
    relative = pathlib.Path("raw") / "gamerules" / f"live-{digest[:12]}.json"
    atomic_write(output / relative, data)
    return {
        "original": url,
        "captured_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "capture_sha256": digest,
        "capture_bytes": len(data),
        "content_type": headers.get("Content-Type"),
        "json_kind": json_kind(data),
        "path": relative.as_posix(),
        "fetch_status": "ok",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=pathlib.Path,
        default=pathlib.Path("evidence/satoshidice"),
    )
    parser.add_argument(
        "--include-game-feeds",
        action="store_true",
        help="also freeze distinct archived public game-log payloads",
    )
    parser.add_argument(
        "--rebuild-manifest-from-raw",
        action="store_true",
        help="perform no network calls; inventory already captured raw files",
    )
    parser.add_argument(
        "--live-only",
        action="store_true",
        help="capture only the live gamerules endpoint and preserve manifest",
    )
    return parser.parse_args()


def rebuild_manifest(output: pathlib.Path) -> dict[str, Any]:
    """Recover provenance inventory after an interrupted network collection."""
    captures: list[dict[str, Any]] = []
    raw = output / "raw"
    for path in sorted(raw.glob("*/*.json")):
        endpoint = path.parent.name
        if endpoint not in GAME_FEEDS | {"gamerules"}:
            continue
        pieces = path.stem.split("-", 2)
        if len(pieces) != 3 or not pieces[0].isdigit():
            continue
        timestamp, digest, _short_hash = pieces
        data = path.read_bytes()
        original = f"https://satoshidice.com/api/{endpoint}"
        captures.append(
            {
                "timestamp": timestamp,
                "original": original,
                "digest": digest,
                "endpoint": endpoint,
                "replay_url": (
                    f"{ARCHIVE}/web/{timestamp}id_/{original}"
                ),
                "capture_sha256": sha256(data),
                "capture_bytes": len(data),
                "json_kind": json_kind(data),
                "fetch_status": "ok",
                "path": path.relative_to(output).as_posix(),
                "provenance_note": (
                    "Recovered from an interrupted capture. The Wayback "
                    "timestamp and CDX digest are encoded in the filename; "
                    "the omitted cache-buster query does not alter endpoint "
                    "semantics."
                ),
            }
        )
    return {
        "schema_version": 1,
        "archive_query_pattern": "recovered-from-raw",
        "archive_captures": captures,
        "archived_pages": [],
        "live_gamerules": None,
        "interpretation": (
            "Archive timestamps prove observation times only; they are not "
            "exact activation or retirement timestamps."
        ),
    }


def main() -> None:
    args = parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)

    if args.rebuild_manifest_from_raw:
        manifest = rebuild_manifest(output)
        encoded = (
            json.dumps(manifest, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
        atomic_write(output / "manifest.json", encoded)
        print(
            json.dumps(
                {
                    "output_dir": os.fspath(output),
                    "captures": len(manifest["archive_captures"]),
                    "manifest": os.fspath(output / "manifest.json"),
                    "network_calls": 0,
                },
                sort_keys=True,
            )
        )
        return

    if args.live_only:
        manifest_path = output / "manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        else:
            manifest = rebuild_manifest(output)
        manifest["live_gamerules"] = capture_live(output)
        encoded = (
            json.dumps(manifest, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
        atomic_write(manifest_path, encoded)
        print(
            json.dumps(
                {
                    "manifest": os.fspath(manifest_path),
                    "live_capture": manifest["live_gamerules"]["path"],
                },
                sort_keys=True,
            )
        )
        return

    endpoints = {"gamerules"}
    pattern = "satoshidice.com/api/gamerules*"
    if args.include_game_feeds:
        endpoints |= GAME_FEEDS
        pattern = "satoshidice.com/api/*"

    rows = cdx_rows(pattern)
    captures = capture_rows(rows, output, endpoints)
    pages = [
        capture_named_page("20170928003150", "rules", output),
        capture_named_page("20170928003150", "provablyfair", output),
    ]
    live = capture_live(output)
    manifest = {
        "schema_version": 1,
        "archive_query_pattern": pattern,
        "archive_captures": captures,
        "archived_pages": pages,
        "live_gamerules": live,
        "interpretation": (
            "Archive timestamps prove observation times only; they are not "
            "exact activation or retirement timestamps."
        ),
    }
    encoded = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    atomic_write(output / "manifest.json", encoded)
    usable_rules = sum(
        item.get("json_kind") == "gamerules" for item in captures
    )
    usable_feeds = sum(
        item.get("json_kind") == "game_feed" for item in captures
    )
    print(
        json.dumps(
            {
                "output_dir": os.fspath(output),
                "archive_rows": len(rows),
                "captures": len(captures),
                "usable_rule_captures": usable_rules,
                "usable_game_feeds": usable_feeds,
                "manifest": os.fspath(output / "manifest.json"),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
