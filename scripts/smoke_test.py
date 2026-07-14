#!/usr/bin/env python3
"""Smoke-test Stern leaderboard fetching without Home Assistant."""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "stern_insider"


def _load(name: str, path: Path):
    """Load a module file without executing package __init__.py."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# Register a package shim so api.py can do `from .const import ...`.
pkg = types.ModuleType("stern_insider")
pkg.__path__ = [str(COMPONENT)]
sys.modules["stern_insider"] = pkg
pkg.const = _load("stern_insider.const", COMPONENT / "const.py")
api = _load("stern_insider.api", COMPONENT / "api.py")
pkg.api = api

from aiohttp import ClientSession  # noqa: E402

SternInsiderClient = api.SternInsiderClient


async def main(url: str) -> int:
    """Fetch and print a suite summary."""
    async with ClientSession() as session:
        client = SternInsiderClient(session)
        suite_id, kiosk_url = await client.resolve_suite(url)
        print(f"suite_id:  {suite_id}")
        print(f"kiosk_url: {kiosk_url}")
        suite = await client.fetch_suite(url)
        print(f"name:      {suite.name}")
        print(f"location:  {suite.location_name}")
        print(f"active:    {suite.active}")
        print(f"titles:    {suite.title_count}")
        print()
        for title in suite.titles:
            top = title.top_score
            if top:
                print(
                    f"  {title.title_code:4} {title.game_name:30} "
                    f"#{top.rank} {top.nickname:20} {top.score:>12,}"
                )
            else:
                print(f"  {title.title_code:4} {title.game_name:30} (no scores)")
        print()
        print(
            json.dumps(
                {
                    "suite_id": suite.suite_id,
                    "name": suite.name,
                    "titles": [
                        {
                            "code": t.title_code,
                            "game": t.game_name,
                            "scores": len(t.scores),
                            "top": t.top_score.as_dict() if t.top_score else None,
                        }
                        for t in suite.titles
                    ],
                },
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "url",
        nargs="?",
        default="https://sternlb.com/fj6gwr6?portrait",
        help="Public Stern kiosk / sternlb.com URL",
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.url)))
