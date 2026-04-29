import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta, date
import os

API_BASE = os.getenv("API_BASE", "http://localhost:8000")

st.set_page_config(page_title="LLM Cost Metrics", page_icon="💰", layout="wide")

# ── Session state ─────────────────────────────────────────────────────────────
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False
if "test_mode" not in st.session_state:
    st.session_state.test_mode = False

dark = st.session_state.dark_mode

# ── Theme tokens ──────────────────────────────────────────────────────────────
if dark:
    BG, SB, CARD, TEXT = "#0e1117", "#161c2d", "#1a2035", "#e8edf5"
    MUTED, BORDER, INP  = "#8899bb", "#2d3a55", "#1e2840"
else:
    BG, SB, CARD, TEXT = "#f8f9fb", "#f0f2f6", "#ffffff", "#1a202c"
    MUTED, BORDER, INP  = "#718096", "#e2e8f0", "#ffffff"

ACCENT       = "#7c6df0"
chart_tmpl   = "plotly_dark" if dark else "plotly_white"
transparent  = dict(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")

# ── CSS injection ─────────────────────────────────────────────────────────────
st.markdown(f"""
<style>
  /* ── Top decoration strip + header toolbar ── */
  [data-testid="stDecoration"] {{ background: {BG} !important; }}
  header[data-testid="stHeader"] {{
      background: {BG} !important;
      border-bottom: 1px solid {BORDER} !important;
  }}
  header[data-testid="stHeader"] * {{ color: {TEXT} !important; fill: {TEXT} !important; }}

  /* ── App + main content ── */
  .stApp {{ background-color: {BG} !important; }}
  [data-testid="stAppViewContainer"],
  [data-testid="stMain"],
  .main,
  .block-container {{ background-color: {BG} !important; }}

  /* ── Sidebar ── */
  section[data-testid="stSidebar"],
  section[data-testid="stSidebar"] > div:first-child {{
      background-color: {SB} !important;
  }}
  section[data-testid="stSidebar"] * {{ color: {TEXT} !important; }}

  /* ── Base text ── */
  body, p, span, div, label {{ color: {TEXT}; }}
  h1, h2, h3, h4 {{ color: {TEXT} !important; }}
  small, .stCaption, [data-testid="stCaptionContainer"] * {{ color: {MUTED} !important; }}

  /* ── All inputs (generic — works regardless of Streamlit's wrapper class) ── */
  input, input[type="text"], input[type="number"], input[type="date"] {{
      background-color: {INP} !important;
      color: {TEXT} !important;
      border-color: {BORDER} !important;
  }}
  textarea {{
      background-color: {INP} !important;
      color: {TEXT} !important;
      border-color: {BORDER} !important;
  }}

  /* ── Number-input step buttons (+/−) ── */
  button[data-testid="stNumberInputStepDown"],
  button[data-testid="stNumberInputStepUp"],
  [data-testid="stNumberInput"] button {{
      background-color: {INP} !important;
      color: {TEXT} !important;
      border-color: {BORDER} !important;
  }}

  /* ── Selectbox ── */
  .stSelectbox [data-baseweb="select"] > div {{
      background-color: {INP} !important;
      border-color: {BORDER} !important;
  }}
  .stSelectbox [data-baseweb="select"] span,
  .stSelectbox [data-baseweb="select"] input {{ color: {TEXT} !important; }}
  [data-baseweb="popover"] [role="listbox"],
  [data-baseweb="menu"] {{ background-color: {INP} !important; }}
  [data-baseweb="option"] {{ background-color: {INP} !important; color: {TEXT} !important; }}
  [data-baseweb="option"]:hover {{ background-color: {BORDER} !important; }}

  /* ── All generic buttons (secondary / icon) ── */
  button[kind="secondary"],
  button[kind="icon"],
  [data-testid="baseButton-secondary"] {{
      background-color: {INP} !important;
      color: {TEXT} !important;
      border-color: {BORDER} !important;
  }}

  /* ── Form submit button ── */
  .stFormSubmitButton > button,
  button[kind="primaryFormSubmit"],
  [data-testid="baseButton-primaryFormSubmit"] {{
      background-color: {ACCENT} !important;
      color: #ffffff !important;
      border: none !important;
  }}

  /* ── Toggle ── */
  [data-testid="stToggle"] > label > div {{ color: {TEXT} !important; }}

  /* ── Form container ── */
  [data-testid="stForm"] {{
      background: {CARD} !important;
      border: 1px solid {BORDER} !important;
      border-radius: 10px !important;
      padding: 16px !important;
  }}

  /* ── Custom HTML table scrollbar ── */
  div[style*="border-radius:10px"] {{ scrollbar-width: thin; }}

  /* ── Divider ── */
  hr {{ border-color: {BORDER} !important; opacity: 0.6; }}

  /* ── Scrollbar ── */
  ::-webkit-scrollbar {{ width: 6px; background: {BG}; }}
  ::-webkit-scrollbar-thumb {{ background: {BORDER}; border-radius: 3px; }}
</style>
""", unsafe_allow_html=True)


# ── Custom HTML table (replaces st.dataframe — fully theme-aware) ─────────────
def html_table(df: pd.DataFrame) -> str:
    th = (f"background:{CARD};color:{MUTED};font-size:11px;font-weight:700;"
          f"text-transform:uppercase;letter-spacing:.6px;"
          f"border-bottom:2px solid {BORDER};padding:11px 14px;text-align:left;white-space:nowrap")
    def td(i):
        bg = CARD if i % 2 else BG
        return (f"background:{bg};color:{TEXT};border-bottom:1px solid {BORDER};"
                f"padding:10px 14px;font-size:13px")

    headers = "".join(f'<th style="{th}">{c}</th>' for c in df.columns)
    rows = "".join(
        "<tr>" + "".join(f'<td style="{td(i)}">{v}</td>' for v in row) + "</tr>"
        for i, (_, row) in enumerate(df.iterrows())
    )
    return (f'<div style="border-radius:10px;overflow:auto;border:1px solid {BORDER};margin-top:8px">'
            f'<table style="width:100%;border-collapse:collapse">'
            f'<thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table></div>')


# ── Custom KPI card (replaces st.metric — immune to Streamlit CSS conflicts) ──
def kpi_card(label: str, value: str) -> str:
    return f"""
    <div style="background:{CARD};border:1px solid {BORDER};border-radius:12px;
                padding:20px 24px;height:100%">
      <div style="color:{MUTED};font-size:12px;font-weight:600;
                  text-transform:uppercase;letter-spacing:.6px;margin-bottom:10px">
        {label}
      </div>
      <div style="color:{TEXT};font-size:26px;font-weight:700;line-height:1.2">
        {value}
      </div>
    </div>"""


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.session_state.test_mode = st.toggle(
        "Test Mode", value=st.session_state.test_mode,
        help="Show event-logging form (hidden in Prod mode)",
    )
    st.caption("🚀 Prod mode" if not st.session_state.test_mode else "🧪 Test mode — log form visible")

    if st.session_state.test_mode:
        st.divider()
        st.subheader("Log a test event")
        with st.form("log_form"):
            provider  = st.selectbox("Provider", ["anthropic", "openai", "google", "mistral", "other"])
            log_model = st.text_input("Model", value="claude-sonnet-4-6")
            log_user  = st.text_input("User",  value="alice@example.com")
            in_tok    = st.number_input("Input tokens",  min_value=0,   value=1000)
            out_tok   = st.number_input("Output tokens", min_value=0,   value=500)
            cost      = st.number_input("Cost (USD)",    min_value=0.0, value=0.003, format="%.6f")
            latency   = st.number_input("Latency (ms)",  min_value=0,   value=800)
            if st.form_submit_button("Log", use_container_width=True):
                resp = requests.post(f"{API_BASE}/metrics/", json={
                    "provider": provider,   "model": log_model,
                    "input_tokens": in_tok, "output_tokens": out_tok,
                    "cost_usd": cost,       "latency_ms": latency,
                    "user": log_user or None,
                })
                st.success("Logged!") if resp.ok else st.error(resp.text)


# ── Header: logo + title + dark-mode toggle ───────────────────────────────────
logo_col, title_col, _, toggle_col = st.columns([1, 6, 5, 2])

with logo_col:
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,#667eea,#764ba2);
                border-radius:14px;width:58px;height:58px;margin-top:4px;
                display:flex;align-items:center;justify-content:center;
                font-size:28px;box-shadow:0 4px 16px rgba(102,126,234,.4)">
      💰
    </div>""", unsafe_allow_html=True)

with title_col:
    st.markdown(
        f"<h1 style='margin:0;padding-top:10px;color:{TEXT}'>LLM Cost Metrics</h1>",
        unsafe_allow_html=True,
    )

with toggle_col:
    st.markdown("<div style='padding-top:18px'>", unsafe_allow_html=True)
    new_dark = st.toggle("🌙 Dark", value=dark)
    st.markdown("</div>", unsafe_allow_html=True)
    if new_dark != dark:
        st.session_state.dark_mode = new_dark
        st.rerun()

st.divider()

# ── Global date filter ────────────────────────────────────────────────────────
d1, d2, _ = st.columns([2, 2, 8])
with d1:
    from_date = st.date_input("From", value=date.today() - timedelta(days=30), key="gfrom")
with d2:
    to_date = st.date_input("To", value=date.today(), key="gto")

start_dt = datetime.combine(from_date, datetime.min.time())
end_dt   = datetime.combine(to_date,   datetime.max.time())
g_params = {"start": start_dt.isoformat(), "end": end_dt.isoformat()}
_gkey    = tuple(sorted(g_params.items()))

st.divider()

# ── Data fetch ────────────────────────────────────────────────────────────────
@st.cache_data(ttl=30)
def fetch(path, params_tuple):
    r = requests.get(f"{API_BASE}{path}", params=dict(params_tuple))
    r.raise_for_status()
    return r.json()

try:
    summary   = fetch("/metrics/summary",  _gkey)
    by_model  = fetch("/metrics/by-model", _gkey)
    daily     = fetch("/metrics/daily",    _gkey)
    all_users = fetch("/metrics/users",    ())
except Exception as e:
    st.error(f"Could not reach API at {API_BASE}: {e}")
    st.stop()

# ── KPI cards ─────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
avg_lat = summary.get("avg_latency_ms")
c1.markdown(kpi_card("Total Cost",   f"${summary['total_cost_usd']:.4f}"), unsafe_allow_html=True)
c2.markdown(kpi_card("Requests",     f"{summary['total_requests']:,}"),     unsafe_allow_html=True)
c3.markdown(kpi_card("Total Tokens", f"{summary['total_input_tokens'] + summary['total_output_tokens']:,}"), unsafe_allow_html=True)
c4.markdown(kpi_card("Avg Latency",  f"{avg_lat:.0f} ms" if avg_lat else "—"), unsafe_allow_html=True)

st.divider()

# ── Charts ────────────────────────────────────────────────────────────────────
# Shared layout kwargs applied to every chart so text/legend colour is always
# explicit and never inherited from the SVG default (which goes invisible on
# transparent dark backgrounds).
chart_layout = dict(
    **transparent,
    font=dict(color=TEXT, size=12),
    legend=dict(font=dict(color=TEXT), bgcolor="rgba(0,0,0,0)"),
)

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Daily Cost")
    if daily:
        df_daily = pd.DataFrame(daily)
        fig = px.bar(df_daily, x="date", y="total_cost_usd",
                     labels={"total_cost_usd": "Cost (USD)", "date": ""},
                     template=chart_tmpl, color_discrete_sequence=[ACCENT])
        fig.update_layout(margin=dict(t=10, b=10), **chart_layout)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data for selected range.")

with col_right:
    st.subheader("Cost by Model")
    if by_model:
        df_m = pd.DataFrame(by_model)
        df_m["label"] = df_m["provider"] + " / " + df_m["model"]
        fig = px.pie(df_m, values="total_cost_usd", names="label",
                     hole=0.42, template=chart_tmpl)
        fig.update_layout(margin=dict(t=10, b=10), **chart_layout)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data for selected range.")

st.subheader("Token Usage by Model")
if by_model:
    df_m = pd.DataFrame(by_model)
    df_m["label"] = df_m["provider"] + " / " + df_m["model"]
    fig = go.Figure([go.Bar(
        name="Tokens", x=df_m["label"], y=df_m["total_tokens"],
        marker_color=ACCENT,
    )])
    fig.update_layout(xaxis_tickangle=-30, margin=dict(t=10, b=10),
                      template=chart_tmpl, **chart_layout)
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# ── Usage table ───────────────────────────────────────────────────────────────
st.subheader("Usage Breakdown")
all_models = sorted({r["model"] for r in by_model}) if by_model else []

tf1, tf2 = st.columns([2, 2])
with tf1:
    selected_user  = st.selectbox("User",  ["All (Top 10)"] + all_users)
with tf2:
    selected_model = st.selectbox("Model", ["All"] + all_models)

tbl_params = dict(g_params)
if selected_user  != "All (Top 10)": tbl_params["user"]  = selected_user
if selected_model != "All":          tbl_params["model"] = selected_model

try:
    table_data = fetch("/metrics/table", tuple(sorted(tbl_params.items())))
except Exception as e:
    st.error(f"Failed to load table: {e}")
    table_data = []

if table_data:
    df_tbl = pd.DataFrame(table_data).rename(columns={
        "user": "User", "provider": "Provider", "model": "Model",
        "requests": "Requests", "total_cost_usd": "Cost (USD)",
        "total_input_tokens": "Input Tokens",
        "total_output_tokens": "Output Tokens",
        "total_tokens": "Total Tokens",
    })
    df_tbl["Cost (USD)"] = df_tbl["Cost (USD)"].map(lambda x: f"${x:.6f}")
    n = df_tbl["User"].nunique()
    st.caption(
        f"Showing all records for **{selected_user}**" if selected_user != "All (Top 10)"
        else f"Top **{n}** users by cost"
    )
    cols = ["User", "Provider", "Model", "Requests", "Cost (USD)",
            "Input Tokens", "Output Tokens", "Total Tokens"]
    st.markdown(html_table(df_tbl[cols]), unsafe_allow_html=True)
else:
    st.info("No data for the selected filters.")
