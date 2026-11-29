from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from datetime import datetime

from app.database import engine, Base, SessionLocal
from app.seed import seed_default_categories
from app.routers import auth, dashboard, transactions, budgets, analytics, subscriptions, categories, goals


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize SQLite database schema
    Base.metadata.create_all(bind=engine)
    # Seed default categories & demo data if fresh deployment
    db = SessionLocal()
    try:
        seed_default_categories(db)
        from seed_demo_data import seed_demo
        seed_demo()
    except Exception as e:
        print(f"Startup seed notice: {e}")
    finally:
        db.close()
    yield


app = FastAPI(
    title="Personal Finance Tracker",
    description="Intelligent personal finance and expense tracking platform",
    version="1.0.0",
    lifespan=lifespan
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include Routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(transactions.router)
app.include_router(budgets.router)
app.include_router(analytics.router)
app.include_router(subscriptions.router)
app.include_router(categories.router)
app.include_router(goals.router)


@app.exception_handler(StarletteHTTPException)
async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 307 and "Location" in exc.headers:
        return RedirectResponse(url=exc.headers["Location"], status_code=302)
    if exc.status_code == 404:
        return RedirectResponse(url="/dashboard", status_code=302)
    return RedirectResponse(url="/dashboard", status_code=302)


@app.get("/health")
async def health_check():
    """Lightweight health endpoint — used by UptimeRobot to keep the service awake."""
    return JSONResponse({"status": "ok", "timestamp": datetime.utcnow().isoformat()})


if __name__ == "__main__":
    import os
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
