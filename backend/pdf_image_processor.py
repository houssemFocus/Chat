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
# Vision models use Ollama instance at 172.21.29.2:11434 (HTTP, no auth)
from llm_config import (
    get_ollama_vision_base_url,
    get_pdf_image_model,
    get_ollama_vision_api_key,
    get_ollama_vision_verify_ssl,
    get_ollama_vision_request_headers,
)


class PDFImageProcessor:
    """Handles PDF image extraction and description generation using AI models.

    Uses Ollama vision server at 172.21.29.2:11434 (HTTP, no auth) for image processing.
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
        Connects to vision Ollama server at 172.21.29.2:11434.

        Returns:
            Model name to use
        """
        default_model = get_pdf_image_model()
        ollama_url = get_ollama_vision_base_url()
        headers = get_ollama_vision_request_headers()
        verify_ssl = get_ollama_vision_verify_ssl()

        try:
            with httpx.Client(verify=verify_ssl, timeout=30.0, trust_env=False) as client:
                response = client.get(f"{ollama_url}/api/tags", headers=headers)
                response.raise_for_status()
                models_data = response.json()

            available_models = [m['name'] if isinstance(m, dict) else m.get('model', '')
                              for m in models_data.get('models', [])]

            # Try configured default model first
            if default_model in available_models:
                return default_model

            # Try fallback models
            for model in PDFImageProcessor.FALLBACK_MODELS:
                if model in available_models:
                    return model

            # If no preferred model found, use the first available model
            if available_models:
                return available_models[0]

            raise ValueError("No models available in Ollama")

        except Exception as e:
            print(f"Warning: Could not get available models: {str(e)}")
            # Return default and let it fail later if not available
            return default_model

    @staticmethod
    def generate_image_description(image_base64: str, model: str = None) -> str:
        """
        Generate a detailed text description for an image using the configured vision model.

        Args:
            image_base64: Base64 encoded image data
            model: Model name to use (optional, will use configured PDF image model by default)

        Returns:
            Detailed text description of the image (2-3 sentences summarizing the information)
        """
        if model is None:
            model = get_pdf_image_model()

        # Use vision-specific Ollama server (172.21.29.2:11434)
        ollama_url = get_ollama_vision_base_url()
        headers = get_ollama_vision_request_headers()
        headers['Content-Type'] = 'application/json'
        verify_ssl = get_ollama_vision_verify_ssl()

        try:
            # Create prompt for detailed image description (2-3 sentences)
            prompt = "Describe this image in 2-3 sentences. Provide details about the main content, key objects, any visible text, data, charts, diagrams, or important information. Be specific and informative."

            # Build chat payload with image
            # Disable thinking mode for qwen3-vl to get direct responses
            chat_payload = {
                'model': model,
                'messages': [{
                    'role': 'user',
                    'content': prompt,
                    'images': [image_base64]
                }],
                'stream': False,
                'options': {
                    'num_ctx': 4096  # Context window for image processing
                },
                'think': False  # Disable thinking mode for faster, direct responses
            }

            # Generate description using httpx POST to Ollama API
            # Use extended timeout for vision model processing (can take longer with images)
            vision_timeout = httpx.Timeout(connect=30.0, read=300.0, write=30.0, pool=30.0)
            with httpx.Client(verify=verify_ssl, timeout=vision_timeout, trust_env=False) as client:
                response = client.post(f"{ollama_url}/api/chat", json=chat_payload, headers=headers)
                response.raise_for_status()
                result = response.json()

            description = result['message']['content']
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
        Uses Ollama vision server at 172.21.29.2.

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

                # Extract text from page (try both methods for compatibility)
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

