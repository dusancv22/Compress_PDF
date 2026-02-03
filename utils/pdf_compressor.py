"""PDF Compression utilities using PyMuPDF and pikepdf."""

import io
import fitz  # PyMuPDF
import pikepdf
from PIL import Image
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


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


def get_pdf_info(pdf_data: bytes) -> dict:
    """Get information about a PDF file."""
    doc = fitz.open(stream=pdf_data, filetype="pdf")

    info = {
        "page_count": len(doc),
        "size_bytes": len(pdf_data),
        "size_mb": len(pdf_data) / (1024 * 1024),
        "metadata": doc.metadata,
        "has_images": False,
        "image_count": 0,
    }

    # Count images
    for page in doc:
        images = page.get_images()
        if images:
            info["has_images"] = True
            info["image_count"] += len(images)

    doc.close()
    return info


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


def estimate_compressed_size(
    pdf_data: bytes,
    settings: CompressionSettings
) -> int:
    """Estimate the compressed file size based on settings."""
    original_size = len(pdf_data)

    # Base compression ratio from stream compression
    base_ratio = 0.85 if settings.compress_streams else 1.0

    # Get PDF info to check for images
    info = get_pdf_info(pdf_data)

    if info["has_images"]:
        # Image quality affects size significantly
        quality_factor = settings.image_quality / 100

        # DPI reduction factor
        dpi_factor = min(1.0, settings.image_dpi / 300)

        # Estimate image portion of PDF (rough estimate: 60-80% for image-heavy PDFs)
        image_portion = min(0.8, info["image_count"] * 0.1)
        text_portion = 1 - image_portion

        # Calculate estimated ratio
        image_reduction = quality_factor * dpi_factor * 0.7  # Images typically compress well
        estimated_ratio = (text_portion * base_ratio) + (image_portion * image_reduction)
    else:
        estimated_ratio = base_ratio * 0.9  # Text-only PDFs compress less

    # Linearization adds slight overhead but improves loading
    if settings.linearize:
        estimated_ratio *= 1.02

    # Metadata removal saves small amount
    if settings.remove_metadata:
        estimated_ratio *= 0.99

    return int(original_size * estimated_ratio)


def compress_pdf(
    pdf_data: bytes,
    settings: CompressionSettings,
    progress_callback: Optional[callable] = None
) -> CompressionResult:
    """
    Compress a PDF file with the given settings.

    Args:
        pdf_data: The PDF file as bytes
        settings: Compression settings
        progress_callback: Optional callback for progress updates (0-100)

    Returns:
        CompressionResult with compressed data and statistics
    """
    original_size = len(pdf_data)

    # Open with PyMuPDF for image processing
    doc = fitz.open(stream=pdf_data, filetype="pdf")
    page_count = len(doc)

    if progress_callback:
        progress_callback(10)

    # Process images in the PDF
    for page_idx, page in enumerate(doc):
        images = page.get_images(full=True)

        for img_idx, img in enumerate(images):
            try:
                xref = img[0]
                base_image = doc.extract_image(xref)

                if base_image:
                    image_bytes = base_image["image"]
                    image_ext = base_image["ext"]

                    # Convert to PIL Image
                    pil_img = Image.open(io.BytesIO(image_bytes))

                    # Calculate new dimensions based on DPI
                    if settings.image_dpi < 300:
                        scale = settings.image_dpi / 300
                        new_width = int(pil_img.width * scale)
                        new_height = int(pil_img.height * scale)
                        if new_width > 50 and new_height > 50:  # Don't make too small
                            pil_img = pil_img.resize(
                                (new_width, new_height),
                                Image.Resampling.LANCZOS
                            )

                    # Convert to RGB if necessary
                    if pil_img.mode in ('RGBA', 'P'):
                        pil_img = pil_img.convert('RGB')

                    # Compress image
                    img_buffer = io.BytesIO()
                    pil_img.save(
                        img_buffer,
                        format='JPEG',
                        quality=settings.image_quality,
                        optimize=True
                    )

                    # Only replace if smaller
                    if len(img_buffer.getvalue()) < len(image_bytes):
                        page.replace_image(xref, stream=img_buffer.getvalue())
            except Exception:
                # Skip problematic images
                continue

        if progress_callback:
            progress = 10 + int((page_idx + 1) / page_count * 50)
            progress_callback(progress)

    # Save to buffer
    temp_buffer = io.BytesIO()
    doc.save(
        temp_buffer,
        garbage=4,  # Maximum garbage collection
        deflate=settings.compress_streams,
        clean=True,
        linear=settings.linearize,
    )
    doc.close()

    if progress_callback:
        progress_callback(70)

    # Further optimize with pikepdf
    temp_buffer.seek(0)

    try:
        with pikepdf.open(temp_buffer) as pdf:
            # Remove metadata if requested
            if settings.remove_metadata:
                with pdf.open_metadata() as meta:
                    # Clear metadata
                    for key in list(meta.keys()):
                        del meta[key]

            # Save with optimization
            output_buffer = io.BytesIO()
            pdf.save(
                output_buffer,
                linearize=settings.linearize,
                compress_streams=settings.compress_streams,
                stream_decode_level=pikepdf.StreamDecodeLevel.specialized,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
            )

            compressed_data = output_buffer.getvalue()
    except Exception:
        # Fall back to PyMuPDF output if pikepdf fails
        temp_buffer.seek(0)
        compressed_data = temp_buffer.read()

    if progress_callback:
        progress_callback(100)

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
            image_quality=95,
            image_dpi=300,
            linearize=True,
            remove_metadata=False,
            compress_streams=True,
        ),
        "high": CompressionSettings(
            image_quality=85,
            image_dpi=200,
            linearize=True,
            remove_metadata=False,
            compress_streams=True,
        ),
        "medium": CompressionSettings(
            image_quality=70,
            image_dpi=150,
            linearize=True,
            remove_metadata=True,
            compress_streams=True,
        ),
        "low": CompressionSettings(
            image_quality=50,
            image_dpi=100,
            linearize=True,
            remove_metadata=True,
            compress_streams=True,
        ),
        "minimum": CompressionSettings(
            image_quality=30,
            image_dpi=72,
            linearize=True,
            remove_metadata=True,
            compress_streams=True,
        ),
    }
    return presets.get(preset, presets["high"])
