"""PDF Compression utilities using Ghostscript (industry standard) with PyMuPDF fallback."""

import io
import os
import subprocess
import tempfile
import shutil
import fitz  # PyMuPDF
import pikepdf
from PIL import Image
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class CompressionSettings:
    """Settings for PDF compression."""
    image_quality: int = 85  # 1-100, JPEG quality for images
    image_dpi: int = 150  # Target DPI for images
    linearize: bool = True  # Optimize for web viewing
    remove_metadata: bool = False
    compress_streams: bool = True


@dataclass
class CompressionResult:
    """Result of PDF compression."""
    original_size: int
    compressed_size: int
    compression_ratio: float
    page_count: int
    compressed_data: bytes


def find_ghostscript() -> Optional[str]:
    """Find Ghostscript executable on the system."""
    gs_names = ['gswin64c', 'gswin32c', 'gs']

    for name in gs_names:
        gs_path = shutil.which(name)
        if gs_path:
            return gs_path

    # Search any version installed under Program Files
    for base in [r"C:\Program Files\gs", r"C:\Program Files (x86)\gs"]:
        if os.path.exists(base):
            for folder in os.listdir(base):
                for exe in ['gswin64c.exe', 'gswin32c.exe']:
                    path = os.path.join(base, folder, 'bin', exe)
                    if os.path.exists(path):
                        return path

    return None


def get_ghostscript_available() -> Tuple[bool, Optional[str]]:
    """Check if Ghostscript is available and return path."""
    gs_path = find_ghostscript()
    return (gs_path is not None, gs_path)


def get_pdf_info(pdf_data: bytes) -> dict:
    """Get detailed information about a PDF file including actual image sizes."""
    doc = fitz.open(stream=pdf_data, filetype="pdf")

    total_image_size = 0
    image_count = 0

    for page in doc:
        images = page.get_images(full=True)
        for img in images:
            try:
                xref = img[0]
                base_image = doc.extract_image(xref)
                if base_image:
                    total_image_size += len(base_image["image"])
                    image_count += 1
            except Exception:
                continue

    page_count = len(doc)
    doc.close()

    return {
        "page_count": page_count,
        "size_bytes": len(pdf_data),
        "size_mb": len(pdf_data) / (1024 * 1024),
        "has_images": image_count > 0,
        "image_count": image_count,
        "total_image_size": total_image_size,
        "image_percentage": (total_image_size / len(pdf_data) * 100) if len(pdf_data) > 0 else 0,
    }


def render_page_preview(pdf_data: bytes, page_num: int = 0, zoom: float = 1.0) -> Image.Image:
    """Render a PDF page as an image for preview."""
    doc = fitz.open(stream=pdf_data, filetype="pdf")

    if page_num >= len(doc):
        page_num = 0

    page = doc[page_num]
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)

    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    doc.close()

    return img


def _build_gs_command(gs_path: str, settings: CompressionSettings, input_path: str, output_path: str) -> list:
    """Build the Ghostscript command list from settings. Shared by estimation and compression."""
    if settings.image_dpi <= 72:
        pdf_setting = "/screen"
    elif settings.image_dpi <= 150:
        pdf_setting = "/ebook"
    elif settings.image_dpi <= 200:
        pdf_setting = "/printer"
    else:
        pdf_setting = "/prepress"

    return [
        gs_path,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        f"-dPDFSETTINGS={pdf_setting}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        "-dDownsampleColorImages=true",
        "-dDownsampleGrayImages=true",
        "-dDownsampleMonoImages=true",
        f"-dColorImageResolution={settings.image_dpi}",
        f"-dGrayImageResolution={settings.image_dpi}",
        f"-dMonoImageResolution={min(settings.image_dpi * 2, 300)}",
        "-dColorImageDownsampleType=/Bicubic",
        "-dGrayImageDownsampleType=/Bicubic",
        "-dMonoImageDownsampleType=/Bicubic",
        f"-dJPEGQ={settings.image_quality}",
        "-dAutoFilterColorImages=false",
        "-dAutoFilterGrayImages=false",
        "-dColorImageFilter=/DCTEncode",
        "-dGrayImageFilter=/DCTEncode",
        "-dCompressFonts=true",
        "-dSubsetFonts=true",
        "-dDetectDuplicateImages=true",
        "-dOptimize=true",
        f"-sOutputFile={output_path}",
        input_path,
    ]


