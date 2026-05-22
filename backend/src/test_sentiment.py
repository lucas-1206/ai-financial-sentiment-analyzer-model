"""Smoke test for model inference."""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.sentiment import SentimentAnalyzer


TEST_SENTENCES = [
    "Revenue exceeded expectations by 15% this quarter",
    "We are facing significant headwinds from regulatory changes",
    "Operating expenses remained flat compared to last quarter",
]

EXTRA_SENTENCES = [
    "The company raised full-year guidance after strong demand and higher margins.",
    "Management warned that lower volumes and pricing pressure will reduce earnings.",
]


def print_prediction(prediction: dict[str, object]) -> None:
    print(f"Text: {prediction['text']}")
    print(f"Cleaned: {prediction['cleaned_text']}")
    print(
        f"Prediction: {prediction['sentiment']} "
        f"({float(prediction['confidence']):.2%} confidence)"
    )
    print(f"Class scores: {prediction['class_scores']}")
    print()


def main() -> None:
    analyzer = SentimentAnalyzer()

    print("Provided test sentences")
    print("-" * 24)
    for prediction in analyzer.predict_batch(TEST_SENTENCES):
        print_prediction(prediction)

    print("Extra sanity-check sentences")
    print("-" * 28)
    for prediction in analyzer.predict_batch(EXTRA_SENTENCES):
        print_prediction(prediction)

    transcript = ". ".join(
        sentence.rstrip(".") for sentence in TEST_SENTENCES + EXTRA_SENTENCES
    ) + "."
    transcript_result = analyzer.predict_transcript(transcript)
    print("Transcript summary")
    print("-" * 18)
    print(f"Overall sentiment: {transcript_result['overall_sentiment']}")
    print(f"Overall score: {transcript_result['overall_sentiment_score']:.3f}")
    print(f"Distribution: {transcript_result['sentiment_distribution']}")


if __name__ == "__main__":
    main()
