# FestivePoster Studio

A web application and REST API for designing personalized Indian festival greeting posters and print-ready banners.

## Key Features

- **9-Step Guided Studio Workflow:**
  1. **Create Profile** — Personal, Professional, Business, or Organization editions
  2. **Choose Plan** — Free, Basic, or Pro (unlocks 300-DPI wide print banners)
  3. **Jan–Dec Event Library** — 240 curated Pan-India, Telangana & Andhra Pradesh events (~20/month)
  4. **Event Selection** — Browse by month or search by festival name
  5. **Personalization Details** — Upload your portrait (automatic background removal) & optional brand logo, add Name, Designation, Business, Phone, Email, Address, Social Handle, Family Wishes, and optional Festive Feast items
  6. **Style & Format Picker** — Traditional, Modern, and Premium styles across Social Post (`1:1`), WhatsApp Status (`9:16`), Editorial Card (`4:5`), and Print/Flex Banner (`16:9` at 300 DPI)
  7. **Multi-Variant Poster Creation** — Produce Poster A (Traditional), Poster B (Modern), and Poster C (Premium) together
  8. **Live Edit & Preview** — Switch styles, refine text, or convert a social post into a 300-DPI print banner instantly
  9. **Download & Share** — Export high-resolution PNGs, Print-Ready PDFs, or copy ready-to-post captions

## Folder Structure

```
Ref/
├── app/
│   ├── main.py                      # FastAPI application entrypoint
│   ├── schemas.py                   # API response schemas
│   ├── api/routes.py                # REST API endpoints
│   ├── data/
│   │   ├── event_library.json       # Full 240-event Jan–Dec catalog
│   │   ├── event_catalog.py         # Month & search filtering helpers
│   │   └── festivals.py             # Curated festival palettes & trilingual greetings
│   └── engine/
│       ├── backdrop_service.py      # Dynamic festive backdrop rendering
│       ├── cutout.py                # Automatic portrait background removal
│       ├── harmonizer.py            # Portrait tone & warmth balancing
│       ├── poster_builder.py        # Multi-style social post & 300-DPI banner compositor
│       ├── style_engines.py         # Dedicated 1:1, 4:5 & 16:9 showcase layouts
│       └── compositor.py            # Multi-format layout helper
├── templates/index.html             # Interactive 9-step Web Studio UI
├── static/                          # Frontend styles & studio scripts
├── outputs/                         # Exported PNGs & Print PDFs
├── tests/test_api.py                # Automated test suite
├── requirements.txt
└── run.py                           # Local server launcher
```

## Quick Start

1. Configure credentials in `.env` (see `.env.example`).
2. Start the server:

```powershell
cd C:\Users\AKSHARA\OneDrive\Desktop\Quiz\Ref
python run.py
```

3. Open in your browser:
   - **Poster & Banner Studio:** http://127.0.0.1:8000
   - **API Documentation:** http://127.0.0.1:8000/docs

## Running Tests

```powershell
cd C:\Users\AKSHARA\OneDrive\Desktop\Quiz\Ref
pytest -v
```
