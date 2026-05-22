"""Flask API for the financial sentiment and earnings risk dashboard."""

from __future__ import annotations

import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.risk_extraction import extract_risk_themes_chunked
from backend.src.sentiment import SentimentAnalyzer
from backend.src.tone_tracker import DATA_DIR, ToneTracker, compare_companies


app = Flask(__name__)
analyzer = SentimentAnalyzer()

RISK_KEYWORDS = {
    "regulatory": ["regulatory", "regulation", "compliance", "export restriction"],
    "supply_chain": ["supply", "component", "capacity", "inventory", "constraint"],
    "competition": ["competition", "competitive", "competitor", "pricing pressure"],
    "macroeconomic": ["macro", "currency", "foreign exchange", "consumer spending"],
    "guidance_revision": ["guidance", "outlook", "forecast", "expectation"],
    "operational": ["cost", "operating expense", "execution", "reliability"],
    "financial": ["margin", "profit", "revenue", "earnings", "cash flow"],
}


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat() + "Z"})


@app.route("/analyze", methods=["POST", "OPTIONS"])
def analyze():
    if request.method == "OPTIONS":
        return ("", 204)

    payload = request.get_json(silent=True) or {}
    transcript_text = str(payload.get("transcript_text") or payload.get("text") or "").strip()
    company_name = payload.get("company_name")
    quarter = payload.get("quarter")

    if not transcript_text:
        return jsonify({"error": "transcript_text is required"}), 400

    sentiment_result = analyzer.predict_transcript(transcript_text)
    risk_result = safe_risk_analysis(transcript_text, company_name=company_name, quarter=quarter)

    return jsonify(
        {
            "sentiment": sentiment_result,
            "risk_analysis": risk_result,
            "risk_themes": risk_result.get("risk_themes", []),
            "executive_summary": risk_result.get("executive_summary", []),
        }
    )


@app.route("/predict", methods=["POST", "OPTIONS"])
def predict():
    if request.method == "OPTIONS":
        return ("", 204)

    payload = request.get_json(silent=True) or {}
    text = str(payload.get("text") or "").strip()
    if not text:
        return jsonify({"error": "text is required"}), 400
    return jsonify(analyzer.predict(text))


@app.route("/companies", methods=["GET"])
def companies():
    public_companies = []
    for company in list_available_companies():
        public_companies.append(
            {
                "ticker": company["ticker"],
                "company_name": company["company_name"],
                "quarters": [
                    {"quarter": quarter["quarter"], "date": quarter["date"]}
                    for quarter in company["quarters"]
                ],
            }
        )
    return jsonify({"companies": public_companies})


@app.route("/company/<ticker>/sentiment", methods=["GET"])
def company_sentiment(ticker: str):
    company = get_company_record(ticker)
    if not company:
        return jsonify({"error": f"No transcripts found for ticker {ticker.upper()}"}), 404

    tracker = ToneTracker(company["company_name"], company["transcript_paths"], analyzer=analyzer)
    results = tracker.run()
    history = dataframe_records(results.drop(columns=["source_path"], errors="ignore"))
    latest_path = company["transcript_paths"][-1]
    latest_metadata, latest_transcript = read_transcript(latest_path)
    latest_sentiment = analyzer.predict_transcript(latest_transcript)
    return jsonify(
        {
            "company": company["company_name"],
            "ticker": company["ticker"],
            "summary": tracker.summary(),
            "history": history,
            "latest": {
                "quarter": latest_metadata.get("quarter", latest_path.stem),
                "date": latest_metadata.get("date", ""),
                "sentiment": latest_sentiment,
            },
        }
    )


@app.route("/company/<ticker>/risks", methods=["GET"])
def company_risks(ticker: str):
    company = get_company_record(ticker)
    if not company:
        return jsonify({"error": f"No transcripts found for ticker {ticker.upper()}"}), 404

    latest_path = company["transcript_paths"][-1]
    metadata, transcript_text = read_transcript(latest_path)
    risk_result = safe_risk_analysis(
        transcript_text,
        company_name=company["company_name"],
        quarter=metadata.get("quarter", latest_path.stem),
    )
    return jsonify(
        {
            "company": company["company_name"],
            "ticker": company["ticker"],
            "quarter": metadata.get("quarter", latest_path.stem),
            "risk_analysis": risk_result,
            "risk_themes": risk_result.get("risk_themes", []),
            "executive_summary": risk_result.get("executive_summary", []),
        }
    )


