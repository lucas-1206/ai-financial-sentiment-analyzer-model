"""Quarter-over-quarter tone tracking for earnings transcripts."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable

import pandas as pd

from backend.src.sentiment import SentimentAnalyzer


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "backend" / "data"


class ToneTracker:
    """Track management tone across quarterly transcript files."""

    def __init__(
        self,
        company_name: str,
        transcript_file_paths: Iterable[str | Path],
        analyzer: SentimentAnalyzer | None = None,
    ) -> None:
        self.company_name = company_name
        self.transcript_file_paths = [Path(path) for path in transcript_file_paths]
        self.analyzer = analyzer or SentimentAnalyzer()
        self.results_: pd.DataFrame | None = None

    def run(self) -> pd.DataFrame:
        """Run sentiment analysis on each transcript and return a results DataFrame."""

        rows: list[dict[str, object]] = []
        for path in self.transcript_file_paths:
            metadata, transcript_text = self._read_transcript(path)
            transcript_result = self.analyzer.predict_transcript(transcript_text)
            sentence_predictions = transcript_result["sentence_predictions"]
            avg_confidence = (
                sum(float(item["confidence"]) for item in sentence_predictions)
                / len(sentence_predictions)
                if sentence_predictions
                else 0.0
            )
            distribution = transcript_result["sentiment_distribution"]

            rows.append(
                {
                    "company": self.company_name,
                    "ticker": metadata.get("ticker", ""),
                    "quarter": metadata.get("quarter", path.stem),
                    "date": metadata.get("date", ""),
                    "overall_sentiment": transcript_result["overall_sentiment"],
                    "overall_sentiment_score": transcript_result[
                        "overall_sentiment_score"
                    ],
                    "pct_positive": distribution.get("positive", 0.0),
                    "pct_negative": distribution.get("negative", 0.0),
                    "pct_neutral": distribution.get("neutral", 0.0),
                    "avg_confidence": avg_confidence,
                    "sentence_count": len(sentence_predictions),
                    "source_path": str(path),
                }
            )

        df = pd.DataFrame(rows)
        if df.empty:
            self.results_ = df
            return df

        df["_quarter_sort"] = df["quarter"].apply(_quarter_sort_key)
        df = df.sort_values(["_quarter_sort", "date"]).drop(columns=["_quarter_sort"])
        df = df.reset_index(drop=True)
        df = self._add_quarter_changes(df)
        self.results_ = df
        return df

    def summary(self) -> dict[str, object]:
        """Return a concise trend summary for the analyzed company."""

        df = self.results_ if self.results_ is not None else self.run()
        if df.empty:
            return {
                "company": self.company_name,
                "trend_direction": "stable",
                "quarters_analyzed": 0,
                "flagged_shifts": [],
            }

        net_tone = df["pct_positive"] - df["pct_negative"]
        total_change = float(net_tone.iloc[-1] - net_tone.iloc[0])
        if total_change > 15:
            trend = "improving"
        elif total_change < -15:
            trend = "declining"
        else:
            trend = "stable"

        flagged = df[df["significant_tone_shift"]].copy()
        return {
            "company": self.company_name,
            "trend_direction": trend,
            "quarters_analyzed": int(len(df)),
            "net_tone_start": float(net_tone.iloc[0]),
            "net_tone_end": float(net_tone.iloc[-1]),
            "net_tone_change": total_change,
            "flagged_shifts": flagged[
                [
                    "quarter",
                    "positive_qoq_change",
                    "negative_qoq_change",
                    "shift_reason",
                ]
            ].to_dict("records"),
        }

    def _read_transcript(self, path: Path) -> tuple[dict[str, str], str]:
        text = path.read_text(encoding="utf-8")
        metadata: dict[str, str] = {}
        body_lines: list[str] = []
        in_metadata = True

        for line in text.splitlines():
            if in_metadata and not line.strip():
                in_metadata = False
                continue
            if in_metadata and ":" in line:
                key, value = line.split(":", 1)
                metadata[key.strip().lower().replace(" ", "_")] = value.strip()
            else:
                in_metadata = False
                body_lines.append(line)

        return metadata, "\n".join(body_lines).strip()

    def _add_quarter_changes(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["positive_qoq_change"] = df["pct_positive"].diff().fillna(0.0)
        df["negative_qoq_change"] = df["pct_negative"].diff().fillna(0.0)
        df["neutral_qoq_change"] = df["pct_neutral"].diff().fillna(0.0)
        df["overall_score_qoq_change"] = (
            df["overall_sentiment_score"].diff().fillna(0.0)
        )
        df["significant_tone_shift"] = (
            df["positive_qoq_change"].abs().gt(15)
            | df["negative_qoq_change"].abs().gt(15)
        )
        df["shift_reason"] = df.apply(_shift_reason, axis=1)
        return df


def compare_companies(
    company_a: ToneTracker | pd.DataFrame,
    company_b: ToneTracker | pd.DataFrame,
) -> pd.DataFrame:
    """Return side-by-side sentiment comparison across quarters."""

    df_a = company_a.run() if isinstance(company_a, ToneTracker) else company_a.copy()
    df_b = company_b.run() if isinstance(company_b, ToneTracker) else company_b.copy()

    left_cols = [
        "quarter",
        "company",
        "overall_sentiment",
        "overall_sentiment_score",
        "pct_positive",
        "pct_negative",
        "pct_neutral",
        "avg_confidence",
    ]
    comparison = df_a[left_cols].merge(
        df_b[left_cols],
        on="quarter",
        how="outer",
        suffixes=("_a", "_b"),
    )
    comparison["positive_gap_a_minus_b"] = (
        comparison["pct_positive_a"] - comparison["pct_positive_b"]
    )
    comparison["negative_gap_a_minus_b"] = (
        comparison["pct_negative_a"] - comparison["pct_negative_b"]
    )
    return comparison.sort_values("quarter").reset_index(drop=True)


def _quarter_sort_key(quarter: str) -> tuple[int, int, str]:
    match = re.search(r"Q([1-4])[\s_-]*(\d{4})", str(quarter), flags=re.IGNORECASE)
    if match:
        return (int(match.group(2)), int(match.group(1)), str(quarter))
    return (0, 0, str(quarter))


def _shift_reason(row: pd.Series) -> str:
    reasons: list[str] = []
    positive_change = float(row["positive_qoq_change"])
    negative_change = float(row["negative_qoq_change"])
    if abs(positive_change) > 15:
        direction = "increased" if positive_change > 0 else "decreased"
        reasons.append(f"positive tone {direction} by {abs(positive_change):.1f} pts")
    if abs(negative_change) > 15:
        direction = "increased" if negative_change > 0 else "decreased"
        reasons.append(f"negative tone {direction} by {abs(negative_change):.1f} pts")
    return "; ".join(reasons)


def _sample_paths(ticker: str) -> list[Path]:
    return sorted(DATA_DIR.glob(f"{ticker}_Q*_*.txt"), key=lambda path: _quarter_sort_key(path.stem))


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Track transcript tone over time.")
    parser.add_argument("company", help="Company name to display in results.")
    parser.add_argument("transcript_paths", nargs="+", type=Path)
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    tracker = ToneTracker(args.company, args.transcript_paths)
    df = tracker.run()
    print(df.to_string(index=False))
    print()
    print(tracker.summary())


if __name__ == "__main__":
    main()
