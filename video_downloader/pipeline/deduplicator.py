from __future__ import annotations
from video_downloader.pipeline.schema import CandidateVideo

def deduplicate_candidates(candidates: list[CandidateVideo]) -> list[CandidateVideo]:
    """
    Deterministic deduplication:
    - Group by (platform, video_id) when video_id is not None.
    - Group by normalized URL otherwise.
    Keep the one with the most complete metrics (or longest title/snippet if tied).
    """
    deduped: dict[str, CandidateVideo] = {}
    
    for c in candidates:
        if c.video_id:
            key = f"{c.platform}:{c.video_id}"
        else:
            key = f"url:{c.url}"
            
        if key in deduped:
            existing = deduped[key]
            # Keep candidate with more metrics
            existing_metrics_count = sum(1 for v in [existing.metrics.views, existing.metrics.likes, existing.metrics.comments, existing.metrics.shares] if v is not None)
            new_metrics_count = sum(1 for v in [c.metrics.views, c.metrics.likes, c.metrics.comments, c.metrics.shares] if v is not None)
            
            if new_metrics_count > existing_metrics_count:
                deduped[key] = c
            elif new_metrics_count == existing_metrics_count:
                # Tie breaker: longer title/snippet context
                if len(c.title + c.snippet) > len(existing.title + existing.snippet):
                    deduped[key] = c
        else:
            deduped[key] = c
            
    return list(deduped.values())
