"""PDF Compression utilities."""

from .pdf_compressor import (
    CompressionSettings,
    CompressionResult,
    compress_pdf,
    get_pdf_info,
    render_page_preview,
    estimate_compressed_size,
    get_quality_preset,
)

__all__ = [
    "CompressionSettings",
    "CompressionResult",
    "compress_pdf",
    "get_pdf_info",
    "render_page_preview",
    "estimate_compressed_size",
    "get_quality_preset",
]
