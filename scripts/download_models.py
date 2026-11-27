#!/usr/bin/env python
"""Explicit model download helper.

MedAtlas AI never downloads model weights during startup.  This script only
acts when called with an explicit model name and verifies the model manifest.

Currently bundled (no download required):
    rapidocr-ppocrv4 - ONNX weights ship inside the rapidocr-onnxruntime wheel.

Other models in the platform plan (MONAI segmentation, ECG models) are not
distributed yet, so requesting them fails with an explicit message.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_DIR = REPO_ROOT / "models" / "manifests"


def load_manifest(name: str) -> dict | None:
    for path in MANIFEST_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if data.get("name") == name:
            return data
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Model name from models/manifests.")
    parser.add_argument("--list", action="store_true", help="List registered models.")
    parser.add_argument(
        "--accept-license",
        action="store_true",
        help="Required for models whose license needs explicit acceptance.",
    )
    args = parser.parse_args()

    manifests = []
    for path in sorted(MANIFEST_DIR.glob("*.json")):
        try:
            manifests.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            print(f"Skipping invalid manifest: {path.name}", file=sys.stderr)

    if args.list or not args.model:
        print("Registered models:")
        for manifest in manifests:
            print(
                f" - {manifest.get('name')}: {manifest.get('task')} "
                f"({manifest.get('license')}) weights={manifest.get('distribution')}"
            )
        print("\nUse --model <name> to inspect/download a specific model.")
        return 0

    manifest = load_manifest(args.model)
    if manifest is None:
        print(f"Model '{args.model}' is not in the manifest.", file=sys.stderr)
        return 2
    if manifest.get("distribution") == "bundled":
        print(f"{args.model} ships with {manifest.get('package')}; no download is required.")
        return 0
    if manifest.get("requires_license_acceptance") and not args.accept_license:
        print(
            f"{args.model} requires '--accept-license'. License: {manifest.get('license')}",
            file=sys.stderr,
        )
        return 3
    print(
        f"{args.model} has no automated download implementation in this release "
        f"(source: {manifest.get('source_url')}). Follow the model card and place weights "
        f"under {manifest.get('target_dir')}, then register them via the ModelRegistry API.",
        file=sys.stderr,
    )
    return 4


if __name__ == "__main__":
    raise SystemExit(main())
