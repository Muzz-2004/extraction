"""
analyzer.py
Enriches raw posts with mention flags, then applies filters and sorting.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any


class PostAnalyzer:
    """Adds mention flags, filters, and sorts post lists."""

    def __init__(self, posts: List[Dict[str, Any]], config: Dict[str, Any]):
        self.config = config
        self.posts  = [self._enrich(p) for p in posts]

    # ── Public ────────────────────────────────────────────────────────────────

    def filter(
        self,
        show_only: List[str] | None = None,
        min_likes: int = 0,
        sort_by: str = "Date (newest)",
    ) -> List[Dict[str, Any]]:
        result = self.posts

        # Date cutoff
        months_back = self.config.get("months_back", 6)
        cutoff = datetime.now() - timedelta(days=30 * months_back)
        result = [p for p in result if self._parse_date(p["date"]) >= cutoff]

        # Mention filters
        if show_only:
            filtered = []
            for p in result:
                keep = False
                if "Your Name" in show_only and p.get("mentions_you"):
                    keep = True
                if "Adya AI"   in show_only and p.get("mentions_adya"):
                    keep = True
                if "Both"      in show_only and p.get("mentions_you") and p.get("mentions_adya"):
                    keep = True
                if keep:
                    filtered.append(p)
            result = filtered if filtered else result

        # Engagement filter
        result = [p for p in result if p.get("likes", 0) >= min_likes]

        # Sort
        key_map = {
            "Date (newest)": lambda p: p.get("date", ""),
            "Likes":         lambda p: p.get("likes", 0),
            "Comments":      lambda p: p.get("comments", 0),
            "Shares":        lambda p: p.get("shares", 0),
        }
        key_fn = key_map.get(sort_by, key_map["Date (newest)"])
        result.sort(key=key_fn, reverse=True)

        return result

    # ── Private ───────────────────────────────────────────────────────────────

    def _enrich(self, post: Dict[str, Any]) -> Dict[str, Any]:
        text = (post.get("text") or "").lower()

        # Shayak Mazumder — name variants
        you_variants = [
            "shayak mazumder", "shayak", "@smhaaz", "smhaaz",
        ]
        if self.config.get("your_name"):
            you_variants.append(self.config["your_name"].lower())

        # Adya AI — brand variants
        adya_variants = [
            "adya ai", "adyadotai", "adya.ai",
            (self.config.get("company_name") or "adya ai").lower(),
        ]
        extra_terms = [t.lower() for t in self.config.get("extra_terms", [])]

        post["mentions_you"]   = any(v in text for v in you_variants if v)
        post["mentions_adya"]  = any(v in text for v in adya_variants if v)
        post["mentions_extra"] = any(t in text for t in extra_terms)

        # Sentiment – simple heuristic
        positive = ["impressed", "amazing", "great", "love", "excellent", "best",
                    "congrats", "congrat", "incredible", "transformative", "innovative",
                    "recommend", "milestone", "exceptional", "remarkable"]
        negative = ["disappointed", "issue", "problem", "bad", "poor", "slow",
                    "concern", "fail", "worst", "terrible"]
        pos = sum(1 for w in positive if w in text)
        neg = sum(1 for w in negative if w in text)
        post["sentiment"] = "Positive" if pos > neg else ("Negative" if neg > pos else "Neutral")

        return post

    @staticmethod
    def _parse_date(date_str: str) -> datetime:
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y", "%B %d, %Y"):
            try:
                return datetime.strptime(date_str, fmt)
            except (ValueError, TypeError):
                pass
        return datetime(2000, 1, 1)