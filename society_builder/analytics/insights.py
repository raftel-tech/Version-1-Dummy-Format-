from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

DATA_DIR = Path("data")


@dataclass
class Record:
    source: str
    text: str
    timestamp: Optional[datetime]
    hashtags: List[str]
    url: Optional[str] = None


KEYWORD_CATEGORIES: Dict[str, Sequence[str]] = {
    "Funding & Capital": (
        "funding",
        "fundraise",
        "raise",
        "valuation",
        "investment",
        "investor",
        "venture",
        "seed",
        "series",
        "equity",
        "capital",
    ),
    "D2C & Brands": (
        "d2c",
        "brand",
        "customer",
        "consumer",
        "retail",
        "product",
        "catalog",
        "marketing",
        "distribution",
    ),
    "Founder Journey": (
        "founder",
        "entrepreneur",
        "team",
        "culture",
        "hiring",
        "story",
        "journey",
        "mindset",
        "mistake",
        "lesson",
    ),
    "Market & Growth": (
        "market",
        "growth",
        "revenue",
        "scale",
        "gmv",
        "unit economics",
        "profit",
        "trend",
        "opportunity",
        "demand",
    ),
    "Tech & Innovation": (
        "technology",
        "ai",
        "software",
        "platform",
        "innovation",
        "productivity",
        "automation",
        "tech",
        "saas",
    ),
}


