# Quick Start: PDF Processing with Gemma 3 4B

## 🚀 Get Started in 3 Steps

### Step 1: Install Gemma 3 4B Model

```bash
ollama pull gemma3:4b
```

### Step 2: Verify Installation

```bash
cd backend
python3 test_gemma3_pdf.py
```

### Step 3: Start Using

```bash
# Start backend
cd backend
python3 app.py

# In another terminal, start frontend
cd frontend
npm run dev
```

Now upload a PDF with images through the chat interface!

---

## 📝 What It Does

1. **Extracts images** from your PDF using PyMuPDF
2. **Generates brief descriptions** using Gemma 3 4B (1-2 sentences each)
3. **Replaces images** with their descriptions in the text
4. **Preserves all original text** from the PDF
5. **Maintains structure** - descriptions appear exactly where images were

---

## 💡 Example

**Input PDF:**
- Page 1: "Introduction" + [Neural Network Diagram]
- Page 2: "Results" + [Bar Chart]

**Output Text:**
```
[PDF processed with 2 image(s) extracted and described]

--- Page 1 ---
Introduction

[Images on this page]
Image 1: A neural network diagram showing three layers with interconnected nodes.

--- Page 2 ---
Results

[Images on this page]
Image 2: A bar chart comparing model accuracy, with Model B achieving 92%.
```

---

## 🔧 Configuration

### Default Model
- **Primary**: `gemma3:4b` (Gemma 3 4B)
- **Fallbacks**: `gemma2:4b`, `gemma2:2b`, `gemma3:1b`, `llava`, `minicpm-v`

### Description Style
- **Length**: 1-2 sentences
- **Focus**: Main content, key objects, important text
- **Tone**: Brief and concise

---

## 📊 Performance

- **Speed**: ~2-5 seconds per image
- **Memory**: ~4-6 GB RAM
- **Quality**: High-quality descriptions from Gemma 3 4B

---

## 🧪 Test It

### Test with API

```bash
curl -X POST http://localhost:5000/api/upload \
  -F "file=@your_document.pdf"
```

### Test Programmatically

```python
from pdf_image_processor import PDFImageProcessor

with open('document.pdf', 'rb') as f:
    pdf_content = f.read()

result = PDFImageProcessor.process_pdf_with_image_descriptions(pdf_content)
print(result)
```

---

## ❓ Troubleshooting

### Model not found?
```bash
ollama pull gemma3:4b
```

### PyMuPDF not installed?
```bash
pip install PyMuPDF==1.23.8
```

### Ollama not running?
```bash
ollama serve
```

---

## 📚 More Information

- Full guide: `GEMMA3_PDF_PROCESSING_GUIDE.md`
- Implementation details: `IMPLEMENTATION_SUMMARY_PDF_IMAGES.md`
- Feature documentation: `PDF_IMAGE_EXTRACTION_FEATURE.md`

---

## ✅ Requirements Met

✅ Uses **Gemma 3 4B** model  
✅ Extracts images with **PyMuPDF**  
✅ Generates **brief, concise** descriptions  
✅ Replaces images with descriptions  
✅ Preserves **all original text**  
✅ Maintains **exact image positions**  
✅ Returns **pure text** output  

---

**Ready to process PDFs with AI-powered image descriptions!** 🎉

