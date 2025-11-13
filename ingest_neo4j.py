"""
Neo4j Ingestion Script for Anurag Trivedi Digital Persona
Ingests data from both rag_dataset.json and Anurag_Trivedi.json into Neo4j
"""
import json
import logging
import sys
from pathlib import Path
from typing import Dict, List, Any

from society_builder.utils.neo4j_client import get_neo4j_client, close_neo4j_client

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_json_file(file_path: str) -> Dict[str, Any]:
    """Load JSON file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        logger.info(f"✅ Loaded {file_path}")
        return data
    except Exception as e:
        logger.error(f"❌ Failed to load {file_path}: {e}")
        return {}


def extract_reels_from_rag_dataset(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract reel data from rag_dataset.json format"""
    reels = []
    
    # Get profile info
    profile_url = data.get('external_url', '')
    username = data.get('username', 'startup.with.anurag')
    full_name = data.get('full_name', 'Anurag Trivedi')
    biography = data.get('biography', '')
    followers = data.get('followers', 0)
    verified = data.get('verified', False)
    
    # Extract posts
    posts = data.get('posts', [])
    
    for idx, post in enumerate(posts, 1):
        reel_data = {
            'reel_url': post.get('reel_url', f'https://instagram.com/reel/{idx}'),
            'profile_url': profile_url,
            'username': username,
            'full_name': full_name,
            'biography': biography,
            'followers': followers,
            'verified': verified,
            'description': post.get('description', ''),
            'transcribed_data': post.get('transcribed_data', ''),
            'hashtags': post.get('hashtags', ''),
            'language': post.get('language', 'en'),
            'timestamp': post.get('timestamp', ''),
            'text_content': f"{post.get('description', '')} {post.get('transcribed_data', '')}".strip()
        }
        reels.append(reel_data)
    
    logger.info(f"📦 Extracted {len(reels)} reels from rag_dataset.json")
    return reels


def extract_reels_from_anurag_dataset(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract reel data from Anurag_Trivedi.json format"""
    reels = []
    
    # Get profile info
    profile_url = data.get('profile_url', '')
    username = data.get('username', 'startup.with.anurag')
    full_name = data.get('full_name', 'Anurag Trivedi')
    biography = data.get('biography', '')
    followers = data.get('followers', 0)
    verified = data.get('verified', False)
    
    # Extract reels
    reels_data = data.get('reels', [])
    
    for reel in reels_data:
        reel_entry = {
            'reel_url': reel.get('reel_url', ''),
            'profile_url': profile_url,
            'username': username,
            'full_name': full_name,
            'biography': biography,
            'followers': followers,
            'verified': verified,
            'description': reel.get('description', ''),
            'transcribed_data': reel.get('transcribed_data', ''),
            'hashtags': reel.get('hashtags', ''),
            'language': reel.get('language', 'en'),
            'timestamp': reel.get('timestamp', ''),
            'text_content': f"{reel.get('description', '')} {reel.get('transcribed_data', '')}".strip()
        }
        reels.append(reel_entry)
    
    logger.info(f"📦 Extracted {len(reels)} reels from Anurag_Trivedi.json")
    return reels


def merge_reels(reels_list: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Merge reels from multiple sources, removing duplicates by reel_url"""
    seen_urls = set()
    merged_reels = []
    
    for reels in reels_list:
        for reel in reels:
            url = reel.get('reel_url', '')
            if url and url not in seen_urls:
                seen_urls.add(url)
                merged_reels.append(reel)
    
    logger.info(f"🔀 Merged {len(merged_reels)} unique reels")
    return merged_reels


def ingest_to_neo4j(reels: List[Dict[str, Any]]):
    """Ingest reels into Neo4j"""
    logger.info("🚀 Starting Neo4j ingestion...")
    
    try:
        # Get Neo4j client
        client = get_neo4j_client()
        
        # Create indices
        logger.info("📊 Creating Neo4j indices...")
        client.create_indices()
        
        # Store reels
        success_count = 0
        error_count = 0
        
        for idx, reel in enumerate(reels, 1):
            if client.store_reel(reel):
                success_count += 1
                if idx % 10 == 0:
                    logger.info(f"✅ Ingested {idx}/{len(reels)} reels...")
            else:
                error_count += 1
        
        # Get database stats
        stats = client.get_database_stats()
        
        logger.info("\n" + "="*60)
        logger.info("✅ NEO4J INGESTION COMPLETE")
        logger.info("="*60)
        logger.info(f"📊 Successfully ingested: {success_count} reels")
        logger.info(f"❌ Failed: {error_count} reels")
        logger.info(f"\n📈 Database Stats:")
        logger.info(f"   • Total Reels: {stats['reels']}")
        logger.info(f"   • Total Creators: {stats['creators']}")
        logger.info(f"   • Total Hashtags: {stats['hashtags']}")
        logger.info("="*60 + "\n")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Neo4j ingestion failed: {e}")
        return False
    finally:
        close_neo4j_client()


def main():
    """Main ingestion function"""
    logger.info("="*60)
    logger.info("  NEO4J DATA INGESTION FOR DIGITAL PERSONA")
    logger.info("="*60 + "\n")
    
    # Check for data files
    data_dir = Path("data")
    rag_dataset_path = data_dir / "rag_dataset.json"
    anurag_dataset_path = data_dir / "Anurag_Trivedi.json"
    
    all_reels = []
    
    # Load and extract from rag_dataset.json
    if rag_dataset_path.exists():
        logger.info(f"📂 Found {rag_dataset_path}")
        rag_data = load_json_file(str(rag_dataset_path))
        if rag_data:
            rag_reels = extract_reels_from_rag_dataset(rag_data)
            all_reels.append(rag_reels)
    else:
        logger.warning(f"⚠️  {rag_dataset_path} not found")
    
    # Load and extract from Anurag_Trivedi.json
    if anurag_dataset_path.exists():
        logger.info(f"📂 Found {anurag_dataset_path}")
        anurag_data = load_json_file(str(anurag_dataset_path))
        if anurag_data:
            anurag_reels = extract_reels_from_anurag_dataset(anurag_data)
            all_reels.append(anurag_reels)
    else:
        logger.warning(f"⚠️  {anurag_dataset_path} not found")
    
    # Check if we have any data
    if not all_reels:
        logger.error("❌ No data files found! Please provide rag_dataset.json or Anurag_Trivedi.json")
        sys.exit(1)
    
    # Merge reels
    merged_reels = merge_reels(all_reels)
    
    if not merged_reels:
        logger.error("❌ No reels extracted from datasets!")
        sys.exit(1)
    
    # Ingest to Neo4j
    success = ingest_to_neo4j(merged_reels)
    
    if success:
        logger.info("✨ Digital Persona data ready in Neo4j!")
        logger.info("🌐 Neo4j Browser: http://localhost:7474")
        logger.info("   Username: neo4j")
        logger.info("   Password: societybuilder123")
    else:
        logger.error("❌ Ingestion failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()

