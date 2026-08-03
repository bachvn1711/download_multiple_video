from __future__ import annotations
import os
import sqlite3
import hashlib
import json
import time
from datetime import datetime
from urllib.parse import urlparse
from serpapi import GoogleSearch

from tenacity import retry, stop_after_attempt, wait_exponential

from video_downloader.pipeline.providers.base import DiscoveryProvider
from video_downloader.pipeline.schema import CandidateVideo, Metrics
from video_downloader.pipeline.url_validator import validate_url, detect_pipeline_platform

class WebSearchDiscoveryProvider(DiscoveryProvider):
    def __init__(self, allow_unknown_domain: bool = False, follow_redirects: bool = True, cache_path: str = ".cache/web_search_cache.db") -> None:
        self.allow_unknown_domain = allow_unknown_domain
        self.follow_redirects = follow_redirects
        self.cache_path = cache_path
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        self._init_cache()

    def _init_cache(self) -> None:
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS search_cache (
                    query_hash TEXT PRIMARY KEY,
                    query TEXT,
                    results_json TEXT,
                    timestamp REAL
                )
            """)
            conn.commit()

    def _get_cached_results(self, query: str) -> list[dict] | None:
        qh = hashlib.sha256(query.encode("utf-8")).hexdigest()
        with sqlite3.connect(self.cache_path) as conn:
            row = conn.execute("SELECT results_json, timestamp FROM search_cache WHERE query_hash = ?", (qh,)).fetchone()
            if row:
                results_json, timestamp = row
                # Cache TTL: 24 hours (86400 seconds)
                if time.time() - timestamp < 86400:
                    return json.loads(results_json)
        return None

    def _set_cached_results(self, query: str, results: list[dict]) -> None:
        qh = hashlib.sha256(query.encode("utf-8")).hexdigest()
        with sqlite3.connect(self.cache_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO search_cache (query_hash, query, results_json, timestamp) VALUES (?, ?, ?, ?)",
                (qh, query, json.dumps(results), time.time())
            )
            conn.commit()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=4))
    def _execute_search_api(self, query: str) -> list[dict]:
        api_key = os.environ.get("SERPAPI_KEY")
        if not api_key:
            raise ValueError("SERPAPI_KEY environment variable is not configured.")
        
        search = GoogleSearch({
            "q": query,
            "api_key": api_key,
            "engine": "google",
            "num": 20
        })
        dictionary = search.get_dict()
        if "error" in dictionary:
            raise RuntimeError(f"SerpAPI Error: {dictionary['error']}")
        return dictionary.get("organic_results", [])

    def search(self, category: str, limit: int, platform: str) -> list[CandidateVideo]:
        # Construct exact queries as requested:
        # "{category} site:tiktok.com video"
        # "{category} site:facebook.com/reel"
        # "{category} site:douyin.com/video"
        queries = []
        if platform == "tiktok" or platform == "all":
            queries.append((f'"{category}" site:tiktok.com video', "tiktok"))
        if platform == "facebook" or platform == "all":
            queries.append((f'"{category}" site:facebook.com/reel', "facebook"))
        if platform == "douyin" or platform == "all":
            queries.append((f'"{category}" site:douyin.com/video', "douyin"))

        candidates = []
        now_str = datetime.utcnow().isoformat() + "Z"

        for query, query_platform in queries:
            results = self._get_cached_results(query)
            if results is None:
                # Rate limit: 1 second sleep between SerpAPI calls
                time.sleep(1.0)
                try:
                    results = self._execute_search_api(query)
                    self._set_cached_results(query, results)
                except Exception as e:
                    # Log error and continue to other platforms
                    print(f"Search API failed for query '{query}': {e}")
                    continue

            platform_count = 0
            for r in results:
                raw_url = r.get("link")
                if not raw_url:
                    continue

                is_valid, clean_u, video_id, err = validate_url(
                    raw_url,
                    allow_unknown_domain=self.allow_unknown_domain,
                    follow_redirects=self.follow_redirects
                )
                if not is_valid:
                    continue

                plat = detect_pipeline_platform(clean_u)
                # Ensure it matches target platform
                if query_platform != plat:
                    continue

                candidates.append(CandidateVideo(
                    url=clean_u,
                    platform=plat,
                    title=r.get("title", ""),
                    snippet=r.get("snippet", ""),
                    source="web_search",
                    retrieved_at=now_str,
                    video_id=video_id,
                    metrics=Metrics()
                ))
                platform_count += 1
                if platform_count >= limit:
                    break

        return candidates[:limit] if platform != "all" else candidates
