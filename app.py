"""
PDF Compressor - A Streamlit application for compressing PDF files.

Features:
- Upload PDFs up to 1GB
- Adjustable compression settings via sliders
- Side-by-side before/after preview
- Real-time file size estimation
- Download compressed PDF
"""

import streamlit as st
from pathlib import Path
import io

from utils import (
    CompressionSettings,
    compress_pdf,
    get_pdf_info,
    render_page_preview,
    estimate_compressed_size,
    get_quality_preset,
)


# Page configuration
st.set_page_config(
    page_title="PDF Compressor",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for better UI
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #666;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 12px;
        color: white;
        text-align: center;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 700;
    }
    .metric-label {
        font-size: 0.9rem;
        opacity: 0.9;
    }
    .success-box {
        background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
        padding: 1rem;
        border-radius: 8px;
        color: white;
        text-align: center;
    }
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
    }
</style>
""", unsafe_allow_html=True)


def format_size(size_bytes: int) -> str:
    """Format file size in human-readable format."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def main():
    # Header
    st.markdown('<p class="main-header">📄 PDF Compressor</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-header">Compress your PDFs while maintaining quality. '
        'Supports files up to 1GB.</p>',
        unsafe_allow_html=True
    )

    # Initialize session state
    if "pdf_data" not in st.session_state:
        st.session_state.pdf_data = None
    if "pdf_info" not in st.session_state:
        st.session_state.pdf_info = None
    if "compressed_result" not in st.session_state:
        st.session_state.compressed_result = None
    if "file_name" not in st.session_state:
        st.session_state.file_name = None

    # Sidebar - Settings
    with st.sidebar:
        st.header("⚙️ Compression Settings")

        # Preset selector
        preset = st.selectbox(
            "Quality Preset",
            ["Custom", "Maximum Quality", "High Quality", "Medium", "Low", "Minimum Size"],
            index=2,
            help="Choose a preset or customize settings below"
        )

        preset_map = {
            "Maximum Quality": "maximum",
            "High Quality": "high",
            "Medium": "medium",
            "Low": "low",
            "Minimum Size": "minimum",
        }

        if preset != "Custom" and preset in preset_map:
            preset_settings = get_quality_preset(preset_map[preset])
            default_quality = preset_settings.image_quality
            default_dpi = preset_settings.image_dpi
            default_linearize = preset_settings.linearize
            default_remove_metadata = preset_settings.remove_metadata
        else:
            default_quality = 85
            default_dpi = 150
            default_linearize = True
            default_remove_metadata = False

        st.divider()
        st.subheader("Image Settings")

        image_quality = st.slider(
            "Image Quality",
            min_value=10,
            max_value=100,
            value=default_quality,
            step=5,
            help="Higher = better quality, larger file. Recommended: 70-85"
        )

        image_dpi = st.slider(
            "Image DPI",
            min_value=72,
            max_value=300,
            value=default_dpi,
            step=10,
            help="Higher = sharper images, larger file. Screen: 72-150, Print: 200-300"
        )

        st.divider()
        st.subheader("Optimization")

        linearize = st.checkbox(
            "Optimize for Web",
            value=default_linearize,
            help="Enables fast web viewing (linearization)"
        )

        remove_metadata = st.checkbox(
            "Remove Metadata",
            value=default_remove_metadata,
            help="Remove author, creation date, etc."
        )

        compress_streams = st.checkbox(
            "Compress Streams",
            value=True,
            help="Apply compression to PDF streams"
        )

    # Create settings object
    settings = CompressionSettings(
        image_quality=image_quality,
        image_dpi=image_dpi,
        linearize=linearize,
        remove_metadata=remove_metadata,
        compress_streams=compress_streams,
    )

    # Main content area
    col_upload, col_info = st.columns([2, 1])

    with col_upload:
        uploaded_file = st.file_uploader(
            "Upload PDF",
            type=["pdf"],
            help="Select a PDF file to compress (up to 1GB)",
            accept_multiple_files=False,
        )

    if uploaded_file is not None:
        # Read file if new upload
        if (st.session_state.file_name != uploaded_file.name or
            st.session_state.pdf_data is None):
            with st.spinner("Loading PDF..."):
                st.session_state.pdf_data = uploaded_file.read()
                st.session_state.pdf_info = get_pdf_info(st.session_state.pdf_data)
                st.session_state.file_name = uploaded_file.name
                st.session_state.compressed_result = None

        pdf_info = st.session_state.pdf_info

        with col_info:
            st.metric("File Size", format_size(pdf_info["size_bytes"]))

        # File information
        st.divider()

        info_cols = st.columns(4)
        with info_cols[0]:
            st.metric("Pages", pdf_info["page_count"])
        with info_cols[1]:
            st.metric("Images", pdf_info["image_count"])
        with info_cols[2]:
            estimated_size = estimate_compressed_size(st.session_state.pdf_data, settings)
            st.metric(
                "Estimated Size",
                format_size(estimated_size),
                delta=f"-{(1 - estimated_size / pdf_info['size_bytes']) * 100:.1f}%"
            )
        with info_cols[3]:
            potential_saving = pdf_info["size_bytes"] - estimated_size
            st.metric("Potential Savings", format_size(potential_saving))

        st.divider()

        # Preview section
        st.subheader("📑 Page Preview")

        preview_cols = st.columns([1, 1])

        # Page selector
        if pdf_info["page_count"] > 1:
            preview_page = st.slider(
                "Select Page to Preview",
                min_value=1,
                max_value=pdf_info["page_count"],
                value=1
            ) - 1
        else:
            preview_page = 0

        # Render previews
        with preview_cols[0]:
            st.markdown("**Original**")
            try:
                original_preview = render_page_preview(
                    st.session_state.pdf_data,
                    page_num=preview_page,
                    zoom=1.0
                )
                st.image(original_preview, use_container_width=True)
            except Exception as e:
                st.error(f"Could not render preview: {e}")

        with preview_cols[1]:
            if st.session_state.compressed_result is not None:
                st.markdown("**Compressed**")
                try:
                    compressed_preview = render_page_preview(
                        st.session_state.compressed_result.compressed_data,
                        page_num=preview_page,
                        zoom=1.0
                    )
                    st.image(compressed_preview, use_container_width=True)
                except Exception as e:
                    st.error(f"Could not render preview: {e}")
            else:
                st.markdown("**Compressed** (compress to see preview)")
                st.info("Click 'Compress PDF' to see the compressed preview")

        st.divider()

        # Compress button
        compress_col, download_col = st.columns(2)

        with compress_col:
            if st.button("🗜️ Compress PDF", type="primary", use_container_width=True):
                progress_bar = st.progress(0)
                status_text = st.empty()

                def update_progress(value):
                    progress_bar.progress(value / 100)
                    if value < 60:
                        status_text.text("Compressing images...")
                    elif value < 90:
                        status_text.text("Optimizing PDF structure...")
                    else:
                        status_text.text("Finalizing...")

                with st.spinner("Compressing PDF..."):
                    result = compress_pdf(
                        st.session_state.pdf_data,
                        settings,
                        progress_callback=update_progress
                    )
                    st.session_state.compressed_result = result

                progress_bar.empty()
                status_text.empty()
                st.rerun()

        with download_col:
            if st.session_state.compressed_result is not None:
                result = st.session_state.compressed_result

                # Generate output filename
                original_name = Path(st.session_state.file_name).stem
                output_name = f"{original_name}_compressed.pdf"

                st.download_button(
                    label="📥 Download Compressed PDF",
                    data=result.compressed_data,
                    file_name=output_name,
                    mime="application/pdf",
                    type="secondary",
                    use_container_width=True,
                )

        # Results
        if st.session_state.compressed_result is not None:
            result = st.session_state.compressed_result

            st.divider()
            st.subheader("📊 Compression Results")

            result_cols = st.columns(4)
            with result_cols[0]:
                st.metric("Original Size", format_size(result.original_size))
            with result_cols[1]:
                st.metric("Compressed Size", format_size(result.compressed_size))
            with result_cols[2]:
                st.metric(
                    "Reduction",
                    f"{result.compression_ratio:.1f}%",
                    delta=f"-{format_size(result.original_size - result.compressed_size)}"
                )
            with result_cols[3]:
                ratio = result.original_size / result.compressed_size if result.compressed_size > 0 else 1
                st.metric("Compression Ratio", f"{ratio:.2f}x")

            if result.compression_ratio > 0:
                st.success(
                    f"Successfully compressed PDF! "
                    f"Saved {format_size(result.original_size - result.compressed_size)} "
                    f"({result.compression_ratio:.1f}% reduction)"
                )
            else:
                st.warning(
                    "The PDF is already well-optimized. "
                    "Try lower quality settings for more compression."
                )

    else:
        # No file uploaded - show instructions
        st.info(
            "👆 Upload a PDF file to get started. "
            "You can adjust compression settings in the sidebar."
        )

        # Feature highlights
        st.divider()
        st.subheader("✨ Features")

        feature_cols = st.columns(3)
        with feature_cols[0]:
            st.markdown("""
            **🎚️ Adjustable Quality**

            Fine-tune image quality and DPI
            to balance size and clarity.
            """)
        with feature_cols[1]:
            st.markdown("""
            **👀 Side-by-Side Preview**

            Compare original and compressed
            pages before downloading.
            """)
        with feature_cols[2]:
            st.markdown("""
            **📊 Real-time Estimates**

            See estimated file size as
            you adjust settings.
            """)


if __name__ == "__main__":
    main()
