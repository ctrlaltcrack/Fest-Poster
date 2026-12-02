from __future__ import annotations

import io
import sys

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.engine.harmonizer import calculate_adjustment
from app.engine.scene_director import direct_poster_blueprint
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


def test_event_accurate_scene_blueprints_never_mismatch():
    xmas = direct_poster_blueprint(
        festival_name="Christmas Day",
        plan_tier="pro",
        style="royal",
        output_format="post_square",
        use_remote_director=False,
    )
    assert "christmas" in xmas.image_prompt.lower() or "reindeer" in xmas.image_prompt.lower()
    assert "harvest" not in xmas.significance.lower()

    pollution = direct_poster_blueprint(
        festival_name="National Pollution Control Day",
        plan_tier="basic",
        style="modern",
        output_format="print_banner",
        use_remote_director=False,
    )
    assert "harvest" not in pollution.significance.lower()
    assert "sankranti" not in pollution.image_prompt.lower()
    assert any(k in pollution.image_prompt.lower() for k in ("forest", "clean", "solar", "river", "sapling"))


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


def test_dynamic_4styles_layers_and_1920px_banner_cap():
    photo_bytes = _make_sample_portrait_bytes()
    with TestClient(app) as client:
        res = client.post(
            "/api/posters/create",
            files={"photo": ("portrait.jpg", photo_bytes, "image/jpeg")},
            data={
                "profile_type": "professional",
                "plan_tier": "pro",
                "festival_name": "Christmas Day",
                "person_name": "Test Sender",
                "designation": "Director",
                "business_name": "Care Foundation",
                "family_members": "Parents, Siblings",
                "food_items": "Plum Cake, Warm Cocoa",
                "style": "all",
                "output_format": "post_square",
                "remove_background": "true",
                "use_remote_backdrop": "false",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert len(body["variants"]) == 4
        assert {v["style"] for v in body["variants"]} == {"traditional", "modern", "royal", "premium"}
        v0 = body["variants"][0]
        assert v0["width"] == 1080 and v0["height"] == 1080
        assert v0["bg_url"].startswith("/api/outputs/")
        assert "text_layers" in v0["editor_layers"]
        assert "portrait_layer" in v0["editor_layers"]
        layer_ids = {l["id"] for l in v0["editor_layers"]["text_layers"]}
        assert {"headline", "significance", "greeting", "food", "sender", "family"}.issubset(layer_ids)

        # Print banner strictly capped <= 1920px for Render 512 MB safety
        edit_res = client.post(
            "/api/posters/update",
            data={
                "bg_id": v0["bg_id"],
                "cutout_id": body["cutout_id"],
                "profile_type": "business",
                "plan_tier": "pro",
                "festival_name": "Christmas Day",
                "person_name": "Test Sender",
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

        # Render health check uses HEAD /
        head_res = client.head("/")
        assert head_res.status_code == 200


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