def _load_json(path: Path) -> Iterable[Dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _parse_timestamp(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        if value.endswith("Z"):
            value = value.replace("Z", "+00:00")
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _normalize_rag_dataset(payload: Iterable[Dict]) -> List[Record]:
    records: List[Record] = []
    for item in payload:
        if item.get("type") != "post":
            continue
        metadata = item.get("metadata", {})
        records.append(
            Record(
                source="rag_dataset",
                text=item.get("text", ""),
                timestamp=_parse_timestamp(metadata.get("timestamp")),
                hashtags=[h.lstrip("#").lower() for h in metadata.get("hashtags", [])],
                url=metadata.get("url"),
            )
        )
    return records


def _normalize_reel_dataset(payload: Iterable[Dict]) -> List[Record]:
    records: List[Record] = []
    for item in payload:
        description = item.get("description") or item.get("transcribed_data") or ""
        hashtags = [tag.lstrip("#").lower() for tag in item.get("hashtags", [])]
        records.append(
            Record(
                source="anurag_reels",
                text=description,
                timestamp=_parse_timestamp(item.get("timestamp")),
                hashtags=hashtags,
                url=item.get("reel_url"),
            )
        )
    return records


@lru_cache(maxsize=1)
def load_records() -> List[Record]:
    records: List[Record] = []
    rag_path = DATA_DIR / "rag_dataset.json"
    anurag_path = DATA_DIR / "Anurag_Trivedi.json"

    records.extend(_normalize_rag_dataset(_load_json(rag_path)))
    records.extend(_normalize_reel_dataset(_load_json(anurag_path)))

    return [record for record in records if record.text]


def get_dashboard_snapshot() -> Dict:
    records = load_records()
    if not records:
        return {
            "total_records": 0,
            "sources": {},
            "timeframe": {},
            "top_hashtags": [],
            "keyword_focus": [],
            "monthly_activity": [],
        }

    source_counts = Counter(record.source for record in records)
    hashtags = Counter(tag for record in records for tag in record.hashtags if tag)

    timestamps = [record.timestamp for record in records if record.timestamp]
    earliest = min(timestamps) if timestamps else None
    latest = max(timestamps) if timestamps else None

    monthly_counts: Dict[str, int] = defaultdict(int)
    for record in records:
        if record.timestamp:
            key = record.timestamp.strftime("%Y-%m")
            monthly_counts[key] += 1

    keyword_counts = Counter()
    for record in records:
        text = record.text.lower()
        for category, keywords in KEYWORD_CATEGORIES.items():
            if any(keyword in text for keyword in keywords):
                keyword_counts[category] += 1

    return {
        "total_records": len(records),
        "sources": dict(source_counts),
        "timeframe": {
            "start": earliest.isoformat() if earliest else None,
            "end": latest.isoformat() if latest else None,
        },
        "top_hashtags": hashtags.most_common(15),
        "keyword_focus": keyword_counts.most_common(),
        "monthly_activity": sorted(
            [{"month": month, "count": count} for month, count in monthly_counts.items()],
            key=lambda item: item["month"],
        ),
    }


def get_sentiment_summary() -> Dict:
    records = load_records()
    analyzer = SentimentIntensityAnalyzer()

    sentiment_buckets = {"positive": 0, "neutral": 0, "negative": 0}
    timeline: Dict[str, List[float]] = defaultdict(list)
    highlights: Dict[str, Tuple[Optional[Record], float]] = {
        "positive": (None, -1.0),
        "negative": (None, 1.0),
    }

    for record in records:
        score = analyzer.polarity_scores(record.text)
        compound = score["compound"]
        if compound >= 0.2:
            sentiment_buckets["positive"] += 1
            if compound > highlights["positive"][1]:
                highlights["positive"] = (record, compound)
        elif compound <= -0.2:
            sentiment_buckets["negative"] += 1
            if compound < highlights["negative"][1]:
                highlights["negative"] = (record, compound)
        else:
            sentiment_buckets["neutral"] += 1

        if record.timestamp:
            month_key = record.timestamp.strftime("%Y-%m")
            timeline[month_key].append(compound)

    timeline_series = []
    for month in sorted(timeline.keys()):
        buckets = timeline[month]
        if buckets:
            timeline_series.append(
                {
                    "month": month,
                    "avg_compound": round(sum(buckets) / len(buckets), 4),
                    "samples": len(buckets),
                }
            )

    def _format_highlight(kind: str) -> Dict:
        record, score = highlights[kind]
        if not record:
            return {}
        preview = record.text.strip().replace("\n", " ")
        if len(preview) > 240:
            preview = preview[:237] + "..."
        return {
            "score": round(score, 3),
            "text": preview,
            "url": record.url,
            "timestamp": record.timestamp.isoformat() if record.timestamp else None,
        }

    total = sum(sentiment_buckets.values()) or 1
    sentiment_percentages = {
        label: round((count / total) * 100, 2) for label, count in sentiment_buckets.items()
    }

    return {
        "totals": sentiment_buckets,
        "percentages": sentiment_percentages,
        "timeline": timeline_series,
        "highlights": {
            "positive": _format_highlight("positive"),
            "negative": _format_highlight("negative"),
        },
    }


def get_trend_matrix() -> Dict:
    records = load_records()
    months = sorted(
        {record.timestamp.strftime("%Y-%m") for record in records if record.timestamp}
    )
    categories = list(KEYWORD_CATEGORIES.keys())

    matrix: Dict[Tuple[str, str], int] = defaultdict(int)
    hashtag_counter = Counter(tag for record in records for tag in record.hashtags if tag)

    for record in records:
        if not record.timestamp:
            continue
        month_key = record.timestamp.strftime("%Y-%m")
        text = record.text.lower()
        matched = False
        for category, keywords in KEYWORD_CATEGORIES.items():
            if any(keyword in text for keyword in keywords):
                matrix[(month_key, category)] += 1
                matched = True
        if not matched:
            matrix[(month_key, "Other Themes")] += 1

    if "Other Themes" not in categories:
        categories.append("Other Themes")

    surface_data = [
        {
            "month": month,
            "category": category,
            "value": matrix.get((month, category), 0),
        }
        for month in months
        for category in categories
    ]

    top_topics = hashtag_counter.most_common(10)

    return {
        "months": months,
        "categories": categories,
        "surface": surface_data,
        "top_topics": top_topics,
    }

