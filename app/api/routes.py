from __future__ import annotations

import base64
import io
import uuid
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from PIL import Image, UnidentifiedImageError

from app.data.event_catalog import find_event_by_id, get_events_by_month, load_event_library
from app.data.festivals import DEFAULT_GREETINGS, FESTIVALS, get_festival
from app.engine.compositor import PosterRequestOptions, render_poster
from app.engine.cutout import cutout_processor
from app.engine.poster_builder import (
    OutputFormat,
    PlanTier,
    PosterSpec,
    ProfileType,
    WorkflowStyle,
    build_festival_poster,
)
from app.schemas import (
    CutoutResponse,
    EventLibraryItem,
    EventLibraryResponse,
    FestivalListResponse,
    FestivalSummary,
    GreetingsResponse,
    HealthResponse,
    PosterCreateResponse,
    PosterGenerateResponse,
    PosterPackResponse,
    PosterVariantItem,
)

router = APIRouter(prefix="/api", tags=["FestivePoster Studio"])

BASE_DIR = Path(__file__).resolve().parents[2]
OUTPUTS_DIR = BASE_DIR / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024

StyleChoice = Literal[
    "campaign_square",
    "editorial_portrait",
    "heritage_banner",
    "traditional",
    "modern",
    "premium",
]
RatioChoice = Literal["9:16", "4:5", "1:1", "16:9"]

VARIANT_LABELS = {
    "traditional": "Poster A — Traditional",
    "modern": "Poster B — Modern",
    "premium": "Poster C — Premium",
}


async def _read_upload_image(upload: UploadFile) -> Image.Image:
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 15 MB limit.")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        return img
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}") from exc


def _split_list(raw: str) -> List[str]:
    if not raw or not raw.strip():
        return []
    parts: List[str] = []
    for line in raw.replace("\r\n", "\n").split("\n"):
        for piece in line.split(","):
            val = piece.strip()
            if val:
                parts.append(val)
    return parts


def _save_poster_and_pdf(img_rgb: Image.Image, stem: str, dpi: int) -> tuple[str, str]:
    png_name = f"{stem}.png"
    pdf_name = f"{stem}_print.pdf"
    img_rgb.save(OUTPUTS_DIR / png_name, format="PNG", dpi=(dpi, dpi))
    img_rgb.save(OUTPUTS_DIR / pdf_name, format="PDF", resolution=float(dpi))
    return png_name, pdf_name


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    if not cutout_processor.is_ready():
        cutout_processor.initialize()
    return HealthResponse(
        status="ok",
        app="FestivePoster Studio",
        ready=cutout_processor.is_ready(),
        total_events=len(load_event_library()),
    )


@router.get("/event-library", response_model=EventLibraryResponse)
def list_event_library(
    month: Optional[int] = Query(default=None, ge=1, le=12),
    search: Optional[str] = Query(default=None),
) -> EventLibraryResponse:
    """Returns the Jan–Dec festival and event catalog (~20 events/month)."""
    raw_events = get_events_by_month(month=month, search=search)
    items = [EventLibraryItem(**e) for e in raw_events]
    return EventLibraryResponse(count=len(items), events=items)


@router.get("/festivals", response_model=FestivalListResponse)
def list_festivals() -> FestivalListResponse:
    items = [
        FestivalSummary(
            id=f.id,
            name=f.name,
            native_title_te=f.native_title_te,
            native_title_hi=f.native_title_hi,
            category=f.category,
            description=f.description,
            has_premium_backdrop=f.backdrop_file is not None,
        )
        for f in FESTIVALS
    ]
    return FestivalListResponse(count=len(items), festivals=items)


@router.get("/greetings/{festival_id}", response_model=GreetingsResponse)
def get_festival_greetings(festival_id: str) -> GreetingsResponse:
    festival = get_festival(festival_id)
    greetings = festival.greetings if festival.greetings else DEFAULT_GREETINGS
    return GreetingsResponse(
        festival_id=festival.id,
        festival_name=festival.name,
        greetings=greetings,
    )


