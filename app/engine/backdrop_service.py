from __future__ import annotations

import base64
import logging
import os
from io import BytesIO
from pathlib import Path
from typing import Literal, Optional

import requests
from PIL import Image, ImageDraw, ImageFilter

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BASE_DIR / ".env"

_ENDPOINT_HOST = "https://api.cloudflare.com/client/v4/accounts"
_RENDER_ROUTE = "@cf/black-forest-labs/flux-1-schnell"


def _load_env_file() -> None:
    if not ENV_PATH.exists():
        return
    for raw in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _get_service_credentials() -> tuple[str, str]:
    _load_env_file()
    acct = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or os.getenv("BACKDROP_ACCOUNT_ID") or "").strip()
    token = (os.getenv("CLOUDFLARE_API_TOKEN") or os.getenv("BACKDROP_API_TOKEN") or "").strip()
    return acct, token


def has_remote_backdrop_service() -> bool:
    acct, token = _get_service_credentials()
    return bool(acct and token)


def build_scene_description(
    festival_name: str,
    style: Literal["traditional", "modern", "royal", "premium"] = "traditional",
    visual_theme: str = "",
    has_food: bool = False,
    is_banner: bool = False,
) -> str:
    """Fallback scenic description builder when called directly without the Scene Director."""
    food_hint = "with warm festive hospitality lamps and dining ambiance, " if has_food else ""
    clean_theme = visual_theme.strip() or f"authentic cultural symbols and festive scenery for {festival_name}"
    canvas_hint = "wide panoramic scenic backdrop, " if is_banner else "scenic studio backdrop, "

    if style == "modern":
        return (
            f"Clean editorial sunlit studio scenery featuring {clean_theme}, "
            f"{canvas_hint}refined ivory and emerald accents, {food_hint}"
            f"uncluttered negative space for typography and portrait, zero text, zero letters, 4k"
        )
    if style == "royal":
        return (
            f"Regal palace heritage celebration featuring {clean_theme}, "
            f"{canvas_hint}ornate gold filigree arches and deep jewel-toned ambient light, {food_hint}"
            f"uncluttered vignette zone for typography and portrait, zero text, zero letters, 8k"
        )
    if style == "premium":
        return (
            f"Luxury glossy magazine art direction featuring {clean_theme}, "
            f"{canvas_hint}dramatic golden spotlighting and deep velvet contrast, {food_hint}"
            f"clean open composition zone for typography and portrait, zero text, zero letters, 8k"
        )
    return (
        f"Vibrant traditional Indian festive scene featuring {clean_theme}, "
        f"{canvas_hint}fresh marigold flower garlands and glowing brass lamps, {food_hint}"
        f"clean shadowed space for typography and portrait, zero text, zero letters, 4k"
    )


def render_festive_backdrop(
    description: str,
    steps: int = 4,
    seed: Optional[int] = None,
    timeout: int = 45,
) -> Image.Image:
    """Renders a fresh festive scenic backdrop canvas using Workers AI FLUX."""
    acct, token = _get_service_credentials()
    if not acct or not token:
        raise RuntimeError("Image backdrop credentials are not configured in environment variables.")

    url = f"{_ENDPOINT_HOST}/{acct}/ai/run/{_RENDER_ROUTE}"
    headers = {"Authorization": f"Bearer {token}"}
    # @cf/black-forest-labs/flux-1-schnell strictly accepts only `prompt` and `steps` (1..8)
    payload: dict = {"prompt": description[:2000], "steps": max(1, min(8, int(steps)))}

    response = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if not response.ok:
        raise RuntimeError(f"Backdrop render error {response.status_code}: {response.text[:200]}")

    content_type = response.headers.get("Content-Type", "")
    if "application/json" in content_type:
        data = response.json()
        image_bytes = base64.b64decode(data["result"]["image"])
    else:
        image_bytes = response.content

    buf = BytesIO(image_bytes)
    try:
        with Image.open(buf) as raw:
            return raw.convert("RGBA")
    finally:
        buf.close()


def create_local_backdrop(style: str = "traditional", size: tuple[int, int] = (1024, 1024)) -> Image.Image:
    """Clean local fallback backdrop used in offline tests or if remote rendering is unavailable."""
    w, h = size
    palettes = {
        "traditional": ((74, 14, 28), (154, 42, 22), (255, 200, 87)),
        "modern": ((248, 244, 234), (226, 240, 234), (19, 111, 82)),
        "royal": ((22, 13, 51), (78, 22, 68), (245, 196, 81)),
        "premium": ((17, 19, 28), (58, 26, 54), (229, 193, 123)),
    }
    c1, c2, accent = palettes.get(style, palettes["traditional"])
    bg = Image.new("RGBA", (w, h), (*c1, 255))
    draw = ImageDraw.Draw(bg)
    for y in range(h):
        t = y / float(max(1, h - 1))
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        draw.line((0, y, w, y), fill=(r, g, b, 255))

    bokeh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bokeh)
    for cx, cy, rad in [(w * 0.78, h * 0.22, 130), (w * 0.62, h * 0.48, 95), (w * 0.22, h * 0.78, 115)]:
        bdraw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(*accent, 60))
    bokeh_blur = bokeh.filter(ImageFilter.GaussianBlur(28))
    bokeh.close()
    combined = Image.alpha_composite(bg, bokeh_blur)
    bg.close()
    bokeh_blur.close()
    return combined
