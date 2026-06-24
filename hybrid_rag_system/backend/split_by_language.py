"""
Document Language Splitter
===========================
This script splits documents into separate folders based on language suffixes (_fr, _ar).

Usage:
    python split_by_language.py [--mode copy|move] [--source SOURCE_DIR]

Options:
    --mode      : 'copy' (default) or 'move' - whether to copy or move files
    --source    : Source directory containing the documents (default: current directory)
"""

import os
import shutil
import argparse
from pathlib import Path
from typing import Dict, List


class DocumentSplitter:
    """Splits documents by language suffix into separate directories."""
    
    def __init__(self, source_dir: str, mode: str = 'copy'):
        """
        Initialize the document splitter.
        
        Args:
            source_dir: Directory containing the documents
            mode: 'copy' or 'move' - how to handle files
        """
        self.source_dir = Path(source_dir)
        self.mode = mode.lower()
        
        if self.mode not in ['copy', 'move']:
            raise ValueError("Mode must be 'copy' or 'move'")
        
        # Define language mappings
        self.language_suffixes = {
            '_fr': 'french',
            '_ar': 'arabic'
        }
        
        # Statistics
        self.stats = {
            'french': 0,
            'arabic': 0,
            'unknown': 0,
            'total': 0
        }
    
    def create_language_directories(self) -> Dict[str, Path]:
        """
        Create subdirectories for each language.
        
        Returns:
            Dictionary mapping language names to their directory paths
        """
        directories = {}
        
        for suffix, lang_name in self.language_suffixes.items():
            lang_dir = self.source_dir / lang_name
            lang_dir.mkdir(exist_ok=True)
            directories[lang_name] = lang_dir
            print(f"✓ Created/verified directory: {lang_dir}")
        
        # Create unknown directory for files without language suffix
        unknown_dir = self.source_dir / 'unknown'
        unknown_dir.mkdir(exist_ok=True)
        directories['unknown'] = unknown_dir
        print(f"✓ Created/verified directory: {unknown_dir}")
        
        return directories
    
    def get_language_from_filename(self, filename: str) -> str:
        """
        Determine the language from the filename suffix.
        
        Args:
            filename: Name of the file
            
        Returns:
            Language name ('french', 'arabic', or 'unknown')
        """
        # Remove file extension
        name_without_ext = os.path.splitext(filename)[0]
        
        # Check for language suffixes
        for suffix, lang_name in self.language_suffixes.items():
            if name_without_ext.endswith(suffix):
                return lang_name
        
        return 'unknown'
    
    def process_files(self) -> None:
        """Process all PDF files in the source directory."""
        # Create language directories
        lang_dirs = self.create_language_directories()
        
        print(f"\n{'='*60}")
        print(f"Processing files in: {self.source_dir}")
        print(f"Mode: {self.mode.upper()}")
        print(f"{'='*60}\n")
        
        # Get all PDF files in the source directory (not in subdirectories)
        pdf_files = [f for f in self.source_dir.iterdir() 
                     if f.is_file() and f.suffix.lower() == '.pdf']
        
        if not pdf_files:
            print("⚠ No PDF files found in the source directory.")
            return
        
        print(f"Found {len(pdf_files)} PDF files to process.\n")
        
        # Process each file
        for pdf_file in pdf_files:
            self.stats['total'] += 1
            
            # Determine language
            language = self.get_language_from_filename(pdf_file.name)
            
            # Get destination directory
            dest_dir = lang_dirs[language]
            dest_path = dest_dir / pdf_file.name
            
            # Handle file operation
            try:
                if self.mode == 'copy':
                    shutil.copy2(pdf_file, dest_path)
                    action = "Copied"
                else:  # move
                    shutil.move(str(pdf_file), str(dest_path))
                    action = "Moved"
                
                self.stats[language] += 1
                print(f"✓ {action}: {pdf_file.name} → {language}/")
                
            except Exception as e:
                print(f"✗ Error processing {pdf_file.name}: {e}")
        
        # Print summary
        self.print_summary()
    
    def print_summary(self) -> None:
        """Print processing summary statistics."""
        print(f"\n{'='*60}")
        print("SUMMARY")
        print(f"{'='*60}")
        print(f"Total files processed: {self.stats['total']}")
        print(f"  • French documents:  {self.stats['french']}")
        print(f"  • Arabic documents:  {self.stats['arabic']}")
        print(f"  • Unknown language:  {self.stats['unknown']}")
        print(f"{'='*60}\n")


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Split documents by language suffix (_fr, _ar)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Copy files to language folders (default)
  python split_by_language.py
  
  # Move files to language folders
  python split_by_language.py --mode move
  
  # Process files from a specific directory
  python split_by_language.py --source /path/to/documents
        """
    )
    
    parser.add_argument(
        '--mode',
        choices=['copy', 'move'],
        default='copy',
        help='Whether to copy or move files (default: copy)'
    )
    
    parser.add_argument(
        '--source',
        type=str,
        default='.',
        help='Source directory containing documents (default: current directory)'
    )
    
    args = parser.parse_args()
    
    # Validate source directory
    source_path = Path(args.source).resolve()
    if not source_path.exists():
        print(f"✗ Error: Source directory does not exist: {source_path}")
        return
    
    if not source_path.is_dir():
        print(f"✗ Error: Source path is not a directory: {source_path}")
        return
    
    # Create splitter and process files
    try:
        splitter = DocumentSplitter(source_path, args.mode)
        splitter.process_files()
        
        print("✓ Processing complete!")
        
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
