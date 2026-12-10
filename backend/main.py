import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from database import init_db
from routers import profile, jobs, applications

app = FastAPI(title="UVic Co-op Bot", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(profile.router)
app.include_router(jobs.router)
app.include_router(applications.router)


@app.on_event("startup")
def startup():
    init_db()
    Path("data/uploads").mkdir(parents=True, exist_ok=True)
    Path("data/sessions").mkdir(parents=True, exist_ok=True)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/ollama/models")
async def ollama_models():
    from ai.cover_letter import list_ollama_models
    models = await list_ollama_models()
    return {"models": models}
