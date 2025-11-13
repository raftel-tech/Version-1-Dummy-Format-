from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Iterable, List, Optional

from llama_index.core import (
    Document,
    PropertyGraphIndex,
    StorageContext,
    VectorStoreIndex,
    load_index_from_storage,
)
from llama_index.core.schema import MetadataMode

from society_builder.utils.clients import configure_llamaindex_defaults
from society_builder.utils.config import get_settings

logger = logging.getLogger(__name__)


class RAGIndexManager:
    """
    Manages ingestion of creator knowledge with Voyage AI embeddings and Neo4j.
    
    Features:
    - Local vector storage with disk persistence
    - Optional Neo4j Property Graph integration
    - Rate limiting for Voyage AI API (7 req/sec)
    - Batch processing with progress tracking
    """

    def __init__(
        self, 
        namespace: str = "global",
        use_neo4j: bool = False,
    ) -> None:
        configure_llamaindex_defaults()
        self._settings = get_settings()
        self._namespace = namespace
        self._use_neo4j = use_neo4j
        self._index: Optional[VectorStoreIndex] = None
        self._graph_index: Optional[PropertyGraphIndex] = None
        
        # Rate limiting for Voyage AI
        # Without payment method: 3 RPM = 1 request per 20 seconds
        # With payment method: 7 requests/sec
        self._last_request_time = 0
        self._min_request_interval = 0.15  # 0.15 seconds = ~7 requests/sec (with payment method)
        
    def _rate_limit(self) -> None:
        """Enforce rate limiting for Voyage AI API"""
        current_time = time.time()
        time_since_last = current_time - self._last_request_time
        
        if time_since_last < self._min_request_interval:
            sleep_time = self._min_request_interval - time_since_last
            logger.debug(f"Rate limiting: sleeping {sleep_time:.3f}s")
            time.sleep(sleep_time)
        
        self._last_request_time = time.time()

    def _get_storage_dir(self) -> Path:
        """Get local storage directory for this namespace"""
        storage_dir = Path("storage") / self._namespace
        storage_dir.mkdir(parents=True, exist_ok=True)
        return storage_dir

    def load_or_create_index(self) -> VectorStoreIndex:
        """Load existing index from disk or create new one"""
        if self._index is not None:
            return self._index

        storage_dir = self._get_storage_dir()
        
        try:
            # Try loading existing index
            if (storage_dir / "docstore.json").exists():
                logger.info("Loading existing index from %s", storage_dir)
                storage_context = StorageContext.from_defaults(persist_dir=str(storage_dir))
                self._index = load_index_from_storage(storage_context)
                logger.info("Index loaded successfully")
            else:
                # Create new index
                logger.info("Creating new index for namespace=%s", self._namespace)
                self._index = VectorStoreIndex([])
                self._index.storage_context.persist(persist_dir=str(storage_dir))
                logger.info("New index created and persisted")
                
        except Exception as exc:
            logger.error("Index loading failed: %s", exc)
            # Create fresh index on failure
            self._index = VectorStoreIndex([])
            logger.warning("Created fresh index due to error")
        
        return self._index
    
    def load_or_create_neo4j_index(self) -> Optional[PropertyGraphIndex]:
        """Create Neo4j Property Graph index (if enabled)"""
        if not self._use_neo4j:
            return None
            
        if self._graph_index is not None:
            return self._graph_index
        
        logger.info("Neo4j Property Graph is optional - skipping for now")
        return None

    def ingest_json_records(self, json_path: Path, batch_size: int = 50) -> int:
        """
        Ingest JSON records with rate limiting for Voyage AI.
        
        Supports multiple JSON formats:
        - rag_dataset.json: {id, type, text, metadata: {url, ...}}
        - Anurag_Trivedi.json: {transcribed_data, username, ...}
        
        Args:
            json_path: Path to JSON file
            batch_size: Number of docs to process before persisting (smaller = safer)
        
        Returns:
            Number of documents ingested
        """
        if not json_path.exists():
            raise FileNotFoundError(json_path)

        logger.info("Starting ingestion: file=%s namespace=%s", json_path, self._namespace)
        documents: List[Document] = []
        ingested = 0

        with json_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, dict):
            iterable: Iterable = data.get("records") or data.values()
        else:
            iterable = data

        total_records = len(list(iterable)) if hasattr(iterable, '__len__') else 0
        logger.info(f"Processing {total_records} records...")
        
        # Track profile URL for posts (from rag_dataset.json structure)
        profile_url = None
        profile_username = None

        for idx, record in enumerate(iterable):
            if not isinstance(record, dict):
                continue
            
            # Handle profile records (from rag_dataset.json)
            record_type = record.get("type", "")
            if record_type == "profile":
                # Extract profile info for later posts
                nested_metadata = record.get("metadata", {})
                profile_username = nested_metadata.get("username", "")
                external_url = nested_metadata.get("external_url", "")
                profile_url = f"https://instagram.com/{profile_username}" if profile_username else external_url
                logger.info(f"Found profile: {profile_username} → {profile_url}")
                # Continue to next record (we don't ingest profile info separately)
                continue
            
            # Extract main text from multiple possible fields
            text = (
                record.get("text")  # rag_dataset.json
                or record.get("transcribed_data")  # Anurag_Trivedi.json
                or record.get("description")
                or record.get("content")
            )
            if not text or not text.strip():
                continue
            
            # Extract nested metadata (rag_dataset.json structure)
            nested_metadata = record.get("metadata", {})
            
            # Extract URLs from different structures
            post_url = (
                nested_metadata.get("url")  # rag_dataset.json
                or record.get("reel_url")  # Anurag_Trivedi.json
                or record.get("video_url")
                or record.get("post_url")
            )
            
            # Extract username from different structures
            username = (
                nested_metadata.get("username")  # rag_dataset.json
                or record.get("username")  # Anurag_Trivedi.json
                or profile_username
                or ""
            )
            
            # Extract hashtags and mentions from nested or root level
            hashtags = (
                nested_metadata.get("hashtags", [])
                or record.get("hashtags", [])
            )
            mentions = (
                nested_metadata.get("mentions", [])
                or record.get("mentions", [])
            )
            
            # Build rich context for social media posts
            source = record.get("source", "instagram")
            
            # Enhanced text for better embeddings
            enriched_text = text
            if hashtags and isinstance(hashtags, list):
                hashtag_str = " ".join(f"#{tag}" for tag in hashtags[:10])  # Limit hashtags
                enriched_text += f"\n\nHashtags: {hashtag_str}"
            if mentions and isinstance(mentions, list):
                mentions_str = " ".join(f"@{m}" for m in mentions[:5])  # Limit mentions
                enriched_text += f"\nMentions: {mentions_str}"
            
            # Build comprehensive metadata
            metadata = {}
            
            # Essential URL fields (CRITICAL for RAG responses)
            if post_url:
                metadata["reel_url"] = post_url
                metadata["post_url"] = post_url
                metadata["video_url"] = post_url
            if profile_url:
                metadata["profile_url"] = profile_url
            
            # Creator information
            if username:
                metadata["username"] = username
                metadata["creator"] = username
            
            # Timestamp and product type from nested metadata
            if "timestamp" in nested_metadata:
                metadata["timestamp"] = nested_metadata["timestamp"]
            if "product_type" in nested_metadata:
                metadata["product_type"] = nested_metadata["product_type"]
            if "video_duration" in nested_metadata:
                metadata["video_duration"] = nested_metadata["video_duration"]
            if "short_code" in nested_metadata:
                metadata["short_code"] = nested_metadata["short_code"]
            
            # Extract from root level as fallback
            essential_fields = {
                "timestamp", "full_name", "followers", "source",
                "biography", "posts", "follows"
            }
            
            for k, v in record.items():
                if k in {"content", "text", "transcribed_data", "description", "metadata", "type", "id"}:
                    continue
                if k not in essential_fields:
                    continue
                    
                # Convert lists to strings
                if isinstance(v, list):
                    metadata[k] = ", ".join(str(x) for x in v[:5])
                elif isinstance(v, (str, int, float, bool)):
                    # Truncate long strings
                    if isinstance(v, str) and len(v) > 200:
                        metadata[k] = v[:200] + "..."
                    else:
                        metadata[k] = v
                elif v is not None:
                    val_str = str(v)
                    metadata[k] = val_str[:200] if len(val_str) > 200 else val_str
            
            # Add searchable fields
            metadata["source_type"] = source
            metadata["doc_id"] = f"{self._namespace}_{idx}"
            metadata["record_type"] = record_type or "post"
            
            doc = Document(
                text=enriched_text,
                metadata=metadata,
            )
            documents.append(doc)
            
            # Process in smaller batches with rate limiting
            if len(documents) >= batch_size:
                self._upsert_documents_with_rate_limit(documents)
                ingested += len(documents)
                logger.info(f"✓ Ingested {ingested}/{total_records} records...")
                documents.clear()

        # Process remaining documents
        if documents:
            self._upsert_documents_with_rate_limit(documents)
            ingested += len(documents)

        logger.info("✅ Completed ingestion: %d documents", ingested)
        return ingested

    def _upsert_documents_with_rate_limit(self, docs: List[Document]) -> None:
        """Insert documents with optimized bulk processing and rate limiting"""
        index = self.load_or_create_index()
        storage_dir = self._get_storage_dir()
        
        logger.info(f"⚡ Bulk processing {len(docs)} documents...")
        batch_start_time = time.time()
        
        # Process in micro-batches to leverage Voyage AI batch_size=7
        micro_batch_size = 7  # Match Voyage AI batch_size
        failed_count = 0
        
        for batch_idx in range(0, len(docs), micro_batch_size):
            micro_batch = docs[batch_idx:batch_idx + micro_batch_size]
            
            # Apply rate limiting before each micro-batch
            if batch_idx > 0:
                self._rate_limit()
            
            # Progress tracking
            i = batch_idx + len(micro_batch)
            if i % 10 == 0 or i == len(docs):  # Update every 10 docs
                elapsed = time.time() - batch_start_time
                avg_time_per_doc = elapsed / i if i > 0 else 0
                remaining_docs = len(docs) - i
                eta_seconds = remaining_docs * avg_time_per_doc if avg_time_per_doc > 0 else 0
                eta_minutes = int(eta_seconds / 60)
                eta_secs = int(eta_seconds % 60)
                
                # Progress bar
                progress_pct = (i / len(docs)) * 100
                bar_length = 30
                filled_length = int(bar_length * i // len(docs))
                bar = '█' * filled_length + '░' * (bar_length - filled_length)
                
                print(f"\r[{bar}] {progress_pct:.1f}% | {i}/{len(docs)} | ETA: {eta_minutes}m {eta_secs}s | ✓{i-failed_count} ✗{failed_count}", end='', flush=True)
            
            # Bulk insert micro-batch (Voyage AI will batch embed these)
            try:
                for doc in micro_batch:
                    index.insert(doc)
            except Exception as exc:
                logger.error(f"Failed to insert micro-batch at {batch_idx}: {exc}")
                failed_count += len(micro_batch)
                continue
        
        print()  # New line after progress bar
        
        # Persist to disk after batch
        try:
            index.storage_context.persist(persist_dir=str(storage_dir))
            batch_time = time.time() - batch_start_time
            docs_per_sec = len(docs) / batch_time if batch_time > 0 else 0
            logger.info(f"✓ Batch completed: {len(docs)} docs in {batch_time:.1f}s ({docs_per_sec:.2f} docs/sec)")
        except Exception as exc:
            logger.error(f"Failed to persist: {exc}")

    def query(
        self, 
        query_text: str, 
        top_k: int = 5,
        use_graph: bool = False
    ) -> dict:
        """Query the index with rate limiting and return structured results"""
        # Rate limit query embeddings too
        self._rate_limit()
        
        index = self.load_or_create_index()
        query_engine = index.as_query_engine(similarity_top_k=top_k)
        
        try:
            response = query_engine.query(query_text)
            
            # Extract source nodes for citations
            sources = []
            if hasattr(response, 'source_nodes'):
                for node in response.source_nodes:
                    sources.append({
                        "text": node.node.get_content(),
                        "metadata": node.node.metadata,
                        "score": node.score if hasattr(node, 'score') else None,
                    })
            
            return {
                "answer": str(response),
                "sources": sources,
            }
        except Exception as exc:
            logger.error(f"Query failed: {exc}")
            return {
                "answer": f"Query failed: {exc}",
                "sources": [],
            }

    def get_stats(self) -> dict:
        """Get index statistics"""
        storage_dir = self._get_storage_dir()
        
        stats = {
            "namespace": self._namespace,
            "storage_dir": str(storage_dir),
            "index_exists": (storage_dir / "docstore.json").exists(),
            "use_neo4j": self._use_neo4j,
        }
        
        if self._index:
            try:
                docstore = self._index.storage_context.docstore
                stats["document_count"] = len(docstore.docs)
            except:
                stats["document_count"] = "unknown"
        
        return stats
