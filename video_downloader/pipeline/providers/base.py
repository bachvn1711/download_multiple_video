from __future__ import annotations
from abc import ABC, abstractmethod
from video_downloader.pipeline.schema import CandidateVideo

class DiscoveryProvider(ABC):
    @abstractmethod
    def search(self, category: str, limit: int, platform: str) -> list[CandidateVideo]:
        """
        Query/search candidates from source.
        platform can be 'tiktok', 'facebook', 'douyin', or 'all'
        """
        pass