@router.post("/cutout", response_model=CutoutResponse)
async def extract_portrait_cutout(photo: UploadFile = File(...)) -> CutoutResponse:
    """Removes the photo background and returns a clean transparent portrait PNG."""
    source_img = await _read_upload_image(photo)
    result = cutout_processor.extract_subject(source_img)

    filename = f"cutout_{uuid.uuid4().hex[:10]}.png"
    result.cropped_portrait.save(OUTPUTS_DIR / filename, format="PNG")

    buf = io.BytesIO()
    result.cropped_portrait.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    return CutoutResponse(
        width=result.cropped_portrait.width,
        height=result.cropped_portrait.height,
        cutout_url=f"/api/outputs/{filename}",
        cutout_base64=f"data:image/png;base64,{b64}",
    )


@router.post("/posters/create", response_model=PosterCreateResponse)
async def create_poster_variants(
    photo: Optional[UploadFile] = File(default=None),
    logo: Optional[UploadFile] = File(default=None),
    profile_type: ProfileType = Form(default="personal"),
    plan_tier: PlanTier = Form(default="pro"),
    event_id: str = Form(default=""),
    festival_name: str = Form(default="Happy Sankranti"),
    greeting_message: str = Form(default="May this auspicious festival bring health, prosperity, and joy to your home."),
    person_name: str = Form(default=""),
    designation: str = Form(default=""),
    business_name: str = Form(default=""),
    phone: str = Form(default=""),
    email: str = Form(default=""),
    address: str = Form(default=""),
    social_media: str = Form(default=""),
    family_members: str = Form(default=""),
    food_items: str = Form(default=""),
    style: Literal["traditional", "modern", "premium", "all"] = Form(default="all"),
    output_format: OutputFormat = Form(default="post_square"),
    remove_background: bool = Form(default=True),
    use_remote_backdrop: bool = Form(default=True),
) -> PosterCreateResponse:
    """
    Creates Poster A (Traditional), Poster B (Modern), and/or Poster C (Premium)
    ready for social media posting or 300-DPI banner printing (PNG + Print PDF).
    """
    subject_img = await _read_upload_image(photo) if photo is not None and photo.filename else None
    logo_img = await _read_upload_image(logo) if logo is not None and logo.filename else None

    visual_theme = ""
    resolved_festival = festival_name.strip() or "Festive Greetings"
    if event_id.strip():
        evt = find_event_by_id(event_id.strip())
        if evt:
            visual_theme = evt.get("visual_theme", "")
            if not festival_name.strip():
                resolved_festival = f"Happy {evt.get('short_name', 'Festival')}"

    cutout_id: Optional[str] = None
    cutout_url: Optional[str] = None
    pre_cutout_img: Optional[Image.Image] = None

    if subject_img is not None:
        token = uuid.uuid4().hex[:10]
        if remove_background:
            res = cutout_processor.extract_subject(subject_img)
            pre_cutout_img = res.cropped_portrait
        else:
            pre_cutout_img = subject_img.convert("RGBA")
        cutout_id = f"cutout_{token}.png"
        pre_cutout_img.save(OUTPUTS_DIR / cutout_id, format="PNG")
        cutout_url = f"/api/outputs/{cutout_id}"

    logo_id: Optional[str] = None
    if logo_img is not None:
        logo_id = f"logo_{uuid.uuid4().hex[:10]}.png"
        logo_img.convert("RGBA").save(OUTPUTS_DIR / logo_id, format="PNG")

    styles_to_run: List[WorkflowStyle] = (
        ["traditional", "modern", "premium"] if style == "all" else [style]
    )
    family_list = _split_list(family_members)
    food_list = _split_list(food_items)

    variants: List[PosterVariantItem] = []
    for st in styles_to_run:
        spec = PosterSpec(
            profile_type=profile_type,
            plan_tier=plan_tier,
            event_id=event_id,
            festival_name=resolved_festival,
            visual_theme=visual_theme,
            greeting_message=greeting_message,
            person_name=person_name,
            designation=designation,
            business_name=business_name,
            phone=phone,
            email=email,
            address=address,
            social_media=social_media,
            family_members=family_list,
            food_items=food_list,
            style=st,
            output_format=output_format,
            remove_background=False,
            use_remote_backdrop=use_remote_backdrop,
        )
        out = build_festival_poster(
            spec=spec,
            subject_image=pre_cutout_img,
            logo_image=logo_img,
        )
        tok = uuid.uuid4().hex[:8]
        bg_id = f"bg_{st}_{tok}.png"
        out.background_rgba.convert("RGB").save(OUTPUTS_DIR / bg_id, format="PNG")

        stem = f"poster_{st}_{output_format}_{tok}"
        png_name, pdf_name = _save_poster_and_pdf(out.poster_rgb, stem, out.dpi)

        variants.append(
            PosterVariantItem(
                variant_label=VARIANT_LABELS[st],
                style=st,
                output_format=output_format,
                width=out.poster_rgb.width,
                height=out.poster_rgb.height,
                dpi=out.dpi,
                filename=png_name,
                poster_url=f"/api/outputs/{png_name}",
                download_png_url=f"/api/outputs/{png_name}?download=1",
                print_pdf_url=f"/api/outputs/{pdf_name}?download=1",
                bg_id=bg_id,
            )
        )

    return PosterCreateResponse(
        profile_type=profile_type,
        plan_tier=plan_tier,
        festival_name=resolved_festival,
        output_format=output_format,
        cutout_id=cutout_id,
        cutout_url=cutout_url,
        logo_id=logo_id,
        variants=variants,
    )


