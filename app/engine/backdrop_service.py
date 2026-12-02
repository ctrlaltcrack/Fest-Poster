"""
Backward-compatible wrapper around app.engine.flux_client.
"""

from __future__ import annotations

from typing import Literal, Optional

from PIL import Image

from app.engine.flux_client import (
    create_local_art_fallback,
    generate_flux_image,
    has_flux_credentials,
    sanitize_flux_prompt,
)


def has_remote_backdrop_service() -> bool:
    return has_flux_credentials()


def build_scene_description(
    festival_name: str,
    style: Literal["traditional", "modern", "royal", "premium", "surprise"] = "traditional",
    visual_theme: str = "",
    has_food: bool = False,
    is_banner: bool = False,
) -> str:
    food_hint = "with brass festive sweet platters, " if has_food else ""
    clean_theme = visual_theme.strip() or f"authentic cultural symbols and festive scenery for {festival_name}"
    canvas_hint = "wide panoramic scenic backdrop, " if is_banner else "scenic studio backdrop, "
    raw = (
        f"Vibrant Indian festive scene featuring {clean_theme}, {canvas_hint}"
        f"fresh marigold garlands and glowing brass oil lamps, {food_hint}uncluttered negative space"
    )
    return sanitize_flux_prompt(raw)


def render_festive_backdrop(
    description: str,
    steps: int = 4,
    seed: Optional[int] = None,
    timeout: int = 45,
) -> Image.Image:
    return generate_flux_image(description, steps=steps, timeout=timeout)


def create_local_backdrop(
    style: str = "traditional",
    size: tuple[int, int] = (1024, 1024),
    primary_rgb: Optional[tuple[int, int, int]] = None,
    secondary_rgb: Optional[tuple[int, int, int]] = None,
    accent_rgb: Optional[tuple[int, int, int]] = None,
) -> Image.Image:
    palettes = {
        "traditional": ((186, 62, 18), (118, 28, 18), (255, 200, 87)),
        "modern": ((24, 108, 78), (18, 74, 96), (222, 184, 90)),
        "royal": ((92, 18, 42), (46, 16, 68), (245, 196, 81)),
        "premium": ((20, 17, 36), (56, 26, 62), (242, 195, 87)),
        "surprise": ((176, 72, 24), (24, 96, 78), (245, 198, 86)),
    }
    p1, p2, acc = palettes.get(style, palettes["traditional"])
    return create_local_art_fallback(
        primary_rgb=primary_rgb or p1,
        secondary_rgb=secondary_rgb or p2,
        accent_rgb=accent_rgb or acc,
        size=size,
    )
