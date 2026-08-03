from dataclasses import dataclass, field

@dataclass
class Metrics:
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None

@dataclass
class CandidateVideo:
    url: str
    platform: str          # tiktok | facebook | douyin | unknown
    title: str
    snippet: str
    source: str            # official_api | web_search | csv | manual
    retrieved_at: str      # ISO-8601
    video_id: str | None = None
    metrics: Metrics = field(default_factory=Metrics)

