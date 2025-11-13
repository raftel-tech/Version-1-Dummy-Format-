from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

from llama_index.core import VectorStoreIndex



from society_builder.rag.loader import RAGIndexManager
from society_builder.utils.clients import SerperClient, cached_call, configure_llamaindex_defaults, get_openai_client
from society_builder.utils.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class HybridResult:
    answer: str
    internal_sources: List[Dict]
    web_sources: List[Dict]
    citations: List[Dict]
    mode: str


class HybridRAGEngine:
    def __init__(self, namespace: str = "global"):
        self._settings = get_settings()
        configure_llamaindex_defaults()
        self._index_manager = RAGIndexManager(namespace=namespace)
        self._serper = SerperClient()
        self._client = get_openai_client()

    def answer(self, query: str, refresh_web: bool = False) -> HybridResult:
        internal_ratio = self._settings.default_internal_ratio
        internal_result = self._query_internal(query)

        internal_sources = internal_result["sources"]
        answer_text = internal_result["answer"]
        need_external = len(internal_sources) == 0 or internal_ratio < 1.0

        web_sources: List[Dict] = []
        if need_external:
            web_sources = self._query_web(query, refresh=refresh_web)

        blended_answer = self._blend_answer(query, answer_text, internal_sources, web_sources)
        mode = "hybrid" if web_sources else "internal"

        citations = self._build_citations(internal_sources, web_sources)
        return HybridResult(
            answer=blended_answer,
            internal_sources=internal_sources,
            web_sources=web_sources,
            citations=citations,
            mode=mode,
        )

    def _query_internal(self, query: str) -> Dict:
        logger.debug("Querying internal RAG for query=%s", query)
        result = self._index_manager.query(query)
        # query() now returns a dict with "answer" and "sources" keys
        return result

    def _query_web(self, query: str, refresh: bool = False) -> List[Dict]:
        logger.debug("Querying web search for query=%s refresh=%s", query, refresh)
        cache_key = f"serper:{query}"
        if refresh:
            cache_key += ":refresh"
        return cached_call(cache_key, ttl=3600, loader=lambda: self._normalize_serper(self._serper.search(query)))

    def _normalize_serper(self, payload: Dict) -> List[Dict]:
        results = []
        organic = payload.get("organic", [])
        for item in organic[:5]:
            results.append(
                {
                    "title": item.get("title"),
                    "link": item.get("link"),
                    "snippet": item.get("snippet"),
                    "source": "web",
                }
            )
        return results

    def _blend_answer(self, query: str, internal_answer: str, internal_sources: List[Dict], web_sources: List[Dict]) -> str:
        prompt = self._build_blend_prompt(query, internal_answer, internal_sources, web_sources)
        logger.debug("Blending answer for query=%s mode=%s", query, "hybrid" if web_sources else "internal")
        response = self._client.responses.create(
            model="gpt-3.5-turbo",
            input=prompt,
            temperature=0.3,
            max_output_tokens=600,
        )
        return response.output_text

    def _build_blend_prompt(
        self,
        query: str,
        internal_answer: str,
        internal_sources: List[Dict],
        web_sources: List[Dict],
    ) -> str:
        # Build internal sources with URLs (reel_url, post_url, profile_url)
        internal_section = "\n".join(
            f"- [Internal] {source.get('text')[:250]}\n"
            f"  📍 Reel: {source.get('metadata', {}).get('reel_url', 'N/A')}\n"
            f"  👤 Profile: {source.get('metadata', {}).get('profile_url', 'N/A')}\n"
            f"  📊 Creator: {source.get('metadata', {}).get('creator', 'Unknown')}"
            for source in internal_sources
        )
        web_section = "\n".join(
            f"- [Web] {source.get('title')} ({source.get('link')}): {source.get('snippet')}"
            for source in web_sources
        )
        instructions = (
            "You are Anurag Trivedi's AI assistant analyzing Indian startup ecosystem content. "
            "Use 70% internal content from Anurag's transcribed Instagram reels and 30% web sources. "
            "The transcribed_data contains Anurag's actual spoken content from videos - this is the CORE knowledge base. "
            "IMPORTANT: Always include URLs (Reel URLs and Profile URLs) when citing internal sources. "
            "Format URLs as clickable links in markdown."
        )
        prompt = (
            f"{instructions}\n\n"
            f"User question: {query}\n\n"
            f"Internal Evidence (from Anurag's content):\n{internal_section or '- none'}\n\n"
            f"Web Evidence:\n{web_section or '- none'}\n\n"
            f"Draft answer (internal): {internal_answer}\n\n"
            "Produce a detailed answer with:\n"
            "1. Main answer (2-3 sentences)\n"
            "2. Key Takeaways (bullet points)\n"
            "3. Data Highlights with URLs\n"
            "4. Sources with clickable links - ALWAYS include reel URLs and profile URLs for internal sources"
        )
        return prompt

    def _build_citations(self, internal_sources: List[Dict], web_sources: List[Dict]) -> List[Dict]:
        citations = []
        for source in internal_sources:
            metadata = source.get("metadata", {})
            citations.append(
                {
                    "label": f"Reel by {metadata.get('creator', 'Anurag Trivedi')}",
                    "type": "internal",
                    "metadata": metadata,
                    "reel_url": metadata.get("reel_url") or metadata.get("video_url") or metadata.get("post_url"),
                    "profile_url": metadata.get("profile_url", ""),
                    "creator": metadata.get("creator", "Anurag Trivedi"),
                }
            )
        for source in web_sources:
            citations.append(
                {
                    "label": source.get("title"),
                    "type": "web",
                    "url": source.get("link"),
                }
            )
        return citations

