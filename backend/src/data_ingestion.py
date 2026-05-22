"""Data ingestion utilities for financial sentiment and earnings risk analysis.

The Financial PhraseBank loader supports both a local CSV and the original
``sentence@label`` text format used by the Malo et al. dataset mirrors.

SEC EDGAR does not provide a clean earnings-call-transcript API. The EDGAR
helper below resolves a ticker to CIK, searches filings on a filing date, and
downloads the primary filing document as a best-effort source for transcript-
like text. For model development, use ``load_sample_transcripts`` with the
sample transcript files in ``backend/data``.
"""

from __future__ import annotations

import csv
import html
import os
import re
import argparse
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable

import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "backend" / "data"
PHRASEBANK_CSV = DATA_DIR / "financial_phrasebank.csv"
PHRASEBANK_RAW = DATA_DIR / "Sentences_50Agree.txt"
PHRASEBANK_RAW_URL = (
    "https://raw.githubusercontent.com/"
    "jonas-peschel/sentiment-analysis-financial-phrase-bank/main/"
    "FinancialPhraseBank-v1.0/Sentences_50Agree.txt"
)
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}"
DEFAULT_SEC_USER_AGENT = (
    "AI Financial Sentiment Earnings Risk Analyzer "
    "research@example.com"
)


@dataclass(frozen=True)
class Transcript:
    """Parsed transcript sections from a local text file."""

    company_name: str
    ticker: str
    date: str
    quarter: str
    prepared_remarks: str
    qa: str
    source_path: Path


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _normalize_filing_date(filing_date: str | date | datetime) -> str:
    if isinstance(filing_date, datetime):
        return filing_date.date().isoformat()
    if isinstance(filing_date, date):
        return filing_date.isoformat()
    return datetime.strptime(filing_date, "%Y-%m-%d").date().isoformat()


def _sec_headers(user_agent: str | None = None) -> dict[str, str]:
    return {
        "User-Agent": user_agent
        or os.getenv("SEC_USER_AGENT")
        or DEFAULT_SEC_USER_AGENT,
        "Accept-Encoding": "gzip, deflate",
        "Accept": "application/json,text/html,text/plain,*/*",
    }


def download_financial_phrasebank(
    destination: str | Path = PHRASEBANK_RAW,
    source_url: str = PHRASEBANK_RAW_URL,
    timeout: int = 30,
) -> Path:
    """Download the 50% agreement Financial PhraseBank raw text file.

    Returns the downloaded path. The raw file uses ``sentence@sentiment`` rows.
    """

    _ensure_data_dir()
    destination = Path(destination)
    response = requests.get(source_url, timeout=timeout)
    response.raise_for_status()
    destination.write_bytes(response.content)
    return destination


def convert_phrasebank_txt_to_csv(
    raw_path: str | Path = PHRASEBANK_RAW,
    csv_path: str | Path = PHRASEBANK_CSV,
) -> Path:
    """Convert a Financial PhraseBank ``sentence@label`` file to CSV."""

    raw_path = Path(raw_path)
    csv_path = Path(csv_path)
    rows: list[dict[str, str]] = []

    with raw_path.open("r", encoding="latin-1") as source:
        for line_number, line in enumerate(source, start=1):
            line = line.strip()
            if not line:
                continue
            if "@" not in line:
                raise ValueError(
                    f"Could not parse PhraseBank line {line_number}: missing '@'."
                )
            sentence, sentiment = line.rsplit("@", 1)
            rows.append(
                {
                    "sentence": sentence.strip(),
                    "sentiment": sentiment.strip().lower(),
                    "source": "financial_phrasebank",
                }
            )

    with csv_path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=["sentence", "sentiment", "source"])
        writer.writeheader()
        writer.writerows(rows)

    return csv_path


