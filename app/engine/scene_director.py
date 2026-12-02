"""
Backward-compatible re-export layer delegating to app.engine.style_director & flux_client.
"""

from __future__ import annotations

from app.engine.flux_client import sanitize_flux_prompt
from app.engine.style_director import (
    ART_FRAMES,
    ART_MEDIUMS,
    COLOR_HARMONIES,
    CORNER_MOTIFS,
    FONT_PAIRINGS,
    LAYOUT_PATTERNS,
    TOP_FRAMES,
    PosterBlueprint,
    SpatialPlan,
    StyleDNA,
    ensure_wcag_contrast,
    solve_spatial_grid,
    synthesize_style_blueprint,
    wcag_contrast_ratio,
)

direct_poster_blueprint = synthesize_style_blueprint

__all__ = [
    "ART_FRAMES",
    "ART_MEDIUMS",
    "COLOR_HARMONIES",
    "CORNER_MOTIFS",
    "FONT_PAIRINGS",
    "LAYOUT_PATTERNS",
    "TOP_FRAMES",
    "PosterBlueprint",
    "SpatialPlan",
    "StyleDNA",
    "direct_poster_blueprint",
    "ensure_wcag_contrast",
    "sanitize_flux_prompt",
    "solve_spatial_grid",
    "synthesize_style_blueprint",
    "wcag_contrast_ratio",
]
