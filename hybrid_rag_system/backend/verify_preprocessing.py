
import asyncio
import os
import sys

# Add src to path
sys.path.append(os.path.join(os.getcwd(), "src"))

from src.ingest import clean_text
from src.prompts import ENTITY_TYPES, RELATIONS, BILINGUAL_ENTITY_EXTRACTION_PROMPT

def test_cleaning():
    print("--- Testing Text Cleaning ---")
    raw_text = """
    Banque Centrale de Tunisie - Page 1
    Circulaire aux Banques
    Il est recom-
    mandé de suivre...
    """
    
    cleaned = clean_text(raw_text)
    print(f"Original:\n{raw_text}")
    print(f"Cleaned:\n{cleaned}")
    
    assert "Banque Centrale de Tunisie - Page 1" not in cleaned
    assert "recommandé" in cleaned
    print("✅ Text cleaning passed!")

def test_ontology():
    print("\n--- Testing Ontology ---")
    print(f"Entities ({len(ENTITY_TYPES)}): {', '.join(ENTITY_TYPES)}")
    print(f"Relations ({len(RELATIONS)}): {', '.join(RELATIONS)}")
    
    assert "Date_Application" in ENTITY_TYPES
    assert "Montant" in ENTITY_TYPES
    assert "ABROGE" in RELATIONS
    print("✅ Ontology Check passed!")

if __name__ == "__main__":
    test_cleaning()
    test_ontology()
