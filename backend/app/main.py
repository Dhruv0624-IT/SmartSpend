from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.routes.category import router as category_router
from backend.app.routes.auth import router as auth_router
from backend.app.routes.transaction import router as transaction_router
from backend.app.routes.budget import router as budget_router
from backend.app.routes.savings_goal import router as savings_goal_router
from backend.app.routes.forecast import router as forecast_router   
from backend.app.routes.analytics import router as analytics_router
from backend.app.routes.csv_import import router as csv_import_router
from backend.app.routes.dashboard import router as dashboard_router

app = FastAPI(
    title="SmartSpend API",
    description="Personal Financial Analytics & Predictive Budgeting Platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(transaction_router)
app.include_router(auth_router)
app.include_router(category_router)
app.include_router(budget_router)
app.include_router(savings_goal_router)
app.include_router(forecast_router)
app.include_router(analytics_router)
app.include_router(csv_import_router)
app.include_router(dashboard_router)


@app.get("/")
def root():
    return {
        "message": "SmartSpend API is running successfully!",
        "status": "online"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }