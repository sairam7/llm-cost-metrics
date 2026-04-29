from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine
from models import Base
from routers import metrics

Base.metadata.create_all(bind=engine)

app = FastAPI(title="LLM Cost Metrics API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(metrics.router)


@app.get("/health")
def health():
    return {"status": "ok"}
