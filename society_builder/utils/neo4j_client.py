"""
Neo4j Graph Database Client for Digital Persona
Handles connection, ingestion, and retrieval operations
"""
from neo4j import GraphDatabase
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime

from society_builder.utils.config import get_settings

logger = logging.getLogger(__name__)


class Neo4jClient:
    """Neo4j database client for managing persona data"""
    
    def __init__(self):
        """Initialize Neo4j connection"""
        self._settings = get_settings()
        self.driver = None
        self._connect()
    
    def _connect(self):
        """Establish connection to Neo4j"""
        try:
            self.driver = GraphDatabase.driver(
                self._settings.neo4j_uri,
                auth=(self._settings.neo4j_user, self._settings.neo4j_password)
            )
            # Test connection
            with self.driver.session() as session:
                session.run("RETURN 1")
            logger.info(f"✅ Connected to Neo4j at {self._settings.neo4j_uri}")
        except Exception as e:
            logger.error(f"❌ Failed to connect to Neo4j: {e}")
            raise
    
    def close(self):
        """Close Neo4j connection"""
        if self.driver:
            self.driver.close()
            logger.info("Neo4j connection closed")
    
    def create_indices(self):
        """Create necessary indices for efficient retrieval"""
        with self.driver.session() as session:
            # Vector similarity index for embeddings (if using Neo4j 5.11+)
            try:
                session.run("""
                    CREATE VECTOR INDEX reel_embeddings IF NOT EXISTS
                    FOR (r:Reel) ON (r.embedding)
                    OPTIONS {indexConfig: {
                        `vector.dimensions`: 1024,
                        `vector.similarity_function`: 'cosine'
                    }}
                """)
                logger.info("Created vector index for embeddings")
            except Exception as e:
                logger.warning(f"Vector index creation skipped: {e}")
            
            # Text indices
            session.run("""
                CREATE INDEX reel_url_idx IF NOT EXISTS
                FOR (r:Reel) ON (r.reel_url)
            """)
            
            session.run("""
                CREATE INDEX creator_username_idx IF NOT EXISTS
                FOR (c:Creator) ON (c.username)
            """)
            
            session.run("""
                CREATE INDEX hashtag_tag_idx IF NOT EXISTS
                FOR (h:Hashtag) ON (h.tag)
            """)
            
            logger.info("✅ Neo4j indices created successfully")
    
    def store_reel(self, reel_data: Dict[str, Any]) -> bool:
        """Store a single reel record in Neo4j"""
        try:
            with self.driver.session() as session:
                # Create Reel node
                session.run("""
                    MERGE (r:Reel {reel_url: $reel_url})
                    SET r.username = $username,
                        r.full_name = $full_name,
                        r.profile_url = $profile_url,
                        r.description = $description,
                        r.transcribed_data = $transcribed_data,
                        r.language = $language,
                        r.timestamp = $timestamp,
                        r.text_content = $text_content,
                        r.updated_at = datetime()
                """, 
                reel_url=reel_data.get('reel_url', ''),
                username=reel_data.get('username', ''),
                full_name=reel_data.get('full_name', ''),
                profile_url=reel_data.get('profile_url', ''),
                description=reel_data.get('description', ''),
                transcribed_data=reel_data.get('transcribed_data', ''),
                language=reel_data.get('language', 'en'),
                timestamp=reel_data.get('timestamp', ''),
                text_content=reel_data.get('text_content', ''))
                
                # Create Creator node and relationship
                session.run("""
                    MERGE (c:Creator {username: $username})
                    SET c.full_name = $full_name,
                        c.profile_url = $profile_url,
                        c.biography = $biography,
                        c.followers = $followers,
                        c.verified = $verified
                    WITH c
                    MATCH (r:Reel {reel_url: $reel_url})
                    MERGE (c)-[:CREATED]->(r)
                """,
                username=reel_data.get('username', ''),
                full_name=reel_data.get('full_name', ''),
                profile_url=reel_data.get('profile_url', ''),
                biography=reel_data.get('biography', ''),
                followers=reel_data.get('followers', 0),
                verified=reel_data.get('verified', False),
                reel_url=reel_data.get('reel_url', ''))
                
                # Create hashtag nodes and relationships
                hashtags = reel_data.get('hashtags', '')
                if isinstance(hashtags, str):
                    hashtag_list = [tag.strip('#').lower() for tag in hashtags.split() if tag.startswith('#')]
                elif isinstance(hashtags, list):
                    hashtag_list = [tag.strip('#').lower() for tag in hashtags]
                else:
                    hashtag_list = []
                
                for tag in hashtag_list:
                    if tag:
                        session.run("""
                            MERGE (h:Hashtag {tag: $tag})
                            WITH h
                            MATCH (r:Reel {reel_url: $reel_url})
                            MERGE (r)-[:TAGGED_WITH]->(h)
                        """, tag=tag, reel_url=reel_data.get('reel_url', ''))
                
                return True
                
        except Exception as e:
            logger.error(f"Error storing reel in Neo4j: {e}")
            return False
    
    def get_all_reels(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Retrieve all reels from Neo4j"""
        try:
            with self.driver.session() as session:
                result = session.run("""
                    MATCH (r:Reel)
                    RETURN r
                    ORDER BY r.timestamp DESC
                    LIMIT $limit
                """, limit=limit)
                
                reels = []
                for record in result:
                    node = record['r']
                    reel_data = dict(node)
                    reels.append(reel_data)
                
                return reels
                
        except Exception as e:
            logger.error(f"Error retrieving reels from Neo4j: {e}")
            return []
    
    def get_reels_by_creator(self, username: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get all reels by a specific creator"""
        try:
            with self.driver.session() as session:
                result = session.run("""
                    MATCH (c:Creator {username: $username})-[:CREATED]->(r:Reel)
                    RETURN r
                    ORDER BY r.timestamp DESC
                    LIMIT $limit
                """, username=username, limit=limit)
                
                reels = []
                for record in result:
                    node = record['r']
                    reel_data = dict(node)
                    reels.append(reel_data)
                
                return reels
                
        except Exception as e:
            logger.error(f"Error retrieving reels by creator: {e}")
            return []
    
    def get_creator_info(self, username: str) -> Optional[Dict[str, Any]]:
        """Get creator information"""
        try:
            with self.driver.session() as session:
                result = session.run("""
                    MATCH (c:Creator {username: $username})
                    OPTIONAL MATCH (c)-[:CREATED]->(r:Reel)
                    RETURN c, count(r) as reel_count
                """, username=username)
                
                record = result.single()
                if record:
                    creator = dict(record['c'])
                    creator['reel_count'] = record['reel_count']
                    return creator
                
                return None
                
        except Exception as e:
            logger.error(f"Error retrieving creator info: {e}")
            return None
    
    def get_trending_hashtags(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get trending hashtags based on usage"""
        try:
            with self.driver.session() as session:
                result = session.run("""
                    MATCH (h:Hashtag)<-[:TAGGED_WITH]-(r:Reel)
                    WITH h.tag as hashtag, count(r) as usage_count
                    ORDER BY usage_count DESC
                    LIMIT $limit
                    RETURN hashtag, usage_count
                """, limit=limit)
                
                hashtags = []
                for record in result:
                    hashtags.append({
                        'hashtag': f"#{record['hashtag']}",
                        'usage_count': record['usage_count']
                    })
                
                return hashtags
                
        except Exception as e:
            logger.error(f"Error retrieving trending hashtags: {e}")
            return []
    
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            with self.driver.session() as session:
                result = session.run("""
                    MATCH (r:Reel)
                    OPTIONAL MATCH (c:Creator)
                    OPTIONAL MATCH (h:Hashtag)
                    RETURN count(DISTINCT r) as reel_count,
                           count(DISTINCT c) as creator_count,
                           count(DISTINCT h) as hashtag_count
                """)
                
                record = result.single()
                if record:
                    return {
                        'reels': record['reel_count'],
                        'creators': record['creator_count'],
                        'hashtags': record['hashtag_count']
                    }
                
                return {'reels': 0, 'creators': 0, 'hashtags': 0}
                
        except Exception as e:
            logger.error(f"Error retrieving database stats: {e}")
            return {'reels': 0, 'creators': 0, 'hashtags': 0}
    
    def clear_database(self):
        """Clear all data from the database (use with caution!)"""
        try:
            with self.driver.session() as session:
                session.run("MATCH (n) DETACH DELETE n")
            logger.info("✅ Neo4j database cleared")
        except Exception as e:
            logger.error(f"Error clearing database: {e}")
            raise


# Global instance
_neo4j_client = None


def get_neo4j_client() -> Neo4jClient:
    """Get or create Neo4j client singleton"""
    global _neo4j_client
    if _neo4j_client is None:
        _neo4j_client = Neo4jClient()
    return _neo4j_client


def close_neo4j_client():
    """Close Neo4j client connection"""
    global _neo4j_client
    if _neo4j_client is not None:
        _neo4j_client.close()
        _neo4j_client = None