@app.route("/compare", methods=["GET"])
def compare():
    raw_companies = request.args.get("companies", "")
    tickers = [ticker.strip().upper() for ticker in raw_companies.split(",") if ticker.strip()]
    if len(tickers) != 2:
        return jsonify({"error": "Provide exactly two tickers, e.g. /compare?companies=AAPL,MSFT"}), 400

    company_records = [get_company_record(ticker) for ticker in tickers]
    if any(record is None for record in company_records):
        missing = [ticker for ticker, record in zip(tickers, company_records) if record is None]
        return jsonify({"error": f"No transcripts found for: {', '.join(missing)}"}), 404

    trackers = [
        ToneTracker(record["company_name"], record["transcript_paths"], analyzer=analyzer)
        for record in company_records
        if record is not None
    ]
    comparison = compare_companies(trackers[0], trackers[1])
    return jsonify(
        {
            "companies": [
                {"ticker": record["ticker"], "company_name": record["company_name"]}
                for record in company_records
                if record is not None
            ],
            "comparison": dataframe_records(comparison),
        }
    )


def safe_risk_analysis(
    transcript_text: str,
    company_name: str | None = None,
    quarter: str | None = None,
) -> dict[str, Any]:
    """Use OpenAI risk extraction when available, otherwise a local fallback."""

    if os.getenv("OPENAI_API_KEY"):
        try:
            result = extract_risk_themes_chunked(
                transcript_text,
                company_name=company_name,
                quarter=quarter,
            )
            result["source"] = "openai:gpt-4o-mini"
            result["available"] = True
            return result
        except Exception as exc:  # noqa: BLE001 - API should return structured errors.
            fallback = local_risk_fallback(transcript_text)
            fallback["source"] = "local_fallback_after_openai_error"
            fallback["available"] = False
            fallback["error"] = str(exc)
            return fallback

    fallback = local_risk_fallback(transcript_text)
    fallback["source"] = "local_fallback_no_api_key"
    fallback["available"] = False
    fallback["error"] = "OPENAI_API_KEY is not set; using local keyword fallback."
    return fallback


def local_risk_fallback(transcript_text: str) -> dict[str, Any]:
    sentences = split_sentences(transcript_text)
    lower_sentences = [(sentence, sentence.lower()) for sentence in sentences]
    category_hits: dict[str, list[str]] = defaultdict(list)

    for sentence, lower_sentence in lower_sentences:
        for category, keywords in RISK_KEYWORDS.items():
            if any(keyword in lower_sentence for keyword in keywords):
                category_hits[category].append(sentence)

    risk_themes = []
    for category, hits in sorted(category_hits.items(), key=lambda item: len(item[1]), reverse=True):
        risk_themes.append(
            {
                "category": category,
                "theme": category.replace("_", " ").title(),
                "severity": "medium" if len(hits) > 1 else "low",
                "evidence_quotes": hits[:2],
                "rationale": f"Detected {len(hits)} sentence(s) mentioning {category.replace('_', ' ')} indicators.",
                "mentions": len(hits),
            }
        )

    guidance_sentences = [
        sentence
        for sentence, lower_sentence in lower_sentences
        if any(word in lower_sentence for word in ["guidance", "outlook", "expect", "forecast"])
    ]
    metric_sentences = [
        sentence
        for sentence, lower_sentence in lower_sentences
        if any(word in lower_sentence for word in ["revenue", "profit", "margin", "sales", "earnings"])
    ]
    metrics = []
    for sentence in metric_sentences[:6]:
        metrics.append(
            {
                "metric": infer_metric_name(sentence),
                "value": infer_metric_value(sentence),
                "context": sentence,
                "quote": sentence,
            }
        )

    confidence_score = 6
    if any("strong" in sentence.lower() or "record" in sentence.lower() for sentence in sentences):
        confidence_score += 1
    if any("cautious" in sentence.lower() or "uncertainty" in sentence.lower() for sentence in sentences):
        confidence_score -= 1

    return {
        "risk_themes": risk_themes[:5],
        "forward_guidance_signals": [
            {
                "signal": infer_guidance_signal(sentence),
                "quote": sentence,
                "explanation": "Local keyword fallback identified this as guidance-related language.",
            }
            for sentence in guidance_sentences[:5]
        ],
        "management_confidence_score": max(1, min(10, confidence_score)),
        "key_financial_metrics": metrics,
        "executive_summary": fallback_summary(sentences),
    }


