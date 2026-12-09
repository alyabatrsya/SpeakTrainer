"""Re-run only the Whisper comparison and merge it into model_comparison.json."""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.evaluation import COMPARISON_PATH, _asr_block, _write_status, read_results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=5)
    args = parser.parse_args()

    try:
        payload = read_results()
        if not payload:
            print("[ASR] no comparison file yet; run the feature evaluation first")
            return 1
        _write_status(state="running", stage="whisper comparison")
        payload["asr"] = _asr_block(args.n)
        payload["asr_generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        COMPARISON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        _write_status(state="complete", stage="finished", elapsed_s=payload.get("elapsed_s", 0))
        for row in payload["asr"]["models"]:
            print(f"[ASR] {row['label']}: WER={row.get('wer')} t={row.get('mean_seconds')} err={row.get('error')}")
        return 0
    except Exception as exc:
        traceback.print_exc()
        _write_status(state="failed", message=str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())