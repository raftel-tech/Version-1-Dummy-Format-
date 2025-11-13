"""
🚀 SocietyBuilder AI - Startup Script

Simple script to start the entire application with one command.
"""
import os
import sys
import subprocess
import time
from pathlib import Path
from typing import Dict, List

# Dataset metadata (filename -> friendly label)
DATASETS: List[Dict[str, str]] = [
    {
        "filename": "rag_dataset.json",
        "label": "📄 rag_dataset.json (Posts + URLs)"
    },
    {
        "filename": "Anurag_Trivedi.json",
        "label": "🎥 Anurag_Trivedi.json (Transcribed Reels)"
    },
]

def print_header():
    print("\n" + "=" * 70)
    print("  🤖 SocietyBuilder AI - Anurag Trivedi Digital Twin")
    print("=" * 70)
    print()

def check_requirements():
    """Check if required files and dependencies exist"""
    print("🔍 Checking requirements...")
    
    # Check .env file
    if not Path(".env").exists():
        print("❌ .env file not found!")
        print("📝 Please create .env file with:")
        print("   OPENAI_API_KEY=your_key")
        print("   VOYAGE_API_KEY=your_key")
        print("   NEO4J_URI=bolt://localhost:7687")
        print("   NEO4J_USERNAME=neo4j")
        print("   NEO4J_PASSWORD=societybuilder123")
        print("   REDIS_URL=redis://localhost:6379/0")
        return False
    
    # Check data file
    if not Path("data/Anurag_Trivedi.json").exists():
        print("❌ Data file not found: data/Anurag_Trivedi.json")
        return False
    
    # Check storage
    storage_exists = Path("storage/global").exists()
    
    print("✅ Requirements check passed")
    print(f"📊 Data ingested: {'Yes' if storage_exists else 'No'}")
    print()
    
    return True

def start_docker_services():
    """Start Docker services (Neo4j + Redis)"""
    print("🐳 Starting Docker services (Neo4j + Redis)...")
    try:
        subprocess.run(["docker-compose", "up", "-d"], check=True)
        print("✅ Docker services started")
        print("   - Neo4j: bolt://localhost:7687")
        print("   - Neo4j Browser: http://localhost:7474")
        print("   - Redis: localhost:6379")
        print("   - Redis Commander: http://localhost:8081")
        print("⏳ Waiting for services to be ready (10 seconds)...")
        time.sleep(2)
    except subprocess.CalledProcessError:
        print("⚠️  Docker services failed to start (optional)")
    except FileNotFoundError:
        print("⚠️  Docker not found (optional - app will work without it)")
    print()

def _detect_datasets() -> List[Dict[str, str]]:
    """Return list of available dataset metadata (filename, label, size)."""
    dataset_dir = Path("data")
    available: List[Dict[str, str]] = []
    for meta in DATASETS:
        path = dataset_dir / meta["filename"]
        if path.exists():
            size_mb = path.stat().st_size / (1024 * 1024)
            available.append(
                {
                    "filename": meta["filename"],
                    "label": meta["label"],
                    "path": str(path),
                    "size_mb": size_mb,
                }
            )
    return available


def _describe_datasets(datasets: List[Dict[str, str]]) -> None:
    """Pretty-print dataset overview."""
    print(f"📁 Found {len(datasets)} dataset(s):")
    for ds in datasets:
        print(f"   - {ds['label']}  ({ds['size_mb']:.2f} MB)")
    print("   ✓ URLs and profile data preserved")
    print("   ✓ Ready for RAG + Persona pipeline")
    print()


def _run_ingest_script(script_name: str, extra_args: List[str] | None = None) -> bool:
    """Helper to run ingestion scripts with consistent error handling."""
    args = [sys.executable, script_name]
    if extra_args:
        args.extend(extra_args)
    try:
        subprocess.run(args, check=True)
        return True
    except subprocess.CalledProcessError:
        print(f"❌ Script failed: python {' '.join(args[1:])}")
        return False
    except FileNotFoundError:
        print(f"❌ Script not found: {script_name}")
        return False


def check_ingestion():
    """Check if data needs to be ingested for both vector store and Neo4j."""
    vector_store_exists = Path("storage/global/docstore.json").exists()
    available_datasets = _detect_datasets()

    if not available_datasets:
        print("❌ No datasets found!")
        print("   Expected at least one of:")
        for meta in DATASETS:
            print(f"   - data/{meta['filename']}")
        return False

    _describe_datasets(available_datasets)

    if vector_store_exists:
        print("✅ Vector store data already ingested")
    else:
        print("📊 Vector store data not ingested yet")
        print("🔄 Starting vector store ingestion...")
        print()

        if len(available_datasets) == 2:
            print("🎯 Using dual dataset ingestion (merges both files)")
            ingest_script = "ingest_both_datasets.py"
        else:
            only_dataset = available_datasets[0]["filename"]
            if only_dataset == "rag_dataset.json":
                print("🎯 Using rag_dataset.json (posts with URLs)")
            else:
                print("🎯 Using Anurag_Trivedi.json (transcribed reels)")
            ingest_script = "ingest_rag_dataset.py"  # Handles either format

        print("⏱️  This may take 2-3 minutes with Voyage AI (1024-dim embeddings)")
        print()

        if not _run_ingest_script(ingest_script):
            print(f"💡 Try running manually: python {ingest_script}")
            return False
        print("✅ Vector store ingestion completed")

    # Always ingest to Neo4j to keep graph in sync
    print()
    print("📊 Ingesting data to Neo4j for Digital Persona...")
    if _run_ingest_script("ingest_neo4j.py"):
        print("✅ Neo4j ingestion completed")
        print("   ✓ Creator profiles, reels, and hashtags stored in graph")
        print("   ✓ Ready for RAFT-enhanced persona chat")
        return True

    print("💡 Try running manually: python ingest_neo4j.py")
    return False

def start_flask_app():
    """Start Flask web application"""
    print("\n" + "=" * 70)
    print("  🌐 Starting Flask Web Application")
    print("=" * 70)
    print()
    print("📍 Application will be available at:")
    print("   🔗 http://localhost:5000")
    print()
    print("📊 Docker services:")
    print("   🔗 Neo4j: bolt://localhost:7687")
    print("   🔗 Neo4j Browser: http://localhost:7474 (neo4j/societybuilder123)")
    print("   🔗 Redis: localhost:6379")
    print("   🔗 Redis Commander: http://localhost:8081")
    print()
    print("💡 Press Ctrl+C to stop the server")
    print("=" * 70)
    print()
    
    try:
        subprocess.run([sys.executable, "flask_app.py"])
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...")
        print("✅ Application stopped")

def main():
    """Main startup sequence"""
    print_header()
    
    # Step 1: Check requirements
    if not check_requirements():
        sys.exit(1)
    
    # Step 2: Start Docker services (optional)
    start_docker_services()
    
    # Step 3: Check/Run data ingestion
    if not check_ingestion():
        print("⚠️  Continuing without full data ingestion")
        print()
    
    # Step 4: Start Flask app
    start_flask_app()

if __name__ == "__main__":
    main()

