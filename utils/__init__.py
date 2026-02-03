"""PDF Compression utilities."""

from .pdf_compressor import (
    CompressionSettings,
    CompressionResult,
    compress_pdf,
    get_pdf_info,
    render_page_preview,
    estimate_compressed_size,
    get_quality_preset,
    get_ghostscript_available,
)

__all__ = [
    "CompressionSettings",
    "CompressionResult",
    "compress_pdf",
    "get_pdf_info",
    "render_page_preview",
    "estimate_compressed_size",
    "get_quality_preset",
    "get_ghostscript_available",
]
