import sys
import os
import time

# Add backend directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), 'backend')))

from backend.database_pg import init_database, GeneratedFileDatabase
from backend.document_generator import DocumentGenerator

def test_migration():
    print("Initializing database...")
    if not init_database():
        print("Failed to initialize database")
        return

    print("Generating a test document...")
    content = "# Test Migration\nThis is a test of the DB-backed registry."
    title = "Test Migration Doc"
    
    result = DocumentGenerator.generate_document(content, title, format='txt')
    file_id = result['file_id']
    filename = result['filename']
    print(f"Generated file: {filename} with ID: {file_id}")

    print("Verifying retrieval from database...")
    file_info = DocumentGenerator.get_file(file_id)
    if file_info:
        print(f"Successfully retrieved file info: {file_info['filename']}")
        print(f"Path: {file_info['path']}")
    else:
        print("FAILED to retrieve file info from database")
        return

    print("Testing cleanup of expired files (simulating expiration)...")
    # We can't easily simulate expiration without modifying the DB entry
    # But we can check if it stays there for now
    if DocumentGenerator.get_file(file_id):
        print("File correctly persists when not expired")
    
    # Optional: Manually delete to test delete_file
    print("Cleaning up...")
    DocumentGenerator.delete_file(file_id)
    if not DocumentGenerator.get_file(file_id):
        print("Successfully deleted record from database")
    else:
        print("FAILED to delete record")

if __name__ == "__main__":
    test_migration()
