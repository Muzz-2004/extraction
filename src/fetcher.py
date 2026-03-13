"""
fetcher.py
LinkedIn OAuth 2.0 (3-legged) post fetcher.

Scopes needed in your LinkedIn App:
  - r_liteprofile
  - r_emailaddress
  - w_member_social
  - r_organization_social  (for company page posts, if available)

LinkedIn v2 API note:
  The public /ugcPosts and /shares endpoints return YOUR OWN posts only.
  To fetch MENTIONS by others requires LinkedIn Marketing Developer Platform
  partner access. This fetcher fetches your own posts + shares and applies
  keyword filtering. Falls back to mock data when no token present.
"""

import time
import random
import urllib.parse
import requests
from datetime import datetime, timedelta
from typing import List, Dict, Any


LI_AUTH_URL  = "https://www.linkedin.com/oauth/v2/authorization"

# ── Target profiles ───────────────────────────────────────────────────────────
SHAYAK_PROFILE_URL  = "https://www.linkedin.com/in/smhaaz/"
ADYA_COMPANY_URL    = "https://www.linkedin.com/company/adyadotai/"
TARGET_PERSON_SLUG  = "smhaaz"
TARGET_COMPANY_SLUG = "adyadotai"
LI_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
LI_API_BASE  = "https://api.linkedin.com/v2"

# ── RapidAPI ──────────────────────────────────────────────────────────────────
RAPIDAPI_HOST        = "linkedin-data-scraper.p.rapidapi.com"
RAPIDAPI_SEARCH_URL  = f"https://{RAPIDAPI_HOST}/search_posts"
RAPIDAPI_PROFILE_URL = f"https://{RAPIDAPI_HOST}/profile_posts"
RAPIDAPI_COMPANY_URL = f"https://{RAPIDAPI_HOST}/company_updates"

SCOPES = [
    "r_liteprofile",
    "r_emailaddress",
    "w_member_social",
    "r_organization_social",
]


class LinkedInOAuthHelper:
    """Generates the authorization URL and exchanges the auth code for tokens."""

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self.client_id     = client_id
        self.client_secret = client_secret
        self.redirect_uri  = redirect_uri

    def get_auth_url(self, state: str = "linkedin_oauth") -> str:
        params = {
            "response_type": "code",
            "client_id":     self.client_id,
            "redirect_uri":  self.redirect_uri,
            "state":         state,
            "scope":         " ".join(SCOPES),
        }
        return f"{LI_AUTH_URL}?{urllib.parse.urlencode(params)}"

    def exchange_code(self, code: str) -> Dict[str, Any]:
        resp = requests.post(LI_TOKEN_URL, data={
            "grant_type":    "authorization_code",
            "code":          code,
            "redirect_uri":  self.redirect_uri,
            "client_id":     self.client_id,
            "client_secret": self.client_secret,
        }, timeout=15)
        resp.raise_for_status()
        return resp.json()

    def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        resp = requests.post(LI_TOKEN_URL, data={
            "grant_type":    "refresh_token",
            "refresh_token": refresh_token,
            "client_id":     self.client_id,
            "client_secret": self.client_secret,
        }, timeout=15)
        resp.raise_for_status()
        return resp.json()


