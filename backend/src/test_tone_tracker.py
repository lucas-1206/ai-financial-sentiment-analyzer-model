"""Smoke test for quarter-over-quarter tone tracking."""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.tone_tracker import DATA_DIR, ToneTracker, compare_companies


def sample_paths(ticker: str) -> list[Path]:
    return sorted(DATA_DIR.glob(f"{ticker}_Q*_*.txt"))


def print_tracker_results(tracker: ToneTracker) -> None:
    df = tracker.run()
    print(f"\n{tracker.company_name} tone tracking")
    print("=" * (len(tracker.company_name) + 14))
    print(
        df[
            [
                "quarter",
                "overall_sentiment",
                "pct_positive",
                "pct_negative",
                "pct_neutral",
                "avg_confidence",
                "positive_qoq_change",
                "negative_qoq_change",
                "significant_tone_shift",
                "shift_reason",
            ]
        ].to_string(index=False)
    )
    print("\nSummary:")
    print(tracker.summary())


def main() -> None:
    apple = ToneTracker("Apple Inc.", sample_paths("AAPL")[:3])
    microsoft = ToneTracker("Microsoft Corporation", sample_paths("MSFT")[:3])

    print_tracker_results(apple)
    print_tracker_results(microsoft)

    print("\nSide-by-side comparison")
    print("=======================")
    comparison = compare_companies(apple, microsoft)
    print(comparison.to_string(index=False))

    flagged_shifts = (
        int(apple.run()["significant_tone_shift"].sum())
        + int(microsoft.run()["significant_tone_shift"].sum())
    )
    print(f"\nFlagged shifts across sample companies: {flagged_shifts}")


if __name__ == "__main__":
    main()
