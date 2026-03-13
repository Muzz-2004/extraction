"""
app.py  –  LinkedIn Mention Tracker
Primary auth: LinkedIn OAuth 2.0
Feed mode:    Combined (your name + Adya AI in one unified feed)
Deploy:       Streamlit Cloud  /  Railway (Dockerfile included)
"""

import os
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

from src.fetcher   import LinkedInFetcher, LinkedInOAuthHelper
from src.analyzer  import PostAnalyzer
from src.exporter  import export_to_csv, export_to_excel

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="LinkedIn Mention Tracker · Adya AI",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
*, html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

.header {
    background: linear-gradient(135deg, #0A66C2 0%, #0057a3 100%);
    padding: 2rem 2.5rem;
    border-radius: 16px;
    color: white;
    margin-bottom: 1.75rem;
}
.header h1  { margin: 0; font-size: 1.9rem; font-weight: 700; }
.header p   { margin: .5rem 0 0; opacity: .85; font-size: .95rem; }

.metric-card {
    background: white;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    padding: 1.2rem 1.4rem;
    text-align: center;
    box-shadow: 0 1px 4px rgba(0,0,0,.06);
}
.metric-card .val   { font-size: 2rem; font-weight: 700; color: #0A66C2; }
.metric-card .label { font-size: .82rem; color: #6b7280; margin-top: 2px; }

.post-card {
    background: white;
    border: 1px solid #e5e7eb;
    border-left: 4px solid #0A66C2;
    border-radius: 10px;
    padding: 1.2rem 1.5rem;
    margin-bottom: .9rem;
    box-shadow: 0 1px 3px rgba(0,0,0,.05);
}
.post-card .author  { font-weight: 600; color: #111; font-size: .95rem; }
.post-card .dt      { color: #9ca3af; font-size: .8rem; margin-top: 2px; }
.post-card .body    { color: #374151; font-size: .88rem; margin-top: .7rem; line-height: 1.65; }
.post-card .tags    { margin-top: .5rem; }
.post-card .tag     { display:inline-block; background:#EBF5FB; color:#0A66C2;
                      font-size:.76rem; padding:2px 10px; border-radius:20px; margin-right:5px; }
.post-card .tag.adya{ background:#FEF3C7; color:#92400E; }
.post-card .stats   { color:#6b7280; font-size:.8rem; margin-top:.55rem; }

.oauth-box {
    background: #f0f7ff;
    border: 1px solid #bfdbfe;
    border-radius: 12px;
    padding: 1.5rem 2rem;
    margin: 1rem 0;
}
.oauth-box h3 { color: #1e40af; margin-top: 0; }
.oauth-box ol { color: #374151; font-size: .9rem; line-height: 1.8; }

.stButton>button { border-radius: 8px; font-weight: 600; }
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="header">
  <h1>🔍 LinkedIn Mention Tracker</h1>
  <p>Track every LinkedIn post mentioning <strong>you</strong> and <strong>Adya AI</strong>
     — combined in one feed, last 6 months.</p>
</div>
""", unsafe_allow_html=True)

# ── Read secrets (Streamlit Cloud or Railway env vars) ────────────────────────
def _secret(key: str, default: str = "") -> str:
    """Tries st.secrets first, then os.environ."""
    try:
        return st.secrets.get(key, os.getenv(key, default))
    except Exception:
        return os.getenv(key, default)

CLIENT_ID     = _secret("LINKEDIN_CLIENT_ID")
CLIENT_SECRET = _secret("LINKEDIN_CLIENT_SECRET")
REDIRECT_URI  = _secret("LINKEDIN_REDIRECT_URI", "http://localhost:8501")

# ── OAuth state ───────────────────────────────────────────────────────────────
if "access_token" not in st.session_state:
    st.session_state["access_token"]  = _secret("LINKEDIN_ACCESS_TOKEN")
if "posts_loaded" not in st.session_state:
    st.session_state["posts_loaded"]  = False
if "posts" not in st.session_state:
    st.session_state["posts"]         = []

# Handle OAuth callback code in URL query params
params = st.query_params
if "code" in params and not st.session_state["access_token"]:
    try:
        helper = LinkedInOAuthHelper(CLIENT_ID, CLIENT_SECRET, REDIRECT_URI)
        token_data = helper.exchange_code(params["code"])
        st.session_state["access_token"] = token_data.get("access_token", "")
        st.query_params.clear()
        st.success("✅ LinkedIn connected! Click **Fetch Posts** to load your mentions.")
        st.rerun()
    except Exception as e:
        st.error(f"OAuth error: {e}")

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/c/ca/LinkedIn_logo_initials.png", width=44)
    st.title("Settings")

    # ── Auth status ───────────────────────────────────────────────────────────
    st.subheader("🔐 LinkedIn Authentication")

    if st.session_state["access_token"]:
        st.success("✅ Connected via OAuth")
        if st.button("Disconnect", use_container_width=True):
            st.session_state["access_token"] = ""
            st.session_state["posts_loaded"]  = False
            st.session_state["posts"]          = []
            st.rerun()
    else:
        # Manual token paste
        manual_token = st.text_input("Paste Access Token (optional)", type="password")
        if manual_token:
            st.session_state["access_token"] = manual_token

        # OAuth button (only shown if client credentials configured)
        if CLIENT_ID and CLIENT_SECRET:
            helper    = LinkedInOAuthHelper(CLIENT_ID, CLIENT_SECRET, REDIRECT_URI)
            auth_url  = helper.get_auth_url()
            st.markdown(f'<a href="{auth_url}" target="_self">'
                        f'<button style="width:100%;padding:10px;background:#0A66C2;color:white;'
                        f'border:none;border-radius:8px;font-weight:600;cursor:pointer;font-size:.9rem;">'
                        f'🔗 Connect LinkedIn</button></a>', unsafe_allow_html=True)
        else:
            st.info("Set `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET` to enable OAuth login.")

        st.caption("Or use **Demo Mode** below to preview with sample data.")

    # ── Demo toggle ───────────────────────────────────────────────────────────
    demo_mode = st.toggle("🎭 Demo Mode (mock data)", value=not bool(st.session_state["access_token"]))

    st.divider()

    # ── Search targets ────────────────────────────────────────────────────────
    st.subheader("🎯 What to Track")
    your_name    = st.text_input("Your Name", placeholder="e.g. Priya Sharma")
    company_name = st.text_input("Company / Brand", value="Adya AI")
    extra_terms  = st.text_input("Extra keywords (comma-separated)", placeholder="e.g. AI automation")

    st.subheader("📅 Date Range")
    months_back  = st.slider("Months back", 1, 6, 6)

    st.subheader("🔧 Filters")
    min_likes    = st.number_input("Min. Likes", 0, 10000, 0)
    sort_by      = st.selectbox("Sort By",
                                ["Date (newest)", "Likes", "Comments", "Shares"])

    fetch_btn = st.button("🚀 Fetch Posts", use_container_width=True, type="primary")

# ── Fetch ─────────────────────────────────────────────────────────────────────
if fetch_btn:
    cfg = {
        "auth_method":  "Demo / Mock Data" if demo_mode else "LinkedIn OAuth",
        "access_token": st.session_state.get("access_token", ""),
        "your_name":    your_name,
        "company_name": company_name,
        "extra_terms":  [t.strip() for t in extra_terms.split(",") if t.strip()],
        "months_back":  months_back,
    }

    with st.spinner("Fetching LinkedIn posts…"):
        try:
            raw      = LinkedInFetcher(cfg).fetch()
            analyzed = PostAnalyzer(raw, cfg).filter(
                min_likes=min_likes,
                sort_by=sort_by,
            )
            st.session_state["posts"]       = analyzed
            st.session_state["posts_loaded"] = True
            st.session_state["cfg"]          = cfg
        except Exception as e:
            st.error(f"Error fetching posts: {e}")

# ── Display ───────────────────────────────────────────────────────────────────
posts = st.session_state.get("posts", [])
cfg   = st.session_state.get("cfg", {})

if posts:
    total       = len(posts)
    name_hits   = sum(1 for p in posts if p.get("mentions_you"))
    adya_hits   = sum(1 for p in posts if p.get("mentions_adya"))
    both_hits   = sum(1 for p in posts if p.get("mentions_you") and p.get("mentions_adya"))
    total_likes = sum(p.get("likes", 0) for p in posts)

    # Metrics
    c1, c2, c3, c4, c5 = st.columns(5)
    for col, val, label in [
        (c1, total,       "Total Posts"),
        (c2, name_hits,   f"Mention {cfg.get('your_name','You') or 'You'}"),
        (c3, adya_hits,   "Mention Adya AI"),
        (c4, both_hits,   "Mention Both"),
        (c5, f"{total_likes:,}", "Total Likes"),
    ]:
        with col:
            st.markdown(
                f'<div class="metric-card"><div class="val">{val}</div>'
                f'<div class="label">{label}</div></div>',
                unsafe_allow_html=True,
            )

    st.markdown("---")

    # Tabs
    tab1, tab2, tab3 = st.tabs(["📋 Combined Feed", "📊 Analytics", "⬇️ Export"])

    # ── Feed ──────────────────────────────────────────────────────────────────
    with tab1:
        date_from = datetime.now() - timedelta(days=30 * cfg.get("months_back", 6))
        st.markdown(f"**{total} posts** from {date_from.strftime('%b %d, %Y')} → today &nbsp;·&nbsp; "
                    f"sorted by **{sort_by}**")

        for post in posts:
            name_label = cfg.get("your_name") or "You"
            adya_label = cfg.get("company_name") or "Adya AI"

            tags = ""
            if post.get("mentions_you"):
                tags += f'<span class="tag">👤 {name_label}</span>'
            if post.get("mentions_adya"):
                tags += f'<span class="tag adya">🤖 {adya_label}</span>'

            view_link = (f'&nbsp;|&nbsp;<a href="{post["url"]}" target="_blank" '
                         f'style="color:#0A66C2;">View ↗</a>'
                         if post.get("url") else "")

            sentiment_icon = {"Positive": "😊", "Negative": "😟", "Neutral": "😐"}.get(
                post.get("sentiment", "Neutral"), "😐")

            body = post.get("text", "")
            if len(body) > 420:
                body = body[:420] + "…"

            st.markdown(f"""
            <div class="post-card">
              <div class="author">{post.get('author','Unknown')}</div>
              <div class="dt">🕒 {post.get('date','')} &nbsp;·&nbsp; {sentiment_icon} {post.get('sentiment','Neutral')}</div>
              <div class="body">{body}</div>
              <div class="tags">{tags}</div>
              <div class="stats">
                👍 {post.get('likes',0):,} &nbsp;|&nbsp;
                💬 {post.get('comments',0):,} &nbsp;|&nbsp;
                🔁 {post.get('shares',0):,}
                {view_link}
              </div>
            </div>
            """, unsafe_allow_html=True)

    # ── Analytics ─────────────────────────────────────────────────────────────
    with tab2:
        df = pd.DataFrame(posts)
        if not df.empty:
            # Monthly trend
            st.subheader("📈 Posts Per Month")
            df["date_parsed"] = pd.to_datetime(df["date"], errors="coerce")
            df["month"]       = df["date_parsed"].dt.to_period("M").astype(str)
            monthly           = df.groupby("month").size().reset_index(name="Posts")
            st.bar_chart(monthly.set_index("month")["Posts"])

            col1, col2 = st.columns(2)

            with col1:
                st.subheader("👥 Top Authors")
                top = df["author"].value_counts().head(10).reset_index()
                top.columns = ["Author", "Posts"]
                st.dataframe(top, use_container_width=True, hide_index=True)

            with col2:
                st.subheader("😊 Sentiment Breakdown")
                sent = df["sentiment"].value_counts().reset_index()
                sent.columns = ["Sentiment", "Count"]
                st.dataframe(sent, use_container_width=True, hide_index=True)

            st.subheader("📊 Engagement Summary")
            st.dataframe(
                df[["likes", "comments", "shares"]].describe().round(1),
                use_container_width=True,
            )

            st.subheader("🏆 Top Posts by Likes")
            top_posts = df.nlargest(5, "likes")[["date", "author", "likes", "comments", "text"]]
            top_posts["text"] = top_posts["text"].str[:80] + "…"
            st.dataframe(top_posts, use_container_width=True, hide_index=True)

    # ── Export ────────────────────────────────────────────────────────────────
    with tab3:
        st.subheader("⬇️ Download Your Data")
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "⬇️ CSV",
                data=export_to_csv(posts),
                file_name=f"linkedin_mentions_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with c2:
            st.download_button(
                "⬇️ Excel",
                data=export_to_excel(posts),
                file_name=f"linkedin_mentions_{datetime.now().strftime('%Y%m%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        st.subheader("Preview (first 50 rows)")
        preview_cols = ["date", "author", "likes", "comments", "shares",
                        "mentions_you", "mentions_adya", "sentiment", "text"]
        st.dataframe(pd.DataFrame(posts)[preview_cols].head(50),
                     use_container_width=True, hide_index=True)

elif st.session_state.get("posts_loaded"):
    st.warning("No posts matched your filters. Try widening the date range or removing the likes filter.")

else:
    # ── Getting started ───────────────────────────────────────────────────────
    st.markdown("""
    <div class="oauth-box">
      <h3>🚀 Getting Started</h3>
      <ol>
        <li>Create a <strong>LinkedIn Developer App</strong> at
            <a href="https://www.linkedin.com/developers/apps" target="_blank">linkedin.com/developers</a></li>
        <li>Add the OAuth 2.0 redirect URL: <code>https://YOUR-APP-URL/</code></li>
        <li>Set <code>LINKEDIN_CLIENT_ID</code> and <code>LINKEDIN_CLIENT_SECRET</code>
            in your Streamlit / Railway environment variables</li>
        <li>Click <strong>Connect LinkedIn</strong> in the sidebar to authenticate</li>
        <li>Enter your name + keywords, then click <strong>Fetch Posts</strong></li>
      </ol>
      <p style="margin-bottom:0">Or toggle <strong>Demo Mode</strong> in the sidebar to preview with sample data — no credentials needed.</p>
    </div>
    """, unsafe_allow_html=True)

    with st.expander("ℹ️ LinkedIn API limitations & what this app fetches"):
        st.markdown("""
**What you get with standard OAuth scopes:**
- All of your own UGC posts (text, articles, reshares)
- Engagement stats (likes, comments, shares) on your shares

**What requires LinkedIn Marketing Developer Platform (partner access):**
- Posts by *other people* mentioning you or your brand
- Full content search across all members

**Practical tip:** To track external mentions at scale, combine this OAuth app
with a tool like [Mention.com](https://mention.com), [Brand24](https://brand24.com),
or the RapidAPI LinkedIn scraper (toggle the fetcher mode in `src/fetcher.py`).
        """)