# PDF Compressor

A Streamlit-based PDF compression application with real-time preview and adjustable quality settings.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## Features

- **Large File Support**: Handle PDFs up to 1GB
- **Adjustable Quality**: Fine-tune image quality (10-100%) and DPI (72-300)
- **Side-by-Side Preview**: Compare original and compressed pages visually
- **Real-time Estimation**: See estimated file size before compression
- **Quality Presets**: Quick selection from Maximum to Minimum quality
- **Web Optimization**: Option to linearize PDFs for fast web viewing
- **Metadata Control**: Remove sensitive metadata from PDFs

## Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/Compress_PDF.git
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

The app will open in your default browser at `http://localhost:8501`.

### Compression Settings

| Setting | Description | Recommended |
|---------|-------------|-------------|
| Image Quality | JPEG compression quality (1-100) | 70-85 for balance |
| Image DPI | Resolution for images | 150 for screen, 200+ for print |
| Optimize for Web | Linearization for fast loading | Enable for web PDFs |
| Remove Metadata | Strip author, dates, etc. | Enable for privacy |
| Compress Streams | Apply deflate compression | Keep enabled |

### Quality Presets

- **Maximum Quality**: Best visual quality, minimal compression
- **High Quality**: Good quality with moderate compression
- **Medium**: Balanced quality and file size
- **Low**: Smaller files, some quality loss
- **Minimum Size**: Smallest files, noticeable quality reduction

## Project Structure

```
Compress_PDF/
├── app.py                    # Main Streamlit application
├── requirements.txt          # Python dependencies
├── README.md                 # This file
├── .gitignore               # Git ignore rules
└── utils/
    ├── __init__.py          # Package exports
    └── pdf_compressor.py    # PDF compression logic
```

## Technologies

- **Streamlit**: Web UI framework
- **PyMuPDF (fitz)**: PDF rendering and manipulation
- **pikepdf**: PDF optimization and metadata handling
- **Pillow**: Image processing

## License

MIT License - see LICENSE file for details.
