import fitz
import sys
import os

# Paths to sample files
files = [
    r"c:\Users\pc\Desktop\RAG\bct_documents\bct_documents\french\Cir_2024_14_fr.pdf",
    r"c:\Users\pc\Desktop\RAG\bct_documents\bct_documents\french\Note_2023_29_fr.pdf"
]

def inspect():
    for fpath in files:
        if not os.path.exists(fpath):
            print(f"File not found: {fpath}")
            continue
            
        print(f"\n--- Inspecting {os.path.basename(fpath)} ---")
        try:
            doc = fitz.open(fpath)
            # Read first 2 pages
            for i in range(min(2, len(doc))):
                page = doc[i]
                text = page.get_text()
                print(f"[Page {i+1}]\n{text[:1000]}") # Print first 1000 chars
                print("-" * 40)
            doc.close()
        except Exception as e:
            print(f"Error reading {fpath}: {e}")

if __name__ == "__main__":
    inspect()
