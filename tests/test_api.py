from __future__ import annotations

import io
import sys

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.engine.flux_client import sanitize_flux_prompt
from app.engine.harmonizer import calculate_adjustment
from app.engine.style_director import (
    ensure_wcag_contrast,
    synthesize_style_blueprint,
    wcag_contrast_ratio,
)
from app.main import app


def _make_sample_portrait_bytes() -> bytes:
    img = Image.new("RGB", (320, 400), (240, 240, 245))
    draw = ImageDraw.Draw(img)
    draw.ellipse((100, 60, 220, 190), fill=(205, 155, 125))
    draw.rounded_rectangle((65, 190, 255, 395), radius=40, fill=(38, 72, 130))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def test_health_status():
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["ready"] is True
        assert body["total_events"] == 240


def test_festivals_and_greetings():
    with TestClient(app) as client:
        res = client.get("/api/festivals")
        assert res.status_code == 200
        data = res.json()
        assert data["count"] >= 10
        ids = {f["id"] for f in data["festivals"]}
        assert {"bathukamma", "diwali", "sankranti", "ugadi"}.issubset(ids)

        g_res = client.get("/api/greetings/bathukamma")
        assert g_res.status_code == 200
        g_data = g_res.json()
        assert {"en", "te", "hi"}.issubset(g_data["greetings"].keys())


def test_color_harmonizer_bounds():
    adj = calculate_adjustment((255, 190, 80))
    assert 0.85 <= adj.red_scale <= 1.15
    assert 0.85 <= adj.green_scale <= 1.15
    assert 0.85 <= adj.blue_scale <= 1.15


