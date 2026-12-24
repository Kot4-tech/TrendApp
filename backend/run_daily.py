#!/usr/bin/env python3
"""Run one daily TrendWatcher collection and export the public snapshot."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def run(command):
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description="Run daily TrendWatcher collection")
    parser.add_argument("--countries", default="US,GB,DE,FR,IT,ES,CA,AU,NL,PL,SG,HK,KR,TW,TH,ID,PH,BR,MX,JP")
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("--trends-delay", type=int, default=3)
    parser.add_argument("--trends", action="store_true", help="Also collect Google Trends (rate-limit sensitive)")
    parser.add_argument("--no-discover", action="store_true", help="Skip candidate discovery")
    args = parser.parse_args()

    collect = [
        sys.executable,
        str(BACKEND / "collect.py"),
        "--countries",
        args.countries,
        "--limit",
        str(args.limit),
        "--postgres",
    ]
    if not args.no_discover:
        collect.append("--discover")
    collect.append("--wiki")
    if args.trends:
        collect.extend(["--trends", "--trends-delay", str(args.trends_delay)])

    run(collect)
    run([sys.executable, str(BACKEND / "export_snapshot.py")])


if __name__ == "__main__":
    main()
