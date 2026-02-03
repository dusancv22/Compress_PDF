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

from utils import (
    CompressionSettings,
    compress_pdf,
    get_pdf_info,
    render_page_preview,
    estimate_compressed_size,
    get_quality_preset,
    get_ghostscript_available,
)


st.set_page_config(
    page_title="PDF Compressor",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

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


# ---------------------------------------------------------------------------
# Session-state defaults – only written once on first load
# ---------------------------------------------------------------------------
_DEFAULTS = {
    "preset_index": 2,          # "High Quality"
    "image_quality": 85,
    "image_dpi": 200,
    "linearize": True,
    "remove_metadata": False,
    "compress_streams": True,
    "pdf_data": None,
    "pdf_info": None,
    "compressed_result": None,
    "file_name": None,
    "est_cache_key": None,      # (dpi, quality, file_name) – invalidates cached estimate
    "est_cache_value": None,
}

for key, val in _DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = val

PRESET_LABELS = ["Custom", "Maximum Quality", "High Quality", "Medium", "Low", "Minimum Size"]
PRESET_KEYS   = [None,      "maximum",        "high",         "medium","low", "minimum"]


def main():
    st.markdown('<p class="main-header">📄 PDF Compressor</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-header">Compress your PDFs while maintaining quality. '
        'Supports files up to 1GB.</p>',
        unsafe_allow_html=True
    )

    # ------------------------------------------------------------------
    # Sidebar – settings with stable session state
    # ------------------------------------------------------------------
    with st.sidebar:
        st.header("⚙️ Compression Settings")

        # Preset selector – when changed, push its values into session state
        chosen_preset_index = st.selectbox(
            "Quality Preset",
            PRESET_LABELS,
            index=st.session_state.preset_index,
            help="Choose a preset or customize settings below",
        )
        # Map label back to index
        chosen_idx = PRESET_LABELS.index(chosen_preset_index)

        # If user switched preset (and it's not "Custom"), apply preset values
        if chosen_idx != st.session_state.preset_index:
            st.session_state.preset_index = chosen_idx
            preset_key = PRESET_KEYS[chosen_idx]
            if preset_key:
                p = get_quality_preset(preset_key)
                st.session_state.image_quality   = p.image_quality
                st.session_state.image_dpi       = p.image_dpi
                st.session_state.linearize       = p.linearize
                st.session_state.remove_metadata = p.remove_metadata
            st.rerun()

        st.divider()
        st.subheader("Image Settings")

        # Sliders read/write session state directly – no value= reset
        st.session_state.image_quality = st.slider(
            "Image Quality",
            min_value=10, max_value=100,
            value=st.session_state.image_quality,
            step=5,
            help="Higher = better quality, larger file. Recommended: 70-85",
        )

        st.session_state.image_dpi = st.slider(
            "Image DPI",
            min_value=72, max_value=300,
            value=st.session_state.image_dpi,
            step=10,
            help="Higher = sharper images, larger file. Screen: 72-150, Print: 200-300",
        )

        # If user manually moved a slider away from preset values, snap dropdown to Custom
        if chosen_idx != 0 and PRESET_KEYS[chosen_idx]:
            p = get_quality_preset(PRESET_KEYS[chosen_idx])
            if (st.session_state.image_quality != p.image_quality or
                st.session_state.image_dpi != p.image_dpi):
                st.session_state.preset_index = 0  # "Custom"

        st.divider()
        st.subheader("Optimization")

        st.session_state.linearize = st.checkbox(
            "Optimize for Web",
            value=st.session_state.linearize,
            help="Enables fast web viewing (linearization)",
        )
        st.session_state.remove_metadata = st.checkbox(
            "Remove Metadata",
            value=st.session_state.remove_metadata,
            help="Remove author, creation date, etc.",
        )
        st.session_state.compress_streams = st.checkbox(
            "Compress Streams",
            value=st.session_state.compress_streams,
            help="Apply compression to PDF streams",
        )

        # Ghostscript status
        st.divider()
        gs_available, _ = get_ghostscript_available()
        if gs_available:
            st.success("✓ Ghostscript detected")
            st.caption("Using industry-standard compression")
        else:
            st.warning("⚠ Ghostscript not found")
            st.caption("Install Ghostscript for better compression")
            st.markdown("[Download Ghostscript](https://ghostscript.com/releases/gsdnld.html)")

    # ------------------------------------------------------------------
    # Build settings object from session state
    # ------------------------------------------------------------------
    settings = CompressionSettings(
        image_quality=st.session_state.image_quality,
        image_dpi=st.session_state.image_dpi,
        linearize=st.session_state.linearize,
        remove_metadata=st.session_state.remove_metadata,
        compress_streams=st.session_state.compress_streams,
    )

    # ------------------------------------------------------------------
    # File upload
    # ------------------------------------------------------------------
    col_upload, col_info = st.columns([2, 1])

    with col_upload:
        uploaded_file = st.file_uploader(
            "Upload PDF",
            type=["pdf"],
            help="Select a PDF file to compress (up to 1GB)",
            accept_multiple_files=False,
        )

    if uploaded_file is not None:
        # Load into session state on new upload
        if (st.session_state.file_name != uploaded_file.name or
                st.session_state.pdf_data is None):
            with st.spinner("Loading PDF..."):
                st.session_state.pdf_data = uploaded_file.read()
                st.session_state.pdf_info = get_pdf_info(st.session_state.pdf_data)
                st.session_state.file_name = uploaded_file.name
                st.session_state.compressed_result = None
                st.session_state.est_cache_key = None  # invalidate estimate cache

        pdf_info = st.session_state.pdf_info

        with col_info:
            st.metric("File Size", format_size(pdf_info["size_bytes"]))

        # ------------------------------------------------------------------
        # Estimation – cached so it only re-runs when settings actually change
        # ------------------------------------------------------------------
        current_cache_key = (settings.image_dpi, settings.image_quality, st.session_state.file_name)
        if st.session_state.est_cache_key != current_cache_key:
            with st.spinner("Calculating estimate…"):
                st.session_state.est_cache_value = estimate_compressed_size(
                    st.session_state.pdf_data, settings
                )
                st.session_state.est_cache_key = current_cache_key

        estimated_size = st.session_state.est_cache_value

        # Info row
        st.divider()
        info_cols = st.columns(4)
        with info_cols[0]:
            st.metric("Pages", pdf_info["page_count"])
        with info_cols[1]:
            st.metric("Images", pdf_info["image_count"])
        with info_cols[2]:
            pct = (1 - estimated_size / pdf_info["size_bytes"]) * 100
            st.metric("Estimated Size", format_size(estimated_size),
                      delta=f"-{pct:.1f}%")
        with info_cols[3]:
            st.metric("Potential Savings",
                      format_size(pdf_info["size_bytes"] - estimated_size))

        st.divider()

        # ------------------------------------------------------------------
        # Preview
        # ------------------------------------------------------------------
        st.subheader("📑 Page Preview")

        if pdf_info["page_count"] > 1:
            preview_page = st.slider(
                "Select Page to Preview",
                min_value=1, max_value=pdf_info["page_count"], value=1
            ) - 1
        else:
            preview_page = 0

        preview_cols = st.columns([1, 1])

        with preview_cols[0]:
            st.markdown("**Original**")
            try:
                st.image(
                    render_page_preview(st.session_state.pdf_data, page_num=preview_page),
                    use_container_width=True,
                )
            except Exception as e:
                st.error(f"Could not render preview: {e}")

        with preview_cols[1]:
            if st.session_state.compressed_result is not None:
                st.markdown("**Compressed**")
                try:
                    st.image(
                        render_page_preview(
                            st.session_state.compressed_result.compressed_data,
                            page_num=preview_page,
                        ),
                        use_container_width=True,
                    )
                except Exception as e:
                    st.error(f"Could not render preview: {e}")
            else:
                st.markdown("**Compressed** (compress to see preview)")
                st.info("Click 'Compress PDF' to see the compressed preview")

        st.divider()

        # ------------------------------------------------------------------
        # Compress / Download
        # ------------------------------------------------------------------
        compress_col, download_col = st.columns(2)

        with compress_col:
            if st.button("🗜️ Compress PDF", type="primary", use_container_width=True):
                progress_bar = st.progress(0)
                status_text = st.empty()

                def update_progress(value):
                    progress_bar.progress(value / 100)
                    if value < 60:
                        status_text.text("Compressing images…")
                    elif value < 90:
                        status_text.text("Optimizing PDF structure…")
                    else:
                        status_text.text("Finalizing…")

                with st.spinner("Compressing PDF…"):
                    result = compress_pdf(
                        st.session_state.pdf_data,
                        settings,
                        progress_callback=update_progress,
                    )
                    st.session_state.compressed_result = result

                progress_bar.empty()
                status_text.empty()
                st.rerun()

        with download_col:
            if st.session_state.compressed_result is not None:
                result = st.session_state.compressed_result
                output_name = f"{Path(st.session_state.file_name).stem}_compressed.pdf"

                st.download_button(
                    label="📥 Download Compressed PDF",
                    data=result.compressed_data,
                    file_name=output_name,
                    mime="application/pdf",
                    type="secondary",
                    use_container_width=True,
                )

        # ------------------------------------------------------------------
        # Results
        # ------------------------------------------------------------------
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
                    delta=f"-{format_size(result.original_size - result.compressed_size)}",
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
        st.info(
            "👆 Upload a PDF file to get started. "
            "You can adjust compression settings in the sidebar."
        )

        st.divider()
        st.subheader("✨ Features")

        feature_cols = st.columns(3)
        with feature_cols[0]:
            st.markdown("**🎚️ Adjustable Quality**\n\n"
                        "Fine-tune image quality and DPI\n"
                        "to balance size and clarity.")
        with feature_cols[1]:
            st.markdown("**👀 Side-by-Side Preview**\n\n"
                        "Compare original and compressed\n"
                        "pages before downloading.")
        with feature_cols[2]:
            st.markdown("**📊 Real-time Estimates**\n\n"
                        "Estimated size is calculated by\n"
                        "actually compressing a sample page.")


if __name__ == "__main__":
    main()
