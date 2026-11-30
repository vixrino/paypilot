# Deploying PayPilot to a Hugging Face Space

## 1. Create the Space

```bash
pip install -U huggingface_hub
hf auth login                       # paste a token with "write" scope
hf repo create PayPilot --repo-type space --space_sdk gradio
```

(Or on the website: **New Space** → name `PayPilot` → SDK **Gradio** → hardware **CPU basic**.)

## 2. Add the secret

Space → **Settings** → **Variables and secrets** → **New secret**:

| Name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | your Anthropic API key |

Optional variable: `PAYPILOT_MODEL` (default `anthropic/claude-sonnet-5-5`).
Without the secret the Space still runs, in offline demo mode.

## 3. Push the code

```bash
git remote add space https://huggingface.co/spaces/<your-username>/PayPilot
git push space main
```

The README front-matter (`sdk: gradio`, `sdk_version: 5.50.0`, `python_version: "3.11"`,
`app_file: app.py`) tells Spaces how to build and launch the app. Build logs are under the **Logs** tab.

## 4. Check

Open the Space, click **Run demo with sample company**, approve the two gates and confirm the five
files appear in **Outputs**.
