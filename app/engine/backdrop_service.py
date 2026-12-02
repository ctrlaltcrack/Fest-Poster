from __future__ import annotations

import base64
import logging
import os
from io import BytesIO
from pathlib import Path
from typing import Literal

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
    acct = (os.getenv("BACKDROP_ACCOUNT_ID") or os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    token = (os.getenv("BACKDROP_API_TOKEN") or os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
    return acct, token


def has_remote_backdrop_service() -> bool:
    acct, token = _get_service_credentials()
    return bool(acct and token)


def build_scene_description(
    festival_name: str,
    style: Literal["traditional", "modern", "premium"] = "traditional",
    visual_theme: str = "",
    has_food: bool = False,
    is_banner: bool = False,
) -> str:
    """Builds a pure decorative scenery description tailored to the festival and style."""
    food_hint = (
        "with subtle golden hospitality lamps and warm festive dining ambience, "
        if has_food
        else ""
    )
    clean_theme = visual_theme.strip() or "Indian festive marigold garlands, brass oil lamps, floral rangoli petals"
    canvas_hint = "wide panoramic scenic photography backdrop, " if is_banner else "scenic studio backdrop, "

    if style == "modern":
        return (
            f"Minimalist sunlit warm ivory cream and soft emerald gold studio wall texture, "
            f"{canvas_hint}delicate botanical leaves and subtle blurred floral bokeh inspired by {clean_theme}, "
            f"{food_hint}generous clean negative space across the frame, "
            f"pure decorative scenery with completely blank surface, zero words, zero calligraphy, zero signs, 4k studio lighting"
        )
    if style == "premium":
        return (
            f"Opulent royal Indian palace twilight archway, deep indigo and crimson velvet atmosphere, "
            f"{canvas_hint}shimmering golden fireworks in distant sky, intricate golden filigree pillars, "
            f"warm hanging brass lanterns inspired by {clean_theme}, {food_hint}"
            f"clean dark shadowed vignette on left side and open space on bottom right, "
            f"pure architectural scenery only, completely blank center, zero letters, zero signs, 8k cinematic digital art"
        )
    return (
        f"Warm rich royal maroon and antique gold Indian festive studio backdrop, "
        f"{canvas_hint}fresh orange and yellow marigold flower garlands hanging at top, "
        f"glowing clay and brass oil lamps diyas with golden bokeh lights inspired by {clean_theme}, "
        f"{food_hint}spacious dark shadowed area on left side and open area on bottom right, "
        f"pure scenic artwork only, completely blank surface, zero letters, zero signs, 4k digital illustration"
    )


def render_festive_backdrop(description: str, steps: int = 4, timeout: int = 45) -> Image.Image:
    """Fetches a fresh festive scenic backdrop canvas."""
    acct, token = _get_service_credentials()
    if not acct or not token:
        raise RuntimeError("Backdrop service credentials are not configured in .env.")

    url = f"{_ENDPOINT_HOST}/{acct}/ai/run/{_RENDER_ROUTE}"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"prompt": description, "steps": max(1, min(8, int(steps)))}

    response = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if not response.ok:
        raise RuntimeError(f"Backdrop render error {response.status_code}")

    content_type = response.headers.get("Content-Type", "")
    if "application/json" in content_type:
        data = response.json()
        image_bytes = base64.b64decode(data["result"]["image"])
    else:
        image_bytes = response.content

    return Image.open(BytesIO(image_bytes)).convert("RGBA")


def create_local_backdrop(style: str = "traditional", size: tuple[int, int] = (1024, 1024)) -> Image.Image:
    """Clean local gradient backdrop used when offline."""
    w, h = size
    palettes = {
        "traditional": ((74, 14, 28), (154, 42, 22), (255, 200, 87)),
        "modern": ((248, 244, 234), (228, 240, 234), (24, 110, 82)),
        "premium": ((20, 14, 52), (82, 18, 56), (255, 212, 92)),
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
    for cx, cy, rad in [(w * 0.8, h * 0.2, 120), (w * 0.65, h * 0.45, 90), (w * 0.2, h * 0.8, 110)]:
        bdraw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(*accent, 55))
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(28))
    return Image.alpha_composite(bg, bokeh)
