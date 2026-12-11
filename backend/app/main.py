import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.routes.category import router as category_router
from backend.app.routes.auth import router as auth_router
from backend.app.routes.transaction import router as transaction_router
from backend.app.routes.budget import router as budget_router
from backend.app.routes.savings_goal import router as savings_goal_router
from backend.app.routes.forecast import router as forecast_router
from backend.app.routes.analytics import router as analytics_router
from backend.app.routes.csv_import import router as csv_import_router
from backend.app.routes.export import router as export_router
from backend.app.routes.dashboard import router as dashboard_router


load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


# Which websites may call the API from a browser. "*" (everyone) is fine on
# your own computer; when you deploy, set CORS_ORIGINS in .env to your real
# address, for example: https://smartspend.example.com
cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]


app = FastAPI(
    title="SmartSpend API",
    description="Personal Financial Analytics & Predictive Budgeting Platform",
    version="1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    # Lets the browser read the row count sent with the transaction list.
    expose_headers=["X-Total-Count", "Content-Disposition"],
)

@app.middleware("http")
async def add_security_headers(request, call_next):
    """Standard browser protections, added to every response."""

    response = await call_next(request)

    # The browser must trust the declared content type (no guessing).
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    # Nobody else can show SmartSpend inside their own page (clickjacking).
    response.headers.setdefault("X-Frame-Options", "DENY")
    # Do not tell other sites which page you came from.
    response.headers.setdefault("Referrer-Policy", "same-origin")
    # The app never needs these browser features.
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )

    return response


app.include_router(transaction_router)
app.include_router(auth_router)
app.include_router(category_router)
app.include_router(budget_router)
app.include_router(savings_goal_router)
app.include_router(forecast_router)
app.include_router(analytics_router)
app.include_router(csv_import_router)
app.include_router(export_router)
app.include_router(dashboard_router)


@app.get("/")
def root():
    return {
        "message": "SmartSpend API is running successfully!",
        "status": "online",
        "app": "/app/",
        "docs": "/docs"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


# Serve the website from the same server, so one command starts everything:
#     uvicorn backend.app.main:app --reload
# and then open http://127.0.0.1:8000/app/
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

if FRONTEND_DIR.is_dir():
    app.mount(
        "/app",
        StaticFiles(directory=FRONTEND_DIR, html=True),
        name="frontend"
    )
