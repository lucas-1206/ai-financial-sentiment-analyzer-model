"""Inference utilities for the trained financial sentiment model."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Iterable

import joblib
import numpy as np
from nltk.tokenize import sent_tokenize

from backend.src.preprocessing import preprocess_pipeline


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "backend" / "models"
DEFAULT_MODEL_PATH = MODELS_DIR / "best_sentiment_model.joblib"
DEFAULT_VECTORIZER_PATH = MODELS_DIR / "tfidf_vectorizer.joblib"
DEFAULT_LABEL_ORDER_PATH = MODELS_DIR / "sentiment_label_order.joblib"

SENTIMENT_SCORE_MAP = {
    "negative": -1.0,
    "neutral": 0.0,
    "positive": 1.0,
}


class SentimentAnalyzer:
    """Load the trained model and run sentiment predictions on new text."""

    def __init__(
        self,
        model_path: str | Path = DEFAULT_MODEL_PATH,
        vectorizer_path: str | Path = DEFAULT_VECTORIZER_PATH,
        label_order_path: str | Path = DEFAULT_LABEL_ORDER_PATH,
    ) -> None:
        self.model_path = Path(model_path)
        self.vectorizer_path = Path(vectorizer_path)
        self.label_order_path = Path(label_order_path)

        self.model = joblib.load(self.model_path)
        self.vectorizer = joblib.load(self.vectorizer_path)
        self.label_order = self._load_label_order()
        self.classes_ = list(getattr(self.model, "classes_", self.label_order))

    def predict(self, text: str) -> dict[str, object]:
        """Predict sentiment for one raw text string."""

        return self.predict_batch([text])[0]

    def predict_batch(self, texts: Iterable[str]) -> list[dict[str, object]]:
        """Predict sentiment for multiple raw text strings."""

        raw_texts = ["" if text is None else str(text) for text in texts]
        cleaned_texts = [preprocess_pipeline(text) for text in raw_texts]
        features = self.vectorizer.transform(cleaned_texts)
        predictions = self.model.predict(features)
        confidence_rows = self._confidence_scores(features)

        results: list[dict[str, object]] = []
        for raw_text, cleaned_text, prediction, class_scores in zip(
            raw_texts,
            cleaned_texts,
            predictions,
            confidence_rows,
        ):
            confidence = float(class_scores.get(prediction, 0.0))
            results.append(
                {
                    "text": raw_text,
                    "cleaned_text": cleaned_text,
                    "sentiment": str(prediction),
                    "confidence": confidence,
                    "class_scores": class_scores,
                }
            )

        return results

    def predict_transcript(self, transcript_text: str) -> dict[str, object]:
        """Predict sentiment for each sentence in a full transcript."""

        sentences = self._split_transcript(transcript_text)
        if not sentences:
            return {
                "overall_sentiment_score": 0.0,
                "overall_sentiment": "neutral",
                "sentence_predictions": [],
                "most_positive_sentences": [],
                "most_negative_sentences": [],
                "sentiment_distribution": {
                    "positive": 0.0,
                    "neutral": 0.0,
                    "negative": 0.0,
                },
            }

        sentence_predictions = self.predict_batch(sentences)
        for prediction in sentence_predictions:
            sentiment = str(prediction["sentiment"])
            confidence = float(prediction["confidence"])
            prediction["sentiment_score"] = SENTIMENT_SCORE_MAP[sentiment] * confidence

        overall_score = float(
            np.mean([prediction["sentiment_score"] for prediction in sentence_predictions])
        )
        distribution = self._sentiment_distribution(sentence_predictions)

        return {
            "overall_sentiment_score": overall_score,
            "overall_sentiment": self._score_to_label(overall_score),
            "sentence_predictions": sentence_predictions,
            "most_positive_sentences": self._top_sentences(sentence_predictions, reverse=True),
            "most_negative_sentences": self._top_sentences(sentence_predictions, reverse=False),
            "sentiment_distribution": distribution,
        }

    def _load_label_order(self) -> list[str]:
        if self.label_order_path.exists():
            return list(joblib.load(self.label_order_path))
        return ["negative", "neutral", "positive"]

    def _confidence_scores(self, features) -> list[dict[str, float]]:
        if hasattr(self.model, "predict_proba"):
            probabilities = self.model.predict_proba(features)
            classes = list(self.model.classes_)
        elif hasattr(self.model, "decision_function"):
            decision_scores = self.model.decision_function(features)
            probabilities = self._softmax_decision_scores(decision_scores)
            classes = list(self.model.classes_)
        else:
            predictions = self.model.predict(features)
            classes = self.classes_
            probabilities = np.zeros((len(predictions), len(classes)))
            for row_index, prediction in enumerate(predictions):
                probabilities[row_index, classes.index(prediction)] = 1.0

        return [
            {str(class_name): float(score) for class_name, score in zip(classes, row)}
            for row in probabilities
        ]

    def _softmax_decision_scores(self, decision_scores) -> np.ndarray:
        scores = np.asarray(decision_scores, dtype=float)
        if scores.ndim == 1:
            scores = np.column_stack([-scores, scores])
        scores = scores - scores.max(axis=1, keepdims=True)
        exp_scores = np.exp(scores)
        return exp_scores / exp_scores.sum(axis=1, keepdims=True)

    def _split_transcript(self, transcript_text: str) -> list[str]:
        text = "" if transcript_text is None else str(transcript_text).strip()
        if not text:
            return []
        text = re.sub(r"\.{2,}", ".", text)
        try:
            sentences = sent_tokenize(text)
        except LookupError:
            sentences = re.split(r"(?<=[.!?])\s+", text)
        return [sentence.strip() for sentence in sentences if sentence.strip()]

    def _sentiment_distribution(
        self,
        sentence_predictions: list[dict[str, object]],
    ) -> dict[str, float]:
        total = len(sentence_predictions)
        counts = {sentiment: 0 for sentiment in SENTIMENT_SCORE_MAP}
        for prediction in sentence_predictions:
            counts[str(prediction["sentiment"])] += 1
        return {
            sentiment: round((count / total) * 100, 2)
            for sentiment, count in counts.items()
        }

    def _top_sentences(
        self,
        sentence_predictions: list[dict[str, object]],
        reverse: bool,
        limit: int = 3,
    ) -> list[dict[str, object]]:
        return sorted(
            sentence_predictions,
            key=lambda prediction: float(prediction["sentiment_score"]),
            reverse=reverse,
        )[:limit]

    def _score_to_label(self, score: float) -> str:
        if score > 0.15:
            return "positive"
        if score < -0.15:
            return "negative"
        return "neutral"


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Predict financial sentiment.")
    parser.add_argument(
        "texts",
        nargs="*",
        help="One or more raw sentences to classify.",
    )
    parser.add_argument(
        "--transcript-file",
        type=Path,
        default=None,
        help="Optional text file containing a longer transcript to analyze.",
    )
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    analyzer = SentimentAnalyzer()

    if args.transcript_file:
        result = analyzer.predict_transcript(args.transcript_file.read_text(encoding="utf-8"))
        print(f"Overall sentiment: {result['overall_sentiment']}")
        print(f"Overall score: {result['overall_sentiment_score']:.3f}")
        print(f"Distribution: {result['sentiment_distribution']}")
        print()
        print("Most positive sentences:")
        for prediction in result["most_positive_sentences"]:
            print(f"- {prediction['text']} ({prediction['confidence']:.2%})")
        print()
        print("Most negative sentences:")
        for prediction in result["most_negative_sentences"]:
            print(f"- {prediction['text']} ({prediction['confidence']:.2%})")

    for prediction in analyzer.predict_batch(args.texts):
        print(f"Text: {prediction['text']}")
        print(
            f"Prediction: {prediction['sentiment']} "
            f"({prediction['confidence']:.2%} confidence)"
        )
        print(f"Class scores: {prediction['class_scores']}")
        print()


if __name__ == "__main__":
    main()
