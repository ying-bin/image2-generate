---
name: image2-generate
description: Generate, batch-generate, or edit raster images through a user-configured OpenAI-compatible Images API gateway. Use for gateway-backed photos, illustrations, project assets, variants, reference-driven generation, and masked edits.
---

# Image2 Generate

Run `uv run <skill-dir>/scripts/image2_generate.py` from the project directory. The script uses the Images API through the configured gateway. Relative output paths are resolved from the project directory.

## Configure the gateway

Reuse the custom provider selected by `model_provider` in `${CODEX_HOME:-$HOME/.codex}/config.toml`. Read its `base_url` and use its `env_key` or existing `experimental_bearer_token` for live requests. If neither credential field is set, use `OPENAI_API_KEY`.

For a skill-specific gateway, set `base_url` in `config.local.json` or set `OPENAI_BASE_URL`. The file takes precedence over the environment variable, and both override the Codex provider. These overrides use `OPENAI_API_KEY`. Use a gateway the user trusts with the prompt and any attached images. Keep credentials out of prompts and logs.

## Choose how to create the image

- Use `generate` for text-only generation or variants of one prompt. Use `generate-batch --input <jobs.jsonl>` for distinct prompts.
- When supplying images, use `edit` with repeated `--image` in the order described in the prompt. For a new image guided by references, identify each image as a reference and describe the new asset. For a targeted edit, put the edit target first, identify any supporting inputs, and specify what changes and what must stay fixed. `--mask` applies to the first image.
- Generation defaults to `gpt-image-2.5-flare`, and editing defaults to `gpt-image-2.5-sunburst`. Use `--model` when the user selects a model. Read [CLI controls](references/cli.md) for model capabilities, transparent output, masks, and batch settings. If the gateway rejects a control, report the issue and preserve the requested model unless the user agrees to a change.

## Prompt, verify, and deliver

1. State the intended use with `--asset-type` and add only the needed framing, style, and constraints. Keep detailed requests faithful to the user. For pictures containing text, provide the exact wording with `--text` and describe its placement. When an edit should preserve specific details, carry those constraints into every iteration. See [prompting examples](references/prompting.md) for generation and edit examples.
2. Add `--dry-run` to inspect options and output paths locally without sending requests or resolving API keys from the environment. Use `--prompt-file` for long prompts and `--no-augment` to skip the prompt wrapper.
3. Use `--out` or `--out-dir` for the user's requested destination. For a project asset, save the selected final image in the workspace by writing there directly or copying it from the default output directory. Preview images can stay in `${CODEX_HOME:-$HOME/.codex}/generated_images/<thread-id>/` and be shown inline when supported. For a readable default filename, use a short `--subject` in the user's language, such as `秋日长城`. The script adds a short ID to the name. If a target file already exists, use a descriptive versioned filename such as `hero-v2.png`. Use `--force` when the user wants to replace the original.
4. Open the reported images and check the subject, composition, exact text, and edit constraints. For transparent output, check the actual alpha channel. Iterate with one targeted change and check again. Report the final saved paths, final prompts, and model used. Update project references when the request includes integrating the new asset.
