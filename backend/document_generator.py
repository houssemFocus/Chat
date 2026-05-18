"""
Document Generator Module
Generates PDF, DOCX, and TXT files from markdown content.
Files are stored temporarily for download with expiration.
"""

import os
import re
import uuid
import time
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from io import BytesIO

# Database integration
from database_oracle import GeneratedFileDatabase

# DOCX generation
from docx import Document as DocxDocument
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE

# Base directory for generated files
GENERATED_FILES_DIR = os.path.join(os.path.dirname(__file__), 'generated_files')
# Registry file for persistent storage
REGISTRY_FILE = os.path.join(GENERATED_FILES_DIR, '.file_registry.json')
# File expiration time in seconds (24 hours for better usability)
FILE_EXPIRATION_SECONDS = 86400


class DocumentGenerator:
    """Generates documents in various formats from markdown content."""

    @staticmethod
    def _ensure_directory():
        """Ensure the generated files directory exists."""
        Path(GENERATED_FILES_DIR).mkdir(parents=True, exist_ok=True)
    
    @staticmethod
    def _generate_filename(title: str, format: str) -> str:
        """Generate a unique filename with timestamp."""
        # Clean the title for filename use
        clean_title = re.sub(r'[^\w\s-]', '', title.lower())
        clean_title = re.sub(r'[-\s]+', '_', clean_title)[:50]
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = uuid.uuid4().hex[:8]
        return f"{clean_title}_{timestamp}_{unique_id}.{format}"
    
    @classmethod
    def _cleanup_expired_files(cls):
        """Remove expired files from storage and database."""
        try:
            expired_paths = GeneratedFileDatabase.cleanup_expired_files(FILE_EXPIRATION_SECONDS)
            
            for file_path in expired_paths:
                if file_path and os.path.exists(file_path):
                    try:
                        os.remove(file_path)
                    except Exception as e:
                        print(f"[DocumentGenerator] Error removing expired file {file_path}: {e}")
        except Exception as e:
            print(f"[DocumentGenerator] Error during cleanup: {e}")
    
    @staticmethod
    def _markdown_to_plain_text(markdown_content: str) -> str:
        """Convert markdown to plain text, removing formatting."""
        text = markdown_content
        # Remove code blocks
        text = re.sub(r'```[\s\S]*?```', lambda m: m.group(0).strip('`').split('\n', 1)[-1] if '\n' in m.group(0) else m.group(0).strip('`'), text)
        # Remove inline code
        text = re.sub(r'`([^`]+)`', r'\1', text)
        # Remove bold/italic
        text = re.sub(r'\*\*\*(.+?)\*\*\*', r'\1', text)
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'\*(.+?)\*', r'\1', text)
        text = re.sub(r'___(.+?)___', r'\1', text)
        text = re.sub(r'__(.+?)__', r'\1', text)
        text = re.sub(r'_(.+?)_', r'\1', text)
        # Remove headers but keep text
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        # Remove link formatting but keep text
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
        # Remove image formatting
        text = re.sub(r'!\[([^\]]*)\]\([^)]+\)', r'[Image: \1]', text)
        return text
    
    @classmethod
    def _save_to_db(cls, file_id: str, file_path: str, filename: str, file_format: str):
        """Helper to read file from disk and save metadata + content to DB."""
        # Ensure file is written to disk before reading for DB (sync for slow storage)
        time.sleep(0.1)
        
        file_content = None
        try:
            with open(file_path, 'rb') as f:
                file_content = f.read()
                print(f"[DocumentGenerator] Captured {len(file_content)} bytes for DB storage ({file_id})")
        except Exception as e:
            print(f"[DocumentGenerator] Error reading file for DB storage: {e}")

        # Always save to DB (even if content read failed, metadata is still useful)
        GeneratedFileDatabase.save_file(
            file_id=file_id,
            file_path=file_path,
            filename=filename,
            file_format=file_format,
            file_size=os.path.getsize(file_path) if os.path.exists(file_path) else 0,
            file_content=file_content
        )

    @classmethod
    def generate_txt(cls, content: str, title: str) -> Tuple[str, str]:
        """
        Generate a TXT file from content.
        Returns: (file_id, filename)
        """
        cls._ensure_directory()
        cls._cleanup_expired_files()

        filename = cls._generate_filename(title, 'txt')
        file_path = os.path.join(GENERATED_FILES_DIR, filename)

        # Convert markdown to plain text
        plain_text = cls._markdown_to_plain_text(content)

        # Add title at the top
        full_content = f"{title.upper()}\n{'=' * len(title)}\n\n{plain_text}"

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(full_content)

        file_id = uuid.uuid4().hex
        cls._save_to_db(file_id, file_path, filename, 'txt')

        return file_id, filename

    @classmethod
    def generate_docx(cls, content: str, title: str) -> Tuple[str, str]:
        """
        Generate a DOCX file from markdown content.
        Returns: (file_id, filename)
        """
        DocumentGenerator._ensure_directory()
        DocumentGenerator._cleanup_expired_files()
        
        filename = DocumentGenerator._generate_filename(title, 'docx')
        file_path = os.path.join(GENERATED_FILES_DIR, filename)
        
        doc = DocxDocument()
        
        # Add title
        title_para = doc.add_heading(title, level=0)
        title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # Add date
        date_para = doc.add_paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y')}")
        date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        doc.add_paragraph()  # Empty line
        
        # Parse and add content
        DocumentGenerator._add_markdown_to_docx(doc, content)
        
        doc.save(file_path)
        
        file_id = uuid.uuid4().hex
        cls._save_to_db(file_id, file_path, filename, 'docx')

        return file_id, filename

    @staticmethod
    def _add_markdown_to_docx(doc: DocxDocument, content: str):
        """Parse markdown content and add to DOCX document."""
        lines = content.split('\n')
        in_code_block = False
        code_lines = []

        for line in lines:
            # Handle code blocks
            if line.startswith('```'):
                if in_code_block:
                    # End code block - add accumulated code
                    if code_lines:
                        code_para = doc.add_paragraph()
                        code_run = code_para.add_run('\n'.join(code_lines))
                        code_run.font.name = 'Courier New'
                        code_run.font.size = Pt(10)
                        code_lines = []
                    in_code_block = False
                else:
                    in_code_block = True
                continue

            if in_code_block:
                code_lines.append(line)
                continue

            # Handle headers
            if line.startswith('#'):
                level = len(line.split()[0]) if line.split() else 1
                level = min(level, 6)
                text = line.lstrip('#').strip()
                if text:
                    doc.add_heading(text, level=level)
                continue

            # Handle bullet points
            if line.strip().startswith('- ') or line.strip().startswith('* '):
                text = line.strip()[2:]
                para = doc.add_paragraph(style='List Bullet')
                DocumentGenerator._add_formatted_text(para, text)
                continue

            # Handle numbered lists
            if re.match(r'^\s*\d+\.\s+', line):
                text = re.sub(r'^\s*\d+\.\s+', '', line)
                para = doc.add_paragraph(style='List Number')
                DocumentGenerator._add_formatted_text(para, text)
                continue

            # Regular paragraph
            if line.strip():
                para = doc.add_paragraph()
                DocumentGenerator._add_formatted_text(para, line)
            elif not in_code_block:
                # Empty line = paragraph break
                doc.add_paragraph()

    @staticmethod
    def _add_formatted_text(paragraph, text: str):
        """Add formatted text (bold, italic, code) to a paragraph."""
        # Pattern for bold, italic, and inline code
        pattern = r'(\*\*\*.*?\*\*\*|\*\*.*?\*\*|\*.*?\*|`[^`]+`)'
        parts = re.split(pattern, text)

        for part in parts:
            if not part:
                continue
            if part.startswith('***') and part.endswith('***'):
                run = paragraph.add_run(part[3:-3])
                run.bold = True
                run.italic = True
            elif part.startswith('**') and part.endswith('**'):
                run = paragraph.add_run(part[2:-2])
                run.bold = True
            elif part.startswith('*') and part.endswith('*'):
                run = paragraph.add_run(part[1:-1])
                run.italic = True
            elif part.startswith('`') and part.endswith('`'):
                run = paragraph.add_run(part[1:-1])
                run.font.name = 'Courier New'
                run.font.size = Pt(10)
            else:
                paragraph.add_run(part)

    @classmethod
    def generate_pdf(cls, content: str, title: str) -> Tuple[str, str]:
        """
        Generate a professional PDF file from markdown content using reportlab.
        Returns: (file_id, filename)
        """
        cls._ensure_directory()
        cls._cleanup_expired_files()

        filename = cls._generate_filename(title, 'pdf')
        file_path = os.path.join(GENERATED_FILES_DIR, filename)

        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch, cm
            from reportlab.lib.colors import HexColor, black, white, grey
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Preformatted,
                Table, TableStyle, PageBreak, ListFlowable, ListItem,
                KeepTogether, HRFlowable
            )
            from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
            from reportlab.platypus.tableofcontents import TableOfContents

            # Professional color scheme
            PRIMARY_COLOR = HexColor('#2563eb')  # Blue
            SECONDARY_COLOR = HexColor('#1e40af')  # Dark blue
            ACCENT_COLOR = HexColor('#3b82f6')  # Light blue
            TEXT_COLOR = HexColor('#1f2937')  # Dark gray
            MUTED_COLOR = HexColor('#6b7280')  # Gray
            CODE_BG = HexColor('#f3f4f6')  # Light gray

            # Create document with better margins
            doc = SimpleDocTemplate(
                file_path,
                pagesize=letter,
                rightMargin=0.75*inch,
                leftMargin=0.75*inch,
                topMargin=0.75*inch,
                bottomMargin=0.75*inch
            )

            styles = getSampleStyleSheet()

            # Professional custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Title'],
                fontSize=28,
                spaceAfter=6,
                alignment=TA_CENTER,
                textColor=PRIMARY_COLOR,
                fontName='Helvetica-Bold'
            )

            subtitle_style = ParagraphStyle(
                'Subtitle',
                parent=styles['Normal'],
                fontSize=12,
                alignment=TA_CENTER,
                textColor=MUTED_COLOR,
                spaceAfter=30
            )

            h1_style = ParagraphStyle(
                'Heading1Custom',
                parent=styles['Heading1'],
                fontSize=20,
                spaceAfter=12,
                spaceBefore=24,
                textColor=PRIMARY_COLOR,
                fontName='Helvetica-Bold',
                borderPadding=(0, 0, 8, 0)
            )

            h2_style = ParagraphStyle(
                'Heading2Custom',
                parent=styles['Heading2'],
                fontSize=16,
                spaceAfter=10,
                spaceBefore=18,
                textColor=SECONDARY_COLOR,
                fontName='Helvetica-Bold'
            )

            h3_style = ParagraphStyle(
                'Heading3Custom',
                parent=styles['Heading3'],
                fontSize=14,
                spaceAfter=8,
                spaceBefore=14,
                textColor=TEXT_COLOR,
                fontName='Helvetica-Bold'
            )

            body_style = ParagraphStyle(
                'BodyCustom',
                parent=styles['Normal'],
                fontSize=11,
                spaceAfter=8,
                leading=16,
                textColor=TEXT_COLOR,
                alignment=TA_JUSTIFY
            )

            bullet_style = ParagraphStyle(
                'BulletCustom',
                parent=styles['Normal'],
                fontSize=11,
                spaceAfter=4,
                leading=14,
                textColor=TEXT_COLOR,
                leftIndent=20,
                bulletIndent=10
            )

            code_style = ParagraphStyle(
                'CodeCustom',
                parent=styles['Code'],
                fontSize=9,
                fontName='Courier',
                backColor=CODE_BG,
                borderPadding=8,
                leading=12
            )

            inline_code_style = ParagraphStyle(
                'InlineCode',
                parent=styles['Normal'],
                fontSize=10,
                fontName='Courier',
                backColor=CODE_BG
            )

            blockquote_style = ParagraphStyle(
                'BlockQuote',
                parent=styles['Normal'],
                fontSize=11,
                leftIndent=20,
                rightIndent=20,
                spaceAfter=10,
                spaceBefore=10,
                textColor=MUTED_COLOR,
                borderColor=ACCENT_COLOR,
                borderWidth=2,
                borderPadding=(10, 10, 10, 10),
                leading=16
            )

            story = []

            # Title section with decorative line
            story.append(Paragraph(cls._escape_html(title), title_style))
            story.append(Paragraph(
                f"Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}",
                subtitle_style
            ))

            # Decorative horizontal rule
            story.append(HRFlowable(
                width="100%",
                thickness=2,
                color=PRIMARY_COLOR,
                spaceBefore=10,
                spaceAfter=20
            ))

            # Parse content with improved markdown handling
            lines = content.split('\n')
            in_code_block = False
            code_lines = []
            code_language = ""
            in_blockquote = False
            blockquote_lines = []
            list_items = []
            in_list = False
            
            # Table accumulation
            in_table = False
            table_rows = []

            def flush_table(rows, story_list):
                if not rows:
                    return
                
                # Split and clean data
                parsed_rows = []
                for row_str in rows:
                    # Remove leading/trailing | and split
                    cells = [c.strip() for c in row_str.strip().strip('|').split('|')]
                    parsed_rows.append(cells)
                
                if len(parsed_rows) < 2: # At least header and divider
                    for row_str in rows:
                        story_list.append(Paragraph(cls._format_inline_markdown(cls._escape_html(row_str)), body_style))
                    return

                # Detect header divider (e.g., |---|---|)
                has_divider = all(all(c in '-: ' for c in cell) and cell.strip('-').count(':') <= 2 for cell in parsed_rows[1] if cell)
                
                data = []
                if has_divider:
                    # Markdown table with header
                    header_cells = [Paragraph(f"<b>{cls._format_inline_markdown(cls._escape_html(c))}</b>", 
                                            ParagraphStyle('TableHeader', parent=body_style, textColor=white, alignment=TA_CENTER)) 
                                   for c in parsed_rows[0]]
                    data.append(header_cells)
                    # Skip divider row
                    for row in parsed_rows[2:]:
                        data.append([Paragraph(cls._format_inline_markdown(cls._escape_html(c)), body_style) for c in row])
                else:
                    # Generic table
                    for row in parsed_rows:
                        data.append([Paragraph(cls._format_inline_markdown(cls._escape_html(c)), body_style) for c in row])

                if not data:
                    return

                # Calculate column widths
                num_cols = max(len(row) for row in data)
                avail_width = 7.0 * inch # (8.5 - 0.75 - 0.75)
                col_width = avail_width / num_cols
                
                t = Table(data, colWidths=[col_width] * num_cols, repeatRows=1)
                
                # Professional table styling
                t_style = [
                    ('GRID', (0, 0), (-1, -1), 0.5, grey),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]
                
                if has_divider:
                    t_style.append(('BACKGROUND', (0, 0), (-1, 0), PRIMARY_COLOR))
                    # Alternate row colors
                    for r in range(1, len(data)):
                        if r % 2 == 0:
                            t_style.append(('BACKGROUND', (0, r), (-1, r), HexColor('#f9fafb')))
                
                t.setStyle(TableStyle(t_style))
                story_list.append(Spacer(1, 0.1*inch))
                story_list.append(t)
                story_list.append(Spacer(1, 0.15*inch))

            for i, line in enumerate(lines):
                # Handle code blocks
                if line.startswith('```'):
                    if in_table:
                        flush_table(table_rows, story)
                        table_rows = []
                        in_table = False
                        
                    if in_code_block:
                        # End code block
                        if code_lines:
                            code_text = '\n'.join(code_lines)
                            # Create a table for code block with background
                            code_table = Table(
                                [[Preformatted(code_text, code_style)]],
                                colWidths=[6.5*inch]
                            )
                            code_table.setStyle(TableStyle([
                                ('BACKGROUND', (0, 0), (-1, -1), CODE_BG),
                                ('BOX', (0, 0), (-1, -1), 1, HexColor('#e5e7eb')),
                                ('TOPPADDING', (0, 0), (-1, -1), 10),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
                                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                            ]))
                            story.append(code_table)
                            story.append(Spacer(1, 0.15*inch))
                            code_lines = []
                        in_code_block = False
                    else:
                        # Start code block
                        in_code_block = True
                        code_language = line[3:].strip()
                    continue

                if in_code_block:
                    code_lines.append(line)
                    continue

                # Handle tables
                if not in_code_block and line.strip().startswith('|') and line.strip().endswith('|'):
                    in_table = True
                    table_rows.append(line.strip())
                    continue
                elif in_table:
                    flush_table(table_rows, story)
                    table_rows = []
                    in_table = False

                # Handle blockquotes
                if line.startswith('>'):
                    quote_text = line.lstrip('>').strip()
                    if quote_text:
                        story.append(Paragraph(
                            f"<i>{cls._escape_html(quote_text)}</i>",
                            blockquote_style
                        ))
                    continue

                # Handle headers with different levels
                if line.startswith('#'):
                    # Flush any pending list
                    if list_items:
                        story.append(cls._create_list(list_items, bullet_style))
                        list_items = []
                        in_list = False

                    level = len(line) - len(line.lstrip('#'))
                    text = line.lstrip('#').strip()
                    if text:
                        text = cls._escape_html(text)
                        if level == 1:
                            story.append(Paragraph(text, h1_style))
                            # Add subtle line under H1
                            story.append(HRFlowable(
                                width="30%",
                                thickness=1,
                                color=ACCENT_COLOR,
                                spaceBefore=2,
                                spaceAfter=12
                            ))
                        elif level == 2:
                            story.append(Paragraph(text, h2_style))
                        else:
                            story.append(Paragraph(text, h3_style))
                    continue

                # Handle horizontal rules
                if line.strip() in ['---', '***', '___']:
                    story.append(HRFlowable(
                        width="100%",
                        thickness=1,
                        color=grey,
                        spaceBefore=15,
                        spaceAfter=15
                    ))
                    continue

                # Handle unordered lists
                if re.match(r'^[\s]*[-*+]\s', line):
                    in_list = True
                    item_text = re.sub(r'^[\s]*[-*+]\s', '', line).strip()
                    if item_text:
                        list_items.append(cls._format_inline_markdown(
                            cls._escape_html(item_text)
                        ))
                    continue

                # Handle ordered lists
                if re.match(r'^[\s]*\d+\.\s', line):
                    in_list = True
                    item_text = re.sub(r'^[\s]*\d+\.\s', '', line).strip()
                    if item_text:
                        list_items.append(cls._format_inline_markdown(
                            cls._escape_html(item_text)
                        ))
                    continue

                # Flush list if we hit non-list content
                if list_items and not re.match(r'^[\s]*[-*+\d]', line):
                    story.append(cls._create_list(list_items, bullet_style))
                    list_items = []
                    in_list = False

                # Regular paragraph text
                if line.strip():
                    text = cls._escape_html(line)
                    text = cls._format_inline_markdown(text)
                    story.append(Paragraph(text, body_style))
                elif not in_list:
                    # Empty line - add small spacer
                    story.append(Spacer(1, 0.1*inch))

            # Flush any remaining table rows
            if table_rows:
                flush_table(table_rows, story)

            # Flush any remaining list items
            if list_items:
                story.append(cls._create_list(list_items, bullet_style))

            # Flush any remaining code block
            if code_lines:
                code_text = '\n'.join(code_lines)
                story.append(Preformatted(code_text, code_style))

            # Build the PDF
            doc.build(story)

        except ImportError as e:
            print(f"ReportLab import error: {e}")
            # Fallback: create a simple text file if reportlab is not available
            plain_text = cls._markdown_to_plain_text(content)
            full_content = f"{title}\n{'=' * len(title)}\n\n{plain_text}"
            txt_path = file_path.replace('.pdf', '.txt')
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(full_content)
            filename = filename.replace('.pdf', '.txt')
            file_path = txt_path

        file_id = uuid.uuid4().hex
        cls._save_to_db(file_id, file_path, filename, 'pdf' if file_path.endswith('.pdf') else 'txt')

        return file_id, filename

    @staticmethod
    def _format_inline_markdown(text: str) -> str:
        """Convert inline markdown to ReportLab XML tags safely handling nested tags."""
        # 1. Handle triple symbols first (bold + italic) to prevent mismatching
        text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<b><i>\1</i></b>', text)
        text = re.sub(r'___(.+?)___', r'<b><i>\1</i></b>', text)
        
        # 2. Handle double symbols (bold)
        text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
        text = re.sub(r'__(.+?)__', r'<b>\1</b>', text)
        
        # 3. Handle single symbols (italic) - exclude < > to prevent matching across tags
        text = re.sub(r'\*([^*<>]+?)\*', r'<i>\1</i>', text)
        text = re.sub(r'_([^_<>]+?)_', r'<i>\1</i>', text)
        
        # 4. Inline code: `code`
        text = re.sub(r'`([^`]+)`', r'<font name="Courier" size="9" color="#dc2626">\1</font>', text)
        
        # 5. Links: [text](url) - just show the text as underlined
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'<u>\1</u>', text)
        
        return text

    @staticmethod
    def _create_list(items: list, style) -> Any:
        """Create a bullet list from items."""
        from reportlab.platypus import ListFlowable, ListItem, Paragraph
        from reportlab.lib.colors import HexColor

        list_items = []
        for item in items:
            list_items.append(ListItem(
                Paragraph(item, style),
                bulletColor=HexColor('#3b82f6'),
                value='circle'
            ))

        return ListFlowable(
            list_items,
            bulletType='bullet',
            start='circle',
            bulletFontSize=8,
            bulletOffsetY=-2,
            leftIndent=15
        )

    @staticmethod
    def _escape_html(text: str) -> str:
        """Escape HTML special characters."""
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        return text

    @classmethod
    def generate_excel(cls, data_json: str, title: str) -> Tuple[str, str]:
        """
        Generate an Excel file from JSON data.
        Returns: (file_id, filename)
        """
        import pandas as pd
        cls._ensure_directory()
        cls._cleanup_expired_files()

        filename = cls._generate_filename(title, 'xlsx')
        file_path = os.path.join(GENERATED_FILES_DIR, filename)

        try:
            data = json.loads(data_json)
            df = pd.DataFrame(data)
            df.to_excel(file_path, index=False, engine='openpyxl')
        except Exception as e:
            print(f"Excel generation error: {e}")
            raise e

        file_id = uuid.uuid4().hex
        cls._save_to_db(file_id, file_path, filename, 'xlsx')

        return file_id, filename

    @classmethod
    def get_file(cls, file_id: str) -> Optional[Dict[str, Any]]:
        """Get file metadata by ID from the database."""
        file_info = GeneratedFileDatabase.get_file(file_id)

        if not file_info:
            print(f"[DocumentGenerator] File ID '{file_id}' not found in database registry")
            return None

        # Check if file has expired (24h)
        created_at = file_info.get('created_at', 0)
        current_time = time.time()
        if current_time - created_at > FILE_EXPIRATION_SECONDS:
            print(f"[DocumentGenerator] File '{file_id}' has expired (age: {(current_time - created_at) / 3600:.1f}h)")
            GeneratedFileDatabase.delete_file(file_id)
            return None

        return file_info

    @classmethod
    def delete_file(cls, file_id: str):
        """Delete a file from disk and database registry."""
        file_info = GeneratedFileDatabase.get_file(file_id)
        if file_info:
            file_path = file_info.get('path')
            if file_path and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception as e:
                    print(f"[DocumentGenerator] Error removing file: {e}")
            GeneratedFileDatabase.delete_file(file_id)

    @staticmethod
    def generate_document(content: str, title: str, format: str = 'pdf') -> Dict[str, Any]:
        """
        Generate a document in the specified format.

        Args:
            content: The markdown content to convert
            title: The document title
            format: The output format (pdf, docx, txt)

        Returns:
            Dictionary with file_id, filename, and format
        """
        format = format.lower()

        if format == 'pdf':
            file_id, filename = DocumentGenerator.generate_pdf(content, title)
        elif format in ('docx', 'doc'):
            file_id, filename = DocumentGenerator.generate_docx(content, title)
        elif format == 'txt':
            file_id, filename = DocumentGenerator.generate_txt(content, title)
        elif format in ('xlsx', 'excel'):
            file_id, filename = DocumentGenerator.generate_excel(content, title)
        else:
            raise ValueError(f"Unsupported format: {format}. Use pdf, docx, txt, or xlsx.")

        return {
            'file_id': file_id,
            'filename': filename,
            'format': format,
            'message': f"Document generated successfully as {filename}."
        }
