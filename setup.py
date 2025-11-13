#!/usr/bin/env python3
"""
🚀 SocietyBuilder AI - Initial Setup Script

This script handles the complete initial setup:
1. Checks Python version and dependencies
2. Creates necessary directories
3. Sets up .env file
4. Installs Python packages
5. Validates Docker setup (optional)
6. Checks for data files
7. Provides next steps

Run this once before starting the application for the first time.
"""
import os
import sys
import subprocess
import shutil
from pathlib import Path
from typing import Dict, List, Tuple


# Minimum required Python version
MIN_PYTHON_VERSION = (3, 9)

# Required environment variables
REQUIRED_ENV_VARS = {
    "OPENAI_API_KEY": "Your OpenAI API key (for GPT models)",
    "VOYAGE_API_KEY": "Your Voyage AI API key (for embeddings)",
    "NEO4J_URI": "bolt://localhost:7687",
    "NEO4J_USERNAME": "neo4j",
    "NEO4J_PASSWORD": "societybuilder123",
    "REDIS_URL": "redis://localhost:6379/0",
}

# Expected data files
EXPECTED_DATA_FILES = [
    "data/rag_dataset.json",
    "data/Anurag_Trivedi.json",
]

# Required directories
REQUIRED_DIRS = [
    "data",
    "storage",
    "logs",
    "templates",
    "static",
]


def print_header():
    """Print setup header"""
    print("\n" + "=" * 70)
    print("  🛠️  SocietyBuilder AI - Initial Setup")
    print("=" * 70)
    print()
    print("  This script will guide you through the initial setup process.")
    print("  Please follow the prompts carefully.")
    print()
    print("=" * 70)
    print()


def print_section(title: str):
    """Print section header"""
    print()
    print("-" * 70)
    print(f"  {title}")
    print("-" * 70)
    print()


def check_python_version() -> bool:
    """Check if Python version meets requirements"""
    print_section("Step 1: Checking Python Version")
    
    current_version = sys.version_info[:2]
    version_str = f"{current_version[0]}.{current_version[1]}"
    min_version_str = f"{MIN_PYTHON_VERSION[0]}.{MIN_PYTHON_VERSION[1]}"
    
    print(f"📍 Current Python version: {version_str}")
    print(f"✅ Required Python version: {min_version_str}+")
    print()
    
    if current_version < MIN_PYTHON_VERSION:
        print(f"❌ Python {min_version_str} or higher is required!")
        print(f"   You have Python {version_str}")
        print()
        print("💡 Please upgrade Python:")
        print("   • Visit: https://www.python.org/downloads/")
        print("   • Or use pyenv: pyenv install 3.11")
        return False
    
    print(f"✅ Python version {version_str} is compatible")
    return True


def create_directories() -> bool:
    """Create required directories"""
    print_section("Step 2: Creating Directories")
    
    all_created = True
    for dir_path in REQUIRED_DIRS:
        path = Path(dir_path)
        if path.exists():
            print(f"✅ Directory exists: {dir_path}")
        else:
            try:
                path.mkdir(parents=True, exist_ok=True)
                print(f"✅ Created directory: {dir_path}")
            except Exception as e:
                print(f"❌ Failed to create {dir_path}: {e}")
                all_created = False
    
    return all_created


