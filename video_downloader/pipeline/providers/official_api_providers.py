from __future__ import annotations
import os
import logging
from video_downloader.pipeline.providers.base import DiscoveryProvider
from video_downloader.pipeline.schema import CandidateVideo

logger = logging.getLogger(__name__)

class TikTokApiDiscoveryProvider(DiscoveryProvider):
    def search(self, category: str, limit: int, platform: str) -> list[CandidateVideo]:
        key = os.environ.get("TIKTOK_API_KEY")
        if not key:
            # Stub warning/empty as requested
            logger.warning("TikTok API key not configured. Skipping TikTokApiDiscoveryProvider.")
            return []
        
        # Real Research API or business API call would go here
        # E.g., requests.post("https://open.tiktokapis.com/v2/research/video/query/", ...)
        logger.info(f"TikTok API query for category {category}")
        return []

class FacebookApiDiscoveryProvider(DiscoveryProvider):
    def search(self, category: str, limit: int, platform: str) -> list[CandidateVideo]:
        token = os.environ.get("FACEBOOK_ACCESS_TOKEN")
        if not token:
            logger.warning("Facebook access token not configured. Skipping FacebookApiDiscoveryProvider.")
            return []
            
        # Graph API call would go here
        logger.info(f"Facebook Graph API search for category {category}")
        return []

class DouyinApiDiscoveryProvider(DiscoveryProvider):
    def search(self, category: str, limit: int, platform: str) -> list[CandidateVideo]:
        key = os.environ.get("DOUYIN_API_KEY")
        if not key:
            logger.warning("Douyin API key not configured. Skipping DouyinApiDiscoveryProvider.")
            return []
            
        # Douyin Open Platform endpoint call would go here
        logger.info(f"Douyin Open Platform search for category {category}")
        return []
