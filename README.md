# PDF Compressor

A Streamlit-based PDF compression application with real-time preview and adjustable quality settings. Uses **Ghostscript** (the same engine Adobe Acrobat uses) for industry-standard compression.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## Features

- **Large File Support**: Handle PDFs up to 1GB
- **Adjustable Quality**: Fine-tune image quality (10-100%) and DPI (72-300)
- **Side-by-Side Preview**: Compare original and compressed pages visually
- **Accurate Estimates**: Size estimation done by compressing a sample page with the exact same settings — no guesswork
- **Quality Presets**: Quick selection from Maximum to Minimum quality; sliders stay put when you customize manually
- **Web Optimization**: Linearize PDFs for fast web viewing
- **Metadata Control**: Remove sensitive metadata from PDFs

## Prerequisites

### Ghostscript (Required for best results)

Ghostscript is the industry-standard PDF rendering and compression engine. Without it the app falls back to a PyMuPDF-based method that produces significantly larger files.

1. Download the installer from [Ghostscript releases](https://ghostscript.com/releases/gsdnld.html) (choose the **64-bit Windows** installer)
2. Run the installer and accept the defaults
3. The app auto-detects Ghostscript — no PATH configuration needed

### Python 3.10+

Make sure Python is installed and available on your system.

## Installation

1. Clone the repository:
```bash
git clone https://github.com/dusancv22/Compress_PDF.git
cd Compress_PDF
```

2. Create and activate a virtual environment:
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

Run the application:
```bash
streamlit run app.py
```

The app opens in your default browser at `http://localhost:8501`.

### How Estimation Works

When you upload a PDF and adjust the sliders, the app extracts a few representative pages (first, middle, last), compresses them with Ghostscript using your exact settings, measures the resulting ratio, and extrapolates that to the full file. This gives estimates within a few percent of the actual output — no heuristic guessing.

### Compression Settings

| Setting | Description | Recommended |
|---------|-------------|-------------|
| Image Quality | JPEG quality for images (10-100) | 70-85 for a good balance |
| Image DPI | Target resolution for images | 150 for screen, 200+ for print |
| Optimize for Web | Linearization for fast web loading | Enable for web-distributed PDFs |
| Remove Metadata | Strip author, dates, software info | Enable when sharing externally |
| Compress Streams | Deflate compression on PDF streams | Keep enabled |

### Quality Presets

| Preset | DPI | Quality | Use Case |
|--------|-----|---------|----------|
| Maximum Quality | 300 | 95 | Print-ready files |
| High Quality | 200 | 85 | High-quality screen viewing |
| Medium | 150 | 70 | Balanced size and quality |
| Low | 100 | 50 | Email attachments |
| Minimum Size | 72 | 30 | Smallest possible file |

Selecting a preset loads its values into the sliders. Moving a slider afterwards automatically switches the dropdown to **Custom** so nothing silently resets.

## Project Structure

```
Compress_PDF/
├── app.py                    # Main Streamlit application
├── requirements.txt          # Python dependencies
├── README.md                 # This file
├── .gitignore                # Git ignore rules
├── .streamlit/
│   └── config.toml           # Streamlit config (1GB upload limit)
└── utils/
    ├── __init__.py           # Package exports
    └── pdf_compressor.py     # Compression & estimation logic
```

## Technologies

| Library | Role |
|---------|------|
| Streamlit | Web UI |
| Ghostscript | PDF compression (via subprocess) |
| PyMuPDF (fitz) | PDF rendering, page previews, fallback compression |
| pikepdf | Linearization, metadata removal, page extraction for estimation |
| Pillow | Image processing |

## License

MIT License
