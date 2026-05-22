"""Feature engineering utilities for financial sentiment modeling."""

from __future__ import annotations

import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.model_selection import train_test_split


SENTIMENT_LABEL_MAP = {
    "negative": 0,
    "neutral": 1,
    "positive": 2,
}


def apply_tfidf_vectorization(
    df: pd.DataFrame,
    text_column: str = "cleaned_text",
    max_features: int = 5000,
    ngram_range: tuple[int, int] = (1, 2),
) -> tuple[sparse.csr_matrix, TfidfVectorizer]:
    """Vectorize preprocessed text with TF-IDF."""

    vectorizer = TfidfVectorizer(max_features=max_features, ngram_range=ngram_range)
    matrix = vectorizer.fit_transform(_text_values(df, text_column))
    return matrix, vectorizer


def apply_count_vectorization(
    df: pd.DataFrame,
    text_column: str = "cleaned_text",
    max_features: int = 5000,
    ngram_range: tuple[int, int] = (1, 2),
) -> tuple[sparse.csr_matrix, CountVectorizer]:
    """Vectorize preprocessed text with bag-of-words counts."""

    vectorizer = CountVectorizer(max_features=max_features, ngram_range=ngram_range)
    matrix = vectorizer.fit_transform(_text_values(df, text_column))
    return matrix, vectorizer


def encode_sentiment_labels(
    df: pd.DataFrame,
    label_column: str = "sentiment",
    output_column: str | None = None,
) -> pd.Series | pd.DataFrame:
    """Encode sentiment labels as positive=2, neutral=1, negative=0."""

    if label_column not in df.columns:
        raise KeyError(f"Column {label_column!r} was not found in the DataFrame.")

    labels = df[label_column].astype(str).str.lower().map(SENTIMENT_LABEL_MAP)
    if labels.isna().any():
        bad_labels = sorted(set(df.loc[labels.isna(), label_column].astype(str)))
        raise ValueError(f"Unexpected sentiment labels: {bad_labels}")

    labels = labels.astype(int)
    if output_column is None:
        return labels

    result = df.copy()
    result[output_column] = labels
    return result


def split_train_test(
    features,
    labels,
    test_size: float = 0.2,
    random_state: int = 42,
):
    """Split feature and label arrays into reproducible train/test sets."""

    return train_test_split(
        features,
        labels,
        test_size=test_size,
        random_state=random_state,
        stratify=labels,
    )


def top_tfidf_features(
    matrix: sparse.csr_matrix,
    vectorizer: TfidfVectorizer,
    top_n: int = 20,
) -> list[tuple[str, float]]:
    """Return the highest mean TF-IDF scoring features."""

    scores = matrix.mean(axis=0).A1
    feature_names = vectorizer.get_feature_names_out()
    top_indices = scores.argsort()[::-1][:top_n]
    return [(feature_names[index], float(scores[index])) for index in top_indices]


def _text_values(df: pd.DataFrame, text_column: str) -> pd.Series:
    if text_column not in df.columns:
        raise KeyError(f"Column {text_column!r} was not found in the DataFrame.")
    return df[text_column].fillna("").astype(str)
