import asyncio
import os
import shutil
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from src import config

async def reset_system():
    print("🛑 STARTING SYSTEM RESET")
    print("============================================")
    
    # 1. Clear LightRAG Working Directory
    if config.LIGHTRAG_WORK_DIR.exists():
        print(f"🗑️  Deleting LightRAG store in {config.LIGHTRAG_WORK_DIR}...")
        try:
            shutil.rmtree(config.LIGHTRAG_WORK_DIR)
            print("   ✅ Deleted LightRAG directory")
        except Exception as e:
            print(f"   ❌ Failed to delete LightRAG directory: {e}")
            
    config.LIGHTRAG_WORK_DIR.mkdir(parents=True, exist_ok=True)

    # Clear multi-source LightRAG store directories
    if config.SOURCES_DIR.exists():
        print(f"🗑️  Scanning multi-source directories in {config.SOURCES_DIR}...")
        for source_dir in config.SOURCES_DIR.iterdir():
            if source_dir.is_dir():
                lr_store = source_dir / "lightrag_store"
                if lr_store.exists():
                    print(f"   - Deleting LightRAG store for source {source_dir.name}...")
                    try:
                        shutil.rmtree(lr_store)
                        print("     ✅ Deleted source LightRAG store")
                    except Exception as e:
                        print(f"     ❌ Failed to delete source LightRAG store: {e}")
                
                # Delete metadata inside input folder
                metadata_file = source_dir / "input" / ".file_metadata.json"
                if metadata_file.exists():
                    try:
                        metadata_file.unlink()
                        print(f"   ✅ Deleted file metadata for source {source_dir.name}")
                    except Exception as e:
                        print(f"   ❌ Failed to delete metadata for source {source_dir.name}: {e}")
    
    # 2. Clear Legacy Input Directory Metadata
    metadata_file = config.INPUT_DIR / ".file_metadata.json"
    if metadata_file.exists():
        try:
            metadata_file.unlink()
            print("✅ Deleted legacy file metadata")
        except Exception as e:
            print(f"❌ Failed to delete legacy metadata: {e}")

    # 3. Clear Neo4j
    print("\n🧹 Clearing Neo4j Database...")
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
        )
        async with driver.session() as session:
            # Note: neo4j python driver is sync by default unless using async driver?
            # config.py usage suggests sync driver in `check_neo4j_connection`.
            # Let's check if we can use sync here for simplicity and robustness.
            # Actually, let's use the sync driver to avoid async loop issues if possible, 
            # or wrap in run_in_executor if needed. 
            # But the driver usage in api.py is sync in `check_neo4j_connection` and `test_ingestion` (sync part).
            pass
        driver.close()
        
        # Re-opening properly
        driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
        )
        with driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
            print("   ✅ Neo4j database cleared")
        driver.close()
            
    except Exception as e:
        print(f"   ❌ Failed to clear Neo4j: {e}")

    # 4. Clear Milvus
    print("\n🧹 Clearing Milvus Collections...")
    try:
        from pymilvus import connections, utility
        connections.connect(alias="default", uri=config.MILVUS_URI, user=config.MILVUS_USER, password=config.MILVUS_PASSWORD)
        
        collections = utility.list_collections()
        for col in collections:
            utility.drop_collection(col)
            print(f"   ✅ Dropped collection: {col}")
        
        connections.disconnect("default")
        print("   ✅ Milvus cleared")
    except Exception as e:
        print(f"   ❌ Failed to clear Milvus: {e}")

    print("\n✅ SYSTEM RESET COMPLETE")
    print("============================================")

if __name__ == "__main__":
    try:
        # Use asyncio.run for the main entry point to ensure proper loop handling
        # But wait, Neo4j and Milvus parts used above are synchronous calls (blocking).
        # We can just run them synchronously to avoid "Event loop is closed" entirely 
        # for the database parts if we don't need async there.
        # However, `reset_system` function is defined as `async`. 
        # Let's make it sync for robustness if we don't need async IO.
        # RAG init is async, but we are NOT initializing RAG here, just cleaning up.
        
        # Redefining as sync for absolute safety against async loop issues
        pass
    except ImportError:
        pass

# --- Sync Version for Robustness ---
def reset_system_sync():
    print("🛑 STARTING SYSTEM RESET")
    print("============================================")
    
    # 1. Clear LightRAG Working Directory
    if config.LIGHTRAG_WORK_DIR.exists():
        print(f"🗑️  Deleting LightRAG store in {config.LIGHTRAG_WORK_DIR}...")
        try:
            shutil.rmtree(config.LIGHTRAG_WORK_DIR)
            print("   ✅ Deleted LightRAG directory")
        except Exception as e:
            print(f"   ❌ Failed to delete LightRAG directory: {e}")
            
    config.LIGHTRAG_WORK_DIR.mkdir(parents=True, exist_ok=True)

    # Clear multi-source LightRAG store directories
    if config.SOURCES_DIR.exists():
        print(f"🗑️  Scanning multi-source directories in {config.SOURCES_DIR}...")
        for source_dir in config.SOURCES_DIR.iterdir():
            if source_dir.is_dir():
                lr_store = source_dir / "lightrag_store"
                if lr_store.exists():
                    print(f"   - Deleting LightRAG store for source {source_dir.name}...")
                    try:
                        shutil.rmtree(lr_store)
                        print("     ✅ Deleted source LightRAG store")
                    except Exception as e:
                        print(f"     ❌ Failed to delete source LightRAG store: {e}")
                
                # Delete metadata inside input folder
                metadata_file = source_dir / "input" / ".file_metadata.json"
                if metadata_file.exists():
                    try:
                        metadata_file.unlink()
                        print(f"   ✅ Deleted file metadata for source {source_dir.name}")
                    except Exception as e:
                        print(f"   ❌ Failed to delete metadata for source {source_dir.name}: {e}")
    
    # 2. Clear Legacy Metadata
    metadata_file = config.INPUT_DIR / ".file_metadata.json"
    if metadata_file.exists():
        try:
            metadata_file.unlink()
            print("✅ Deleted legacy file metadata")
        except Exception as e:
            print(f"❌ Failed to delete legacy metadata: {e}")

    # 3. Clear Neo4j
    print("\n🧹 Clearing Neo4j Database...")
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
        )
        with driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
            print("   ✅ Neo4j database cleared")
        driver.close()
    except Exception as e:
        print(f"   ❌ Failed to clear Neo4j: {e}")

    # 4. Clear Milvus
    print("\n🧹 Clearing Milvus Collections...")
    try:
        from pymilvus import connections, utility
        print(f"   Connecting to Milvus at {config.MILVUS_URI}...")
        connections.connect(alias="default", uri=config.MILVUS_URI, user=config.MILVUS_USER, password=config.MILVUS_PASSWORD)
        
        collections = utility.list_collections()
        for col in collections:
             utility.drop_collection(col)
             print(f"   ✅ Dropped collection: {col}")
        
        connections.disconnect("default")
        print("   ✅ Milvus cleared")
    except Exception as e:
        print(f"   ❌ Failed to clear Milvus: {e}")

    print("\n✅ SYSTEM RESET COMPLETE")
    print("============================================")

if __name__ == "__main__":
    reset_system_sync()
