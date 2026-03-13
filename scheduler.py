"""
scheduler.py
Standalone script to auto-fetch LinkedIn posts on a schedule
and save them to data/posts_cache.json.

Run manually:    python scheduler.py
Run as cron:     0 8 * * * cd /app && python scheduler.py
Railway cron:    Add a separate Railway cron service pointing to this script.

The Streamlit app reads from the cache automatically when it exists,
so the UI always loads instantly even without a live API call.
"""

import json
import os
import sys
import logging
from datetime import datetime
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).parent))

from src.fetcher  import LinkedInFetcher
from src.analyzer import PostAnalyzer

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level   = logging.INFO,
    format  = "%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("data/scheduler.log", mode="a"),
    ],
)
log = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────────
CACHE_PATH = Path("data/posts_cache.json")

def get_config() -> dict:
    return {
        "auth_method":  "LinkedIn OAuth" if os.getenv("LINKEDIN_ACCESS_TOKEN") else "Demo / Mock Data",
        "access_token": os.getenv("LINKEDIN_ACCESS_TOKEN", ""),
        "your_name":    "Shayak Mazumder",
        "company_name": "Adya AI",
        "extra_terms":  ["adya.ai", "adyadotai"],
        "months_back":  6,
    }

# ── Main ──────────────────────────────────────────────────────────────────────
def run():
    log.info("=== Extraction scheduler started ===")
    cfg = get_config()
    log.info(f"Auth method : {cfg['auth_method']}")
    log.info(f"Targets     : {cfg['your_name']} + {cfg['company_name']}")

    try:
        log.info("Fetching posts from LinkedIn…")
        raw      = LinkedInFetcher(cfg).fetch()
        analyzed = PostAnalyzer(raw, cfg).filter(sort_by="Date (newest)")
        log.info(f"Fetched {len(analyzed)} posts")

        # Save to cache
        CACHE_PATH.parent.mkdir(exist_ok=True)
        cache_data = {
            "fetched_at": datetime.now().isoformat(),
            "count":      len(analyzed),
            "posts":      analyzed,
        }
        CACHE_PATH.write_text(json.dumps(cache_data, indent=2, default=str))
        log.info(f"Cache saved → {CACHE_PATH}")

    except Exception as e:
        log.error(f"Scheduler failed: {e}", exc_info=True)
        sys.exit(1)

    log.info("=== Done ===")

if __name__ == "__main__":
    run()