"""
FestivePoster Studio — Full-Featured Command-Line & Interactive Poster Maker.

Supports:
  - 9-step guided interactive wizard (--interactive) or direct CLI flags
  - Full 240-event Jan–Dec Indian festival & event catalog (--list-events / --search)
  - Reusable saved user profiles (--save-profile / --load-profile)
  - Automatic portrait background removal + optional business/org logo overlay
  - Multi-variant creation: Poster A (Traditional), Poster B (Modern), Poster C (Premium)
  - Social media posts (1:1, 4:5, 9:16), 300-DPI Print/Flex Banners (16:9), & Print PDFs
  - Dual export (--both-formats) reusing one backdrop for both Social Post & Print Banner
  - Ready-to-share WhatsApp / Instagram caption file export
  - Month batch poster generator (--batch-month)
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

from app.data.event_catalog import MONTH_NAMES, find_event_by_id, get_events_by_month
from app.data.festivals import get_greeting_text
from app.engine.poster_builder import (
    OutputFormat,
    PlanTier,
    PosterSpec,
    ProfileType,
    WorkflowStyle,
    build_festival_poster,
)

BASE_DIR = Path(__file__).resolve().parent
PROFILES_FILE = BASE_DIR / "profiles.json"
DEFAULT_OUTPUT_DIR = BASE_DIR / "outputs" / "cli_posters"

STYLE_LABELS: Dict[str, str] = {
    "traditional": "Poster A — Traditional",
    "modern": "Poster B — Modern",
    "premium": "Poster C — Premium",
}


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "festival"


def _parse_csv(raw: str | List[str] | None) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [item.strip() for item in raw if item and item.strip()]
    items: List[str] = []
    for line in str(raw).replace("\r\n", "\n").split("\n"):
        for part in line.split(","):
            val = part.strip()
            if val:
                items.append(val)
    return items


# ---------------------------------------------------------------------
# Saved Profile Management (profiles.json)
# ---------------------------------------------------------------------
def load_all_profiles() -> Dict[str, Dict[str, Any]]:
    if not PROFILES_FILE.exists():
        return {}
    try:
        return json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_profile(profile_name: str, data: Dict[str, Any]) -> Path:
    profiles = load_all_profiles()
    profiles[profile_name.strip().lower()] = data
    PROFILES_FILE.write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
    return PROFILES_FILE


def get_saved_profile(profile_name: str) -> Optional[Dict[str, Any]]:
    return load_all_profiles().get(profile_name.strip().lower())


# ---------------------------------------------------------------------
# Event Catalog Browser
# ---------------------------------------------------------------------
def print_events(month: Optional[int] = None, search: Optional[str] = None, limit: int = 30) -> None:
    events = get_events_by_month(month=month, search=search)
    if not events:
        print("No matching events found in the Jan–Dec library.")
        return
    heading = f"Month: {MONTH_NAMES[month - 1]}" if month else "All Months (Jan–Dec)"
    if search:
        heading += f" | Filter: '{search}'"
    print(f"\n=== FestivePoster Event Library ({heading}) — {len(events)} found ===")
    for idx, ev in enumerate(events[:limit], start=1):
        print(f"  {idx:2d}. [{ev['month'][:3]}] {ev['short_name']} ({ev['date_period']}) — {ev['region']}")
        print(f"      ID: {ev['id']} | Theme: {ev['visual_theme'][:85]}")
    if len(events) > limit:
        print(f"  ... and {len(events) - limit} more. Use --month <1-12> or --search <word> to narrow down.")
    print()


# ---------------------------------------------------------------------
# Caption Generator for WhatsApp / Instagram Sharing
# ---------------------------------------------------------------------
def build_share_caption(
    festival_name: str,
    greeting_message: str,
    person_name: str = "",
    designation: str = "",
    business_name: str = "",
    family_members: Optional[List[str]] = None,
    food_items: Optional[List[str]] = None,
    social_media: str = "",
) -> str:
    lines = [f"✨ {festival_name}! ✨", "", greeting_message.strip()]
    if food_items:
        lines.append("")
        lines.append("🍽️ Special Festive Feast & Prasadam:")
        for item in food_items:
            lines.append(f"  • {item}")
    sig_parts = [p for p in [person_name.strip(), designation.strip(), business_name.strip()] if p]
    if sig_parts:
        lines.append("")
        lines.append("— " + " | ".join(sig_parts))
    if family_members:
        lines.append(f"Warm wishes from: {', '.join(family_members)}")
    if social_media.strip():
        lines.append(f"Connect: {social_media.strip()}")
    tag = re.sub(r"[^A-Za-z0-9]", "", festival_name.replace("Happy", ""))
    lines.append(f"\n#{tag or 'FestiveGreetings'} #IndianFestivals #WarmWishes")
    return "\n".join(lines).strip() + "\n"


# ---------------------------------------------------------------------
# Core Poster & Banner Creation API
# ---------------------------------------------------------------------
def create_festival_poster(
    portrait_image_path: Optional[str] = None,
    festival_name: str = "Happy Sankranti",
    greeting_message: str = "",
    person_name: str = "Akshara Paul",
    designation: str = "Creative Lead & Event Coordinator",
    family_members: List[str] | str | None = None,
    food_items: Optional[List[str] | str] = None,
    output_path: Optional[str] = None,
    *,
    logo_image_path: Optional[str] = None,
    profile_type: ProfileType = "professional",
    plan_tier: PlanTier = "pro",
    event_id: str = "",
    business_name: str = "",
    phone: str = "",
    email: str = "",
    address: str = "",
    social_media: str = "",
    language: str = "en",
    tone: str = "warm",
    style: str = "traditional",
    output_format: OutputFormat = "post_square",
    both_formats: bool = False,
    remove_background: bool = True,
    offline: bool = False,
    export_pdf: bool = True,
    export_caption: bool = True,
) -> List[Path]:
    """
    Creates one or all three style variants (Traditional, Modern, Premium) in
    Social Post and/or 300-DPI Print Banner format, plus Print PDF & share caption.
    """
    subject_img: Optional[Image.Image] = None
    if portrait_image_path:
        p = Path(portrait_image_path)
        if p.exists():
            subject_img = Image.open(p).convert("RGBA")
        else:
            print(f"Notice: Portrait '{portrait_image_path}' not found — continuing without portrait.")

    logo_img: Optional[Image.Image] = None
    if logo_image_path:
        lp = Path(logo_image_path)
        if lp.exists():
            logo_img = Image.open(lp).convert("RGBA")
        else:
            print(f"Notice: Logo '{logo_image_path}' not found — continuing without logo.")

    visual_theme = ""
    resolved_festival = festival_name.strip() or "Festive Greetings"
    if event_id.strip():
        evt = find_event_by_id(event_id.strip())
        if evt:
            visual_theme = evt.get("visual_theme", "")
            if not festival_name.strip():
                short = evt.get("short_name", "Festival")
                resolved_festival = short if short.lower().startswith("happy") else f"Happy {short}"

    # Auto-pick curated greeting if none was provided
    resolved_greeting = greeting_message.strip()
    if not resolved_greeting:
        lookup_key = _slugify(resolved_festival.replace("Happy", "").strip())
        resolved_greeting = get_greeting_text(lookup_key, language=language, tone=tone)

    family_list = _parse_csv(family_members)
    food_list = _parse_csv(food_items)

    styles_to_build: List[WorkflowStyle] = (
        ["traditional", "modern", "premium"]
        if style.lower() == "all"
        else [style.lower()]  # type: ignore[list-item]
    )

    formats_to_build: List[OutputFormat] = (
        ["post_square", "print_banner"] if both_formats else [output_format]
    )

    saved_files: List[Path] = []
    slug = _slugify(resolved_festival)

    for st in styles_to_build:
        cached_bg: Optional[Image.Image] = None
        for fmt in formats_to_build:
            spec = PosterSpec(
                profile_type=profile_type,
                plan_tier=plan_tier,
                event_id=event_id,
                festival_name=resolved_festival,
                visual_theme=visual_theme,
                greeting_message=resolved_greeting,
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
                output_format=fmt,
                remove_background=remove_background,
                use_remote_backdrop=(not offline and cached_bg is None),
            )

            result = build_festival_poster(
                spec=spec,
                subject_image=subject_img,
                logo_image=logo_img,
                existing_background=cached_bg,
            )
            cached_bg = result.background_rgba

            if output_path and len(styles_to_build) == 1 and len(formats_to_build) == 1:
                out_png = Path(output_path)
            else:
                out_dir = Path(output_path).parent if output_path else DEFAULT_OUTPUT_DIR
                out_png = out_dir / f"{slug}_{st}_{fmt}.png"

            out_png.parent.mkdir(parents=True, exist_ok=True)
            result.poster_rgb.save(out_png, format="PNG", dpi=(result.dpi, result.dpi))
            saved_files.append(out_png)
            print(
                f"  [OK] {STYLE_LABELS.get(st, st)} ({fmt}) -> {out_png} "
                f"[{result.poster_rgb.width}x{result.poster_rgb.height} @ {result.dpi} DPI]"
            )

            if export_pdf:
                pdf_path = out_png.with_suffix(".pdf")
                result.poster_rgb.save(pdf_path, format="PDF", resolution=float(result.dpi))
                saved_files.append(pdf_path)

    if export_caption and saved_files:
        caption_text = build_share_caption(
            festival_name=resolved_festival,
            greeting_message=resolved_greeting,
            person_name=person_name,
            designation=designation,
            business_name=business_name,
            family_members=family_list,
            food_items=food_list,
            social_media=social_media,
        )
        caption_path = saved_files[0].parent / f"{slug}_caption.txt"
        caption_path.write_text(caption_text, encoding="utf-8")
        saved_files.append(caption_path)
        print(f"  [OK] Share caption -> {caption_path}")

    return saved_files


# ---------------------------------------------------------------------
# Guided 9-Step Interactive Studio Wizard
# ---------------------------------------------------------------------
def _prompt(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    val = input(f"{label}{suffix}: ").strip()
    return val if val else default


def run_interactive_wizard() -> None:
    print("\n============================================================")
    print("        FestivePoster Studio — 9-Step Interactive CLI       ")
    print("============================================================")

    # Check saved profiles
    profiles = load_all_profiles()
    loaded: Dict[str, Any] = {}
    if profiles:
        print("Saved profiles:", ", ".join(profiles.keys()))
        pick = _prompt("Load a saved profile name (or press Enter for new)", "")
        if pick and pick.lower() in profiles:
            loaded = profiles[pick.lower()]
            print(f"Loaded profile '{pick}'.")

    # Step 1 & 2
    profile_type = _prompt("Step 1 · Profile (personal/professional/business/organization)", loaded.get("profile_type", "professional")).lower()
    if profile_type not in ("personal", "professional", "business", "organization"):
        profile_type = "professional"

    plan_tier = _prompt("Step 2 · Plan (free/basic/pro)", loaded.get("plan_tier", "pro")).lower()
    if plan_tier not in ("free", "basic", "pro"):
        plan_tier = "pro"

    # Step 3 & 4
    month_raw = _prompt("Step 3 · Browse Event Library month (1–12, or Enter to type event)", "1")
    event_id = ""
    festival_name = "Happy Makara Sankranti"
    if month_raw.isdigit() and 1 <= int(month_raw) <= 12:
        month_events = get_events_by_month(month=int(month_raw))
        print_events(month=int(month_raw), limit=20)
        choice = _prompt("Step 4 · Enter event number (1–20) or type custom festival name", "7")
        if choice.isdigit() and 1 <= int(choice) <= len(month_events):
            ev = month_events[int(choice) - 1]
            event_id = ev["id"]
            short = ev["short_name"]
            festival_name = short if short.lower().startswith("happy") else f"Happy {short}"
        else:
            festival_name = choice
    else:
        festival_name = _prompt("Step 4 · Festival Name", festival_name)

    # Step 5: Details
    print("\nStep 5 · Enter Personalization Details (press Enter to keep default or skip)")
    portrait = _prompt("Portrait Photo Path", loaded.get("portrait_image_path", "1000142695.png"))
    logo = _prompt("Optional Logo Path", loaded.get("logo_image_path", ""))
    person_name = _prompt("Your Full Name", loaded.get("person_name", "Akshara Paul"))
    designation = _prompt("Designation / Role", loaded.get("designation", "Creative Lead & Event Coordinator"))
    business = _prompt("Business / Organization", loaded.get("business_name", ""))
    phone = _prompt("Phone", loaded.get("phone", ""))
    email = _prompt("Email", loaded.get("email", ""))
    address = _prompt("Address / City", loaded.get("address", "Hyderabad, Telangana"))
    social = _prompt("Social Handle", loaded.get("social_media", ""))
    family = _prompt("Family Wishes (comma-separated)", loaded.get("family_members", "Paul Family, Parents & Relatives"))
    food = _prompt("Festive Feast / Food Items (comma-separated, optional)", "")
    greeting = _prompt("Custom Greeting (leave blank for curated message)", "")

    save_as = _prompt("Save these details as a reusable profile? (name or Enter to skip)", "")
    if save_as:
        save_profile(
            save_as,
            {
                "profile_type": profile_type,
                "plan_tier": plan_tier,
                "portrait_image_path": portrait,
                "logo_image_path": logo,
                "person_name": person_name,
                "designation": designation,
                "business_name": business,
                "phone": phone,
                "email": email,
                "address": address,
                "social_media": social,
                "family_members": family,
            },
        )
        print(f"Saved profile '{save_as}' to {PROFILES_FILE}")

    # Step 6: Style & Format
    style = _prompt("Step 6 · Style (traditional / modern / premium / all)", "all").lower()
    if style not in ("traditional", "modern", "premium", "all"):
        style = "all"

    fmt_choice = _prompt("Output Format (post_square / status_story / editorial_card / print_banner / both)", "both").lower()
    both_formats = fmt_choice == "both"
    output_format: OutputFormat = "post_square" if both_formats else (
        fmt_choice if fmt_choice in ("post_square", "status_story", "editorial_card", "print_banner") else "post_square"  # type: ignore[assignment]
    )

    print("\nStep 7 · Creating your festival posters & print PDFs...")
    files = create_festival_poster(
        portrait_image_path=portrait,
        logo_image_path=logo or None,
        festival_name=festival_name,
        greeting_message=greeting,
        person_name=person_name,
        designation=designation,
        business_name=business,
        phone=phone,
        email=email,
        address=address,
        social_media=social,
        family_members=family,
        food_items=food,
        profile_type=profile_type,  # type: ignore[arg-type]
        plan_tier=plan_tier,        # type: ignore[arg-type]
        event_id=event_id,
        style=style,
        output_format=output_format,
        both_formats=both_formats,
    )
    print(f"\nDone! Generated {len(files)} file(s) in {files[0].parent if files else DEFAULT_OUTPUT_DIR}.")


# ---------------------------------------------------------------------
# CLI Argument Parser
# ---------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mini.py",
        description="FestivePoster Studio CLI — Create festival greeting posters & 300-DPI print banners.",
    )
    parser.add_argument("--interactive", "-i", action="store_true", help="Launch the 9-step interactive studio wizard.")
    parser.add_argument("--list-events", action="store_true", help="Browse the 240-event Jan–Dec library.")
    parser.add_argument("--month", type=int, choices=range(1, 13), metavar="1-12", help="Filter event library by month (1–12).")
    parser.add_argument("--search", type=str, default="", help="Search events by keyword (e.g., Diwali, Bathukamma).")
    parser.add_argument("--batch-month", type=int, choices=range(1, 13), metavar="1-12", help="Batch-create posters for top events in a month.")
    parser.add_argument("--batch-limit", type=int, default=3, help="Max events to render in --batch-month mode (default: 3).")

    # Profiles
    parser.add_argument("--save-profile", type=str, default="", help="Save current details under a profile name in profiles.json.")
    parser.add_argument("--load-profile", type=str, default="", help="Load saved details from profiles.json.")
    parser.add_argument("--list-profiles", action="store_true", help="List saved profiles.")

    # Poster options
    parser.add_argument("--profile", dest="profile_type", choices=["personal", "professional", "business", "organization"], default=None)
    parser.add_argument("--plan", dest="plan_tier", choices=["free", "basic", "pro"], default=None)
    parser.add_argument("--event-id", type=str, default="", help="Event ID from --list-events (optional).")
    parser.add_argument("--festival", type=str, default="", help="Festival headline (e.g., 'Happy Sankranti').")
    parser.add_argument("--greeting", type=str, default="", help="Custom greeting message (auto-selected if omitted).")
    parser.add_argument("--language", choices=["en", "te", "hi"], default="en", help="Auto-greeting language.")
    parser.add_argument("--tone", choices=["formal", "warm", "joyful"], default="warm", help="Auto-greeting tone.")
    parser.add_argument("--photo", type=str, default="", help="Path to portrait photo.")
    parser.add_argument("--logo", type=str, default="", help="Path to optional organization/brand logo.")
    parser.add_argument("--name", type=str, default="", help="Sender full name.")
    parser.add_argument("--designation", type=str, default="", help="Sender role / designation.")
    parser.add_argument("--business", type=str, default="", help="Business / clinic / organization name.")
    parser.add_argument("--phone", type=str, default="", help="Phone number.")
    parser.add_argument("--email", type=str, default="", help="Email address.")
    parser.add_argument("--address", type=str, default="", help="Address / city.")
    parser.add_argument("--social", type=str, default="", help="Social media handle.")
    parser.add_argument("--family", type=str, default="", help="Comma-separated family or team names.")
    parser.add_argument("--food", type=str, default="", help="Comma-separated feast / prasadam items (optional).")
    parser.add_argument("--style", choices=["traditional", "modern", "premium", "all"], default="traditional")
    parser.add_argument("--format", dest="output_format", choices=["post_square", "status_story", "editorial_card", "print_banner"], default="post_square")
    parser.add_argument("--both-formats", action="store_true", help="Export both 1:1 Social Post and 300-DPI 16:9 Print Banner.")
    parser.add_argument("--keep-bg", action="store_true", help="Skip automatic portrait background removal.")
    parser.add_argument("--offline", action="store_true", help="Use fast local festive gradients without remote backdrop calls.")
    parser.add_argument("--output", type=str, default="", help="Output file path (single file) or directory.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_profiles:
        profs = load_all_profiles()
        if not profs:
            print("No saved profiles yet. Use --save-profile <name> to create one.")
        else:
            print("Saved profiles:", ", ".join(profs.keys()))
        return 0

    if args.list_events or (args.search and not args.festival and not args.interactive):
        print_events(month=args.month, search=args.search or None)
        return 0

    if args.interactive:
        run_interactive_wizard()
        return 0

    # Merge saved profile (if requested) with explicit CLI flags
    saved: Dict[str, Any] = {}
    if args.load_profile:
        found = get_saved_profile(args.load_profile)
        if not found:
            print(f"Profile '{args.load_profile}' not found in {PROFILES_FILE}.")
            return 1
        saved = found

    profile_type: ProfileType = args.profile_type or saved.get("profile_type", "professional")
    plan_tier: PlanTier = args.plan_tier or saved.get("plan_tier", "pro")
    photo = args.photo or saved.get("portrait_image_path", "1000142695.png")
    logo = args.logo or saved.get("logo_image_path", "")
    name = args.name or saved.get("person_name", "Akshara Paul")
    designation = args.designation or saved.get("designation", "Creative Lead & Event Coordinator")
    business = args.business or saved.get("business_name", "")
    phone = args.phone or saved.get("phone", "")
    email = args.email or saved.get("email", "")
    address = args.address or saved.get("address", "")
    social = args.social or saved.get("social_media", "")
    family = args.family or saved.get("family_members", "Paul Family, Parents, Siblings & Relatives")
    food = args.food

    if args.save_profile:
        save_profile(
            args.save_profile,
            {
                "profile_type": profile_type,
                "plan_tier": plan_tier,
                "portrait_image_path": photo,
                "logo_image_path": logo,
                "person_name": name,
                "designation": designation,
                "business_name": business,
                "phone": phone,
                "email": email,
                "address": address,
                "social_media": social,
                "family_members": family,
            },
        )
        print(f"Saved profile '{args.save_profile}' -> {PROFILES_FILE}")

    # Batch month export mode
    if args.batch_month:
        events = get_events_by_month(month=args.batch_month)[: max(1, args.batch_limit)]
        print(f"Batch creating posters for {len(events)} {MONTH_NAMES[args.batch_month - 1]} event(s)...")
        for ev in events:
            short = ev["short_name"]
            title = short if short.lower().startswith("happy") else f"Happy {short}"
            create_festival_poster(
                portrait_image_path=photo,
                logo_image_path=logo or None,
                festival_name=title,
                event_id=ev["id"],
                person_name=name,
                designation=designation,
                business_name=business,
                phone=phone,
                email=email,
                address=address,
                social_media=social,
                family_members=family,
                food_items=food,
                profile_type=profile_type,
                plan_tier=plan_tier,
                language=args.language,
                tone=args.tone,
                style=args.style,
                output_format=args.output_format,
                both_formats=args.both_formats,
                remove_background=not args.keep_bg,
                offline=args.offline,
            )
        return 0

    # Standard single-event / multi-variant run
    festival = args.festival or ("Happy Sankranti" if not args.event_id else "")
    create_festival_poster(
        portrait_image_path=photo,
        logo_image_path=logo or None,
        festival_name=festival,
        greeting_message=args.greeting,
        event_id=args.event_id,
        person_name=name,
        designation=designation,
        business_name=business,
        phone=phone,
        email=email,
        address=address,
        social_media=social,
        family_members=family,
        food_items=food,
        output_path=args.output or None,
        profile_type=profile_type,
        plan_tier=plan_tier,
        language=args.language,
        tone=args.tone,
        style=args.style,
        output_format=args.output_format,
        both_formats=args.both_formats,
        remove_background=not args.keep_bg,
        offline=args.offline,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
