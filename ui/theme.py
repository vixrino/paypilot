"""Quiet neutral theme: ink on off-white, pill buttons, system fonts (no external font requests)."""

import gradio as gr

# Inter and JetBrains Mono are bundled in assets/fonts (SIL OFL) and served locally; see app.py.
SANS = ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "Arial", "sans-serif"]
MONO = ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"]

# PayPilot charter v2.0: Noir, Lime (on dark only), Blanc, Craie, Graphite, Alerte (anomalies only).
NOIR, LIME, BLANC, CRAIE, GRAPHITE = "#111111", "#C6F432", "#FFFFFF", "#F4F4F2", "#6B6B6B"  # Alerte #D9480F: styles.css
LINE, LINE_DARK = "#E4E4E0", "#2A2A2A"

theme = gr.themes.Base(
    primary_hue=gr.themes.colors.neutral,
    secondary_hue=gr.themes.colors.neutral,
    neutral_hue=gr.themes.colors.neutral,
    radius_size=gr.themes.sizes.radius_lg,
    spacing_size=gr.themes.sizes.spacing_md,
    font=SANS,
    font_mono=MONO,
).set(
    body_background_fill=CRAIE,
    body_background_fill_dark=NOIR,
    body_text_color=NOIR,
    body_text_color_dark=BLANC,
    body_text_color_subdued=GRAPHITE,
    body_text_color_subdued_dark="#A3A3A3",
    background_fill_primary=BLANC,
    background_fill_primary_dark="#1A1A1A",
    background_fill_secondary=CRAIE,
    background_fill_secondary_dark="#202020",
    border_color_primary=LINE,
    border_color_primary_dark=LINE_DARK,
    block_background_fill=BLANC,
    block_background_fill_dark="#1A1A1A",
    block_border_width="1px",
    block_border_color=LINE,
    block_border_color_dark=LINE_DARK,
    block_radius="16px",
    block_shadow="none",
    block_label_text_size="*text_xs",
    block_title_text_weight="500",
    button_border_width="0px",
    button_large_radius="999px",
    button_small_radius="999px",
    button_medium_radius="999px",
    button_large_text_weight="600",
    button_medium_text_weight="600",
    button_small_text_weight="600",
    button_primary_background_fill=NOIR,
    button_primary_background_fill_hover="#2B2B2B",
    button_primary_background_fill_dark=LIME,
    button_primary_background_fill_hover_dark="#B4E21F",
    button_primary_text_color=BLANC,
    button_primary_text_color_dark=NOIR,
    button_secondary_background_fill=BLANC,
    button_secondary_background_fill_hover="#EAEAE6",
    button_secondary_background_fill_dark="#202020",
    button_secondary_background_fill_hover_dark="#2A2A2A",
    button_secondary_text_color=NOIR,
    button_secondary_text_color_dark=BLANC,
    input_background_fill=BLANC,
    input_background_fill_dark="#1A1A1A",
    input_radius="12px",
    input_shadow="none",
    checkbox_label_background_fill="transparent",
    checkbox_label_background_fill_dark="transparent",
)
