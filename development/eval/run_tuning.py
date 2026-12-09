"""CLI entry point for hyperparameter tuning."""
from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import DEFAULT_MODEL, RESULTS_DIR
from backend.tuning import _write_status, run_tuning


def main() -> int:
    parser = argparse.ArgumentParser(description="Tune GOP aggregation hyperparameters")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--n", type=int, default=100)
    args = parser.parse_args()

    try:
        payload = run_tuning(args.model, args.n)
        best = payload["best"]
        print(f"[TUNE] done in {payload['elapsed_s']}s -> {RESULTS_DIR / 'tuning.json'}")
        print(f"[TUNE] best {best['word_agg']}/{best['phone_agg']}/trim{best['trim']} "
              f"F1={best['best']['f1']} tau={best['best']['threshold']}")
        return 0
    except Exception as exc:
        traceback.print_exc()
        _write_status(state="failed", message=str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())