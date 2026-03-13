"""
pages/2_⚙️_Setup_Guide.py
Step-by-step LinkedIn OAuth setup guide with interactive checklist.
"""

import streamlit as st
import os

st.set_page_config(
    page_title="Setup Guide · Extraction",
    page_icon="⚙️",
    layout="wide",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
*, html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

.step-card {
    background: white;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    padding: 1.4rem 1.75rem;
    margin-bottom: 1rem;
    box-shadow: 0 1px 4px rgba(0,0,0,.05);
}
.step-card h3 { margin-top: 0; color: #0A66C2; font-size: 1.05rem; }
.step-card p, .step-card li { color: #374151; font-size: .9rem; line-height: 1.7; }
.step-num {
    display: inline-block;
    background: #0A66C2;
    color: white;
    width: 28px; height: 28px;
    border-radius: 50%;
    text-align: center;
    line-height: 28px;
    font-weight: 700;
    margin-right: 10px;
    font-size: .9rem;
}
.code-box {
    background: #1e293b;
    color: #e2e8f0;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    font-family: monospace;
    font-size: .85rem;
    line-height: 1.7;
    margin-top: .5rem;
}
.tip {
    background: #fefce8;
    border-left: 4px solid #eab308;
    border-radius: 6px;
    padding: .75rem 1rem;
    font-size: .88rem;
    color: #713f12;
    margin-top: .75rem;
}
</style>
""", unsafe_allow_html=True)

st.title("⚙️ Setup Guide")
st.markdown("Complete these steps to connect the **extraction** app to LinkedIn and deploy it live.")

# ── Progress checklist ────────────────────────────────────────────────────────
st.subheader("📋 Checklist")
col1, col2 = st.columns(2)
with col1:
    c1 = st.checkbox("Created LinkedIn Developer App")
    c2 = st.checkbox("Added OAuth Redirect URI")
    c3 = st.checkbox("Copied Client ID & Secret")
    c4 = st.checkbox("Set environment variables")
with col2:
    c5 = st.checkbox("Pushed code to GitHub")
    c6 = st.checkbox("Deployed to Streamlit Cloud or Railway")
    c7 = st.checkbox("Clicked Connect LinkedIn in sidebar")
    c8 = st.checkbox("Fetched first live posts ✅")

done = sum([c1,c2,c3,c4,c5,c6,c7,c8])
st.progress(done / 8, text=f"{done}/8 steps complete")

st.markdown("---")

# ── Steps ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="step-card">
  <h3><span class="step-num">1</span> Create a LinkedIn Developer App</h3>
  <ol>
    <li>Go to <a href="https://www.linkedin.com/developers/apps" target="_blank">linkedin.com/developers/apps</a></li>
    <li>Click <strong>Create App</strong></li>
    <li>Fill in: App Name <code>extraction</code>, your LinkedIn company page (<a href="https://www.linkedin.com/company/adyadotai/" target="_blank">Adya AI</a>), logo</li>
    <li>Click <strong>Create App</strong></li>
  </ol>
</div>

<div class="step-card">
  <h3><span class="step-num">2</span> Configure OAuth 2.0 Redirect URL</h3>
  <ol>
    <li>In your app dashboard → <strong>Auth</strong> tab</li>
    <li>Under <em>OAuth 2.0 settings</em>, click ✏️ next to Redirect URLs</li>
    <li>Add your app URL:
      <ul>
        <li>Local dev: <code>http://localhost:8501</code></li>
        <li>Streamlit Cloud: <code>https://YOUR-APP.streamlit.app</code></li>
        <li>Railway: <code>https://YOUR-APP.up.railway.app</code></li>
      </ul>
    </li>
    <li>Save changes</li>
  </ol>
  <div class="tip">⚠️ The redirect URL must <strong>exactly match</strong> what you set in <code>LINKEDIN_REDIRECT_URI</code>. Even a trailing slash difference will cause an OAuth error.</div>
</div>

<div class="step-card">
  <h3><span class="step-num">3</span> Add LinkedIn Products / Scopes</h3>
  <ol>
    <li>In your app → <strong>Products</strong> tab</li>
    <li>Request access to: <strong>Sign In with LinkedIn using OpenID Connect</strong></li>
    <li>Request access to: <strong>Share on LinkedIn</strong></li>
    <li>Optional (for company posts): <strong>Marketing Developer Platform</strong></li>
  </ol>
</div>

<div class="step-card">
  <h3><span class="step-num">4</span> Copy Your Credentials</h3>
  <p>From the <strong>Auth</strong> tab, copy:</p>
  <ul>
    <li><strong>Client ID</strong> — public identifier</li>
    <li><strong>Client Secret</strong> — keep this secret, never commit to git</li>
  </ul>
</div>
""", unsafe_allow_html=True)

# ── Env vars section ──────────────────────────────────────────────────────────
st.markdown("""
<div class="step-card">
  <h3><span class="step-num">5</span> Set Environment Variables</h3>
  <p><strong>Local development</strong> — create a <code>.env</code> file:</p>
  <div class="code-box">
LINKEDIN_CLIENT_ID=your_client_id_here<br>
LINKEDIN_CLIENT_SECRET=your_client_secret_here<br>
LINKEDIN_REDIRECT_URI=http://localhost:8501
  </div>
  <br>
  <p><strong>Streamlit Cloud</strong> — App Settings → Secrets:</p>
  <div class="code-box">
LINKEDIN_CLIENT_ID     = "your_client_id_here"<br>
LINKEDIN_CLIENT_SECRET = "your_client_secret_here"<br>
LINKEDIN_REDIRECT_URI  = "https://YOUR-APP.streamlit.app"
  </div>
  <br>
  <p><strong>Railway</strong> — Variables tab:</p>
  <div class="code-box">
LINKEDIN_CLIENT_ID=your_client_id_here<br>
LINKEDIN_CLIENT_SECRET=your_client_secret_here<br>
LINKEDIN_REDIRECT_URI=https://YOUR-APP.up.railway.app<br>
PORT=8501
  </div>
</div>
""", unsafe_allow_html=True)

# ── GitHub + deploy ───────────────────────────────────────────────────────────
st.markdown("""
<div class="step-card">
  <h3><span class="step-num">6</span> Push to GitHub</h3>
  <div class="code-box">
cd extraction<br>
git init<br>
git add .<br>
git commit -m "init: Shayak Mazumder + Adya AI LinkedIn tracker"<br>
git remote add origin https://github.com/YOUR_USERNAME/extraction.git<br>
git push -u origin main
  </div>
  <div class="tip">⚠️ Make sure <code>.gitignore</code> includes <code>.env</code> and <code>.streamlit/secrets.toml</code> — never push secrets to git.</div>
</div>

<div class="step-card">
  <h3><span class="step-num">7</span> Deploy to Streamlit Cloud</h3>
  <ol>
    <li>Go to <a href="https://share.streamlit.io" target="_blank">share.streamlit.io</a> → <strong>New app</strong></li>
    <li>Select your GitHub repo → branch <code>main</code> → file <code>app.py</code></li>
    <li>Click <strong>Advanced settings</strong> → paste your secrets</li>
    <li>Click <strong>Deploy</strong> — live in ~2 minutes 🚀</li>
  </ol>
</div>

<div class="step-card">
  <h3><span class="step-num">8</span> Deploy to Railway (alternative)</h3>
  <ol>
    <li>Go to <a href="https://railway.app" target="_blank">railway.app</a> → <strong>New Project → Deploy from GitHub repo</strong></li>
    <li>Select the <code>extraction</code> repo</li>
    <li>Go to <strong>Variables</strong> tab → add all env vars from Step 5</li>
    <li>Railway auto-detects the <code>Dockerfile</code> — no extra config needed</li>
    <li>Your app is live at <code>https://YOUR-APP.up.railway.app</code></li>
  </ol>
</div>
""", unsafe_allow_html=True)

st.markdown("---")

# ── Live credential check ─────────────────────────────────────────────────────
st.subheader("🔍 Live Credential Check")

def _secret(key):
    try:
        return st.secrets.get(key, os.getenv(key, ""))
    except Exception:
        return os.getenv(key, "")

checks = {
    "LINKEDIN_CLIENT_ID":     _secret("LINKEDIN_CLIENT_ID"),
    "LINKEDIN_CLIENT_SECRET": _secret("LINKEDIN_CLIENT_SECRET"),
    "LINKEDIN_REDIRECT_URI":  _secret("LINKEDIN_REDIRECT_URI"),
    "LINKEDIN_ACCESS_TOKEN":  _secret("LINKEDIN_ACCESS_TOKEN"),
}

for key, val in checks.items():
    if val:
        masked = val[:6] + "…" + val[-3:] if len(val) > 10 else "***"
        st.success(f"✅ `{key}` = `{masked}`")
    else:
        st.error(f"❌ `{key}` — not set")