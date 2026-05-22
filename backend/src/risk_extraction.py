"""OpenAI-powered extraction of earnings-call risk themes."""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "backend" / "data"
DEFAULT_MODEL = "gpt-4o-mini"

RiskCategory = Literal[
    "regulatory",
    "supply_chain",
    "competition",
    "macroeconomic",
    "guidance_revision",
    "operational",
    "financial",
]
RiskSeverity = Literal["low", "medium", "high"]
GuidanceSignal = Literal["bullish", "bearish", "neutral"]


class RiskTheme(BaseModel):
    category: RiskCategory
    theme: str
    severity: RiskSeverity
    evidence_quotes: list[str]
    rationale: str


class ForwardGuidance(BaseModel):
    signal: GuidanceSignal
    quote: str
    explanation: str


class FinancialMetric(BaseModel):
    metric: str
    value: str
    context: str
    quote: str


class RiskExtractionResult(BaseModel):
    risk_themes: list[RiskTheme]
    forward_guidance_signals: list[ForwardGuidance]
    management_confidence_score: int
    key_financial_metrics: list[FinancialMetric]
    executive_summary: list[str]


def extract_risk_themes(
    transcript_text: str,
    company_name: str | None = None,
    quarter: str | None = None,
    model: str = DEFAULT_MODEL,
) -> dict[str, object]:
    """Extract structured risk themes from an earnings transcript with OpenAI."""

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError(
            "OPENAI_API_KEY is not set. Add it to your environment to run "
            "OpenAI risk extraction."
        )

    client = OpenAI()
    response = client.responses.parse(
        model=model,
        temperature=0.2,
        max_output_tokens=3000,
        instructions=_risk_extraction_instructions(company_name, quarter),
        input=_risk_extraction_prompt(transcript_text),
        text_format=RiskExtractionResult,
    )
    parsed = response.output_parsed
    if parsed is None:
        raise ValueError("OpenAI response did not include parsed structured output.")
    return _normalize_extraction_result(parsed.model_dump())


def extract_risk_themes_chunked(
    transcript_text: str,
    company_name: str | None = None,
    quarter: str | None = None,
    model: str = DEFAULT_MODEL,
    max_chunk_chars: int = 12000,
) -> dict[str, object]:
    """Chunk a long transcript, extract each chunk, and merge the results."""

    chunks = chunk_transcript(transcript_text, max_chunk_chars=max_chunk_chars)
    if len(chunks) == 1:
        return extract_risk_themes(chunks[0], company_name, quarter, model=model)

    chunk_results = []
    for index, chunk in enumerate(chunks, start=1):
        chunk_quarter = f"{quarter or 'unknown quarter'} chunk {index}/{len(chunks)}"
        chunk_results.append(
            extract_risk_themes(
                chunk,
                company_name=company_name,
                quarter=chunk_quarter,
                model=model,
            )
        )

    return merge_risk_extraction_results(chunk_results)


def chunk_transcript(
    transcript_text: str,
    max_chunk_chars: int = 12000,
    overlap_chars: int = 600,
) -> list[str]:
    """Split a long transcript into rough sentence/paragraph-safe chunks."""

    text = " ".join(str(transcript_text).split())
    if not text:
        return []
    if len(text) <= max_chunk_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chunk_chars, len(text))
        if end < len(text):
            split_at = max(
                text.rfind(". ", start, end),
                text.rfind("? ", start, end),
                text.rfind("! ", start, end),
                text.rfind("\n", start, end),
            )
            if split_at > start + max_chunk_chars // 2:
                end = split_at + 1

        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(0, end - overlap_chars)

    return [chunk for chunk in chunks if chunk]


