"""Smoke test for PhraseBank preprocessing."""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.data_ingestion import DATA_DIR, load_financial_phrasebank
from backend.src.preprocessing import preprocess_dataframe


def main() -> None:
    df = load_financial_phrasebank(download_if_missing=False)
    processed_df = preprocess_dataframe(df, text_column="sentence")
    output_path = DATA_DIR / "processed_phrasebank.csv"
    processed_df.to_csv(output_path, index=False)

    print(f"Original shape: {df.shape}")
    print(f"Processed shape: {processed_df.shape}")
    print(f"Rows lost: {len(df) - len(processed_df)}")
    print()

    for index, row in processed_df.head(5).iterrows():
        print(f"Example {index + 1}")
        print(f"Original: {row['sentence']}")
        print(f"Cleaned : {row['cleaned_text']}")
        print()

    if len(df) != len(processed_df):
        raise RuntimeError("Preprocessing changed the number of rows.")

    print(f"Saved preprocessed data to {output_path}")


if __name__ == "__main__":
    main()
