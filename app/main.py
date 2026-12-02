from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.routes import router as api_router
from app.engine.cutout import cutout_processor

BASE_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cutout_processor.initialize()
    yield


app = FastAPI(
    title="FestivePoster Studio",
    description=(
        "Interactive Indian festival greeting poster and print-ready banner creator "
        "featuring a 240-event Jan–Dec calendar, automatic portrait background removal, "
        "multiple visual styles, live editing, and PNG / 300-DPI Print PDF export."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

app.include_router(api_router)


@app.get("/", response_class=HTMLResponse)
def studio_home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request=request, name="index.html")
