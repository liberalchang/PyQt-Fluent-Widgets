#!/usr/bin/env python3
"""Submit documentation sitemap URLs to IndexNow (Bing, Yandex, Seznam, Naver).

The IndexNow key file ``<32-hex-key>.txt`` lives at the GitHub Pages site root
(``docs/site/<key>.txt``) and must contain exactly the key string.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import List, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = REPO_ROOT / "docs" / "site"
HOST = "liberalchang.github.io"
SITE_PREFIX = f"https://{HOST}/PySide6-Fluent-Kit/"
ENDPOINT = "https://api.indexnow.org/indexnow"


def find_key_file(site_dir: Path) -> Tuple[str, Path]:
    candidates: List[Tuple[str, Path]] = []
    for path in sorted(site_dir.glob("*.txt")):
        stem = path.stem
        if not re.fullmatch(r"[0-9a-f]{32}", stem):
            continue
        content = path.read_text(encoding="utf-8").strip()
        if content == stem:
            candidates.append((stem, path))
    if len(candidates) != 1:
        names = [name for name, _ in candidates]
        raise SystemExit(
            f"Expected exactly one valid IndexNow key file <32-hex>.txt in {site_dir}, found {names}"
        )
    return candidates[0]


def collect_urls(site_dir: Path) -> List[str]:
    sitemap = site_dir / "sitemap.xml"
    if not sitemap.is_file():
        raise SystemExit(f"Sitemap not found: {sitemap}")
    text = sitemap.read_text(encoding="utf-8")
    urls: List[str] = []
    for loc in re.findall(r"<loc>([^<]+)</loc>", text):
        url = loc.strip()
        if url.startswith(SITE_PREFIX) and url not in urls:
            urls.append(url)
    if not urls:
        raise SystemExit(f"No URLs under {SITE_PREFIX} found in {sitemap}")
    return urls


def build_payload(site_dir: Path) -> Tuple[dict, Path]:
    key, key_file = find_key_file(site_dir)
    urls = collect_urls(site_dir)
    payload = {
        "host": HOST,
        "key": key,
        "keyLocation": f"{SITE_PREFIX}{key_file.name}",
        "urlList": urls,
    }
    return payload, key_file


def submit(payload: dict, endpoint: str, timeout: float, retries: int) -> int:
    body = json.dumps(payload).encode("utf-8")
    last_error = ""
    for attempt in range(1, retries + 1):
        request = urllib.request.Request(
            endpoint,
            data=body,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": "PySide6-Fluent-Kit-IndexNow/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                print(f"IndexNow accepted: HTTP {response.status}, {len(payload['urlList'])} URLs")
                return 0
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            last_error = f"HTTP {exc.code}: {detail}"
        except Exception as exc:  # network errors, timeouts
            last_error = f"{type(exc).__name__}: {exc}"
        print(
            f"IndexNow attempt {attempt}/{retries} failed: {last_error}",
            file=sys.stderr,
        )
        if attempt < retries:
            time.sleep(2 ** attempt)
    print(f"IndexNow submission failed: {last_error}", file=sys.stderr)
    return 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Submit docs sitemap URLs to IndexNow.")
    parser.add_argument("--site-dir", type=Path, default=SITE_DIR, help="Docs site directory")
    parser.add_argument("--endpoint", default=ENDPOINT, help="IndexNow endpoint URL")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout in seconds")
    parser.add_argument("--retries", type=int, default=3, help="Number of submission attempts")
    parser.add_argument("--dry-run", action="store_true", help="Print payload summary without submitting")
    args = parser.parse_args(argv)

    payload, key_file = build_payload(args.site_dir)
    urls = payload["urlList"]
    print(
        f"IndexNow: {len(urls)} URLs, key file {key_file.name}, "
        f"keyLocation={payload['keyLocation']}"
    )
    if args.dry_run:
        print(
            json.dumps(
                {
                    "host": payload["host"],
                    "keyLocation": payload["keyLocation"],
                    "urlCount": len(urls),
                    "firstUrl": urls[0],
                    "lastUrl": urls[-1],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    return submit(payload, args.endpoint, args.timeout, max(1, args.retries))


if __name__ == "__main__":
    raise SystemExit(main())
