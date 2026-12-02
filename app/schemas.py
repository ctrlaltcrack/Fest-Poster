from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app: str
    ready: bool
    total_events: int = 0


class FestivalSummary(BaseModel):
    id: str
    name: str
    native_title_te: str
    native_title_hi: str
    category: str
    description: str
    has_premium_backdrop: bool


class FestivalListResponse(BaseModel):
    count: int
    festivals: List[FestivalSummary]


class EventLibraryItem(BaseModel):
    id: str
    month_num: int
    month: str
    name: str
    short_name: str
    date_period: str
    region: str
    best_profiles: str
    visual_theme: str


class EventLibraryResponse(BaseModel):
    count: int
    events: List[EventLibraryItem]


class GreetingsResponse(BaseModel):
    festival_id: str
    festival_name: str
    greetings: Dict[str, Dict[str, str]]


class CutoutResponse(BaseModel):
    width: int
    height: int
    cutout_url: str
    cutout_base64: str


class PosterGenerateResponse(BaseModel):
    filename: str
    poster_url: str
    download_url: str
    cutout_url: Optional[str] = None
    width: int
    height: int
    festival_id: str
    style: str
    aspect_ratio: str
    portrait_mode: str
    resolved_title: str
    resolved_subtitle: str
    resolved_greeting: str


class PosterPackResponse(BaseModel):
    festival_id: str
    festival_name: str
    posters: List[PosterGenerateResponse]


class PosterVariantItem(BaseModel):
    variant_label: str
    style: str
    output_format: str
    width: int
    height: int
    dpi: int
    filename: str
    poster_url: str
    download_png_url: str
    print_pdf_url: str
    bg_id: str
    bg_url: str
    archetype: str
    variation_seed: int
    editor_layers: Dict[str, Any]


class PosterCreateResponse(BaseModel):
    profile_type: str
    plan_tier: str
    festival_name: str
    output_format: str
    cutout_id: Optional[str] = None
    cutout_url: Optional[str] = None
    logo_id: Optional[str] = None
    logo_url: Optional[str] = None
    secondary_logo_id: Optional[str] = None
    secondary_logo_url: Optional[str] = None
    variants: List[PosterVariantItem]
