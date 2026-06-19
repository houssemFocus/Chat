"""
PDF Image Extraction and Description Generation Module.
Uses PyMuPDF (fitz) to extract images from PDFs and vision models to generate descriptions.
"""

import io
import base64
from typing import List, Dict, Any, Tuple
import fitz  # PyMuPDF
import httpx

# Import centralized configuration
# Vision models use Ollama instance on localhost:11434 (HTTP, no auth)
from llm_config import (
    get_llmverse_vision_base_url,
    get_pdf_image_model,
    get_llmverse_vision_api_key,
    get_llmverse_vision_verify_ssl,
    get_llmverse_vision_request_headers,
)


class PDFImageProcessor:
    """Handles PDF image extraction and description generation using AI models.

    Uses Ollama vision server at localhost:11434 (HTTP, no auth) for image processing.
    Default model: qwen3-vl:4b for PDF image descriptions.
    """

    # Fallback models if the configured model is not available
    FALLBACK_MODELS = ["qwen3-vl:4b", "qwen3-vl:32b", "qwen3-vl:8b", "llava", "minicpm-v"]
    
    @staticmethod
    def extract_images_from_pdf(file_content: bytes) -> List[Dict[str, Any]]:
        """
        Extract all images from a PDF file.
        
        Args:
            file_content: Binary content of the PDF file
            
        Returns:
            List of dictionaries containing image data and metadata
        """
        images = []
        
        try:
            # Open PDF from bytes
            pdf_document = fitz.open(stream=file_content, filetype="pdf")
            
            # Iterate through each page
            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]
                
                # Get list of images on the page
                image_list = page.get_images(full=True)
                
                # Extract each image
                for img_index, img_info in enumerate(image_list):
                    xref = img_info[0]  # Image reference number
                    
                    # Extract image bytes
                    base_image = pdf_document.extract_image(xref)
                    image_bytes = base_image["image"]
                    image_ext = base_image["ext"]  # Image extension (png, jpg, etc.)
                    
                    # Convert to base64 for model input
                    image_base64 = base64.b64encode(image_bytes).decode('utf-8')
                    
                    # Get image position on page (approximate)
                    image_rects = page.get_image_rects(xref)
                    position = image_rects[0] if image_rects else None
                    
                    images.append({
                        'page_num': page_num + 1,
                        'image_index': img_index,
                        'xref': xref,
                        'extension': image_ext,
                        'bytes': image_bytes,
                        'base64': image_base64,
                        'position': position,
                        'size': len(image_bytes)
                    })
            
            pdf_document.close()
            
        except Exception as e:
            raise ValueError(f"Error extracting images from PDF: {str(e)}")
        
        return images
    
    @staticmethod
    def get_available_model() -> str:
        """
        Get the best available model for image description.
        Uses centralized configuration for the default model.

        Returns:
            Model name to use
        """
        return get_pdf_image_model()

    @staticmethod
    def generate_image_description(image_base64: str, model: str = None) -> str:
        """
        Generate a detailed text description for an image using the configured vision model.
        """
        if model is None:
            model = get_pdf_image_model()

        try:
            from llmverse_service import get_llmverse_vision_client
            client = get_llmverse_vision_client()

            prompt = "Describe this image in 2-3 sentences. Provide details about the main content, key objects, any visible text, data, charts, diagrams, or important information. Be specific and informative."

            # Build messages for multimodal OpenAI-compatible API
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ]

            response = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=512,
                temperature=0.4
            )

            description = response.choices[0].message.content
            return description.strip()

        except Exception as e:
            # Return error message as description
            return f"[Error generating image description: {str(e)}]"

    @staticmethod
    def detect_duplicate_images(images: List[Dict[str, Any]]) -> set:
        """
        Detect duplicate images that appear on multiple pages (headers/footers/logos).

        Args:
            images: List of extracted images with metadata
        Returns:
            Set of xrefs (image references) that are duplicates and should be skipped
        """
        import hashlib

        # Track image hashes and their occurrences
        image_hashes = {}

        for img in images:
            # Create hash of image bytes
            img_hash = hashlib.md5(img['bytes']).hexdigest()

            if img_hash not in image_hashes:
                image_hashes[img_hash] = {
                    'xrefs': set(),
                    'pages': set(),
                    'size': img['size']
                }

            image_hashes[img_hash]['xrefs'].add(img['xref'])
            image_hashes[img_hash]['pages'].add(img['page_num'])

        # Find duplicates (images appearing on 2+ pages)
        duplicate_xrefs = set()
        for img_hash, info in image_hashes.items():
            if len(info['pages']) >= 2:
                # This image appears on multiple pages - likely header/footer/logo
                duplicate_xrefs.update(info['xrefs'])
                print(f"Skipping duplicate image (appears on {len(info['pages'])} pages, size: {info['size']} bytes)")

        return duplicate_xrefs

    @staticmethod
    def process_pdf_with_image_descriptions(file_content: bytes, model: str = None) -> str:
        """
        Process a PDF file by extracting text and replacing images with their descriptions.
        Automatically skips duplicate images (headers/footers/logos) that appear on multiple pages.

        NOTE: Image descriptions use the configured PDF image model (default: qwen3-vl:4b)
        regardless of the model parameter, because image description requires a multimodal model.
        Uses Ollama vision server at localhost.

        Args:
            file_content: Binary content of the PDF file
            model: Ignored - kept for API compatibility. Image descriptions use configured PDF image model.

        Returns:
            Text content with image descriptions embedded at appropriate positions
        """
        try:
            print(f"\n{'='*60}")
            print(f"PDF IMAGE PROCESSING STARTED")
            print(f"{'='*60}")

            # Extract images first
            images = PDFImageProcessor.extract_images_from_pdf(file_content)
            print(f"\n📊 EXTRACTION SUMMARY:")
            print(f"  - Total images found: {len(images)}")

            # Detect and skip duplicate images (headers/footers/logos)
            duplicate_xrefs = PDFImageProcessor.detect_duplicate_images(images)

            # Filter out duplicate images
            unique_images = [img for img in images if img['xref'] not in duplicate_xrefs]

            duplicates_count = len(images) - len(unique_images)
            print(f"  - Duplicate images (headers/footers/logos): {duplicates_count}")
            print(f"  - Unique images to process: {len(unique_images)}")

            # Use configured PDF image model for image descriptions (multimodal model)
            # Ignore the model parameter - it's for text processing, not image description
            vision_model = get_pdf_image_model()
            print(f"\n🔍 Using vision model '{vision_model}' for image descriptions (multimodal)")
            print(f"   (Image descriptions use configured PDF image model regardless of selected chat model)")

            # Generate descriptions for unique images only
            image_descriptions = {}
            print(f"\n{'='*60}")
            print(f"GENERATING DESCRIPTIONS FOR {len(unique_images)} IMAGE(S)")
            print(f"{'='*60}")

            for idx, img in enumerate(unique_images, 1):
                print(f"\n[Image {idx}/{len(unique_images)}]")
                print(f"  - Page: {img['page_num']}")
                print(f"  - Index on page: {img['image_index'] + 1}")
                print(f"  - Format: {img['extension']}")
                print(f"  - Size: {img['size']} bytes")
                print(f"  - Generating description using vision model '{vision_model}'...")

                description = PDFImageProcessor.generate_image_description(img['base64'], vision_model)

                print(f"  ✓ Description generated: {description[:100]}{'...' if len(description) > 100 else ''}")

                # Store description keyed by page and xref
                key = (img['page_num'], img['xref'])
                image_descriptions[key] = {
                    'description': description,
                    'position': img['position'],
                    'image_index': img['image_index']
                }

            print(f"\n{'='*60}")
            print(f"COMPLETED: {len(image_descriptions)} DESCRIPTION(S) GENERATED")
            print(f"{'='*60}\n")

            # Now extract text from PDF and insert image descriptions
            pdf_document = fitz.open(stream=file_content, filetype="pdf")
            text_parts = []

            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]

                # Extract text from page (use blocks for better structure preservation)
                try:
                    blocks = page.get_text("blocks")
                    # Sort blocks by vertical then horizontal position
                    blocks.sort(key=lambda b: (b[1], b[0]))
                    text = "\n".join([b[4] for b in blocks if b[4].strip()])
                except Exception:
                    # Fallback if block extraction fails
                    try:
                        text = page.get_text()
                    except AttributeError:
                        text = page.extract_text()

                # Get images on this page
                page_images = page.get_images(full=True)

                # Build page content with image descriptions
                page_content = f"--- Page {page_num + 1} ---\n"

                if text.strip():
                    page_content += text + "\n"

                # Add image descriptions for this page
                if page_images:
                    page_content += "\n[Images on this page]\n"
                    for img_index, img_info in enumerate(page_images):
                        xref = img_info[0]
                        key = (page_num + 1, xref)

                        if key in image_descriptions:
                            img_desc = image_descriptions[key]
                            page_content += f"\nImage {img_index + 1}: {img_desc['description']}\n"

                if page_content.strip() != f"--- Page {page_num + 1} ---":
                    text_parts.append(page_content)

            pdf_document.close()

            result = "\n\n".join(text_parts) if text_parts else "No content found in PDF."

            # Add summary at the beginning
            if images:
                duplicates_count = len(images) - len(unique_images)
                if duplicates_count > 0:
                    summary = f"[PDF processed: {len(images)} total image(s), {duplicates_count} duplicate(s) skipped (headers/footers/logos), {len(unique_images)} unique image(s) described]\n\n"
                else:
                    summary = f"[PDF processed with {len(unique_images)} image(s) extracted and described]\n\n"
                result = summary + result

            print(f"\n{'='*60}")
            print(f"PDF PROCESSING COMPLETE")
            print(f"{'='*60}")
            print(f"✓ Total images found: {len(images)}")
            print(f"✓ Duplicates skipped: {len(images) - len(unique_images)}")
            print(f"✓ Descriptions generated: {len(unique_images)}")
            print(f"✓ Text content extracted: {len(text_parts)} page(s)")
            print(f"{'='*60}\n")

            return result

        except Exception as e:
            raise ValueError(f"Error processing PDF with image descriptions: {str(e)}")

