from __future__ import annotations
import pytest
from video_downloader.pipeline.schema import CandidateVideo, Metrics
from video_downloader.pipeline.deduplicator import deduplicate_candidates

def test_deduplicate_candidates():
    c1 = CandidateVideo("https://tiktok.com/vid1", "tiktok", "Title 1", "Snippet 1", "csv", "2026-08-01T00:00:00Z", "vid1", Metrics(views=100))
    c2 = CandidateVideo("https://tiktok.com/vid1", "tiktok", "Title 1 Diff", "Snippet 1 Diff", "csv", "2026-08-01T00:00:00Z", "vid1", Metrics(views=200, likes=10))
    c3 = CandidateVideo("https://tiktok.com/vid2", "tiktok", "Title 2", "Snippet 2", "csv", "2026-08-01T00:00:00Z", None, Metrics())
    
    deduped = deduplicate_candidates([c1, c2, c3])
    # Should have 2 unique entries
    assert len(deduped) == 2
    # The one with more metrics (c2) should be preferred over c1
    vid1_candidate = next(c for c in deduped if c.video_id == "vid1")
    assert vid1_candidate.metrics.likes == 10