def merge_risk_extraction_results(results: list[dict[str, object]]) -> dict[str, object]:
    """Merge structured outputs from multiple transcript chunks."""

    if not results:
        return _empty_result()

    themes_by_key: dict[tuple[str, str], dict[str, object]] = {}
    severity_rank = {"low": 1, "medium": 2, "high": 3}
    for result in results:
        for theme in result.get("risk_themes", []):
            key = (
                str(theme["category"]),
                str(theme["theme"]).strip().lower(),
            )
            if key not in themes_by_key:
                themes_by_key[key] = dict(theme)
                themes_by_key[key]["mentions"] = 1
                continue

            existing = themes_by_key[key]
            existing["mentions"] = int(existing.get("mentions", 1)) + 1
            existing_quotes = list(existing.get("evidence_quotes", []))
            for quote in theme.get("evidence_quotes", []):
                if quote not in existing_quotes:
                    existing_quotes.append(quote)
            existing["evidence_quotes"] = existing_quotes[:5]
            if severity_rank[str(theme["severity"])] > severity_rank[str(existing["severity"])]:
                existing["severity"] = theme["severity"]
                existing["rationale"] = theme["rationale"]

    merged_themes = sorted(
        themes_by_key.values(),
        key=lambda item: (
            severity_rank[str(item["severity"])],
            int(item.get("mentions", 1)),
        ),
        reverse=True,
    )[:5]

    guidance = _dedupe_dicts(
        item
        for result in results
        for item in result.get("forward_guidance_signals", [])
    )[:8]
    metrics = _dedupe_dicts(
        item
        for result in results
        for item in result.get("key_financial_metrics", [])
    )[:12]
    confidence_scores = [
        int(result.get("management_confidence_score", 5))
        for result in results
        if result.get("management_confidence_score") is not None
    ]
    summaries = [
        sentence
        for result in results
        for sentence in result.get("executive_summary", [])
        if str(sentence).strip()
    ]

    return _normalize_extraction_result(
        {
            "risk_themes": merged_themes,
            "forward_guidance_signals": guidance,
            "management_confidence_score": round(sum(confidence_scores) / len(confidence_scores))
            if confidence_scores
            else 5,
            "key_financial_metrics": metrics,
            "executive_summary": _merge_summary_sentences(summaries),
        }
    )


def _risk_extraction_instructions(
    company_name: str | None = None,
    quarter: str | None = None,
) -> str:
    context = []
    if company_name:
        context.append(f"Company: {company_name}")
    if quarter:
        context.append(f"Quarter/date: {quarter}")
    context_text = "\n".join(context) if context else "Company and quarter are unknown."

    return f"""
You are a financial analyst reviewing an earnings-call transcript.

{context_text}

Extract only information supported by the transcript. Return exactly:
- the top five risk themes when possible
- forward guidance signals with direct quotes
- a management confidence score from 1 to 10
- key financial metrics with surrounding context
- a three-sentence executive summary

Use these risk categories only: regulatory, supply_chain, competition,
macroeconomic, guidance_revision, operational, financial.
""".strip()


def _risk_extraction_prompt(transcript_text: str) -> str:
    return f"""
Analyze this earnings transcript section and extract structured risk information.

Transcript:
{transcript_text}
""".strip()


def _normalize_extraction_result(result: dict[str, object]) -> dict[str, object]:
    result["risk_themes"] = list(result.get("risk_themes", []))[:5]
    result["forward_guidance_signals"] = list(
        result.get("forward_guidance_signals", [])
    )
    result["key_financial_metrics"] = list(result.get("key_financial_metrics", []))

    score = int(result.get("management_confidence_score", 5))
    result["management_confidence_score"] = max(1, min(10, score))

    summary = [str(sentence).strip() for sentence in result.get("executive_summary", [])]
    summary = [sentence for sentence in summary if sentence]
    result["executive_summary"] = _merge_summary_sentences(summary)
    return result


def _merge_summary_sentences(sentences: list[str]) -> list[str]:
    if not sentences:
        return [
            "The transcript did not provide enough information for a detailed summary.",
            "Risk and guidance signals should be reviewed manually.",
            "No additional financial metric context was extracted.",
        ]
    if len(sentences) >= 3:
        return sentences[:3]
    return sentences + ["No additional summary sentence was available."] * (3 - len(sentences))


def _dedupe_dicts(items) -> list[dict[str, object]]:
    seen: set[str] = set()
    deduped: list[dict[str, object]] = []
    for item in items:
        key = json.dumps(item, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(dict(item))
    return deduped


def _empty_result() -> dict[str, object]:
    return {
        "risk_themes": [],
        "forward_guidance_signals": [],
        "management_confidence_score": 5,
        "key_financial_metrics": [],
        "executive_summary": _merge_summary_sentences([]),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract risk themes from a transcript.")
    parser.add_argument(
        "transcript_path",
        type=Path,
        help="Path to a transcript text file.",
    )
    parser.add_argument("--company", default=None, help="Optional company name.")
    parser.add_argument("--quarter", default=None, help="Optional quarter or filing date.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="OpenAI model to use.")
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    transcript_text = args.transcript_path.read_text(encoding="utf-8")
    result = extract_risk_themes_chunked(
        transcript_text,
        company_name=args.company,
        quarter=args.quarter,
        model=args.model,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
