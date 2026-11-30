"""Quiet neutral theme: ink on off-white, pill buttons, system fonts (no external font requests)."""

import gradio as gr

# Inter and JetBrains Mono are bundled in assets/fonts (SIL OFL) and served locally; see app.py.
SANS = ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "Arial", "sans-serif"]
MONO = ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"]

INK, PAPER = "#0E0F12", "#F7F8FA"

theme = gr.themes.Base(
    primary_hue=gr.themes.colors.neutral,
    secondary_hue=gr.themes.colors.blue,
    neutral_hue=gr.themes.colors.gray,
    radius_size=gr.themes.sizes.radius_md,
    spacing_size=gr.themes.sizes.spacing_md,
    font=SANS,
    font_mono=MONO,
).set(
    body_background_fill=PAPER,
    body_background_fill_dark="#0C0D10",
    body_text_color=INK,
    body_text_color_dark="#F6F7F9",
    body_text_color_subdued="#686D78",
    body_text_color_subdued_dark="#969CA8",
    background_fill_primary="#FFFFFF",
    background_fill_primary_dark="#121317",
    background_fill_secondary=PAPER,
    background_fill_secondary_dark="#1A1C20",
    border_color_primary="#E0E3E8",
    border_color_primary_dark="#282B31",
    block_background_fill="#FFFFFF",
    block_background_fill_dark="#121317",
    block_border_width="1px",
    block_border_color="#E0E3E8",
    block_border_color_dark="#282B31",
    block_shadow="none",
    block_label_text_size="*text_xs",
    block_title_text_weight="500",
    button_border_width="0px",
    button_large_radius="999px",
    button_small_radius="999px",
    button_medium_radius="999px",
    button_primary_background_fill=INK,
    button_primary_background_fill_hover="#2A2C31",
    button_primary_background_fill_dark="#F6F7F9",
    button_primary_background_fill_hover_dark="#D9DADE",
    button_primary_text_color=PAPER,
    button_primary_text_color_dark=INK,
    button_secondary_background_fill="#ECEEF1",
    button_secondary_background_fill_hover="#E0E3E8",
    button_secondary_background_fill_dark="#1A1C20",
    button_secondary_background_fill_hover_dark="#282B31",
    button_secondary_text_color=INK,
    button_secondary_text_color_dark="#F6F7F9",
    input_background_fill="#FFFFFF",
    input_background_fill_dark="#121317",
    input_shadow="none",
    checkbox_label_background_fill="transparent",
    checkbox_label_background_fill_dark="transparent",
)
