"""Text preprocessing helpers for financial NLP."""

from __future__ import annotations

import re
from pathlib import Path

import nltk
import pandas as pd
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize


_NLTK_RESOURCES = {
    "tokenizers/punkt": "punkt",
    "tokenizers/punkt_tab": "punkt_tab",
    "corpora/stopwords": "stopwords",
    "corpora/wordnet": "wordnet",
    "corpora/omw-1.4": "omw-1.4",
}


def ensure_nltk_data() -> None:
    """Download NLTK data required by this module if missing."""

    for resource_path, package_name in _NLTK_RESOURCES.items():
        try:
            nltk.data.find(resource_path)
        except LookupError:
            nltk.download(package_name, quiet=True)


ensure_nltk_data()
_STOPWORDS = set(stopwords.words("english"))
_LEMMATIZER = WordNetLemmatizer()


def clean_text(text: str, remove_numbers: bool = True) -> str:
    """Lowercase text, remove special characters, and normalize whitespace."""

    text = "" if pd.isna(text) else str(text)
    text = text.lower()
    if remove_numbers:
        text = re.sub(r"\d+", " ", text)
        text = re.sub(r"[^a-z\s]", " ", text)
    else:
        text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> list[str]:
    """Split text into individual word tokens with NLTK."""

    return word_tokenize(text)


def remove_stopwords(tokens: list[str]) -> list[str]:
    """Remove common English stopwords from a token list."""

    return [token for token in tokens if token not in _STOPWORDS]


def lemmatize(tokens: list[str]) -> list[str]:
    """Reduce words to simple base forms."""

    lemmas: list[str] = []
    for token in tokens:
        noun_lemma = _LEMMATIZER.lemmatize(token, pos="n")
        verb_lemma = _LEMMATIZER.lemmatize(noun_lemma, pos="v")
        lemmas.append(verb_lemma)
    return lemmas


def preprocess_pipeline(text: str, remove_numbers: bool = True) -> str:
    """Clean, tokenize, remove stopwords, lemmatize, and rejoin text."""

    cleaned = clean_text(text, remove_numbers=remove_numbers)
    tokens = tokenize(cleaned)
    filtered_tokens = remove_stopwords(tokens)
    lemmas = lemmatize(filtered_tokens)
    return " ".join(lemmas)


def preprocess_dataframe(
    df: pd.DataFrame,
    text_column: str,
    output_column: str = "cleaned_text",
    remove_numbers: bool = True,
) -> pd.DataFrame:
    """Apply preprocessing to a DataFrame text column."""

    if text_column not in df.columns:
        raise KeyError(f"Column {text_column!r} was not found in the DataFrame.")

    result = df.copy()
    result[output_column] = result[text_column].apply(
        lambda value: preprocess_pipeline(value, remove_numbers=remove_numbers)
    )
    return result
