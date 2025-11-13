from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import pandas as pd
from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline

from society_builder.rag.loader import RAGIndexManager
from society_builder.utils.clients import SerperClient, cached_call, configure_llamaindex_defaults
from society_builder.utils.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SentimentResult:
    label: str
    score: float
    text: str
    source: str


class SentimentEngine:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._tokenizer = AutoTokenizer.from_pretrained(self._settings.huggingface_model)
        self._model = AutoModelForSequenceClassification.from_pretrained(self._settings.huggingface_model)
        self._pipeline = pipeline("sentiment-analysis", model=self._model, tokenizer=self._tokenizer, device=-1)

    def analyze(self, texts: List[Tuple[str, str]]) -> List[SentimentResult]:
        if not texts:
            return []
        payload = [text for text, _ in texts]
        outputs = self._pipeline(payload, truncation=True)
        results = []
        for output, (text, source) in zip(outputs, texts):
            results.append(
                SentimentResult(
                    label=output["label"],
                    score=output["score"],
                    text=text,
                    source=source,
                )
            )
        return results


class TrendAnalyzer:
    def __init__(self, namespace: str = "global_trends"):
        configure_llamaindex_defaults()
        self._index_manager = RAGIndexManager(namespace=namespace)
        self._sentiment = SentimentEngine()
        self._serper = SerperClient()

    def trending_topics(self, query: str, refresh: bool = False) -> Dict:
        internal_result = self._index_manager.query(query)
        # query() now returns a dict with "answer" and "sources" keys
        internal_sources = internal_result.get("sources", [])
        web = self._query_web(query, refresh=refresh)
        sentiment_inputs = [
            (snippet, item.get("source", "web"))
            for item in web
            if (snippet := item.get("snippet") or item.get("title"))
        ]
        sentiment = self._sentiment.analyze(sentiment_inputs)
        df_sentiment = pd.DataFrame([result.__dict__ for result in sentiment])
        topic_summary = {
            "internal_records": len(internal_sources),
            "web_records": len(web),
            "sentiment": df_sentiment,
        }
        return topic_summary

    def _query_web(self, query: str, refresh: bool = False) -> List[Dict]:
        cache_key = f"trend-serper:{query}"
        if refresh:
            cache_key += ":refresh"
        return cached_call(cache_key, ttl=900, loader=lambda: self._normalize(self._serper.search(query)))

    def _normalize(self, payload: Dict) -> List[Dict]:
        organic = payload.get("news", []) or payload.get("organic", [])
        results = []
        for item in organic:
            results.append(
                {
                    "title": item.get("title"),
                    "link": item.get("link"),
                    "snippet": item.get("snippet"),
                    "date": item.get("date") or item.get("time"),
                    "source": item.get("source", "web"),
                }
            )
        return results