@router.post("/posters/update", response_model=PosterVariantItem)
async def update_poster_preview(
    bg_id: str = Form(...),
    cutout_id: Optional[str] = Form(default=None),
    logo_id: Optional[str] = Form(default=None),
    profile_type: ProfileType = Form(default="personal"),
    plan_tier: PlanTier = Form(default="pro"),
    festival_name: str = Form(default="Happy Sankranti"),
    greeting_message: str = Form(default=""),
    person_name: str = Form(default=""),
    designation: str = Form(default=""),
    business_name: str = Form(default=""),
    phone: str = Form(default=""),
    email: str = Form(default=""),
    address: str = Form(default=""),
    social_media: str = Form(default=""),
    family_members: str = Form(default=""),
    food_items: str = Form(default=""),
    style: WorkflowStyle = Form(default="traditional"),
    output_format: OutputFormat = Form(default="post_square"),
) -> PosterVariantItem:
    """Applies live text, detail, or format edits instantly on the saved backdrop."""
    safe_bg = Path(bg_id).name
    bg_path = OUTPUTS_DIR / safe_bg
    if not bg_path.exists():
        raise HTTPException(status_code=404, detail="Saved backdrop not found.")
    existing_bg = Image.open(bg_path).convert("RGBA")

    cutout_img: Optional[Image.Image] = None
    if cutout_id:
        cp = OUTPUTS_DIR / Path(cutout_id).name
        if cp.exists():
            cutout_img = Image.open(cp).convert("RGBA")

    logo_img: Optional[Image.Image] = None
    if logo_id:
        lp = OUTPUTS_DIR / Path(logo_id).name
        if lp.exists():
            logo_img = Image.open(lp).convert("RGBA")

    spec = PosterSpec(
        profile_type=profile_type,
        plan_tier=plan_tier,
        festival_name=festival_name,
        greeting_message=greeting_message,
        person_name=person_name,
        designation=designation,
        business_name=business_name,
        phone=phone,
        email=email,
        address=address,
        social_media=social_media,
        family_members=_split_list(family_members),
        food_items=_split_list(food_items),
        style=style,
        output_format=output_format,
        remove_background=False,
        use_remote_backdrop=False,
    )
    out = build_festival_poster(
        spec=spec,
        subject_image=cutout_img,
        logo_image=logo_img,
        existing_background=existing_bg,
    )
    tok = uuid.uuid4().hex[:8]
    stem = f"edited_{style}_{output_format}_{tok}"
    png_name, pdf_name = _save_poster_and_pdf(out.poster_rgb, stem, out.dpi)

    return PosterVariantItem(
        variant_label=VARIANT_LABELS[style],
        style=style,
        output_format=output_format,
        width=out.poster_rgb.width,
        height=out.poster_rgb.height,
        dpi=out.dpi,
        filename=png_name,
        poster_url=f"/api/outputs/{png_name}",
        download_png_url=f"/api/outputs/{png_name}?download=1",
        print_pdf_url=f"/api/outputs/{pdf_name}?download=1",
        bg_id=safe_bg,
    )


