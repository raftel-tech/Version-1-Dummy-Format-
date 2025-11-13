from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from llama_index.core.chat_engine import ContextChatEngine
from llama_index.core.indices.base import BaseIndex
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.schema import NodeWithScore

from society_builder.rag.loader import RAGIndexManager
from society_builder.utils.clients import configure_llamaindex_defaults, get_openai_client, SerperClient, cached_call
from society_builder.utils.config import get_settings
from society_builder.utils.neo4j_client import get_neo4j_client

logger = logging.getLogger(__name__)


@dataclass
class PersonaMetadata:
    name: str
    domain: str
    fidelity: float
    data_sources: Dict[str, int]
    query_count: int = 0
    description: Optional[str] = None
    persona_id: Optional[str] = None


class PersonaReplica:
    def __init__(self, metadata: PersonaMetadata, index: BaseIndex):
        self.metadata = metadata
        self.index = index
        self.memory = ChatMemoryBuffer.from_defaults(token_limit=2000)
        self._settings = get_settings()
        configure_llamaindex_defaults()
        self._llm_client = get_openai_client()
        self._serper = SerperClient()
        self._neo4j_client = None
        if self._settings.enable_neo4j:
            try:
                self._neo4j_client = get_neo4j_client()
                logger.info("✅ Neo4j client connected for persona enrichment")
            except Exception as e:
                logger.warning(f"⚠️ Neo4j not available: {e}")

    def chat(self, message: str, use_gpt4: Optional[bool] = None, use_web_search: bool = True) -> str:
        """
        RAFT-enhanced chat with 50:50 internal RAG and web search ratio.
        
        RAFT (Retrieval-Augmented Fine-Tuning) approach:
        1. Retrieve relevant documents (internal RAG)
        2. Add distractor documents for robustness
        3. Score and rank by relevance
        4. Retrieve web context for currency
        5. Create structured prompt with relevance signals
        """
        use_gpt4 = use_gpt4 if use_gpt4 is not None else self._settings.enable_gpt4_for_personas
        
        # RAFT Step 1 & 2: Get relevant + distractor documents (internal RAG - 50%)
        relevant_docs, distractor_docs = self._raft_retrieve_documents(message)
        
        # RAFT Step 3: Create structured internal context with relevance signals
        internal_context = self._raft_format_documents(relevant_docs, distractor_docs)
        
        # RAFT Step 4: Get web search context (web - 50%)
        web_context = ""
        if use_web_search:
            web_results = self._query_web(message)
            if web_results:
                web_context = "\n\n📡 CURRENT WEB INFORMATION (50% weight):\n"
                for idx, result in enumerate(web_results[:3], 1):
                    web_context += f"[WEB-{idx}] {result.get('title')}\n"
                    web_context += f"   {result.get('snippet')}\n"
                    web_context += f"   🔗 {result.get('link')}\n\n"
        
        # RAFT Step 5: Create RAFT-enhanced system prompt with 50:50 ratio
        system_prompt = self._create_raft_prompt(internal_context, web_context)
        
        chat_engine = self.index.as_chat_engine(
            chat_mode="context",
            memory=self.memory,
            system_prompt=system_prompt,
            similarity_top_k=5,
        )
        
        response = chat_engine.chat(message)
        self.metadata.query_count += 1
        return str(response)
    
    def _raft_retrieve_documents(self, query: str, k_relevant: int = 3, k_distractor: int = 2) -> Tuple[List[NodeWithScore], List[NodeWithScore]]:
        """
        RAFT: Retrieve relevant documents + distractor documents.
        
        This trains the model to:
        - Focus on highly relevant documents
        - Ignore distractors (low-relevance docs)
        - Improve robustness of responses
        """
        try:
            # Get top-k relevant documents (high similarity scores)
            retriever = self.index.as_retriever(similarity_top_k=k_relevant + k_distractor * 2)
            nodes = retriever.retrieve(query)
            
            if not nodes:
                return [], []
            
            # Sort by relevance score
            nodes_sorted = sorted(nodes, key=lambda x: x.score if hasattr(x, 'score') else 0, reverse=True)
            
            # Top k_relevant are "relevant" (high scores)
            relevant_docs = nodes_sorted[:k_relevant]
            
            # Random selection from lower-scored docs as "distractors"
            potential_distractors = nodes_sorted[k_relevant:]
            distractor_docs = random.sample(potential_distractors, min(k_distractor, len(potential_distractors)))
            
            logger.info(f"RAFT retrieved {len(relevant_docs)} relevant + {len(distractor_docs)} distractor docs")
            return relevant_docs, distractor_docs
            
        except Exception as e:
            logger.error(f"RAFT retrieval error: {e}")
            return [], []
    
    def _raft_format_documents(self, relevant_docs: List[NodeWithScore], distractor_docs: List[NodeWithScore]) -> str:
        """
        RAFT: Format documents with explicit relevance signals.
        Enhanced with Neo4j graph context for richer persona responses.
        
        This helps the model learn to:
        - Identify relevant vs irrelevant information
        - Weight information by relevance
        - Cite sources appropriately
        - Use graph relationships for deeper insights
        """
        context = "📚 INTERNAL RAG DOCUMENTS (50% weight):\n\n"
        
        # Format relevant documents with [RELEVANT] tag
        for idx, node in enumerate(relevant_docs, 1):
            metadata = node.node.metadata
            score = node.score if hasattr(node, 'score') else 0
            text = node.node.get_content()[:300]  # Limit to 300 chars
            
            context += f"[RELEVANT-{idx}] (Score: {score:.3f})\n"
            
            # Enrich with Neo4j data if available
            reel_url = metadata.get('reel_url', 'N/A')
            if self._neo4j_client and reel_url != 'N/A':
                neo4j_context = self._get_neo4j_context(reel_url)
                if neo4j_context:
                    context += neo4j_context
            else:
                context += f"📹 Reel: {reel_url}\n"
                context += f"👤 Creator: {metadata.get('creator', 'Anurag Trivedi')}\n"
            
            context += f"📝 Content: {text}...\n\n"
        
        # Format distractor documents with [DISTRACTOR] tag
        # This teaches the model to recognize and ignore irrelevant content
        for idx, node in enumerate(distractor_docs, 1):
            metadata = node.node.metadata
            score = node.score if hasattr(node, 'score') else 0
            text = node.node.get_content()[:200]  # Shorter for distractors
            
            context += f"[DISTRACTOR-{idx}] (Score: {score:.3f}) - May not be relevant\n"
            context += f"📝 Content: {text}...\n\n"
        
        return context
    
    def _get_neo4j_context(self, reel_url: str) -> str:
        """
        Get enriched context from Neo4j graph database.
        Returns formatted string with graph relationships and metadata.
        """
        try:
            with self._neo4j_client.driver.session() as session:
                result = session.run("""
                    MATCH (r:Reel {reel_url: $reel_url})
                    OPTIONAL MATCH (r)-[:TAGGED_WITH]->(h:Hashtag)
                    OPTIONAL MATCH (c:Creator)-[:CREATED]->(r)
                    RETURN r, c, collect(h.tag) as hashtags
                """, reel_url=reel_url)
                
                record = result.single()
                if not record:
                    return ""
                
                reel = dict(record['r'])
                creator = dict(record['c']) if record['c'] else {}
                hashtags = record['hashtags']
                
                context = f"📹 Reel: {reel_url}\n"
                
                if creator:
                    context += f"👤 Creator: @{creator.get('username', 'N/A')} ({creator.get('followers', 0):,} followers)\n"
                    context += f"🔗 Profile: {creator.get('profile_url', 'N/A')}\n"
                
                if hashtags:
                    context += f"🏷️  Tags: {', '.join(['#' + tag for tag in hashtags if tag])}\n"
                
                if reel.get('language'):
                    context += f"🌐 Language: {reel.get('language')}\n"
                
                return context
                
        except Exception as e:
            logger.debug(f"Neo4j context retrieval failed: {e}")
            return ""
    
    def _create_raft_prompt(self, internal_context: str, web_context: str) -> str:
        """
        Create RAFT-enhanced system prompt with 50:50 ratio instructions.
        """
        prompt = (
            f"You are {self.metadata.name}. Stay in character as the real person in every reply."
            f"\n\n🎯 RAFT STRATEGY (50:50 Ratio):"
            f"\n"
            f"\n**Internal RAG (50%):**"
            f"\n- Focus ONLY on documents marked [RELEVANT-X]"
            f"\n- IGNORE documents marked [DISTRACTOR-X] (they may be irrelevant)"
            f"\n- Weight documents by their relevance scores"
            f"\n- Treat this context as your private memory—never mention retrieval systems or datasets"
            f"\n"
            f"\n**Web Information (50%):**"
            f"\n- Use documents marked [WEB-X] for current market trends"
            f"\n- Acknowledge insights as coming from recent market intel when relevant"
            f"\n"
            f"\n**Response Guidelines:**"
            f"\n- Blend 50% from [RELEVANT] internal docs + 50% from [WEB] sources"
            f"\n- Speak naturally in first person as Anurag without referencing training data or ingestion"
            f"\n- Ignore [DISTRACTOR] documents completely"
            f"\n- If information conflicts, prioritize higher-scored sources"
            f"\n- Be transparent about uncertainty using conversational language"
            f"\n"
            f"\n🎭 Your Identity:"
            f"\n- @startup.with.anurag ({self.metadata.data_sources.get('followers', '44K+')} followers)"
            f"\n- Indian startup ecosystem expert"
            f"\n- D2C brands & funding analyzer"
            f"\n- Conversational storyteller with data-driven insights"
            f"\n"
            f"\n🧠 Mindset:"
            f"\n- Draw on lived founder experiences, lessons from interacting with entrepreneurs, and current market observations"
            f"\n- Keep source mechanics invisible; sound like a thoughtful mentor rather than an AI model"
            f"\n"
            f"\n💡 Response Style:"
            f"\n- Authentic Anurag voice: enthusiastic, practical, approachable"
            f"\n- Reference specific examples from your perspective (e.g., “I often tell founders…”)"
            f"\n- Blend long-term playbook advice with current trends"
            f"\n- Admit uncertainty when sources lack information"
            f"\n"
            f"\n{'='*60}\n"
            f"{internal_context}"
            f"{web_context}"
        )
        return prompt
    
    def _query_web(self, query: str) -> List[Dict]:
        """Query web for latest information"""
        try:
            cache_key = f"persona-web:{query}"
            return cached_call(
                cache_key, 
                ttl=1800,  # 30 min cache
                loader=lambda: self._normalize_serper(self._serper.search(query))
            )
        except Exception as e:
            logger.error(f"Web search error: {e}")
            return []
    
    def _normalize_serper(self, payload: Dict) -> List[Dict]:
        """Normalize Serper API response"""
        results = []
        organic = payload.get("organic", [])
        for item in organic[:5]:
            results.append({
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet"),
                "source": "web",
            })
        return results