def test_portrait_cutout_endpoint():
    photo_bytes = _make_sample_portrait_bytes()
    with TestClient(app) as client:
        res = client.post(
            "/api/cutout",
            files={"photo": ("portrait.jpg", photo_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["width"] > 0 and body["height"] > 0
        assert body["cutout_base64"].startswith("data:image/png;base64,")

        img_res = client.get(body["cutout_url"])
        assert img_res.status_code == 200
        assert img_res.headers["content-type"] == "image/png"


def test_event_library_240_events():
    with TestClient(app) as client:
        res = client.get("/api/event-library")
        assert res.status_code == 200
        assert res.json()["count"] == 240

        jan = client.get("/api/event-library?month=1").json()
        assert jan["count"] == 20


def test_zero_ai_human_sanitizer_blocks_all_people_words():
    dirty = (
        "National Pollution Control Day with factory workers in hard hats, "
        "a doctor portrait, smiling person and crowd in foreground"
    )
    clean = sanitize_flux_prompt(dirty)
    low = clean.lower()
    # The sanitized scene description before the negative constraint must contain zero human nouns
    scene_part = low.split("strictly uninhabited")[0]
    for banned in ("worker", "portrait", "doctor", "person", "crowd", "hard hat"):
        assert banned not in scene_part, f"Banned human term leaked into scene prompt: {banned}"
    assert "strictly uninhabited" in low
    assert "zero people" in low


def test_unlimited_style_dna_uniqueness_and_wcag_contrast():
    # Calling Surprise Me 6 times on the exact same festival must produce genuinely unique Style DNAs
    signatures = set()
    for i in range(6):
        bp = synthesize_style_blueprint(
            festival_name="Diwali",
            profile_type="personal",
            style="surprise",
            variation_seed=100001 + i * 31337,
            use_remote_director=False,
        )
        dna = bp.style_dna
        signatures.add((dna.art_medium_id, dna.top_frame, dna.corner_motif, dna.color_harmony_id, dna.layout_pattern, dna.font_pairing_id))
        assert wcag_contrast_ratio(bp.palette["dark_text"], bp.palette["canvas_bg"]) >= 4.5
        assert wcag_contrast_ratio(bp.palette["footer_text"], bp.palette["footer_bg"]) >= 4.5
    assert len(signatures) == 6, f"Expected 6 unique Style DNAs, got {len(signatures)}"

    # Verify WCAG auto-correction rescues illegible color pairs
    fixed = ensure_wcag_contrast("#222222", "#141124", min_ratio=4.5)
    assert wcag_contrast_ratio(fixed, "#141124") >= 4.5


def test_event_accurate_scene_blueprints_never_mismatch():
    xmas = synthesize_style_blueprint(
        festival_name="Christmas Day",
        plan_tier="pro",
        style="royal",
        output_format="post_square",
        use_remote_director=False,
    )
    assert "christmas" in xmas.image_prompt.lower() or "pine" in xmas.image_prompt.lower()
    assert "harvest" not in xmas.significance.lower()

    pollution = synthesize_style_blueprint(
        festival_name="National Pollution Control Day",
        plan_tier="basic",
        style="modern",
        output_format="print_banner",
        use_remote_director=False,
    )
    assert "harvest" not in pollution.significance.lower()
    assert "sankranti" not in pollution.image_prompt.lower()
    assert any(k in pollution.image_prompt.lower() for k in ("forest", "clean", "solar", "river", "sapling", "wind"))


def test_multi_format_pack():
    photo_bytes = _make_sample_portrait_bytes()
    with TestClient(app) as client:
        res = client.post(
            "/api/posters/pack",
            files={"photo": ("portrait.jpg", photo_bytes, "image/jpeg")},
            data={"festival_id": "bathukamma"},
        )
        assert res.status_code == 200
        body = res.json()
        assert len(body["posters"]) == 3
        sizes = {(p["style"], p["width"], p["height"]) for p in body["posters"]}
        assert sizes == {
            ("campaign_square", 1080, 1080),
            ("editorial_portrait", 1080, 1350),
            ("heritage_banner", 1920, 1080),
        }


def test_three_commercial_archetypes_layers_and_1920px_banner_cap():
    photo_bytes = _make_sample_portrait_bytes()
    logo_bytes = _make_sample_portrait_bytes()
    with TestClient(app) as client:
        # 1. Professional / Specialist (4 styles + credentials + 4 service pillars + identity pill)
        res_prof = client.post(
            "/api/posters/create",
            files={
                "photo": ("portrait.jpg", photo_bytes, "image/jpeg"),
                "logo": ("logo.jpg", logo_bytes, "image/jpeg"),
            },
            data={
                "profile_type": "professional",
                "plan_tier": "pro",
                "festival_name": "Vinayaka Chavithi",
                "person_name": "Dr. Test Specialist",
                "designation": "Paediatrician",
                "credentials": "MBBS, MD",
                "business_name": "Care Clinic",
                "service_highlights": "Newborn Care, Paediatrics, Intensive Care, Advocacy",
                "food_items": "Modak, Undrallu",
                "style": "all",
                "output_format": "editorial_card",
                "remove_background": "true",
                "use_remote_backdrop": "false",
            },
        )
        assert res_prof.status_code == 200
        body_prof = res_prof.json()
        assert len(body_prof["variants"]) == 4
        assert {v["style"] for v in body_prof["variants"]} == {"traditional", "modern", "royal", "premium"}
        v0 = body_prof["variants"][0]
        assert v0["width"] == 1080 and v0["height"] == 1350
        assert v0["bg_url"].startswith("/api/outputs/")
        assert v0["editor_layers"].get("identity_pill") is not None
        assert v0["editor_layers"].get("style_dna", {}).get("footer_module") == "professional_service_bar"
        prof_ids = {l["id"] for l in v0["editor_layers"]["text_layers"]}
        assert {"headline", "significance", "sender_name", "credentials", "service_1", "service_4", "motto"}.issubset(prof_ids)

        # 2. Personal / Public Leader with "surprise" Unlimited Style DNA Mix
        res_leader = client.post(
            "/api/posters/create",
            files={"photo": ("portrait.jpg", photo_bytes, "image/jpeg")},
            data={
                "profile_type": "personal",
                "plan_tier": "pro",
                "festival_name": "International Yoga Day",
                "person_name": "Test Leader",
                "designation": "Community Coordinator",
                "family_members": "Family & Friends",
                "style": "surprise",
                "output_format": "post_square",
                "use_remote_backdrop": "false",
            },
        )
        assert res_leader.status_code == 200
        vl = res_leader.json()["variants"][0]
        assert vl["style"] == "surprise"
        assert vl["width"] == 1080 and vl["height"] == 1080
        assert "style_dna" in vl["editor_layers"]
        leader_ids = {l["id"] for l in vl["editor_layers"]["text_layers"]}
        assert {"headline", "sender_name"}.issubset(leader_ids)

        # 3. Business / Corporate Heritage (dual logos + 1920x1080 print banner cap)
        res_biz = client.post(
            "/api/posters/create",
            files={
                "logo": ("logo1.jpg", logo_bytes, "image/jpeg"),
                "secondary_logo": ("logo2.jpg", logo_bytes, "image/jpeg"),
            },
            data={
                "profile_type": "business",
                "plan_tier": "pro",
                "festival_name": "Vijayadashami",
                "business_name": "Shiva Enterprises",
                "designation": "Authorized Distributor",
                "style": "royal",
                "output_format": "print_banner",
                "use_remote_backdrop": "false",
            },
        )
        assert res_biz.status_code == 200
        biz_body = res_biz.json()
        assert biz_body["logo_url"] is not None
        assert biz_body["secondary_logo_url"] is not None
        vb = biz_body["variants"][0]
        assert vb["editor_layers"]["style_dna"]["footer_module"] == "corporate_dual_lockup"
        assert vb["width"] == 1920 and vb["height"] == 1080
        assert vb["editor_layers"]["logo_layer"] is not None
        assert vb["editor_layers"]["secondary_logo_layer"] is not None

        # Instant re-composite via /api/posters/update
        edit_res = client.post(
            "/api/posters/update",
            data={
                "bg_id": vb["bg_id"],
                "logo_id": biz_body["logo_id"],
                "secondary_logo_id": biz_body["secondary_logo_id"],
                "profile_type": "business",
                "plan_tier": "pro",
                "festival_name": "Diwali",
                "business_name": "Shiva Enterprises",
                "style": "royal",
                "output_format": "print_banner",
            },
        )
        assert edit_res.status_code == 200
        edited = edit_res.json()
        assert edited["width"] == 1920 and edited["height"] == 1080


def test_home_ui_head_and_empty_name_placeholder():
    with TestClient(app) as client:
        res = client.get("/")
        assert res.status_code == 200
        html = res.text
        assert 'placeholder="Enter your name"' in html
        assert "Akshara Paul" not in html
        assert "posterCanvas" in html
        assert "regenerateVariationBtn" in html
        assert "layerFontSelect" in html
        assert 'value="surprise"' in html
        assert "credentials" in html
        assert "serviceHighlights" in html
        assert "secondaryLogoInput" in html

        # Render health check uses HEAD /
        head_res = client.head("/")
        assert head_res.status_code == 200


def _make_opaque_white_logo_bytes(w: int = 500, h: int = 200, color=(180, 28, 36)) -> bytes:
    """Simulates a real-world wide Partner/Brand JPG logo with a solid white box background."""
    img = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((35, 35, 165, 165), fill=color)
    draw.rounded_rectangle((190, 55, w - 35, h - 55), radius=16, fill=(24, 54, 110))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def test_background_removal_for_all_three_upload_sections_and_partner_logo_bounds():
    portrait_bytes = _make_sample_portrait_bytes()
    logo1_bytes = _make_opaque_white_logo_bytes(420, 200, (190, 32, 32))
    partner_logo_bytes = _make_opaque_white_logo_bytes(540, 180, (18, 112, 68))

    with TestClient(app) as client:
        # 1. Unified /api/remove-bg works for both logo & portrait
        r_logo = client.post(
            "/api/remove-bg",
            files={"image": ("partner.jpg", partner_logo_bytes, "image/jpeg")},
            data={"mode": "logo"},
        )
        assert r_logo.status_code == 200
        logo_png_res = client.get(r_logo.json()["cutout_url"])
        assert logo_png_res.status_code == 200
        with Image.open(io.BytesIO(logo_png_res.content)) as cleaned:
            assert cleaned.mode == "RGBA"
            # Corner pixel of the previously white-box JPG must now be transparent!
            assert cleaned.getpixel((0, 0))[3] < 20
            # Center emblem pixel must remain opaque!
            assert cleaned.getpixel((cleaned.width // 2, cleaned.height // 2))[3] > 200

        r_port = client.post(
            "/api/remove-bg",
            files={"image": ("portrait.jpg", portrait_bytes, "image/jpeg")},
            data={"mode": "portrait"},
        )
        assert r_port.status_code == 200
        port_png_res = client.get(r_port.json()["cutout_url"])
        with Image.open(io.BytesIO(port_png_res.content)) as cleaned_p:
            assert cleaned_p.mode == "RGBA"
            assert cleaned_p.getpixel((0, 0))[3] < 25

        # 2. Partner Logo + Primary Logo + Portrait stay strictly inside canvas bounds across all profiles
        for profile, fmt in [("personal", "post_square"), ("professional", "editorial_card"), ("business", "print_banner")]:
            res = client.post(
                "/api/posters/create",
                files={
                    "photo": ("portrait.jpg", portrait_bytes, "image/jpeg"),
                    "logo": ("logo1.jpg", logo1_bytes, "image/jpeg"),
                    "secondary_logo": ("partner.jpg", partner_logo_bytes, "image/jpeg"),
                },
                data={
                    "profile_type": profile,
                    "plan_tier": "pro",
                    "festival_name": "Diwali",
                    "person_name": "Test User",
                    "business_name": "Apex Distributors",
                    "style": "surprise",
                    "output_format": fmt,
                    "remove_background": "true",
                    "use_remote_backdrop": "false",
                },
            )
            assert res.status_code == 200
            body = res.json()
            assert body["logo_url"] is not None
            assert body["secondary_logo_url"] is not None

            # Verify saved partner logo PNG had its white background stripped!
            sec_img_res = client.get(body["secondary_logo_url"])
            assert sec_img_res.status_code == 200
            with Image.open(io.BytesIO(sec_img_res.content)) as sec_png:
                assert sec_png.getpixel((0, 0))[3] < 20

            v = body["variants"][0]
            w, h = v["width"], v["height"]
            l1 = v["editor_layers"]["logo_layer"]
            l2 = v["editor_layers"]["secondary_logo_layer"]
            assert l1 is not None and l2 is not None
            for layer in (l1, l2):
                assert layer["x"] >= 10 and layer["y"] >= 10
                assert layer["x"] + layer["w"] <= w - 10
                assert layer["y"] + layer["h"] <= h - 10


def test_large_upload_is_downscaled_and_no_heavy_ml_loaded():
    for heavy in ("torch", "torchvision", "cv2", "rembg", "onnxruntime", "tensorflow", "mediapipe"):
        assert heavy not in sys.modules, f"Heavy dependency unexpectedly loaded: {heavy}"

    big = Image.new("RGB", (2400, 1800), (220, 210, 200))
    buf = io.BytesIO()
    big.save(buf, format="JPEG", quality=80)
    big.close()

    with TestClient(app) as client:
        res = client.post(
            "/api/cutout",
            files={"photo": ("huge.jpg", buf.getvalue(), "image/jpeg")},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["width"] <= 1024 and body["height"] <= 1024