def load_financial_phrasebank(
    csv_path: str | Path | None = None,
    raw_path: str | Path | None = None,
    download_if_missing: bool = True,
) -> pd.DataFrame:
    """Load the Financial PhraseBank dataset into a pandas DataFrame.

    Args:
        csv_path: Optional local CSV path. Expected columns are ``sentence`` and
            ``sentiment`` or a recognizable equivalent.
        raw_path: Optional local ``sentence@label`` text file path.
        download_if_missing: Download the public raw mirror if no local file
            exists.

    Returns:
        DataFrame with normalized ``sentence`` and ``sentiment`` columns.
    """

    csv_path = Path(csv_path) if csv_path else PHRASEBANK_CSV
    raw_path = Path(raw_path) if raw_path else PHRASEBANK_RAW

    if csv_path.exists():
        df = pd.read_csv(csv_path)
    else:
        if not raw_path.exists() and download_if_missing:
            download_financial_phrasebank(raw_path)
        if raw_path.exists():
            convert_phrasebank_txt_to_csv(raw_path, csv_path)
            df = pd.read_csv(csv_path)
        else:
            raise FileNotFoundError(
                "Financial PhraseBank data was not found. Provide csv_path or "
                f"place a CSV at {PHRASEBANK_CSV}."
            )

    df = _normalize_phrasebank_columns(df)
    allowed = {"negative", "neutral", "positive"}
    unexpected = sorted(set(df["sentiment"]) - allowed)
    if unexpected:
        raise ValueError(f"Unexpected sentiment labels: {unexpected}")
    return df


def _normalize_phrasebank_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized_columns = {column.lower().strip(): column for column in df.columns}
    sentence_column = (
        normalized_columns.get("sentence")
        or normalized_columns.get("text")
        or normalized_columns.get("headline")
    )
    sentiment_column = (
        normalized_columns.get("sentiment")
        or normalized_columns.get("label")
        or normalized_columns.get("labels")
    )

    if not sentence_column or not sentiment_column:
        raise ValueError(
            "PhraseBank CSV must include sentence/text/headline and "
            "sentiment/label columns."
        )

    result = df[[sentence_column, sentiment_column]].copy()
    result.columns = ["sentence", "sentiment"]
    result["sentence"] = result["sentence"].astype(str).str.strip()
    result["sentiment"] = result["sentiment"].astype(str).str.strip().str.lower()
    source_column = normalized_columns.get("source")
    if source_column:
        result["source"] = df[source_column].astype(str).str.strip()
    else:
        result["source"] = "financial_phrasebank"
    result = result[result["sentence"].ne("")].drop_duplicates().reset_index(drop=True)
    return result


def resolve_ticker_to_cik(ticker: str, user_agent: str | None = None) -> tuple[str, str]:
    """Resolve a stock ticker to a zero-padded SEC CIK and company name."""

    response = requests.get(
        SEC_TICKERS_URL,
        headers=_sec_headers(user_agent),
        timeout=30,
    )
    response.raise_for_status()
    ticker = ticker.upper().strip()

    for record in response.json().values():
        if record.get("ticker", "").upper() == ticker:
            cik = str(record["cik_str"]).zfill(10)
            return cik, record["title"]

    raise LookupError(f"Ticker {ticker!r} was not found in the SEC ticker map.")


def fetch_earnings_call_transcript_from_sec(
    ticker: str,
    filing_date: str | date | datetime,
    form_types: Iterable[str] = ("8-K", "10-Q", "10-K"),
    user_agent: str | None = None,
) -> dict[str, str | None]:
    """Fetch transcript-like filing text from SEC EDGAR for a ticker/date.

    EDGAR filings are not a transcript feed. This function retrieves the primary
    document for a matching filing date and returns best-effort extracted text
    plus prepared remarks and Q&A sections if those headings exist.
    """

    normalized_date = _normalize_filing_date(filing_date)
    cik, company_name = resolve_ticker_to_cik(ticker, user_agent=user_agent)
    submissions_response = requests.get(
        SEC_SUBMISSIONS_URL.format(cik=cik),
        headers=_sec_headers(user_agent),
        timeout=30,
    )
    submissions_response.raise_for_status()
    recent = submissions_response.json()["filings"]["recent"]
    form_set = {form_type.upper() for form_type in form_types}

    for index, filed_at in enumerate(recent.get("filingDate", [])):
        form = recent["form"][index].upper()
        if filed_at != normalized_date or form not in form_set:
            continue

        accession = recent["accessionNumber"][index]
        accession_no_dashes = accession.replace("-", "")
        primary_document = recent["primaryDocument"][index]
        document_url = SEC_ARCHIVE_URL.format(
            cik=str(int(cik)),
            accession=accession_no_dashes,
            document=primary_document,
        )
        document_response = requests.get(
            document_url,
            headers=_sec_headers(user_agent),
            timeout=30,
        )
        document_response.raise_for_status()
        text = _html_to_text(document_response.text)
        sections = _extract_transcript_sections(text)

        return {
            "company_name": company_name,
            "ticker": ticker.upper(),
            "filing_date": normalized_date,
            "form": form,
            "accession_number": accession,
            "document_url": document_url,
            "text": text,
            "prepared_remarks": sections.get("prepared_remarks"),
            "qa": sections.get("qa"),
        }

    raise FileNotFoundError(
        f"No matching SEC filing found for {ticker.upper()} on {normalized_date} "
        f"with forms {sorted(form_set)}."
    )


