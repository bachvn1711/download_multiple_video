from __future__ import annotations
import math
from video_downloader.pipeline.schema import CandidateVideo

def compute_trend_score(candidate: CandidateVideo, category_relevance: float, device_confidence: float) -> float:
    """
    Deterministic trend score calculation.
    Combines engagement metrics with DeepSeek analyzer scores.
    """
    m = candidate.metrics
    # Standard engagement calculation
    views = m.views or 0
    likes = m.likes or 0
    comments = m.comments or 0
    shares = m.shares or 0
    
    # Calculate engagement multiplier based on log scale of metrics to handle wide ranges
    engagement = (likes * 2) + (comments * 5) + (shares * 10)
    if views > 0:
        engagement_rate = min(1.0, engagement / views)
    else:
        engagement_rate = 0.0
        
    log_views = math.log10(views + 1)
    
    # Base metric score (0.0 to 10.0 scale)
    metrics_score = min(10.0, (log_views * 1.5) + (engagement_rate * 5.0))
    
    # Combined score
    score = (metrics_score * 0.4) + (category_relevance * 3.0) + (device_confidence * 3.0)
    return round(score, 2)
