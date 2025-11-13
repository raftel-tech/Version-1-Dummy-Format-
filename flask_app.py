"""Flask Web Application for SocietyBuilder AI"""
import json
import logging
from pathlib import Path
from typing import Dict

from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS

from society_builder.analytics.insights import (
    get_dashboard_snapshot,
    get_sentiment_summary,
    get_trend_matrix,
)
from society_builder.rag.hybrid_engine import HybridRAGEngine
from society_builder.persona.engine import PersonaManager, PersonaMetadata
from society_builder.trends.analyzer import TrendAnalyzer
from society_builder.utils.config import get_settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__, 
            template_folder='templates',
            static_folder='static')
app.config['SECRET_KEY'] = 'societybuilder-secret-key-change-in-production'
CORS(app)

# Initialize AI engines
settings = get_settings()
rag_engine = None
persona_manager = None
trend_analyzer = None


def init_engines():
    """Initialize AI engines on first request"""
    global rag_engine, persona_manager, trend_analyzer
    
    if rag_engine is None:
        try:
            logger.info("Initializing RAG Engine...")
            rag_engine = HybridRAGEngine()
            logger.info("✅ RAG Engine initialized successfully")
        except Exception as e:
            logger.error(f"❌ RAG Engine initialization failed: {e}")
            logger.exception(e)
    
    if persona_manager is None:
        try:
            logger.info("Initializing Persona Manager...")
            # Use "global" namespace where data is actually stored
            persona_manager = PersonaManager(namespace_prefix="")
            
            # Load Anurag Trivedi persona from global namespace
            stats = load_json_stats()
            persona_meta = PersonaMetadata(
                persona_id="global",  # Use global namespace where data exists
                name=stats["full_name"],
                domain="Indian Startup Ecosystem",
                fidelity=95,
                data_sources={"instagram_reels": stats["count"], "followers": stats["followers"]},
                description=stats["biography"] or "Startup storyteller sharing Indian startup news",
            )
            persona_manager.load_persona("global", persona_meta)
            logger.info("✅ Persona Manager initialized successfully")
        except Exception as e:
            logger.error(f"❌ Persona Manager initialization failed: {e}")
            logger.exception(e)
    
    if trend_analyzer is None:
        try:
            logger.info("Initializing Trend Analyzer...")
            trend_analyzer = TrendAnalyzer()
            logger.info("✅ Trend Analyzer initialized successfully")
        except Exception as e:
            logger.error(f"❌ Trend Analyzer initialization failed: {e}")
            logger.exception(e)


