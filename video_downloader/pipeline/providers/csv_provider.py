from __future__ import annotations
import csv
import os
from datetime import datetime
from pathlib import Path
from video_downloader.pipeline.providers.base import DiscoveryProvider
from video_downloader.pipeline.schema import CandidateVideo, Metrics
from video_downloader.pipeline.url_validator import validate_url, detect_pipeline_platform

class CsvDiscoveryProvider(DiscoveryProvider):
    def __init__(self, csv_path: str | Path, allow_unknown_domain: bool = False, follow_redirects: bool = True) -> None:
        self.csv_path = Path(csv_path)
        self.allow_unknown_domain = allow_unknown_domain
        self.follow_redirects = follow_redirects

    def search(self, category: str, limit: int, platform: str) -> list[CandidateVideo]:
        if not self.csv_path.is_file():
            raise FileNotFoundError(f"CSV file not found: {self.csv_path}")
            
        candidates = []
        mtime = datetime.fromtimestamp(os.path.getmtime(self.csv_path)).isoformat()
        
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            # Find the URL column
            url_col = None
            if reader.fieldnames:
                for fn in reader.fieldnames:
                    if fn.lower() in {"url", "link", "video url", "video link"}:
                        url_col = fn
                        break
            
            if not url_col and reader.fieldnames:
                # Fallback to first column
                url_col = reader.fieldnames[0]
                
            if not url_col:
                return []
                
            for row in reader:
                raw_url = row.get(url_col, "").strip()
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
                if platform != "all" and plat != platform:
                    continue
                    
                title = row.get("title", "") or row.get("name", "") or ""
                snippet = row.get("snippet", "") or row.get("description", "") or ""
                
                # Parse metrics if present
                views = int(row["views"]) if row.get("views") and row["views"].isdigit() else None
                likes = int(row["likes"]) if row.get("likes") and row["likes"].isdigit() else None
                comments = int(row["comments"]) if row.get("comments") and row["comments"].isdigit() else None
                shares = int(row["shares"]) if row.get("shares") and row["shares"].isdigit() else None
                
                candidates.append(CandidateVideo(
                    url=clean_u,
                    platform=plat,
                    title=title,
                    snippet=snippet,
                    source="csv",
                    retrieved_at=mtime,
                    video_id=video_id,
                    metrics=Metrics(views=views, likes=likes, comments=comments, shares=shares)
                ))
                
                if len(candidates) >= limit:
                    break
                    
        return candidates
