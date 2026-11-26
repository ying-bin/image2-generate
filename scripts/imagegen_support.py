"""Configuration, request construction, and validation helpers."""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from openai import DefaultHttpxClient, OpenAI

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

DEFAULT_GENERATE_MODEL = "gpt-image-2.5-flare"
DEFAULT_EDIT_MODEL = "gpt-image-2.5-sunburst"
DEFAULT_SIZE = "auto"
DEFAULT_QUALITY = "medium"
DEFAULT_FORMAT = "png"
DEFAULT_MAX_ATTEMPTS = 3
MAX_ATTEMPTS = 10
COMPATIBLE_USER_AGENT = "python-requests/2.32.5"
SKILL_ROOT = Path(__file__).resolve().parent.parent
LOCAL_CONFIG_PATH = SKILL_ROOT / "config.local.json"
STANDARD_IMAGE_SIZES = frozenset({"auto", "1024x1024", "1536x1024", "1024x1536"})
STANDARD_QUALITY_VALUES = frozenset({"low", "medium", "high", "auto"})


@dataclass(frozen=True)
class ModelProfile:
    sizes: frozenset[str] | None
    qualities: frozenset[str]
    supports_transparent_background: bool
    supports_input_fidelity: bool
    custom_size_rules: bool = False


MODEL_PROFILES = {
    "gpt-image-2": ModelProfile(
        sizes=None,
        qualities=STANDARD_QUALITY_VALUES,
        supports_transparent_background=False,
        supports_input_fidelity=False,
        custom_size_rules=True,
    ),
    "gpt-image-2.5-flare": ModelProfile(
        sizes=STANDARD_IMAGE_SIZES,
        qualities=STANDARD_QUALITY_VALUES,
        supports_transparent_background=False,
        supports_input_fidelity=False,
    ),
    "gpt-image-2.5-sunburst": ModelProfile(
        sizes=STANDARD_IMAGE_SIZES,
        qualities=STANDARD_QUALITY_VALUES,
        supports_transparent_background=False,
        supports_input_fidelity=False,
    ),
}
FALLBACK_MODEL_PROFILE = ModelProfile(
    sizes=STANDARD_IMAGE_SIZES,
    qualities=STANDARD_QUALITY_VALUES,
    supports_transparent_background=True,
    supports_input_fidelity=True,
)
PROMPT_FIELDS = (
    ("scene", "Scene/background"),
    ("subject", "Subject"),
    ("style", "Style/medium"),
    ("composition", "Composition/framing"),
    ("lighting", "Lighting/mood"),
    ("palette", "Color palette"),
    ("materials", "Materials/textures"),
    ("text", "Text (verbatim)"),
    ("constraints", "Constraints"),
    ("negative", "Avoid"),
)


def clean_sdk_headers(request: httpx.Request) -> None:
    """Apply the two compatibility changes required by the target gateway."""
    for name in list(request.headers):
        if name.lower().startswith("x-stainless-"):
            del request.headers[name]
    request.headers["User-Agent"] = COMPATIBLE_USER_AGENT


@dataclass(frozen=True)
class Gateway:
    base_url: str
    api_key_env: str = "OPENAI_API_KEY"
    bearer_token: str | None = field(default=None, repr=False)


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser()


def resolve_gateway() -> Gateway:
    if LOCAL_CONFIG_PATH.is_file():
        try:
            config = json.loads(LOCAL_CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"cannot read valid JSON from {LOCAL_CONFIG_PATH}: {exc}") from exc
        value = config.get("base_url") if isinstance(config, dict) else None
        if isinstance(value, str) and value.strip():
            return Gateway(value.strip())
        raise RuntimeError(f'{LOCAL_CONFIG_PATH.name} requires a non-empty "base_url" string')
    value = os.environ.get("OPENAI_BASE_URL")
    if value is not None:
        if value.strip():
            return Gateway(value.strip())
        raise RuntimeError("OPENAI_BASE_URL is set but empty")

    codex_config = codex_home() / "config.toml"
    if codex_config.is_file():
        try:
            with codex_config.open("rb") as stream:
                config = tomllib.load(stream)
        except (OSError, ValueError):
            raise RuntimeError("cannot read valid TOML from Codex config.toml") from None
        providers = config.get("model_providers", {})
        provider_name = config.get("model_provider")
        if isinstance(providers, dict) and isinstance(provider_name, str):
            provider = providers.get(provider_name)
            if isinstance(provider, dict):
                base_url = provider.get("base_url")
                if isinstance(base_url, str) and base_url.strip():
                    env_key = provider.get("env_key")
                    if isinstance(env_key, str) and env_key.strip():
                        return Gateway(base_url.strip(), api_key_env=env_key.strip())
                    token = provider.get("experimental_bearer_token")
                    if isinstance(token, str) and token.strip():
                        return Gateway(base_url.strip(), bearer_token=token.strip())
                    return Gateway(base_url.strip())
    raise RuntimeError("set base_url on the selected Codex provider, in config.local.json, or via OPENAI_BASE_URL")


def resolve_api_key(gateway: Gateway) -> str:
    key = gateway.bearer_token or os.environ.get(gateway.api_key_env)
    if not key:
        raise RuntimeError(f"set {gateway.api_key_env} to send requests")
    return key