def load_json_stats() -> Dict:
    """Load statistics from JSON files (supports both formats, merges if both exist)"""
    rag_dataset_path = Path("data/rag_dataset.json")
    anurag_dataset_path = Path("data/Anurag_Trivedi.json")
    
    # Initialize stats
    stats = {
        "count": 0,
        "username": "startup.with.anurag",
        "full_name": "Anurag Trivedi",
        "followers": 48958,
        "biography": "Implanting the entrepreneurial bug in every Indian",
        "profile_url": "https://instagram.com/startup.with.anurag",
        "verified": True,
        "datasets": [],
    }
    
    # Load rag_dataset.json if exists
    if rag_dataset_path.exists():
        try:
            with open(rag_dataset_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            post_count = 0
            for record in data:
                record_type = record.get("type", "")
                
                # Extract profile info
                if record_type == "profile":
                    profile_metadata = record.get("metadata", {})
                    profile_text = record.get("text", "")
                    
                    stats["username"] = profile_metadata.get("username", stats["username"])
                    stats["full_name"] = profile_metadata.get("full_name", stats["full_name"])
                    stats["followers"] = profile_metadata.get("followers", stats["followers"])
                    stats["external_url"] = profile_metadata.get("external_url", "")
                    stats["posts"] = profile_metadata.get("posts", 0)
                    
                    # Extract biography
                    if "\n" in profile_text:
                        lines = profile_text.split("\n")
                        stats["biography"] = "\n".join(lines[1:4])
                    
                    stats["profile_url"] = f"https://instagram.com/{stats['username']}"
                    
                elif record_type == "post":
                    post_count += 1
            
            stats["count"] += post_count
            stats["datasets"].append(f"rag_dataset.json ({post_count} posts)")
            logger.debug(f"Loaded rag_dataset.json: {post_count} posts")
            
        except Exception as e:
            logger.error(f"Error loading rag_dataset.json: {e}")
    
    # Load Anurag_Trivedi.json if exists
    if anurag_dataset_path.exists():
        try:
            with open(anurag_dataset_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            reel_count = len(data)
            
            # If we don't have profile info yet, get from first record
            if not stats.get("external_url") and data:
                first_record = data[0]
                stats["username"] = first_record.get("username", stats["username"])
                stats["full_name"] = first_record.get("full_name", stats["full_name"])
                stats["followers"] = first_record.get("followers", stats["followers"])
                stats["biography"] = first_record.get("biography", stats["biography"])
                stats["profile_url"] = first_record.get("profile_url", stats["profile_url"])
                stats["verified"] = first_record.get("verified", True)
            
            stats["count"] += reel_count
            stats["datasets"].append(f"Anurag_Trivedi.json ({reel_count} reels)")
            logger.debug(f"Loaded Anurag_Trivedi.json: {reel_count} reels")
            
        except Exception as e:
            logger.error(f"Error loading Anurag_Trivedi.json: {e}")
    
    # Format datasets string
    if stats["datasets"]:
        stats["datasets_info"] = " + ".join(stats["datasets"])
    else:
        stats["datasets_info"] = "No datasets loaded"
    
    return stats


@app.route('/')
def index():
    """Home page"""
    init_engines()
    stats = load_json_stats()
    return render_template('index.html', stats=stats)


@app.route('/sentiment')
def sentiment():
    """Sentiment intelligence page"""
    init_engines()
    stats = load_json_stats()
    return render_template('sentiment.html', stats=stats)


@app.route('/trends')
def trends():
    """Trend exploration page"""
    init_engines()
    stats = load_json_stats()
    return render_template('trends.html', stats=stats)


@app.route('/api/status', methods=['GET'])
def status():
    """Check service status"""
    # Check if data has been ingested
    data_ingested = Path("storage/global/docstore.json").exists()
    
    if not data_ingested:
        return jsonify({
            "success": False,
            "error": "Data not ingested. Please run: python start.py or python ingest_rag_dataset.py",
            "services": {
                "rag_engine": False,
                "persona_manager": False,
                "trend_analyzer": False,
            },
            "stats": load_json_stats(),
            "data_ingested": False
        })
    
    # Try to initialize engines if not already done
    try:
        init_engines()
    except Exception as e:
        logger.error(f"Engine initialization error: {e}")
        return jsonify({
            "success": False,
            "error": f"Engine initialization failed: {str(e)}",
            "services": {
                "rag_engine": rag_engine is not None,
                "persona_manager": persona_manager is not None,
                "trend_analyzer": trend_analyzer is not None,
            },
            "stats": load_json_stats(),
            "data_ingested": True
        })
    
    # Check each service
    services = {
        "rag_engine": rag_engine is not None,
        "persona_manager": persona_manager is not None,
        "trend_analyzer": trend_analyzer is not None,
    }
    
    stats = load_json_stats()
    
    return jsonify({
        "success": True,
        "services": services,
        "stats": stats,
        "data_ingested": True
    })


@app.route('/api/chat', methods=['POST'])
def chat():
    """Chat with Anurag Trivedi AI persona"""
    init_engines()
    
    data = request.json
    message = data.get('message', '')
    
    if not message:
        return jsonify({"error": "Message is required"}), 400
    
    try:
        response = persona_manager.chat_with("global", message)  # Use global namespace
        return jsonify({
            "success": True,
            "response": response,
            "persona": "Anurag Trivedi"
        })
    except Exception as e:
        logger.error(f"Chat error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/query', methods=['POST'])
def query():
    """Query RAG engine"""
    init_engines()
    
    data = request.json
    query_text = data.get('query', '')
    refresh_web = data.get('refresh_web', False)
    
    if not query_text:
        return jsonify({"error": "Query is required"}), 400
    
    try:
        result = rag_engine.answer(query_text, refresh_web=refresh_web)
        
        return jsonify({
            "success": True,
            "answer": result.answer,
            "sources": [
                {
                    "label": citation["label"],
                    "type": citation["type"],
                    "reel_url": citation.get("reel_url", ""),
                    "profile_url": citation.get("profile_url", ""),
                    "url": citation.get("url", ""),
                    "creator": citation.get("creator", ""),
                }
                for citation in result.citations
            ],
            "mode": result.mode,
        })
    except Exception as e:
        logger.error(f"Query error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/analytics/dashboard', methods=['GET'])
def analytics_dashboard():
    """Return aggregated dashboard metrics"""
    try:
        snapshot = get_dashboard_snapshot()
        return jsonify({"success": True, "data": snapshot})
    except Exception as exc:
        logger.error(f"Dashboard analytics error: {exc}")
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route('/api/analytics/sentiment', methods=['GET'])
def analytics_sentiment():
    """Return sentiment distribution and highlights"""
    try:
        summary = get_sentiment_summary()
        return jsonify({"success": True, "data": summary})
    except Exception as exc:
        logger.error(f"Sentiment analytics error: {exc}")
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route('/api/analytics/trends', methods=['GET'])
def analytics_trends():
    """Return trend surface matrix for charts"""
    try:
        payload = get_trend_matrix()
        return jsonify({"success": True, "data": payload})
    except Exception as exc:
        logger.error(f"Trend analytics error: {exc}")
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get system statistics"""
    stats = load_json_stats()
    
    return jsonify({
        "success": True,
        "stats": stats,
        "services": {
            "rag_engine": rag_engine is not None,
            "persona_manager": persona_manager is not None,
            "trend_analyzer": trend_analyzer is not None,
        }
    })


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    print("\n" + "=" * 70)
    print("  🚀 SocietyBuilder AI - Flask Web Application")
    print("=" * 70)
    print("  📊 Loading Anurag Trivedi's AI Digital Twin...")
    print("  🌐 Server: http://localhost:5000")
    print("  📖 API Docs: http://localhost:5000/api/stats")
    print("=" * 70)
    print()
    
    app.run(debug=True, host='0.0.0.0', port=5000)

