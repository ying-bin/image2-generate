# image2-generate

一个通过自配 OpenAI 兼容网关生图、修图和批量出图的 Codex Skill。需要 `uv` 和支持 Images API 的网关。生成和批量默认用 `gpt-image-2.5-flare`，编辑默认用 `gpt-image-2.5-sunburst`。用 `--model gpt-image-2` 可选择 Image 2，请以实际网关支持为准。

## 在 Codex 中安装

在 Codex 会话里发送以下消息。

```text
用 $skill-installer 从 ying-bin/image2-generate 的 main 分支根目录安装 image2-generate。
```

安装器会将仓库根目录的技能安装到 `${CODEX_HOME:-$HOME/.codex}/skills/image2-generate`。配置好下方的网关后，在下一轮对话发送「用 `$image2-generate` 生成一张冬季故宫照片的照片」。技能入口见 [SKILL.md](SKILL.md)。

## 配置

默认复用 `~/.codex/config.toml` 中 `model_provider` 选中的自定义 Provider。设置了 `CODEX_HOME` 时，改读该目录下的 `config.toml`。网关地址取自所选 Provider 的 `base_url`，发请求时使用 `env_key` 指定的环境变量或已有的 `experimental_bearer_token`。两者均未配置时读取 `OPENAI_API_KEY`。

如需给技能单独指定网关，可复制 `config.example.json` 为 `config.local.json` 并填入地址，或设置 `OPENAI_BASE_URL`。这两项优先于 Codex Provider，且配置文件优先于环境变量。单独指定网关时使用 `OPENAI_API_KEY`。

## 使用

在仓库根目录运行以下示例。要将图片生成到其他项目，可在目标项目目录运行，并使用脚本的绝对路径。

```bash
uv run scripts/image2_generate.py generate \
  --prompt '一张冬季故宫的照片' \
  --dry-run
```

默认存到 `~/.codex/generated_images/<会话 ID>/`，文件名采用 `主题-短编号.格式`，例如 `秋日长城-7e6e525e.png`。主题优先取自 `--subject`，否则取提示词开头。设置了 `CODEX_HOME` 时使用该目录下的 `generated_images/`。要将成品交付到项目里，可用 `--out` 指定文件或用 `--out-dir` 指定目录。

`--dry-run` 在本地校验参数和输出路径，无需发送请求。去掉 `--dry-run` 即可调用网关。多图编辑、蒙版、并发批量和透明输出的参数见 [CLI 文档](references/cli.md)。

## 来源

技能工作流参考 Codex 内置 `imagegen` 的提示词和交付规则。
