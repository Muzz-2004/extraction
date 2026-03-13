"""
pages/3_📊_Analytics.py
Deep analytics on fetched LinkedIn mentions.
"""

import json
import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import datetime

st.set_page_config(
    page_title="Analytics · Extraction",
    page_icon="📊",
    layout="wide",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
*, html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.section { background:white; border:1px solid #e5e7eb; border-radius:12px;
           padding:1.4rem 1.6rem; margin-bottom:1rem;
           box-shadow:0 1px 4px rgba(0,0,0,.05); }
</style>
""", unsafe_allow_html=True)

st.title("📊 Mention Analytics")
st.markdown("Deep-dive into your LinkedIn mention data for **Shayak Mazumder** and **Adya AI**.")

# ── Load data ─────────────────────────────────────────────────────────────────
CACHE = Path("data/posts_cache.json")

posts = st.session_state.get("posts", [])
fetched_at = ""

if not posts and CACHE.exists():
    try:
        data       = json.loads(CACHE.read_text())
        posts      = data.get("posts", [])
        fetched_at = data.get("fetched_at", "")
    except Exception:
        pass

if not posts:
    st.info("No data yet. Go to the **main page** and click **Fetch Live Posts** or **Load from Cache**.")
    st.stop()

df = pd.DataFrame(posts)
df["date_parsed"] = pd.to_datetime(df["date"], errors="coerce")
df["month"]       = df["date_parsed"].dt.to_period("M").astype(str)
df["week"]        = df["date_parsed"].dt.to_period("W").astype(str)

if fetched_at:
    st.caption(f"Data fetched: {fetched_at[:16].replace('T',' ')} · {len(posts)} total posts")

st.markdown("---")

# ── Top metrics ───────────────────────────────────────────────────────────────
c1, c2, c3, c4, c5, c6 = st.columns(6)
metrics = [
    ("Total Posts",     len(df)),
    ("Mention Shayak",  df.get("mentions_you",  pd.Series(dtype=bool)).sum()),
    ("Mention Adya AI", df.get("mentions_adya", pd.Series(dtype=bool)).sum()),
    ("Total Likes",     f"{df['likes'].sum():,}"    if "likes"    in df else 0),
    ("Total Comments",  f"{df['comments'].sum():,}" if "comments" in df else 0),
    ("Avg Likes/Post",  f"{df['likes'].mean():.1f}" if "likes"    in df else 0),
]
for col, (label, val) in zip([c1,c2,c3,c4,c5,c6], metrics):
    col.metric(label, val)

st.markdown("---")

col_l, col_r = st.columns(2)

with col_l:
    st.subheader("📅 Posts Per Month")
    monthly = df.groupby("month").size().reset_index(name="Posts")
    st.bar_chart(monthly.set_index("month"))

with col_r:
    st.subheader("📈 Cumulative Posts Over Time")
    monthly["Cumulative"] = monthly["Posts"].cumsum()
    st.line_chart(monthly.set_index("month")["Cumulative"])

st.markdown("---")
col_l2, col_r2 = st.columns(2)

with col_l2:
    st.subheader("😊 Sentiment Breakdown")
    if "sentiment" in df.columns:
        sent = df["sentiment"].value_counts()
        st.bar_chart(sent)
    else:
        st.info("Sentiment data not available.")

with col_r2:
    st.subheader("🏷️ Mention Type Breakdown")
    breakdown = {
        "Shayak only":  int(((df.get("mentions_you", False)) & ~(df.get("mentions_adya", False))).sum()),
        "Adya AI only": int((~(df.get("mentions_you", False)) & (df.get("mentions_adya", False))).sum()),
        "Both":         int(((df.get("mentions_you", False)) & (df.get("mentions_adya", False))).sum()),
    }
    st.bar_chart(pd.Series(breakdown))

st.markdown("---")

# ── Top posts ─────────────────────────────────────────────────────────────────
st.subheader("🏆 Top 10 Posts by Engagement")
if "likes" in df.columns:
    df["engagement"] = df["likes"] + df["comments"].fillna(0) + df["shares"].fillna(0)
    top = df.nlargest(10, "engagement")[["date", "author", "likes", "comments", "shares", "text"]]
    top["text"] = top["text"].str[:100] + "…"
    top.columns = ["Date", "Author", "Likes", "Comments", "Shares", "Post"]
    st.dataframe(top, use_container_width=True, hide_index=True)

st.markdown("---")

# ── Author leaderboard ────────────────────────────────────────────────────────
st.subheader("👥 Top Authors Mentioning You")
if "author" in df.columns:
    author_stats = (
        df.groupby("author")
          .agg(posts=("text","count"),
               likes=("likes","sum"),
               comments=("comments","sum"))
          .sort_values("posts", ascending=False)
          .head(15)
          .reset_index()
    )
    author_stats.columns = ["Author", "Posts", "Total Likes", "Total Comments"]
    st.dataframe(author_stats, use_container_width=True, hide_index=True)

st.markdown("---")

# ── Raw data ──────────────────────────────────────────────────────────────────
with st.expander("🗂️ Raw data table"):
    st.dataframe(df, use_container_width=True, hide_index=True)