def estimate_compressed_size(pdf_data: bytes, settings: CompressionSettings) -> int:
    """
    Estimate compressed size by actually compressing a sample page with Ghostscript
    and extrapolating the ratio to the full file. Falls back to heuristic if GS unavailable.
    """
    original_size = len(pdf_data)
    gs_available, gs_path = get_ghostscript_available()

    if gs_available:
        return _estimate_with_ghostscript(pdf_data, settings, gs_path)

    # Heuristic fallback when Ghostscript is not installed
    return _estimate_heuristic(pdf_data, settings)


def _estimate_with_ghostscript(pdf_data: bytes, settings: CompressionSettings, gs_path: str) -> int:
    """
    Extract a few sample pages, compress them with Ghostscript using the exact same
    settings, measure the real ratio, and extrapolate to the full file.
    """
    original_size = len(pdf_data)

    try:
        # Extract sample pages (first, middle, last) for representative ratio
        with pikepdf.open(io.BytesIO(pdf_data)) as src:
            page_count = len(src.pages)

            # Pick representative pages
            sample_indices = {0}  # Always include first page
            if page_count > 1:
                sample_indices.add(page_count - 1)  # Last page
            if page_count > 2:
                sample_indices.add(page_count // 2)  # Middle page

            sample_doc = pikepdf.new()
            for idx in sorted(sample_indices):
                sample_doc.pages.append(src.pages[idx])

            with tempfile.TemporaryDirectory() as temp_dir:
                sample_input = os.path.join(temp_dir, "sample_input.pdf")
                sample_output = os.path.join(temp_dir, "sample_output.pdf")

                sample_doc.save(sample_input)
                sample_input_size = os.path.getsize(sample_input)

                # Run Ghostscript on the sample with identical settings
                gs_command = _build_gs_command(gs_path, settings, sample_input, sample_output)
                subprocess.run(gs_command, capture_output=True, text=True, timeout=60)

                if not os.path.exists(sample_output) or os.path.getsize(sample_output) == 0:
                    return _estimate_heuristic(pdf_data, settings)

                sample_output_size = os.path.getsize(sample_output)

        # Calculate ratio from sample and apply to full file
        sample_ratio = sample_output_size / sample_input_size
        estimated_size = int(original_size * sample_ratio)

        # Clamp: never predict smaller than 1% or larger than original
        return max(int(original_size * 0.01), min(estimated_size, original_size))

    except Exception:
        return _estimate_heuristic(pdf_data, settings)


def _estimate_heuristic(pdf_data: bytes, settings: CompressionSettings) -> int:
    """Heuristic fallback when Ghostscript is not available."""
    original_size = len(pdf_data)
    info = get_pdf_info(pdf_data)

    if not info["has_images"]:
        return int(original_size * 0.90)

    # DPI-based ratio (quadratic: halving DPI quarters the pixel count)
    dpi_ratio = min(1.0, (settings.image_dpi / 300) ** 2)
    # Quality factor mapped to realistic JPEG output sizes
    quality_ratio = 0.1 + (settings.image_quality / 100) * 0.7  # 0.1 – 0.8

    image_size = info["total_image_size"]
    non_image_size = original_size - image_size

    estimated = (image_size * dpi_ratio * quality_ratio) + (non_image_size * 0.92)
    return max(int(original_size * 0.01), min(int(estimated), original_size))


def compress_with_ghostscript(
    pdf_data: bytes,
    settings: CompressionSettings,
    gs_path: str,
    progress_callback: Optional[callable] = None
) -> bytes:
    """Compress PDF using Ghostscript."""

    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = os.path.join(temp_dir, "input.pdf")
        output_path = os.path.join(temp_dir, "output.pdf")

        with open(input_path, "wb") as f:
            f.write(pdf_data)

        if progress_callback:
            progress_callback(20)

        gs_command = _build_gs_command(gs_path, settings, input_path, output_path)

        if progress_callback:
            progress_callback(40)

        try:
            result = subprocess.run(
                gs_command,
                capture_output=True,
                text=True,
                timeout=600
            )
            if result.returncode != 0:
                raise Exception(f"Ghostscript error: {result.stderr}")
        except subprocess.TimeoutExpired:
            raise Exception("Compression timed out")

        if progress_callback:
            progress_callback(80)

        with open(output_path, "rb") as f:
            compressed_data = f.read()

        # Final pikepdf pass for linearization / metadata stripping
        if settings.linearize or settings.remove_metadata:
            try:
                with pikepdf.open(io.BytesIO(compressed_data)) as pdf:
                    if settings.remove_metadata:
                        with pdf.open_metadata() as meta:
                            for key in list(meta.keys()):
                                del meta[key]

                    output_buffer = io.BytesIO()
                    pdf.save(
                        output_buffer,
                        linearize=settings.linearize,
                        object_stream_mode=pikepdf.ObjectStreamMode.generate,
                    )
                    compressed_data = output_buffer.getvalue()
            except Exception:
                pass

        if progress_callback:
            progress_callback(100)

        return compressed_data


def compress_with_pymupdf(
    pdf_data: bytes,
    settings: CompressionSettings,
    progress_callback: Optional[callable] = None
) -> bytes:
    """Fallback compression using PyMuPDF when Ghostscript is not available."""

    doc = fitz.open(stream=pdf_data, filetype="pdf")
    page_count = len(doc)

    if progress_callback:
        progress_callback(10)

    new_doc = fitz.open()

    for page_idx in range(page_count):
        page = doc[page_idx]
        rect = page.rect

        zoom = settings.image_dpi / 72
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)

        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        img_buffer = io.BytesIO()
        img.save(img_buffer, format='JPEG', quality=settings.image_quality, optimize=True)
        img_buffer.seek(0)

        new_page = new_doc.new_page(width=rect.width, height=rect.height)
        new_page.insert_image(rect, stream=img_buffer.getvalue())

        if progress_callback:
            progress = 10 + int((page_idx + 1) / page_count * 70)
            progress_callback(progress)

    doc.close()

    temp_buffer = io.BytesIO()
    new_doc.save(temp_buffer, garbage=4, deflate=True, clean=True)
    new_doc.close()

    if progress_callback:
        progress_callback(90)

    temp_buffer.seek(0)
    try:
        with pikepdf.open(temp_buffer) as pdf:
            if settings.remove_metadata:
                with pdf.open_metadata() as meta:
                    for key in list(meta.keys()):
                        del meta[key]

            output_buffer = io.BytesIO()
            pdf.save(
                output_buffer,
                linearize=settings.linearize,
                compress_streams=settings.compress_streams,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
            )
            compressed_data = output_buffer.getvalue()
    except Exception:
        temp_buffer.seek(0)
        compressed_data = temp_buffer.read()

    if progress_callback:
        progress_callback(100)

    return compressed_data


