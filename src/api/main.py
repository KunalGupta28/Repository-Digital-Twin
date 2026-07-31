from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
import sys

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from src.api.routes import index, query, impact, architecture

app = FastAPI(
    title="Repository Digital Twin API",
    description="Software Intelligence Platform serving codebase graph retrieval and change impact predictions.",
    version="1.0.0"
)

# Enable CORS for frontend dashboard connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include endpoint routes
app.include_router(index.router, prefix="/api")
app.include_router(query.router, prefix="/api")
app.include_router(impact.router, prefix="/api")
app.include_router(architecture.router, prefix="/api")


@app.get("/")
def read_root():
    return {"status": "online", "message": "Repository Digital Twin Backend API is running."}
