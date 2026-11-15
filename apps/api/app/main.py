import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.endpoints.tickets import router as tickets_router
from app.api.v1.endpoints.users import router as users_router
from app.api.v1.endpoints.knowledge_articles import (
    router as knowledge_articles_router,
)
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.rag import router as rag_router
from app.api.v1.endpoints.customers import router as customers_router
from app.api.v1.endpoints.workflows import router as workflows_router

APP_NAME = os.getenv("APP_NAME", "SupportPilot API")
APP_ENV = os.getenv("APP_ENV", "development")
API_V1_PREFIX = os.getenv("API_V1_PREFIX", "/api/v1")

frontend_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGIN",
        "http://localhost:3000",
    ).split(",")
    if origin.strip()
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Database connections and other resources will be initialized here.
    yield
    # Cleanup will be added when those resources are implemented.


app = FastAPI(
    title=APP_NAME,
    version="0.1.0",
    description="Backend API for the SupportPilot support platform.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tickets_router, prefix=API_V1_PREFIX)
app.include_router(knowledge_articles_router, prefix=API_V1_PREFIX)
app.include_router(users_router, prefix=API_V1_PREFIX)
app.include_router(auth_router, prefix=API_V1_PREFIX)
app.include_router(rag_router, prefix=API_V1_PREFIX)
app.include_router(customers_router, prefix=API_V1_PREFIX)
app.include_router(workflows_router, prefix=API_V1_PREFIX)


@app.get("/", tags=["System"])
async def root():
    return {
        "name": APP_NAME,
        "environment": APP_ENV,
        "docs": "/docs",
        "health": f"{API_V1_PREFIX}/health",
    }


@app.get(f"{API_V1_PREFIX}/health", tags=["System"])
async def health():
    return JSONResponse(
        status_code=200,
        content={
            "status": "ok",
            "service": "supportpilot-api",
            "version": "0.1.0",
        },
    )