def make_client(gateway: Gateway, max_attempts: int) -> OpenAI:
    if not 1 <= max_attempts <= MAX_ATTEMPTS:
        raise ValueError(f"--max-attempts must be between 1 and {MAX_ATTEMPTS}")
    key = resolve_api_key(gateway)
    transport = DefaultHttpxClient(event_hooks={"request": [clean_sdk_headers]})
    return OpenAI(
        api_key=key,
        base_url=gateway.base_url,
        http_client=transport,
        max_retries=max_attempts - 1,
    )


def read_prompt(prompt: str | None, prompt_file: str | None, base_dir: Path | None = None) -> str:
    if bool(prompt) == bool(prompt_file):
        raise ValueError("provide exactly one of --prompt or --prompt-file")
    if prompt_file:
        path = Path(prompt_file).expanduser()
        if base_dir is not None and not path.is_absolute():
            path = base_dir / path
        try:
            prompt = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"cannot read prompt file {path}: {exc}") from exc
    assert prompt is not None
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("prompt must not be empty")
    return prompt


def structured_prompt(prompt: str, values: Mapping[str, Any]) -> str:
    if values.get("augment") is False:
        return prompt
    lines: list[str] = []
    for key, label in (("use_case", "Use case"), ("asset_type", "Asset type")):
        if value := values.get(key):
            lines.append(f"{label}: {value}")
    lines.append(f"Primary request: {prompt}")
    for key, label in PROMPT_FIELDS:
        value = values.get(key)
        if value:
            rendered = f'"{value}"' if key == "text" else str(value)
            lines.append(f"{label}: {rendered}")
    return "\n".join(lines)


def model_profile(model: str) -> ModelProfile:
    if not model.startswith("gpt-image-"):
        raise ValueError("model must be in the gpt-image family")
    return MODEL_PROFILES.get(model, FALLBACK_MODEL_PROFILE)


def validate_size(model: str, size: str) -> None:
    profile = model_profile(model)
    if not profile.custom_size_rules:
        assert profile.sizes is not None
        if size not in profile.sizes:
            supported = ", ".join(sorted(profile.sizes))
            raise ValueError(f"{model} supports these sizes: {supported}")
        return
    if size == "auto":
        return
    match = re.fullmatch(r"(\d+)x(\d+)", size)
    if not match:
        raise ValueError("gpt-image-2 size must be auto or WIDTHxHEIGHT")
    width, height = map(int, match.groups())
    if max(width, height) > 3840:
        raise ValueError("gpt-image-2 size cannot exceed 3840px on either edge")
    if width % 16 or height % 16:
        raise ValueError("gpt-image-2 width and height must be multiples of 16")
    if max(width, height) > 3 * min(width, height):
        raise ValueError("gpt-image-2 aspect ratio cannot exceed 3:1")
    pixels = width * height
    if not 655_360 <= pixels <= 8_294_400:
        raise ValueError("gpt-image-2 total pixels must be between 655360 and 8294400")


def validate_options(values: Mapping[str, Any], command: str) -> None:
    model = str(values["model"])
    profile = model_profile(model)
    validate_size(model, str(values["size"]))
    n = int(values["n"])
    if not 1 <= n <= 10:
        raise ValueError("--n must be between 1 and 10")
    if values["quality"] not in profile.qualities:
        supported = ", ".join(sorted(profile.qualities))
        raise ValueError(f"{model} supports these quality values: {supported}")
    output_format = values["output_format"]
    if output_format not in {"png", "jpeg", "jpg", "webp"}:
        raise ValueError("output format must be png, jpeg, jpg, or webp")
    background = values.get("background")
    if background not in {None, "auto", "opaque", "transparent"}:
        raise ValueError("background must be auto, opaque, or transparent")
    if background == "transparent":
        if not profile.supports_transparent_background:
            raise ValueError(
                f"transparent background output is not supported or verified for {model}"
            )
        if output_format not in {"png", "webp"}:
            raise ValueError("transparent backgrounds require png or webp output")
    compression = values.get("output_compression")
    if compression is not None and not 0 <= int(compression) <= 100:
        raise ValueError("--output-compression must be between 0 and 100")
    if values.get("moderation") not in {None, "auto", "low"}:
        raise ValueError("moderation must be auto or low")
    fidelity = values.get("input_fidelity")
    if command != "edit" and fidelity is not None:
        raise ValueError("--input-fidelity is edit-only")
    if fidelity not in {None, "low", "high"}:
        raise ValueError("input fidelity must be low or high")
    if fidelity is not None and not profile.supports_input_fidelity:
        if model == "gpt-image-2":
            raise ValueError("gpt-image-2 always uses high input fidelity; omit --input-fidelity")
        raise ValueError(f"--input-fidelity is not supported or verified for {model}")
    downscale = values.get("downscale_max_dim")
    if downscale is not None and int(downscale) < 1:
        raise ValueError("--downscale-max-dim must be positive")


def request_kwargs(values: Mapping[str, Any], prompt: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "model": values["model"],
        "prompt": prompt,
        "n": int(values["n"]),
        "size": values["size"],
        "quality": values["quality"],
        "output_format": "jpeg" if values["output_format"] == "jpg" else values["output_format"],
    }
    for key in ("background", "output_compression", "moderation"):
        if values.get(key) is not None:
            result[key] = values[key]
    if values.get("input_fidelity") is not None:
        result["input_fidelity"] = values["input_fidelity"]
    return result