def setup_env_file() -> bool:
    """Create or update .env file"""
    print_section("Step 3: Setting Up Environment Variables")
    
    env_path = Path(".env")
    env_exists = env_path.exists()
    
    if env_exists:
        print(f"📄 Found existing .env file")
        response = input("   Do you want to update it? (y/N): ").strip().lower()
        if response != 'y':
            print("   ⏭️  Skipping .env update")
            return True
        print()
    
    print("🔧 Setting up environment variables...")
    print()
    
    # Load existing values if file exists
    existing_values = {}
    if env_exists:
        try:
            with open(env_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        existing_values[key.strip()] = value.strip()
        except Exception as e:
            print(f"⚠️  Warning: Could not read existing .env: {e}")
    
    # Collect values
    env_values = {}
    for var_name, description in REQUIRED_ENV_VARS.items():
        existing_value = existing_values.get(var_name, "")
        
        print(f"📝 {var_name}")
        print(f"   Description: {description}")
        
        if existing_value:
            print(f"   Current value: {existing_value[:20]}{'...' if len(existing_value) > 20 else ''}")
            prompt = f"   New value (press Enter to keep current): "
        else:
            prompt = f"   Enter value: "
        
        new_value = input(prompt).strip()
        
        if new_value:
            env_values[var_name] = new_value
        elif existing_value:
            env_values[var_name] = existing_value
        else:
            # Use default for non-secret values
            if var_name in ["NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "REDIS_URL"]:
                env_values[var_name] = description
                print(f"   ℹ️  Using default: {description}")
            else:
                print(f"   ⚠️  Warning: {var_name} not set")
        
        print()
    
    # Write .env file
    try:
        with open(env_path, 'w') as f:
            f.write("# SocietyBuilder AI - Environment Configuration\n")
            f.write("# Generated by setup.py\n\n")
            
            f.write("# API Keys\n")
            f.write(f"OPENAI_API_KEY={env_values.get('OPENAI_API_KEY', '')}\n")
            f.write(f"VOYAGE_API_KEY={env_values.get('VOYAGE_API_KEY', '')}\n\n")
            
            f.write("# Neo4j Configuration\n")
            f.write(f"NEO4J_URI={env_values.get('NEO4J_URI', 'bolt://localhost:7687')}\n")
            f.write(f"NEO4J_USERNAME={env_values.get('NEO4J_USERNAME', 'neo4j')}\n")
            f.write(f"NEO4J_PASSWORD={env_values.get('NEO4J_PASSWORD', 'societybuilder123')}\n\n")
            
            f.write("# Redis Configuration\n")
            f.write(f"REDIS_URL={env_values.get('REDIS_URL', 'redis://localhost:6379/0')}\n")
        
        print("✅ .env file created successfully")
        return True
        
    except Exception as e:
        print(f"❌ Failed to create .env file: {e}")
        return False


def install_dependencies() -> bool:
    """Install Python dependencies"""
    print_section("Step 4: Installing Python Dependencies")
    
    requirements_file = Path("requirements.txt")
    if not requirements_file.exists():
        print("❌ requirements.txt not found!")
        print("   Please ensure requirements.txt exists in the project root")
        return False
    
    print("📦 Installing Python packages...")
    print("   This may take a few minutes...")
    print()
    
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            check=True
        )
        print()
        print("✅ Python dependencies installed successfully")
        return True
        
    except subprocess.CalledProcessError as e:
        print()
        print(f"❌ Failed to install dependencies: {e}")
        print()
        print("💡 Try manually:")
        print(f"   {sys.executable} -m pip install -r requirements.txt")
        return False


def check_docker() -> Tuple[bool, bool]:
    """Check if Docker is available and docker-compose.yml exists"""
    print_section("Step 5: Checking Docker (Optional)")
    
    docker_available = False
    compose_exists = False
    
    # Check Docker
    try:
        subprocess.run(
            ["docker", "--version"],
            check=True,
            capture_output=True
        )
        docker_available = True
        print("✅ Docker is installed")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("⚠️  Docker not found (optional - app works without it)")
    
    # Check docker-compose.yml
    compose_file = Path("docker-compose.yml")
    if compose_file.exists():
        compose_exists = True
        print("✅ docker-compose.yml found")
    else:
        print("⚠️  docker-compose.yml not found")
    
    print()
    if docker_available and compose_exists:
        print("ℹ️  Docker services (Neo4j + Redis) can be started with:")
        print("   docker-compose up -d")
        print()
        print("   Note: These services are optional. The app will work")
        print("         with basic functionality even without Docker.")
    
    return docker_available, compose_exists


def check_data_files() -> List[str]:
    """Check for data files"""
    print_section("Step 6: Checking Data Files")
    
    found_files = []
    missing_files = []
    
    for file_path in EXPECTED_DATA_FILES:
        path = Path(file_path)
        if path.exists():
            size_mb = path.stat().st_size / (1024 * 1024)
            found_files.append(file_path)
            print(f"✅ Found: {file_path} ({size_mb:.2f} MB)")
        else:
            missing_files.append(file_path)
            print(f"⚠️  Missing: {file_path}")
    
    print()
    if missing_files:
        print("💡 Missing data files:")
        for file_path in missing_files:
            print(f"   • {file_path}")
        print()
        print("   You need at least one of these files to run the application.")
        print("   Please add your data files to the 'data' directory.")
    
    return found_files


def print_next_steps(
    python_ok: bool,
    dirs_ok: bool,
    env_ok: bool,
    deps_ok: bool,
    docker_available: bool,
    compose_exists: bool,
    data_files: List[str]
):
    """Print next steps based on setup results"""
    print_section("Setup Summary")
    
    print("📊 Setup Status:")
    print(f"   {'✅' if python_ok else '❌'} Python version")
    print(f"   {'✅' if dirs_ok else '❌'} Directories created")
    print(f"   {'✅' if env_ok else '❌'} Environment variables configured")
    print(f"   {'✅' if deps_ok else '❌'} Dependencies installed")
    print(f"   {'✅' if docker_available else '⚠️ '} Docker available (optional)")
    print(f"   {'✅' if data_files else '⚠️ '} Data files present")
    print()
    
    all_critical_ok = python_ok and dirs_ok and env_ok and deps_ok
    
    if all_critical_ok and data_files:
        print("=" * 70)
        print("  🎉 Setup Complete!")
        print("=" * 70)
        print()
        print("📋 Next Steps:")
        print()
        
        if docker_available and compose_exists:
            print("1️⃣  Start Docker services (Neo4j + Redis):")
            print("   docker-compose up -d")
            print()
        
        print("2️⃣  Start the application:")
        print("   python start.py")
        print()
        print("   This will:")
        print("   • Ingest your data (first time only)")
        print("   • Start the Flask web server")
        print("   • Open the app at http://localhost:5000")
        print()
        
        print("💡 Alternative: Manual data ingestion")
        print("   python ingest_both_datasets.py  # For both datasets")
        print("   python ingest_rag_dataset.py    # For rag_dataset.json only")
        print("   python ingest_neo4j.py          # For Neo4j graph database")
        print()
        
    elif all_critical_ok:
        print("⚠️  Setup mostly complete, but data files are missing")
        print()
        print("📋 Next Steps:")
        print()
        print("1️⃣  Add data files to the 'data' directory:")
        for file_path in EXPECTED_DATA_FILES:
            print(f"   • {file_path}")
        print()
        print("2️⃣  Then run:")
        print("   python start.py")
        print()
        
    else:
        print("❌ Setup incomplete - please fix the errors above")
        print()
        print("💡 Common issues:")
        if not python_ok:
            print("   • Upgrade Python to 3.9 or higher")
        if not env_ok:
            print("   • Add API keys to .env file")
        if not deps_ok:
            print("   • Install dependencies: pip install -r requirements.txt")
        print()
    
    print("=" * 70)
    print()


def main():
    """Main setup function"""
    print_header()
    
    # Run setup steps
    python_ok = check_python_version()
    if not python_ok:
        print()
        print("❌ Cannot continue without compatible Python version")
        sys.exit(1)
    
    dirs_ok = create_directories()
    env_ok = setup_env_file()
    deps_ok = install_dependencies()
    docker_available, compose_exists = check_docker()
    data_files = check_data_files()
    
    # Print summary and next steps
    print_next_steps(
        python_ok=python_ok,
        dirs_ok=dirs_ok,
        env_ok=env_ok,
        deps_ok=deps_ok,
        docker_available=docker_available,
        compose_exists=compose_exists,
        data_files=data_files
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Setup failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)