"""Populate the DB with synthetic data for local development."""
import random
from datetime import datetime, timedelta
from database import SessionLocal, engine
from models import Base, LLMUsage

MODELS = [
    ("anthropic", "claude-opus-4-7",   0.000015, 0.000075),
    ("anthropic", "claude-sonnet-4-6", 0.000003, 0.000015),
    ("anthropic", "claude-haiku-4-5",  0.0000008, 0.000004),
    ("openai",    "gpt-4o",            0.0000025, 0.000010),
    ("openai",    "gpt-4o-mini",       0.00000015, 0.0000006),
    ("google",    "gemini-1.5-pro",    0.00000125, 0.000005),
]

USERS = [
    "alice@example.com",
    "bob@example.com",
    "carol@example.com",
    "dave@example.com",
    "eve@example.com",
    "frank@example.com",
    "grace@example.com",
    "heidi@example.com",
    "ivan@example.com",
    "judy@example.com",
    "mallory@example.com",
    "niaj@example.com",
]

Base.metadata.create_all(bind=engine)
db = SessionLocal()

now = datetime.utcnow()
records = []
for i in range(400):
    provider, model, in_price, out_price = random.choice(MODELS)
    in_tok = random.randint(200, 8000)
    out_tok = random.randint(50, 2000)
    cost = in_tok * in_price + out_tok * out_price
    records.append(LLMUsage(
        timestamp=now - timedelta(days=random.uniform(0, 30)),
        provider=provider,
        model=model,
        input_tokens=in_tok,
        output_tokens=out_tok,
        total_tokens=in_tok + out_tok,
        cost_usd=cost,
        latency_ms=random.randint(300, 5000),
        user=random.choice(USERS),
    ))

db.add_all(records)
db.commit()
db.close()
print(f"Seeded {len(records)} records.")
