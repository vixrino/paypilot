# Deploying

## GitHub Pages (in-browser, offline mode)

Every push to `main` runs `.github/workflows/pages.yml`, which builds the Gradio-Lite version with
`python scripts/build_site.py` and publishes it at https://vixrino.github.io/paypilot/. It is free and
needs no server; the trade-off is that there is no API key, so it always runs the scripted offline mode.

To try the build locally:

```bash
python scripts/build_site.py
python -m http.server -d site 8000   # http://127.0.0.1:8000
```

If Gradio-Lite stops installing (it resolves some packages from PyPI at load time), regenerate
`scripts/lite-pins.txt` with `uv pip compile --exclude-newer <Gradio-Lite release date>` as explained
at the top of `scripts/build_site.py`.

# Hugging Face Space (with Claude)

## 1. Create the Space

```bash
pip install -U huggingface_hub
hf auth login          # a token with write access
hf repo create PayPilot --repo-type space --space_sdk gradio
```

## 2. Add the key

In the Space, open Settings, then Variables and secrets, and add a secret named `ANTHROPIC_API_KEY`.
`PAYPILOT_MODEL` is optional (default `anthropic/claude-sonnet-5-5`). Without the key the Space
still works, in offline mode.

## 3. Upload the code

```bash
hf upload <your-username>/PayPilot . --repo-type space \
  --exclude ".venv/*" ".git/*" "**/__pycache__/*" ".pytest_cache/*" ".ruff_cache/*"
```

Use `hf upload` rather than `git push`: the Hub refuses binary files (the fonts, the README images)
pushed over plain git unless they go through LFS or Xet, and `hf upload` handles that for you.

The README front matter (`sdk`, `sdk_version`, `python_version`, `app_file`) tells the Space how to
build. Build output is under Logs.

## 4. Check

Open the Space, press Run the demo month, approve both steps and check that the five files show up
under Outputs.
