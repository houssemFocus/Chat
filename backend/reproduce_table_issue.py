import os
import sys

# Add the backend directory to the path so we can import document_generator
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from document_generator import DocumentGenerator

def reproduce_table_issue():
    content = """
# Test Report with Table and Edge Cases

This is a test to see how tables and complex tags are rendered.

## Tag Edge Cases
- Triple symbols: ***Bold and Italic***
- Mismatched single stars: **Bold with * star** and *italic*
- Multiple triples: ***One*** and ***Two***
- Empty-ish: *** ***
- Underscores: ___Underscored Bold Italic___ and __Bold__ and _Italic_

## 2.2 Core Features
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-006 | Users shall be able to create new records | High |
| FR-007 | Users shall be able to **view** existing records | High |
| FR-008 | Users shall be able to *edit* existing records | High |
| FR-009 | Users shall be able to ***delete*** records | Medium |
"""
    title = "Table Rendering Test"
    
    print("Generating PDF...")
    result = DocumentGenerator.generate_pdf(content, title)
    print(f"PDF generated: {result}")
    
    file_id, filename = result
    file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'generated_files', filename)
    print(f"File path: {file_path}")
    
    if os.path.exists(file_path):
        print(f"File exists and size is {os.path.getsize(file_path)} bytes.")
    else:
        print("File does not exist!")

if __name__ == "__main__":
    reproduce_table_issue()
