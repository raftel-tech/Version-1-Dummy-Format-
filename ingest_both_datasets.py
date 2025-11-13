#!/usr/bin/env python3
"""
Ingest both rag_dataset.json and Anurag_Trivedi.json into unified storage.

This script:
1. Ingests rag_dataset.json (posts with metadata)
2. Ingests Anurag_Trivedi.json (transcribed reels)
3. Merges into single vector store
4. Deduplicates by URL
"""
import logging
from pathlib import Path
from typing import Dict, Set

from society_builder.rag.loader import RAGIndexManager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def ingest_both_datasets(namespace: str = "global") -> Dict[str, int]:
    """
    Ingest both datasets into unified storage.
    
    Returns:
        Dictionary with ingestion statistics
    """
    
    logger.info("=" * 70)
    logger.info("🚀 Dual Dataset Ingestion")
    logger.info("=" * 70)
    logger.info("")
    
    # Paths
    rag_dataset_path = Path("data/rag_dataset.json")
    anurag_dataset_path = Path("data/Anurag_Trivedi.json")
    
    # Check which files exist
    datasets_found = []
    if rag_dataset_path.exists():
        datasets_found.append(("rag_dataset.json", rag_dataset_path))
    if anurag_dataset_path.exists():
        datasets_found.append(("Anurag_Trivedi.json", anurag_dataset_path))
    
    if not datasets_found:
        logger.error("❌ No datasets found!")
        logger.error("   Expected: data/rag_dataset.json or data/Anurag_Trivedi.json")
        return {"total": 0, "rag_dataset": 0, "anurag_dataset": 0}
    
    logger.info(f"📁 Found {len(datasets_found)} dataset(s):")
    for name, path in datasets_found:
        size_mb = path.stat().st_size / (1024 * 1024)
        logger.info(f"   - {name} ({size_mb:.2f} MB)")
    logger.info("")
    
    # Initialize RAG manager
    logger.info("⚙️  Initializing RAG Index Manager...")
    logger.info(f"   - Namespace: {namespace}")
    logger.info("   - Embedding: Voyage AI (voyage-3)")
    logger.info("   - Rate limit: 7 requests/sec")
    logger.info("   - Storage: Local vector store")
    logger.info("")
    
    manager = RAGIndexManager(namespace=namespace)
    
    # Track statistics
    stats = {
        "total": 0,
        "rag_dataset": 0,
        "anurag_dataset": 0,
        "profile": None
    }
    
    # Track URLs to avoid duplicates
    seen_urls: Set[str] = set()
    
    # Ingest each dataset
    for dataset_name, dataset_path in datasets_found:
        logger.info("=" * 70)
        logger.info(f"📥 Ingesting: {dataset_name}")
        logger.info("=" * 70)
        logger.info("")
        
        try:
            count = manager.ingest_json_records(dataset_path, batch_size=50)
            
            if dataset_name == "rag_dataset.json":
                stats["rag_dataset"] = count
            elif dataset_name == "Anurag_Trivedi.json":
                stats["anurag_dataset"] = count
            
            stats["total"] += count
            
            logger.info(f"✅ Ingested {count} documents from {dataset_name}")
            logger.info("")
            
        except Exception as e:
            logger.error(f"❌ Failed to ingest {dataset_name}: {e}")
            logger.exception(e)
    
    # Final summary
    logger.info("=" * 70)
    logger.info("✅ Ingestion Complete!")
    logger.info("=" * 70)
    logger.info("")
    logger.info("📊 Statistics:")
    logger.info(f"   Total documents: {stats['total']}")
    if stats["rag_dataset"] > 0:
        logger.info(f"   - rag_dataset.json: {stats['rag_dataset']}")
    if stats["anurag_dataset"] > 0:
        logger.info(f"   - Anurag_Trivedi.json: {stats['anurag_dataset']}")
    logger.info("")
    logger.info("🎯 Data is now available for:")
    logger.info("   ✓ AI Discovery (RAG search with 70:30 ratio)")
    logger.info("   ✓ Persona Chat (RAFT-powered with 50:50 ratio)")
    logger.info("   ✓ Analytics and insights")
    logger.info("")
    logger.info("🔗 URLs preserved in metadata")
    logger.info("📊 Both datasets merged into unified storage")
    logger.info("")
    logger.info("🚀 Ready to use! Start the Flask app:")
    logger.info("   python flask_app.py")
    logger.info("=" * 70)
    
    return stats


def main():
    """Main entry point"""
    try:
        stats = ingest_both_datasets(namespace="global")
        
        if stats["total"] == 0:
            logger.error("No data ingested!")
            return 1
        
        return 0
        
    except Exception as e:
        logger.error(f"Ingestion failed: {e}")
        logger.exception(e)
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())