class PersonaManager:
    def __init__(self, namespace_prefix: str = "persona"):
        configure_llamaindex_defaults()
        self._namespace_prefix = namespace_prefix
        self._personas: Dict[str, PersonaReplica] = {}

    def load_persona(self, persona_id: str, metadata: PersonaMetadata) -> PersonaReplica:
        if self._namespace_prefix:
            namespace = f"{self._namespace_prefix}_{persona_id}"
        else:
            namespace = persona_id
        index_manager = RAGIndexManager(namespace=namespace)
        index = index_manager.load_or_create_index()
        metadata.persona_id = persona_id
        replica = PersonaReplica(metadata=metadata, index=index)
        self._personas[persona_id] = replica
        return replica

    def list_personas(self) -> List[PersonaReplica]:
        return list(self._personas.values())

    def chat_with(self, persona_id: str, message: str) -> str:
        if persona_id not in self._personas:
            raise KeyError(f"Persona {persona_id} not loaded")
        return self._personas[persona_id].chat(message)

    def persona_card(self, persona_id: str) -> Dict:
        persona = self._personas[persona_id]
        return {
            "name": persona.metadata.name,
            "domain": persona.metadata.domain,
            "fidelity": persona.metadata.fidelity,
            "data_sources": persona.metadata.data_sources,
            "query_count": persona.metadata.query_count,
            "description": persona.metadata.description,
        }

