"""
File processing utilities for extracting text from various document formats.
Supports PDF, DOCX, XLSX, PPTX, TXT, and CSV files.
"""

import io
import csv
from typing import Dict, Any
from PyPDF2 import PdfReader
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
import pandas as pd
from pdf_image_processor import PDFImageProcessor


class FileProcessor:
    """Main class for processing different file types and extracting text content."""
    
    # Maximum file size: 50MB
    MAX_FILE_SIZE = 50 * 1024 * 1024
    
    # Supported file extensions (Comprehensive list)
    SUPPORTED_EXTENSIONS = {
        # Documents
        '.pdf', '.txt', '.rtf', '.odt', '.ods', '.odp', '.csv', '.tsv', 
        '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.pages', '.numbers', '.key',
        # Web
        '.html', '.htm', '.xhtml', '.css', '.scss', '.sass', '.less', 
        '.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs', '.json', '.xml', 
        '.vue', '.svelte', '.php', '.jsp', '.asp', '.aspx', '.wasm',
        # Python
        '.py', '.pyw', '.pyx', '.pxd', '.pxi', '.pyi', '.pyc', '.pyd', '.ipynb',
        # Java/JVM
        '.java', '.class', '.jar', '.kt', '.kts', '.scala', '.groovy', '.clj', '.cljs', '.cljc',
        # C/C++
        '.c', '.cpp', '.cc', '.cxx', '.h', '.hpp', '.hh', '.hxx', '.m', '.mm',
        # C#/.NET
        '.cs', '.fs', '.fsx', '.fsi', '.vb',
        # Go, Rust, Swift
        '.go', '.rs', '.rlib', '.swift',
        # Scripting
        '.rb', '.erb', '.rake', '.gemspec', '.pl', '.pm', '.t', '.lua', '.dart',
        # Shell
        '.sh', '.bash', '.zsh', '.fish', '.bat', '.cmd', '.ps1', '.psm1', '.psd1', '.awk', '.sed',
        # Config & Data
        '.yaml', '.yml', '.toml', '.ini', '.conf', '.cfg', '.env', '.properties', '.plist',
        '.tf', '.tfvars', '.hcl', '.dockerfile', '.mk', '.makefile',
        # Markdown & Documentation
        '.md', '.mdx', '.rst', '.adoc', '.tex', '.latex', '.org', '.wiki',
        # Other Languages
        '.r', '.jl', '.ex', '.exs', '.erl', '.hrl', '.hs', '.lhs', '.v', '.sv', '.vhdl',
        '.asm', '.s', '.pas', '.d', '.nim', '.zig', '.cr', '.elm', '.purs', '.sol', '.vy',
        # Logs & Misc
        '.log', '.out', '.err', '.bak', '.tmp', '.lock', '.gitignore', '.npmignore', '.dockerignore'
    }
    
    @staticmethod
    def get_file_extension(filename: str) -> str:
        """Extract file extension from filename."""
        return filename.lower().split('.')[-1] if '.' in filename else ''
    
    @staticmethod
    def is_supported(filename: str) -> bool:
        """Check if file type is supported."""
        ext = f".{FileProcessor.get_file_extension(filename)}"
        # Support extensionless files like Dockerfile or Makefile by checking filename
        if not FileProcessor.get_file_extension(filename):
            ext = f".{filename.lower()}"
            
        return ext in FileProcessor.SUPPORTED_EXTENSIONS
    
    @staticmethod
    def process_pdf(file_content: bytes, model: str = None) -> str:
        """
        Extract text from PDF file and replace images with AI-generated descriptions.
        Uses PyMuPDF for image extraction and specified model for description generation.

        Args:
            file_content: Binary content of the PDF file
            model: Optional model name to use for image descriptions. If not provided, will auto-detect.
        """
        try:
            # Use the new PDF image processor to extract text and describe images
            return PDFImageProcessor.process_pdf_with_image_descriptions(file_content, model)
        except Exception as e:
            # If image processing fails, fall back to basic text extraction
            print(f"Warning: Image processing failed, falling back to basic text extraction: {str(e)}")
            try:
                pdf_file = io.BytesIO(file_content)
                reader = PdfReader(pdf_file)

                text_parts = []
                for page_num, page in enumerate(reader.pages, 1):
                    text = page.extract_text()
                    if text.strip():
                        text_parts.append(f"--- Page {page_num} ---\n{text}")

                return "\n\n".join(text_parts) if text_parts else "No text content found in PDF."
            except Exception as fallback_error:
                raise ValueError(f"Error processing PDF: {str(fallback_error)}")
    
    @staticmethod
    def process_docx(file_content: bytes) -> str:
        """Extract text from DOCX file."""
        try:
            doc_file = io.BytesIO(file_content)
            doc = Document(doc_file)
            
            text_parts = []
            
            # Extract paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # Extract tables
            for table in doc.tables:
                table_text = []
                for row in table.rows:
                    row_text = [cell.text.strip() for cell in row.cells]
                    table_text.append(" | ".join(row_text))
                if table_text:
                    text_parts.append("\n".join(table_text))
            
            return "\n\n".join(text_parts) if text_parts else "No text content found in document."
        except Exception as e:
            raise ValueError(f"Error processing DOCX: {str(e)}")
    
    @staticmethod
    def process_xlsx(file_content: bytes) -> str:
        """Extract text from XLSX file."""
        try:
            excel_file = io.BytesIO(file_content)
            workbook = load_workbook(excel_file, data_only=True)
            
            text_parts = []
            
            for sheet_name in workbook.sheetnames:
                sheet = workbook[sheet_name]
                text_parts.append(f"--- Sheet: {sheet_name} ---")
                
                rows_data = []
                for row in sheet.iter_rows(values_only=True):
                    # Filter out completely empty rows
                    if any(cell is not None and str(cell).strip() for cell in row):
                        row_text = [str(cell) if cell is not None else "" for cell in row]
                        rows_data.append(" | ".join(row_text))
                
                if rows_data:
                    text_parts.append("\n".join(rows_data))
            
            return "\n\n".join(text_parts) if text_parts else "No data found in spreadsheet."
        except Exception as e:
            raise ValueError(f"Error processing XLSX: {str(e)}")
    
    @staticmethod
    def process_pptx(file_content: bytes) -> str:
        """Extract text from PPTX file."""
        try:
            ppt_file = io.BytesIO(file_content)
            presentation = Presentation(ppt_file)
            
            text_parts = []
            
            for slide_num, slide in enumerate(presentation.slides, 1):
                slide_text = []
                slide_text.append(f"--- Slide {slide_num} ---")
                
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text)
                
                if len(slide_text) > 1:  # More than just the header
                    text_parts.append("\n".join(slide_text))
            
            return "\n\n".join(text_parts) if text_parts else "No text content found in presentation."
        except Exception as e:
            raise ValueError(f"Error processing PPTX: {str(e)}")
    
    @staticmethod
    def process_csv(file_content: bytes) -> str:
        """Extract text from CSV file."""
        try:
            csv_text = file_content.decode('utf-8')
            csv_file = io.StringIO(csv_text)
            reader = csv.reader(csv_file)

            rows = []
            for row in reader:
                if any(cell.strip() for cell in row):
                    rows.append(" | ".join(row))

            return "\n".join(rows) if rows else "No data found in CSV file."
        except Exception as e:
            raise ValueError(f"Error processing CSV: {str(e)}")

    @staticmethod
    def process_txt(file_content: bytes) -> str:
        """Extract text from TXT file."""
        try:
            # Try UTF-8 first, fall back to latin-1
            try:
                return file_content.decode('utf-8')
            except UnicodeDecodeError:
                return file_content.decode('latin-1')
        except Exception as e:
            raise ValueError(f"Error processing TXT: {str(e)}")

    @staticmethod
    def process_file(filename: str, file_content: bytes, model: str = None) -> Dict[str, Any]:
        """
        Process a file and extract its text content.

        Args:
            filename: Name of the file
            file_content: Binary content of the file
            model: Optional model name to use for PDF image descriptions. If not provided, will auto-detect.

        Returns:
            Dictionary with extracted text and metadata
        """
        # Validate file size
        if len(file_content) > FileProcessor.MAX_FILE_SIZE:
            raise ValueError(f"File size exceeds maximum allowed size of {FileProcessor.MAX_FILE_SIZE / (1024*1024)}MB")

        # Check if file type is supported
        if not FileProcessor.is_supported(filename):
            ext = f".{FileProcessor.get_file_extension(filename)}"
            raise ValueError(f"Unsupported file type: {ext}. Supported types: {', '.join(FileProcessor.SUPPORTED_EXTENSIONS)}")

        # Get file extension
        ext = f".{FileProcessor.get_file_extension(filename)}"

        # Process based on file type
        try:
            if ext == '.pdf':
                text = FileProcessor.process_pdf(file_content, model)
            elif ext in ['.docx', '.doc']:
                text = FileProcessor.process_docx(file_content)
            elif ext in ['.xlsx', '.xls']:
                text = FileProcessor.process_xlsx(file_content)
            elif ext in ['.pptx', '.ppt']:
                text = FileProcessor.process_pptx(file_content)
            elif ext == '.csv':
                text = FileProcessor.process_csv(file_content)
            elif ext in ['.txt', '.py', '.json', '.html', '.css', '.md', '.yaml', '.yml', '.sh', '.xml', '.sql', '.js', '.ts', '.jsx', '.tsx', '.c', '.cpp', '.h', '.java', '.go', '.rs', '.rb', '.php', '.log', '.ini', '.conf', '.env']:
                text = FileProcessor.process_txt(file_content)
            else:
                # Fallback: try to process as text anyway
                try:
                    text = FileProcessor.process_txt(file_content)
                except Exception:
                    raise ValueError(f"Unsupported file type and could not process as text: {ext}")

            return {
                'success': True,
                'filename': filename,
                'text': text,
                'size': len(file_content),
                'type': ext
            }
        except Exception as e:
            return {
                'success': False,
                'filename': filename,
                'error': str(e),
                'size': len(file_content),
                'type': ext
            }

