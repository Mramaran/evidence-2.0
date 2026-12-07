"""Run the dashboard: python -m webapp [--port 8000] [--processed data/processed]"""
from __future__ import annotations

import argparse
import os

import uvicorn


def main() -> None:
    p = argparse.ArgumentParser(description="EVidence 2.0 web dashboard (local, offline)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--processed", help="processed data folder (default: data/processed or EVIDENCE_PROCESSED)")
    a = p.parse_args()
    if a.processed:
        os.environ["EVIDENCE_PROCESSED"] = a.processed
    print(f"EVidence dashboard: http://{a.host}:{a.port}")
    uvicorn.run("webapp.server:app", host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
