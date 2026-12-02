from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.engine.harmonizer import calculate_adjustment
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


def test_multi_format_pack():
    photo_bytes = _make_sample_portrait_bytes()
    with TestClient(app) as client:
        res = client.post(
            "/api/posters/pack",
            files={"photo": ("portrait.jpg", photo_bytes, "image/jpeg")},
            data={
                "festival_id": "bathukamma",
                "sender_name": "Akshara Reddy",
                "sender_title": "FestivePoster Studio",
            },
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


def test_9step_poster_create_and_live_banner_update():
    photo_bytes = _make_sample_portrait_bytes()
    with TestClient(app) as client:
        res = client.post(
            "/api/posters/create",
            files={"photo": ("portrait.jpg", photo_bytes, "image/jpeg")},
            data={
                "profile_type": "professional",
                "plan_tier": "pro",
                "festival_name": "Happy Sankranti",
                "greeting_message": "May this harvest festival bring abundance, health, and joy.",
                "person_name": "Akshara Paul",
                "designation": "Creative Lead & Event Coordinator",
                "business_name": "FestivePoster Studio",
                "phone": "+91 98765 43210",
                "email": "contact@festiveposter.in",
                "address": "Hyderabad, Telangana",
                "social_media": "@festiveposter",
                "family_members": "Paul Family, Parents, Siblings",
                "food_items": "Traditional Pongal & Pulihora, Bobbatlu & Ariselu, Lunch at 12:30 PM",
                "style": "all",
                "output_format": "post_square",
                "remove_background": "true",
                "use_remote_backdrop": "false",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert len(body["variants"]) == 3
        assert {v["style"] for v in body["variants"]} == {"traditional", "modern", "premium"}
        v0 = body["variants"][0]
        assert v0["width"] == 1080 and v0["height"] == 1080

        pdf_res = client.get(v0["print_pdf_url"])
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"

        edit_res = client.post(
            "/api/posters/update",
            data={
                "bg_id": v0["bg_id"],
                "cutout_id": body["cutout_id"],
                "profile_type": "business",
                "plan_tier": "pro",
                "festival_name": "Happy Sankranti",
                "greeting_message": "Updated Banner Greeting!",
                "person_name": "Akshara Paul",
                "designation": "Creative Lead",
                "style": "traditional",
                "output_format": "print_banner",
            },
        )
        assert edit_res.status_code == 200
        edited = edit_res.json()
        assert edited["width"] == 2400 and edited["height"] == 1350
        assert edited["dpi"] == 300


def test_studio_home_is_humanized():
    with TestClient(app) as client:
        res = client.get("/")
        assert res.status_code == 200
        html = res.text.lower()
        assert "festiveposter studio" in html
        for forbidden in ("cloudflare", "flux", "pytorch", "lraspp", "mobilenet", "neural"):
            assert forbidden not in html

        # Render health check uses HEAD /
        head_res = client.head("/")
        assert head_res.status_code == 200


def test_large_upload_is_downscaled_and_no_heavy_ml_loaded():
    import sys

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
