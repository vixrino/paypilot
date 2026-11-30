# Deploying to a Hugging Face Space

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
