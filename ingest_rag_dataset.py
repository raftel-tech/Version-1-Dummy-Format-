#!/usr/bin/env python3
"""
Ingest rag_dataset.json into the RAG system.

This script processes the rag_dataset.json file which contains:
- Profile information
- Instagram posts with metadata (URLs, hashtags, mentions)
- Structured format with nested metadata

The ingested data will be available for:
- RAG queries (AI Discovery)
- Persona chat (RAFT-powered)
- Analytics and insights
"""
import logging
from pathlib import Path

from society_builder.rag.loader import RAGIndexManager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Ingest rag_dataset.json into global namespace"""
    
    logger.info("=" * 70)
    logger.info("🚀 RAG Dataset Ingestion")
    logger.info("=" * 70)
    logger.info("")
    
    # Paths
    json_path = Path("data/rag_dataset.json")
    namespace = "global"
    
    if not json_path.exists():
        logger.error(f"❌ File not found: {json_path}")
        logger.error("   Please ensure data/rag_dataset.json exists")
        return
    
    logger.info(f"📁 File: {json_path}")
    logger.info(f"📦 Namespace: {namespace}")
    logger.info("")
    
    # File size info
    file_size_mb = json_path.stat().st_size / (1024 * 1024)
    logger.info(f"📊 File size: {file_size_mb:.2f} MB")
    logger.info("")
    
    # Initialize manager
    logger.info("⚙️  Initializing RAG Index Manager...")
    logger.info("   - Embedding: Voyage AI (voyage-3)")
    logger.info("   - Rate limit: 7 requests/sec (with payment method)")
    logger.info("   - Storage: Local vector store (disk)")
    logger.info("")
    
    manager = RAGIndexManager(namespace=namespace)
    
    # Ingestion
    logger.info("🔄 Starting ingestion process...")
    logger.info("   This will take 1-2 minutes depending on file size")
    logger.info("")
    
    try:
        count = manager.ingest_json_records(json_path, batch_size=50)
        
        logger.info("")
        logger.info("=" * 70)
        logger.info(f"✅ Ingestion Complete!")
        logger.info("=" * 70)
        logger.info(f"📊 Total documents ingested: {count}")
        logger.info("")
        logger.info("🎯 Data is now available for:")
        logger.info("   ✓ AI Discovery (RAG search with 70:30 ratio)")
        logger.info("   ✓ Persona Chat (RAFT-powered with 50:50 ratio)")
        logger.info("   ✓ Analytics and insights")
        logger.info("")
        logger.info("🔗 URLs are preserved in metadata:")
        logger.info("   ✓ Post URLs (reel_url, post_url)")
        logger.info("   ✓ Profile URLs (profile_url)")
        logger.info("   ✓ External URLs (from profile)")
        logger.info("")
        logger.info("🚀 Ready to use! Start the Flask app:")
        logger.info("   python start.py")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error("")
        logger.error("=" * 70)
        logger.error(f"❌ Ingestion failed: {e}")
        logger.error("=" * 70)
        logger.error("")
        logger.error("💡 Troubleshooting:")
        logger.error("   1. Check your .env file has VOYAGE_API_KEY")
        logger.error("   2. Verify Voyage AI payment method is active")
        logger.error("   3. Ensure data/rag_dataset.json is valid JSON")
        logger.error("   4. Check internet connection")
        logger.error("")
        raise


if __name__ == "__main__":
    main()

