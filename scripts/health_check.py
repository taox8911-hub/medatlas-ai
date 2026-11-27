#!/usr/bin/env python
"""Call the running API's readiness endpoint and report service health."""

from __future__ import annotations

import argparse
import json
import sys

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()

    url = args.base_url.rstrip("/") + "/health/ready"
    try:
        response = httpx.get(url, timeout=args.timeout)
    except httpx.HTTPError as exc:
        print(f"Health check failed: cannot reach {url}: {exc}", file=sys.stderr)
        return 2
    try:
        body = response.json()
    except ValueError:
        print(
            f"Health check failed: non-JSON response (HTTP {response.status_code}).",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(body, indent=2))
    return 0 if response.status_code == 200 and body.get("ready") else 1


if __name__ == "__main__":
    raise SystemExit(main())