def _html_to_text(content: str) -> str:
    content = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", content)
    content = re.sub(r"(?is)<br\s*/?>|</p>|</div>|</tr>|</h[1-6]>", "\n", content)
    content = re.sub(r"(?is)<[^>]+>", " ", content)
    content = html.unescape(content)
    content = re.sub(r"[ \t]+", " ", content)
    content = re.sub(r"\n\s*\n+", "\n\n", content)
    return content.strip()


def _extract_transcript_sections(text: str) -> dict[str, str | None]:
    prepared_patterns = [
        r"prepared remarks?",
        r"management discussion",
        r"company participants",
    ]
    qa_patterns = [
        r"question(?:s)? and answer(?:s)?",
        r"\bq\s*&\s*a\b",
        r"question-and-answer",
    ]

    prepared_start = _first_heading_index(text, prepared_patterns)
    qa_start = _first_heading_index(text, qa_patterns)

    prepared = None
    qa = None
    if prepared_start is not None and qa_start is not None and prepared_start < qa_start:
        prepared = text[prepared_start:qa_start].strip()
        qa = text[qa_start:].strip()
    elif prepared_start is not None:
        prepared = text[prepared_start:].strip()
    elif qa_start is not None:
        qa = text[qa_start:].strip()

    return {"prepared_remarks": prepared, "qa": qa}


def _first_heading_index(text: str, patterns: Iterable[str]) -> int | None:
    matches = [
        match.start()
        for pattern in patterns
        if (match := re.search(pattern, text, flags=re.IGNORECASE))
    ]
    return min(matches) if matches else None


def load_sample_transcripts(data_dir: str | Path = DATA_DIR) -> list[Transcript]:
    """Load local sample earnings transcripts from text files."""

    data_dir = Path(data_dir)
    transcripts: list[Transcript] = []

    for path in sorted(data_dir.glob("*_Q*_*.txt")):
        text = path.read_text(encoding="utf-8")
        metadata, body = _split_front_matter(text)
        sections = _extract_marked_sections(body)
        transcripts.append(
            Transcript(
                company_name=metadata.get("company_name", ""),
                ticker=metadata.get("ticker", ""),
                date=metadata.get("date", ""),
                quarter=metadata.get("quarter", ""),
                prepared_remarks=sections.get("prepared_remarks", ""),
                qa=sections.get("qa", ""),
                source_path=path,
            )
        )

    return transcripts


def _split_front_matter(text: str) -> tuple[dict[str, str], str]:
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


def _extract_marked_sections(text: str) -> dict[str, str]:
    prepared_match = re.search(
        r"(?is)prepared remarks\s*(.*?)(?:\n\s*q&a\s*|\n\s*questions and answers\s*)",
        text,
    )
    qa_match = re.search(r"(?is)(?:\n\s*q&a\s*|\n\s*questions and answers\s*)(.*)", text)
    return {
        "prepared_remarks": prepared_match.group(1).strip() if prepared_match else "",
        "qa": qa_match.group(1).strip() if qa_match else "",
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Load Phase 1 financial datasets.")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=None,
        help="Optional local Financial PhraseBank CSV path.",
    )
    parser.add_argument(
        "--raw-path",
        type=Path,
        default=None,
        help="Optional local sentence@label PhraseBank text path.",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Disable automatic PhraseBank download when local files are missing.",
    )
    return parser


if __name__ == "__main__":
    args = _build_arg_parser().parse_args()
    phrasebank = load_financial_phrasebank(
        csv_path=args.csv_path,
        raw_path=args.raw_path,
        download_if_missing=not args.no_download,
    )
    transcripts = load_sample_transcripts()
    print(f"Loaded Financial PhraseBank rows: {len(phrasebank):,}")
    print(f"Loaded sample transcripts: {len(transcripts):,}")