@router.post("/posters/pack", response_model=PosterPackResponse)
async def create_multi_format_pack(
    photo: Optional[UploadFile] = File(default=None),
    festival_id: str = Form(default="bathukamma"),
    sender_name: str = Form(default="Akshara Reddy"),
    sender_title: str = Form(default="FestivePoster Studio, Hyderabad"),
    remove_background: bool = Form(default=True),
) -> PosterPackResponse:
    """Creates a 3-format layout pack (1:1 Campaign, 4:5 Editorial, 16:9 Heritage Banner)."""
    subject_img = await _read_upload_image(photo) if photo is not None and photo.filename else None
    festival = get_festival(festival_id)
    pack_specs: list[tuple[StyleChoice, RatioChoice]] = [
        ("campaign_square", "1:1"),
        ("editorial_portrait", "4:5"),
        ("heritage_banner", "16:9"),
    ]
    posters: list[PosterGenerateResponse] = []
    for st, ratio in pack_specs:
        opts = PosterRequestOptions(
            festival_id=festival.id,
            style=st,
            aspect_ratio=ratio,
            sender_name=sender_name,
            sender_title=sender_title,
            remove_background=remove_background,
        )
        rendered = render_poster(subject_img, opts)
        token = uuid.uuid4().hex[:8]
        fname = f"pack_{festival.id}_{st}_{token}.jpg"
        rendered.poster_rgb.save(OUTPUTS_DIR / fname, format="JPEG", quality=95)
        posters.append(
            PosterGenerateResponse(
                filename=fname,
                poster_url=f"/api/outputs/{fname}",
                download_url=f"/api/outputs/{fname}?download=1",
                width=rendered.poster_rgb.width,
                height=rendered.poster_rgb.height,
                festival_id=festival.id,
                style=st,
                aspect_ratio=ratio,
                portrait_mode="cutout",
                resolved_title=rendered.resolved_title,
                resolved_subtitle=rendered.resolved_subtitle,
                resolved_greeting=rendered.resolved_greeting,
            )
        )
    return PosterPackResponse(festival_id=festival.id, festival_name=festival.name, posters=posters)


@router.post("/generate-poster/image")
async def stream_poster_image(
    photo: Optional[UploadFile] = File(default=None),
    festival_id: str = Form(default="bathukamma"),
    language: Literal["en", "te", "hi"] = Form(default="en"),
    tone: Literal["formal", "warm", "joyful"] = Form(default="warm"),
    style: StyleChoice = Form(default="campaign_square"),
    aspect_ratio: RatioChoice = Form(default="1:1"),
    portrait_mode: Literal["cutout", "oval_frame", "medallion"] = Form(default="cutout"),
    sender_name: str = Form(default=""),
    sender_title: str = Form(default=""),
    custom_message: str = Form(default=""),
    remove_background: bool = Form(default=True),
) -> StreamingResponse:
    subject_img = await _read_upload_image(photo) if photo is not None and photo.filename else None
    options = PosterRequestOptions(
        festival_id=festival_id,
        language=language,
        tone=tone,
        style=style,
        aspect_ratio=aspect_ratio,
        portrait_mode=portrait_mode,
        sender_name=sender_name,
        sender_title=sender_title,
        custom_message=custom_message,
        remove_background=remove_background,
    )
    rendered = render_poster(subject_img, options)
    buf = io.BytesIO()
    rendered.poster_rgb.save(buf, format="JPEG", quality=95)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="image/jpeg",
        headers={"Content-Disposition": f'inline; filename="festive_poster_{festival_id}.jpg"'},
    )


@router.get("/outputs/{filename}")
def get_output_file(filename: str, download: int = 0) -> FileResponse:
    safe_name = Path(filename).name
    if safe_name != filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    target = OUTPUTS_DIR / safe_name
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Requested file not found.")

    low = safe_name.lower()
    if low.endswith(".png"):
        media_type = "image/png"
    elif low.endswith(".pdf"):
        media_type = "application/pdf"
    else:
        media_type = "image/jpeg"

    if download:
        return FileResponse(path=target, media_type=media_type, filename=safe_name)
    return FileResponse(path=target, media_type=media_type)
