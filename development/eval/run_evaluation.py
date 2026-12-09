"""CLI entry point for the offline evaluation."""
from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import RESULTS_DIR
from backend.evaluation import _write_status, run_evaluation


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate pronunciation models on SpeechOcean762")
    parser.add_argument("--val", type=int, default=100)
    parser.add_argument("--test", type=int, default=100)
    parser.add_argument("--asr", type=int, default=10)
    parser.add_argument("--models", nargs="*", default=None)
    args = parser.parse_args()

    try:
        payload = run_evaluation(args.val, args.test, args.asr, args.models)
        print(f"[EVAL] done in {payload['elapsed_s']}s -> {RESULTS_DIR / 'model_comparison.json'}")
        for m in payload["models"]:
            t = m["test"]
            print(f"[EVAL] {m['key']}: F1={t['f1']} P={t['precision']} R={t['recall']} tau={m['tuned_threshold']}")
        return 0
    except Exception as exc:
        traceback.print_exc()
        _write_status(state="failed", message=str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())