def compress_pdf(
    pdf_data: bytes,
    settings: CompressionSettings,
    progress_callback: Optional[callable] = None
) -> CompressionResult:
    """
    Compress a PDF file with the given settings.
    Uses Ghostscript when available, falls back to PyMuPDF.
    """
    original_size = len(pdf_data)

    doc = fitz.open(stream=pdf_data, filetype="pdf")
    page_count = len(doc)
    doc.close()

    gs_available, gs_path = get_ghostscript_available()

    if gs_available:
        compressed_data = compress_with_ghostscript(
            pdf_data, settings, gs_path, progress_callback
        )
    else:
        compressed_data = compress_with_pymupdf(
            pdf_data, settings, progress_callback
        )

    compressed_size = len(compressed_data)
    compression_ratio = (1 - compressed_size / original_size) * 100

    return CompressionResult(
        original_size=original_size,
        compressed_size=compressed_size,
        compression_ratio=compression_ratio,
        page_count=page_count,
        compressed_data=compressed_data,
    )


def get_quality_preset(preset: str) -> CompressionSettings:
    """Get compression settings for a named preset."""
    presets = {
        "maximum": CompressionSettings(
            image_quality=95, image_dpi=300, linearize=True,
            remove_metadata=False, compress_streams=True,
        ),
        "high": CompressionSettings(
            image_quality=85, image_dpi=200, linearize=True,
            remove_metadata=False, compress_streams=True,
        ),
        "medium": CompressionSettings(
            image_quality=70, image_dpi=150, linearize=True,
            remove_metadata=True, compress_streams=True,
        ),
        "low": CompressionSettings(
            image_quality=50, image_dpi=100, linearize=True,
            remove_metadata=True, compress_streams=True,
        ),
        "minimum": CompressionSettings(
            image_quality=30, image_dpi=72, linearize=True,
            remove_metadata=True, compress_streams=True,
        ),
    }
    return presets.get(preset, presets["high"])
