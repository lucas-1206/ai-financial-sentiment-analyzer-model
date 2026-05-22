"""Smoke test for PhraseBank feature engineering."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.data_ingestion import DATA_DIR
from backend.src.feature_engineering import (
    apply_tfidf_vectorization,
    encode_sentiment_labels,
    split_train_test,
    top_tfidf_features,
)


def main() -> None:
    input_path = DATA_DIR / "processed_phrasebank.csv"
    if not input_path.exists():
        raise FileNotFoundError(
            f"{input_path} does not exist. Run backend/src/test_preprocessing.py first."
        )

    df = pd.read_csv(input_path)
    tfidf_matrix, vectorizer = apply_tfidf_vectorization(df)
    labels = encode_sentiment_labels(df)
    x_train, x_test, y_train, y_test = split_train_test(tfidf_matrix, labels)

    print(f"TF-IDF matrix shape: {tfidf_matrix.shape}")
    print("Top 20 TF-IDF features:")
    for feature, score in top_tfidf_features(tfidf_matrix, vectorizer, top_n=20):
        print(f"  {feature}: {score:.6f}")
    print()
    print(f"Train feature shape: {x_train.shape}")
    print(f"Test feature shape: {x_test.shape}")
    print(f"Train labels: {len(y_train)}")
    print(f"Test labels: {len(y_test)}")


if __name__ == "__main__":
    main()
