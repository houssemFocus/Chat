#!/usr/bin/env python3
"""
Test script for duplicate image detection (headers/footers/logos).
This verifies that images appearing on multiple pages are automatically skipped.
"""

import sys
from pdf_image_processor import PDFImageProcessor


def test_duplicate_detection():
    """Test the duplicate image detection functionality."""
    print("=" * 70)
    print("Testing Duplicate Image Detection")
    print("=" * 70)
    
    # Simulate images extracted from a PDF
    # Image with xref=1 appears on pages 1, 2, 3 (header logo)
    # Image with xref=2 appears on pages 1, 2, 3 (footer logo)
    # Image with xref=3 appears only on page 1 (unique content image)
    # Image with xref=4 appears only on page 2 (unique content image)
    
    test_images = [
        # Header logo on page 1
        {
            'page_num': 1,
            'image_index': 0,
            'xref': 1,
            'bytes': b'FAKE_HEADER_LOGO_BYTES',
            'size': 1024
        },
        # Unique image on page 1
        {
            'page_num': 1,
            'image_index': 1,
            'xref': 3,
            'bytes': b'UNIQUE_IMAGE_PAGE_1',
            'size': 5000
        },
        # Footer logo on page 1
        {
            'page_num': 1,
            'image_index': 2,
            'xref': 2,
            'bytes': b'FAKE_FOOTER_LOGO_BYTES',
            'size': 800
        },
        # Header logo on page 2 (same as page 1)
        {
            'page_num': 2,
            'image_index': 0,
            'xref': 1,
            'bytes': b'FAKE_HEADER_LOGO_BYTES',
            'size': 1024
        },
        # Unique image on page 2
        {
            'page_num': 2,
            'image_index': 1,
            'xref': 4,
            'bytes': b'UNIQUE_IMAGE_PAGE_2',
            'size': 6000
        },
        # Footer logo on page 2 (same as page 1)
        {
            'page_num': 2,
            'image_index': 2,
            'xref': 2,
            'bytes': b'FAKE_FOOTER_LOGO_BYTES',
            'size': 800
        },
        # Header logo on page 3 (same as pages 1, 2)
        {
            'page_num': 3,
            'image_index': 0,
            'xref': 1,
            'bytes': b'FAKE_HEADER_LOGO_BYTES',
            'size': 1024
        },
        # Footer logo on page 3 (same as pages 1, 2)
        {
            'page_num': 3,
            'image_index': 1,
            'xref': 2,
            'bytes': b'FAKE_FOOTER_LOGO_BYTES',
            'size': 800
        },
    ]
    
    print(f"\nTest scenario:")
    print(f"  Total images: {len(test_images)}")
    print(f"  - Header logo (xref=1): appears on pages 1, 2, 3")
    print(f"  - Footer logo (xref=2): appears on pages 1, 2, 3")
    print(f"  - Unique image (xref=3): appears only on page 1")
    print(f"  - Unique image (xref=4): appears only on page 2")
    
    print(f"\nExpected behavior:")
    print(f"  - Skip xref=1 (header logo - appears on 3 pages)")
    print(f"  - Skip xref=2 (footer logo - appears on 3 pages)")
    print(f"  - Process xref=3 (unique to page 1)")
    print(f"  - Process xref=4 (unique to page 2)")
    
    print(f"\nRunning duplicate detection...")
    print("-" * 70)
    
    # Run duplicate detection
    duplicate_xrefs = PDFImageProcessor.detect_duplicate_images(test_images)
    
    print("-" * 70)
    print(f"\nResults:")
    print(f"  Duplicate xrefs detected: {duplicate_xrefs}")
    print(f"  Number of duplicates: {len(duplicate_xrefs)}")
    
    # Verify results
    expected_duplicates = {1, 2}  # Header and footer logos
    
    if duplicate_xrefs == expected_duplicates:
        print(f"\n✓ SUCCESS: Correctly identified duplicates!")
        print(f"  Expected: {expected_duplicates}")
        print(f"  Got: {duplicate_xrefs}")
        
        # Filter unique images
        unique_images = [img for img in test_images if img['xref'] not in duplicate_xrefs]
        print(f"\n✓ Unique images to process: {len(unique_images)}")
        print(f"  xref=3 (page 1): {any(img['xref'] == 3 for img in unique_images)}")
        print(f"  xref=4 (page 2): {any(img['xref'] == 4 for img in unique_images)}")
        
        return True
    else:
        print(f"\n✗ FAILED: Incorrect duplicate detection")
        print(f"  Expected: {expected_duplicates}")
        print(f"  Got: {duplicate_xrefs}")
        return False


def test_no_duplicates():
    """Test with no duplicate images."""
    print("\n" + "=" * 70)
    print("Testing with No Duplicates")
    print("=" * 70)
    
    test_images = [
        {'page_num': 1, 'xref': 1, 'bytes': b'IMAGE_1', 'size': 1000},
        {'page_num': 2, 'xref': 2, 'bytes': b'IMAGE_2', 'size': 2000},
        {'page_num': 3, 'xref': 3, 'bytes': b'IMAGE_3', 'size': 3000},
    ]
    
    print(f"\nTest scenario: 3 unique images, no duplicates")
    
    duplicate_xrefs = PDFImageProcessor.detect_duplicate_images(test_images)
    
    if len(duplicate_xrefs) == 0:
        print(f"✓ SUCCESS: No duplicates detected (as expected)")
        return True
    else:
        print(f"✗ FAILED: Incorrectly detected duplicates: {duplicate_xrefs}")
        return False


def main():
    """Run all tests."""
    print("\n" + "=" * 70)
    print("Duplicate Image Detection Test Suite")
    print("=" * 70 + "\n")
    
    results = []
    
    # Run tests
    results.append(("Duplicate Detection", test_duplicate_detection()))
    results.append(("No Duplicates", test_no_duplicates()))
    
    # Print summary
    print("\n" + "=" * 70)
    print("Test Summary")
    print("=" * 70)
    
    for test_name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    all_passed = all(result[1] for result in results)
    
    print("\n" + "=" * 70)
    if all_passed:
        print("✓ All tests passed! Duplicate detection working correctly")
    else:
        print("✗ Some tests failed")
    print("=" * 70 + "\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

