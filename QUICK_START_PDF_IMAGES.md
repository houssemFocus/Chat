# Quick Start Guide - PDF Image Extraction

## 🚀 Get Started in 3 Steps

### Step 1: Install Dependencies
```bash
cd backend
pip install PyMuPDF==1.23.8
```

### Step 2: Install AI Model
```bash
# Choose one:
ollama pull gemma2:4b    # Recommended
ollama pull llava        # Vision model
ollama pull gemma2:2b    # Lightweight
```

### Step 3: Test It
```bash
# Run test suite
python3 test_pdf_image_processing.py

# Start server
python3 app.py
```

## 📤 Upload a PDF

### Via Frontend
1. Open the chat application
2. Click the paperclip icon
3. Select a PDF file with images
4. The file will be processed automatically
5. Image descriptions will be included in the text

### Via API
```bash
curl -X POST http://localhost:5000/api/upload \
  -F "file=@your_document.pdf"
```

## 📊 What You Get

**Input**: PDF with images  
**Output**: Text with AI-generated image descriptions

Example:
```
[PDF processed with 2 image(s) extracted and described]

--- Page 1 ---
Chapter 1: Introduction

[Images on this page]

Image 1: A flowchart showing the process flow with 5 steps...

--- Page 2 ---
Data Analysis Results

[Images on this page]

Image 1: A bar chart comparing sales data across quarters...
```

## 🔧 Troubleshooting

### PyMuPDF not installed?
```bash
pip install --upgrade pip
pip install PyMuPDF==1.23.8
```

### No model available?
```bash
ollama list              # Check installed models
ollama pull gemma2:4b    # Install recommended model
```

### Processing too slow?
```bash
ollama pull gemma2:2b    # Use lighter model
```

## 📚 More Information

- **Full Documentation**: See `PDF_IMAGE_EXTRACTION_FEATURE.md`
- **Implementation Details**: See `IMPLEMENTATION_SUMMARY_PDF_IMAGES.md`
- **Code Examples**: See `backend/example_pdf_usage.py`
- **Tests**: Run `backend/test_pdf_image_processing.py`

## ✅ Verification

To verify everything is working:

```bash
cd backend

# Test 1: Check imports
python3 -c "import fitz; print('✅ PyMuPDF OK')"

# Test 2: Check Ollama
python3 -c "import ollama; print('✅ Ollama OK')"

# Test 3: Run full test suite
python3 test_pdf_image_processing.py
```

## 🎯 Key Features

✅ Automatic image extraction from PDFs  
✅ AI-powered image descriptions  
✅ Seamless integration with existing upload  
✅ No frontend changes needed  
✅ Fallback to basic extraction if needed  
✅ Multiple model support  

## 💡 Tips

- Use **gemma2:4b** for best quality descriptions
- Use **gemma2:2b** for faster processing
- The feature works automatically - no configuration needed
- Image descriptions are embedded in the text response
- You can chat about both text and image content

## 🆘 Need Help?

1. Check the logs: `python3 app.py` shows processing details
2. Run tests: `python3 test_pdf_image_processing.py`
3. Review documentation: `PDF_IMAGE_EXTRACTION_FEATURE.md`
4. Check examples: `backend/example_pdf_usage.py`

---

**Ready to use!** Just upload a PDF with images and see the magic happen! ✨