def list_available_companies() -> list[dict[str, Any]]:
    companies_by_ticker: dict[str, dict[str, Any]] = {}
    for path in sorted(DATA_DIR.glob("*_Q*_*.txt"), key=lambda item: item.name):
        metadata, _ = read_transcript(path)
        ticker = metadata.get("ticker") or path.name.split("_", 1)[0]
        ticker = ticker.upper()
        record = companies_by_ticker.setdefault(
            ticker,
            {
                "ticker": ticker,
                "company_name": metadata.get("company_name", ticker),
                "quarters": [],
                "transcript_paths": [],
            },
        )
        record["quarters"].append(
            {
                "quarter": metadata.get("quarter", path.stem),
                "date": metadata.get("date", ""),
                "path": str(path),
            }
        )
        record["transcript_paths"].append(path)

    for record in companies_by_ticker.values():
        sorted_pairs = sorted(
            zip(record["quarters"], record["transcript_paths"]),
            key=lambda pair: quarter_sort_key(pair[0]["quarter"]),
        )
        record["quarters"] = [pair[0] for pair in sorted_pairs]
        record["transcript_paths"] = [pair[1] for pair in sorted_pairs]

    return sorted(companies_by_ticker.values(), key=lambda item: item["ticker"])


def get_company_record(ticker: str) -> dict[str, Any] | None:
    ticker = ticker.upper()
    for company in list_available_companies():
        if company["ticker"] == ticker:
            return company
    return None


def read_transcript(path: Path) -> tuple[dict[str, str], str]:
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


def dataframe_records(df) -> list[dict[str, Any]]:
    return df.where(df.notna(), None).to_dict(orient="records")


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", str(text)).strip()
    if not text:
        return []
    return [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", text) if sentence.strip()]


def fallback_summary(sentences: list[str]) -> list[str]:
    if not sentences:
        return [
            "No transcript text was available for summary.",
            "No risks or guidance signals could be reviewed.",
            "Add transcript text to generate analysis.",
        ]
    summary = sentences[:3]
    while len(summary) < 3:
        summary.append("No additional transcript context was available.")
    return summary


def infer_guidance_signal(sentence: str) -> str:
    lower = sentence.lower()
    if any(word in lower for word in ["strong", "growth", "improve", "raise", "constructive"]):
        return "bullish"
    if any(word in lower for word in ["cautious", "weaker", "decline", "pressure", "uncertainty"]):
        return "bearish"
    return "neutral"


def infer_metric_name(sentence: str) -> str:
    lower = sentence.lower()
    for metric in ["revenue", "profit", "margin", "sales", "earnings"]:
        if metric in lower:
            return metric
    return "financial metric"


def infer_metric_value(sentence: str) -> str:
    match = re.search(r"[-+]?\d+(?:\.\d+)?\s*%|\$?\d+(?:\.\d+)?\s*(?:million|billion|mn|bn)?", sentence, re.I)
    return match.group(0) if match else "not specified"


def quarter_sort_key(quarter: str) -> tuple[int, int, str]:
    match = re.search(r"Q([1-4])[\s_-]*(\d{4})", str(quarter), re.I)
    if match:
        return (int(match.group(2)), int(match.group(1)), str(quarter))
    return (0, 0, str(quarter))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
