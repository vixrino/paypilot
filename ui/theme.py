"""Custom fintech theme: indigo + emerald on slate, system fonts (no external font requests)."""

import gradio as gr

SYSTEM_FONTS = ["ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "Helvetica Neue", "Arial",
                "sans-serif"]
MONO_FONTS = ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"]

theme = gr.themes.Base(
    primary_hue=gr.themes.colors.indigo,
    secondary_hue=gr.themes.colors.emerald,
    neutral_hue=gr.themes.colors.slate,
    radius_size=gr.themes.sizes.radius_md,
    font=SYSTEM_FONTS,
    font_mono=MONO_FONTS,
).set(
    body_background_fill="#F8FAFC",
    body_background_fill_dark="#0B1120",
    block_background_fill="#FFFFFF",
    block_background_fill_dark="#111827",
    block_border_width="1px",
    block_shadow="0 1px 2px rgba(15,23,42,.06)",
    button_primary_background_fill="linear-gradient(90deg, *primary_600, *primary_500)",
    button_primary_background_fill_hover="linear-gradient(90deg, *primary_700, *primary_600)",
    button_primary_text_color="#FFFFFF",
    button_secondary_background_fill="*secondary_500",
    button_secondary_background_fill_hover="*secondary_600",
    button_secondary_text_color="#FFFFFF",
    button_large_radius="*radius_lg",
)
