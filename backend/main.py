from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from database import engine
from models import Base
from routers import metrics

Base.metadata.create_all(bind=engine)

# add user column to existing DBs that pre-date the schema change
with engine.connect() as conn:
    try:
        conn.execute(text("ALTER TABLE llm_usage ADD COLUMN user VARCHAR"))
        conn.commit()
    except Exception:
        pass  # column already exists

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
