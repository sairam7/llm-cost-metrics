import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import os

API_BASE = os.getenv("API_BASE", "http://localhost:8000")

st.set_page_config(page_title="LLM Cost Metrics", page_icon="💰", layout="wide")
st.title("LLM Cost & Usage Dashboard")

# ── Sidebar filters ──────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Filters")
    days = st.selectbox("Time range", [7, 14, 30, 90], index=2, format_func=lambda d: f"Last {d} days")
    end_dt = datetime.utcnow()
    start_dt = end_dt - timedelta(days=days)
    params = {"start": start_dt.isoformat(), "end": end_dt.isoformat()}

    st.divider()
    st.subheader("Log a test event")
    with st.form("log_form"):
        provider = st.selectbox("Provider", ["anthropic", "openai", "google", "mistral", "other"])
        model = st.text_input("Model", value="claude-sonnet-4-6")
        in_tok = st.number_input("Input tokens", min_value=0, value=1000)
        out_tok = st.number_input("Output tokens", min_value=0, value=500)
        cost = st.number_input("Cost (USD)", min_value=0.0, value=0.003, format="%.6f")
        latency = st.number_input("Latency (ms)", min_value=0, value=800)
        if st.form_submit_button("Log"):
            resp = requests.post(f"{API_BASE}/metrics/", json={
                "provider": provider, "model": model,
                "input_tokens": in_tok, "output_tokens": out_tok,
                "cost_usd": cost, "latency_ms": latency,
            })
            if resp.ok:
                st.success("Logged!")
            else:
                st.error(resp.text)


# ── Fetch data ────────────────────────────────────────────────────────────────
@st.cache_data(ttl=30)
def fetch(path, params):
    r = requests.get(f"{API_BASE}{path}", params=params)
    r.raise_for_status()
    return r.json()


try:
    summary = fetch("/metrics/summary", params)
    by_model = fetch("/metrics/by-model", params)
    daily = fetch("/metrics/daily", params)
except Exception as e:
    st.error(f"Could not reach API at {API_BASE}: {e}")
    st.stop()


# ── KPI cards ─────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Cost", f"${summary['total_cost_usd']:.4f}")
c2.metric("Requests", f"{summary['total_requests']:,}")
c3.metric("Total Tokens", f"{summary['total_input_tokens'] + summary['total_output_tokens']:,}")
avg_lat = summary.get("avg_latency_ms")
c4.metric("Avg Latency", f"{avg_lat:.0f} ms" if avg_lat else "—")

st.divider()

# ── Charts ────────────────────────────────────────────────────────────────────
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Daily Cost")
    if daily:
        df_daily = pd.DataFrame(daily)
        fig = px.bar(df_daily, x="date", y="total_cost_usd", labels={"total_cost_usd": "Cost (USD)", "date": "Date"})
        fig.update_layout(margin=dict(t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data yet.")

with col_right:
    st.subheader("Cost by Model")
    if by_model:
        df_model = pd.DataFrame(by_model)
        df_model["label"] = df_model["provider"] + " / " + df_model["model"]
        fig = px.pie(df_model, values="total_cost_usd", names="label", hole=0.4)
        fig.update_layout(margin=dict(t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data yet.")

# ── Token breakdown ───────────────────────────────────────────────────────────
st.subheader("Token Usage by Model")
if by_model:
    df_model = pd.DataFrame(by_model)
    df_model["label"] = df_model["provider"] + " / " + df_model["model"]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Tokens", x=df_model["label"], y=df_model["total_tokens"]))
    fig.update_layout(xaxis_tickangle=-30, margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)

# ── Raw table ─────────────────────────────────────────────────────────────────
st.subheader("Model Breakdown")
if by_model:
    df = pd.DataFrame(by_model)[["provider", "model", "requests", "total_cost_usd", "total_tokens"]]
    df.columns = ["Provider", "Model", "Requests", "Cost (USD)", "Tokens"]
    st.dataframe(df, use_container_width=True, hide_index=True)
