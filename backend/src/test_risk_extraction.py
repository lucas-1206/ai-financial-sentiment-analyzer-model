"""Smoke test for OpenAI risk extraction on a sample transcript."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.risk_extraction import (
    DATA_DIR,
    chunk_transcript,
    extract_risk_themes_chunked,
)


def main() -> None:
    transcript_path = DATA_DIR / "MSFT_Q2_2025.txt"
    transcript_text = transcript_path.read_text(encoding="utf-8")
    chunks = chunk_transcript(transcript_text)

    print(f"Transcript: {transcript_path}")
    print(f"Chunks created: {len(chunks)}")

    if not os.getenv("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set, so the live OpenAI extraction test was skipped.")
        print("Set OPENAI_API_KEY and rerun this script to call gpt-4o-mini.")
        return

    result = extract_risk_themes_chunked(
        transcript_text,
        company_name="Microsoft Corporation",
        quarter="Q2 2025",
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