class LinkedInFetcher:
    """Fetches and normalises LinkedIn posts via OAuth access token."""

    def __init__(self, config: Dict[str, Any]):
        self.config      = config
        self.auth_method = config.get("auth_method", "Demo / Mock Data")
        self.keywords    = self._build_keywords()
        self._session    = None
        self._me_urn     = None

    # ── Entry point ───────────────────────────────────────────────────────────

    def fetch(self) -> List[Dict[str, Any]]:
        if self.auth_method == "RapidAPI" and self.config.get("rapidapi_key"):
            return self._fetch_rapidapi()
        if self.auth_method == "LinkedIn OAuth" and self.config.get("access_token"):
            return self._fetch_oauth()
        return self._mock_data()

    # ── RapidAPI fetch ───────────────────────────────────────────────────────────

    def _fetch_rapidapi(self) -> List[Dict[str, Any]]:
        """
        Fetches posts mentioning Shayak Mazumder AND Adya AI using RapidAPI.
        Unlike OAuth, this CAN fetch posts by other people — not just your own.

        Calls:
          1. search_posts  — keyword search for "Shayak Mazumder" + "Adya AI"
          2. profile_posts — Shayak's own posts from linkedin.com/in/smhaaz/
          3. company_updates — Adya AI posts from linkedin.com/company/adyadotai/
        """
        key = self.config.get("rapidapi_key", "")
        if not key:
            raise ValueError("RapidAPI key missing. Add RAPIDAPI_KEY to your env vars.")

        headers = {
            "x-rapidapi-host": RAPIDAPI_HOST,
            "x-rapidapi-key":  key,
            "Content-Type":    "application/json",
        }

        all_posts: List[Dict] = []

        # 1) Keyword search — posts by ANYONE mentioning these terms
        for keyword in ["Shayak Mazumder", "Adya AI", "adyadotai", "@smhaaz"]:
            try:
                resp = requests.post(
                    RAPIDAPI_SEARCH_URL,
                    headers=headers,
                    json={
                        "keyword":   keyword,
                        "dateRange": f"past-{self.config.get('months_back', 6)}-months",
                        "count":     50,
                    },
                    timeout=30,
                )
                resp.raise_for_status()
                data  = resp.json()
                posts = data.get("data", data.get("posts", []))
                all_posts.extend([self._normalize_rapidapi(p, keyword) for p in posts])
                time.sleep(0.4)   # be polite to rate limits
            except requests.HTTPError as e:
                print(f"[rapidapi] search_posts '{keyword}' error: {e}")
            except Exception as e:
                print(f"[rapidapi] search_posts '{keyword}' unexpected: {e}")

        # 2) Shayak's own profile posts (linkedin.com/in/smhaaz/)
        try:
            resp = requests.get(
                RAPIDAPI_PROFILE_URL,
                headers=headers,
                params={"profile_url": SHAYAK_PROFILE_URL, "count": 50},
                timeout=30,
            )
            if resp.status_code == 200:
                posts = resp.json().get("data", resp.json().get("posts", []))
                for p in posts:
                    n = self._normalize_rapidapi(p, "profile")
                    n["author"]     = n["author"] or "Shayak Mazumder"
                    n["author_url"] = SHAYAK_PROFILE_URL
                    all_posts.append(n)
        except Exception as e:
            print(f"[rapidapi] profile_posts error: {e}")

        # 3) Adya AI company posts (linkedin.com/company/adyadotai/)
        try:
            resp = requests.get(
                RAPIDAPI_COMPANY_URL,
                headers=headers,
                params={"company_url": ADYA_COMPANY_URL, "count": 50},
                timeout=30,
            )
            if resp.status_code == 200:
                posts = resp.json().get("data", resp.json().get("posts", []))
                for p in posts:
                    n = self._normalize_rapidapi(p, "company")
                    n["author"]     = n["author"] or "Adya AI"
                    n["author_url"] = ADYA_COMPANY_URL
                    all_posts.append(n)
        except Exception as e:
            print(f"[rapidapi] company_updates error: {e}")

        # Deduplicate, filter by date
        all_posts = self._deduplicate(all_posts)
        cutoff    = datetime.now() - timedelta(days=30 * self.config.get("months_back", 6))
        return [p for p in all_posts if self._parse_date(p["date"]) >= cutoff]

    def _normalize_rapidapi(self, raw: Dict, keyword: str) -> Dict:
        """Normalize a RapidAPI post response to our standard schema."""
        # Author — handle nested or flat structures
        author_obj = raw.get("author", {})
        if isinstance(author_obj, dict):
            author_name = author_obj.get("name", raw.get("authorName", "Unknown"))
            author_url  = author_obj.get("url",  raw.get("authorUrl",  ""))
        else:
            author_name = str(author_obj) or raw.get("authorName", "Unknown")
            author_url  = raw.get("authorUrl", "")

        # Date — try multiple field names
        raw_date = (raw.get("postedAt") or raw.get("date") or
                    raw.get("publishedAt") or raw.get("createdAt") or "")

        # Engagement stats
        likes    = int(raw.get("numLikes",    raw.get("likes",    0)) or 0)
        comments = int(raw.get("numComments", raw.get("comments", 0)) or 0)
        shares   = int(raw.get("numShares",   raw.get("shares",   0)) or 0)

        return {
            "id":        raw.get("urn", raw.get("id", raw.get("postUrn", ""))),
            "author":    author_name,
            "author_url": author_url,
            "date":      self._parse_rapidapi_date(raw_date),
            "text":      raw.get("text", raw.get("content", raw.get("commentary", ""))),
            "likes":     likes,
            "comments":  comments,
            "shares":    shares,
            "url":       raw.get("url", raw.get("postUrl", raw.get("shareUrl", ""))),
            "image_url": (raw.get("image", {}) or {}).get("url", "") if isinstance(raw.get("image"), dict) else "",
            "source":    "rapidapi",
            "_keyword":  keyword,
        }

    @staticmethod
    def _parse_rapidapi_date(raw: str) -> str:
        """Convert RapidAPI date strings to YYYY-MM-DD."""
        if not raw:
            return datetime.now().strftime("%Y-%m-%d")
        # ISO format: 2024-10-15T12:00:00.000Z
        for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ",
                    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(raw[:26], fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        # Relative: "2 days ago", "1 month ago"
        raw_lower = raw.lower()
        now = datetime.now()
        try:
            if "hour" in raw_lower or "hr" in raw_lower:
                n = int("".join(filter(str.isdigit, raw_lower)) or 1)
                return (now - timedelta(hours=n)).strftime("%Y-%m-%d")
            if "day" in raw_lower:
                n = int("".join(filter(str.isdigit, raw_lower)) or 1)
                return (now - timedelta(days=n)).strftime("%Y-%m-%d")
            if "week" in raw_lower:
                n = int("".join(filter(str.isdigit, raw_lower)) or 1)
                return (now - timedelta(weeks=n)).strftime("%Y-%m-%d")
            if "month" in raw_lower:
                n = int("".join(filter(str.isdigit, raw_lower)) or 1)
                return (now - timedelta(days=n * 30)).strftime("%Y-%m-%d")
        except Exception:
            pass
        return now.strftime("%Y-%m-%d")

    # ── OAuth fetch ───────────────────────────────────────────────────────────

    def _fetch_oauth(self) -> List[Dict[str, Any]]:
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization":             f"Bearer {self.config['access_token']}",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version":          "202401",
        })

        all_posts: List[Dict] = []

        # Fetch Shayak Mazumder's own UGC posts (linkedin.com/in/smhaaz/)
        try:
            all_posts += self._fetch_own_ugc_posts()
        except Exception as e:
            print(f"[fetcher] ugcPosts error (smhaaz): {e}")

        # Fetch Shayak's own shares
        try:
            all_posts += self._fetch_own_shares()
        except Exception as e:
            print(f"[fetcher] shares error (smhaaz): {e}")

        # Fetch Adya AI company page posts (linkedin.com/company/adyadotai/)
        try:
            all_posts += self._fetch_company_posts()
        except Exception as e:
            print(f"[fetcher] company posts error (adyadotai): {e}")

        all_posts = self._deduplicate(all_posts)
        all_posts = self._keyword_filter(all_posts)

        cutoff = datetime.now() - timedelta(days=30 * self.config.get("months_back", 6))
        return [p for p in all_posts if self._parse_date(p["date"]) >= cutoff]

    def _fetch_company_posts(self) -> List[Dict]:
        """Fetch posts from Adya AI company page (adyadotai)."""
        # Get company URN via vanity name
        resp = self._session.get(
            f"{LI_API_BASE}/organizations",
            params={"q": "vanityName", "vanityName": TARGET_COMPANY_SLUG},
            timeout=15,
        )
        if resp.status_code != 200:
            print(f"[fetcher] Could not resolve company URN for {TARGET_COMPANY_SLUG}")
            return []
        elements = resp.json().get("elements", [])
        if not elements:
            return []
        org_urn = elements[0].get("id", "")
        if not org_urn:
            return []
        org_urn_full = f"urn:li:organization:{org_urn}"

        # Fetch UGC posts authored by the company
        params = {
            "q":       "authors",
            "authors": f"List({org_urn_full})",
            "count":   50,
            "sortBy":  "LAST_MODIFIED",
        }
        resp2 = self._session.get(f"{LI_API_BASE}/ugcPosts", params=params, timeout=30)
        if resp2.status_code != 200:
            return []
        posts = []
        for el in resp2.json().get("elements", []):
            p = self._normalize_ugc(el)
            p["author"]     = "Adya AI"
            p["author_url"] = ADYA_COMPANY_URL
            p["source"]     = "oauth_company"
            posts.append(p)
        return posts

    def _fetch_own_ugc_posts(self) -> List[Dict]:
        me     = self._get_profile_urn()
        params = {
            "q":       "authors",
            "authors": f"List({me})",
            "count":   100,
            "sortBy":  "LAST_MODIFIED",
        }
        resp = self._session.get(f"{LI_API_BASE}/ugcPosts", params=params, timeout=30)
        resp.raise_for_status()
        return [self._normalize_ugc(el) for el in resp.json().get("elements", [])]

    def _fetch_own_shares(self) -> List[Dict]:
        me     = self._get_profile_urn()
        params = {"q": "owners", "owners": f"List({me})", "count": 100}
        resp   = self._session.get(f"{LI_API_BASE}/shares", params=params, timeout=30)
        resp.raise_for_status()
        return [self._normalize_share(el) for el in resp.json().get("elements", [])]

    def _get_profile_urn(self) -> str:
        if not self._me_urn:
            resp = self._session.get(f"{LI_API_BASE}/me", timeout=10)
            resp.raise_for_status()
            self._me_urn = f"urn:li:person:{resp.json()['id']}"
        return self._me_urn

    # ── Normalizers ───────────────────────────────────────────────────────────

    def _normalize_ugc(self, el: Dict) -> Dict:
        content    = (el.get("specificContent", {})
                        .get("com.linkedin.ugc.ShareContent", {}))
        text       = content.get("shareCommentary", {}).get("text", "")
        created_ms = el.get("created", {}).get("time", 0)
        created_dt = datetime.fromtimestamp(created_ms / 1000) if created_ms else datetime.now()
        return {
            "id":        el.get("id", ""),
            "author":    "You",
            "author_url": "",
            "date":      created_dt.strftime("%Y-%m-%d"),
            "text":      text,
            "likes":     0,
            "comments":  0,
            "shares":    0,
            "url":       f"https://www.linkedin.com/feed/update/{el.get('id','')}",
            "image_url": "",
            "source":    "oauth_ugc",
            "_keyword":  "own",
        }

    def _normalize_share(self, el: Dict) -> Dict:
        text       = el.get("text", {}).get("text", "")
        created_ms = el.get("created", {}).get("time", 0)
        created_dt = datetime.fromtimestamp(created_ms / 1000) if created_ms else datetime.now()
        stats      = el.get("totalShareStatistics", {})
        return {
            "id":        el.get("id", ""),
            "author":    "You",
            "author_url": "",
            "date":      created_dt.strftime("%Y-%m-%d"),
            "text":      text,
            "likes":     stats.get("likeCount", 0),
            "comments":  stats.get("commentCount", 0),
            "shares":    stats.get("shareCount", 0),
            "url":       f"https://www.linkedin.com/feed/update/{el.get('id','')}",
            "image_url": "",
            "source":    "oauth_share",
            "_keyword":  "own",
        }

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _build_keywords(self) -> List[str]:
        """
        Always includes Shayak Mazumder name variants + Adya AI as base keywords.
        Adds any extra terms the user specifies.
        """
        # Base keywords — always present
        kws = [
            "shayak mazumder",   # full name
            "shayak",            # first name (common in posts)
            "@smhaaz",           # LinkedIn handle mention
            "adya ai",           # brand name
            "adyadotai",         # company slug / URL mention
            "adya.ai",           # domain mention
        ]
        # User-supplied overrides
        if self.config.get("your_name"):
            kws.append(self.config["your_name"].lower())
        company = (self.config.get("company_name") or "").lower()
        if company and company not in kws:
            kws.append(company)
        for t in self.config.get("extra_terms", []):
            if t and t.lower() not in kws:
                kws.append(t.lower())
        return list(dict.fromkeys(kws))  # deduplicate, preserve order

    def _keyword_filter(self, posts: List[Dict]) -> List[Dict]:
        if not self.keywords:
            return posts
        filtered = [p for p in posts
                    if any(kw in (p.get("text") or "").lower() for kw in self.keywords)]
        return filtered if filtered else posts   # fallback: return all if nothing matches

    def _deduplicate(self, posts: List[Dict]) -> List[Dict]:
        seen, result = set(), []
        for p in posts:
            uid = p.get("id") or p.get("url") or (p.get("text", "")[:80])
            if uid not in seen:
                seen.add(uid)
                result.append(p)
        return result

    @staticmethod
    def _parse_date(date_str: str) -> datetime:
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y", "%B %d, %Y"):
            try:
                return datetime.strptime(date_str, fmt)
            except (ValueError, TypeError):
                pass
        return datetime(2000, 1, 1)

    # ── Mock data ─────────────────────────────────────────────────────────────

    def _mock_data(self) -> List[Dict[str, Any]]:
        """
        Sample posts for demo mode — uses Shayak Mazumder & Adya AI as real targets.
        These represent the kind of posts the tool will find when live.
        """
        now = datetime.now()

        templates = [
            ("Really impressed by what Shayak Mazumder and the Adya AI team have built. "
             "The AI-native approach to enterprise workflows is unlike anything I've seen. "
             "Definitely one to watch 👀 #AIStartups #FutureOfWork",
             "Sarah Chen, VP Product @ TechCorp",
             "https://www.linkedin.com/in/smhaaz/"),

            ("Caught Shayak's talk at the AI Summit last month — easily the best session of the day. "
             "The Adya AI product demo was mind-blowing 🤯. Go follow @smhaaz if you haven't.",
             "Rahul Sharma, Founder @ VentureHub",
             "https://www.linkedin.com/in/smhaaz/"),

            ("We just closed a deal powered by Adya AI. The time-savings are real and quantifiable. "
             "Thanks to Shayak Mazumder for the onboarding — exceptional founder experience.",
             "Priya Patel, CTO @ DataScale",
             "https://www.linkedin.com/company/adyadotai/"),

            ("The Adya AI waitlist is growing fast. Shayak is building something "
             "genuinely transformative in the AI automation space. linkedin.com/company/adyadotai/",
             "Michael Torres, Partner @ Summit Ventures",
             "https://www.linkedin.com/company/adyadotai/"),

            ("Hot take: Adya AI will be a category-defining company in enterprise AI. "
             "Shayak Mazumder understands the problem space deeply — rare clarity of vision. #EnterpriseAI",
             "Jessica Liu, Head of AI @ FinEdge",
             "https://www.linkedin.com/in/smhaaz/"),

            ("Just had a 30-min demo with Shayak — walked away with 3 pages of notes. "
             "Adya AI's contextual approach is genuinely novel. Big things ahead 🚀 #AdyaAI",
             "Arun Kapoor, Director of Eng @ CloudSys",
             "https://www.linkedin.com/company/adyadotai/"),

            ("Congrats to Shayak Mazumder and Adya AI on the latest product milestone! "
             "The traction they're building in such a short time is remarkable. Keep going! 🙌",
             "Nina Williams, COO @ GrowthLabs",
             "https://www.linkedin.com/in/smhaaz/"),

            ("Shoutout to adya.ai — their customer success team led by Shayak is best-in-class. "
             "Rare to see this level of care at early stage. Follow the journey at adyadotai.",
             "David Park, AI Researcher @ OpenTech",
             "https://www.linkedin.com/company/adyadotai/"),

            ("Been following adyadotai closely since Shayak gave that keynote. "
             "The problem Adya AI is solving is massive and the solution is elegant.",
             "Ananya Krishnan, GM @ ScaleForce",
             "https://www.linkedin.com/company/adyadotai/"),

            ("Our team saved 12 hrs/week in the first month with Adya AI. "
             "Shayak Mazumder listens to feedback and ships fast. Rare combo. 💪",
             "Tom Bradfield, CTO @ Nexus Labs",
             "https://www.linkedin.com/company/adyadotai/"),
        ]

        posts = []
        for i, (text, author, profile_url) in enumerate(templates):
            days_ago  = random.randint(1, 30 * self.config.get("months_back", 6))
            post_date = now - timedelta(days=days_ago)
            posts.append({
                "id":         f"mock_{i:04d}",
                "author":     author,
                "author_url": profile_url,
                "date":       post_date.strftime("%Y-%m-%d"),
                "text":       text,
                "likes":      random.randint(10, 800),
                "comments":   random.randint(2, 120),
                "shares":     random.randint(0, 60),
                "url":        f"https://www.linkedin.com/feed/update/urn:li:activity:mock{i:010d}",
                "image_url":  "",
                "source":     "mock",
                "_keyword":   "mock",
            })

        return sorted(posts, key=lambda p: p["date"], reverse=True)