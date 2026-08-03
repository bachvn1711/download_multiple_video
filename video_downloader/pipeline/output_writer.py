from __future__ import annotations
import csv
import json
import os
from pathlib import Path

def write_outputs(
    output_dir: str | Path,
    candidates: list[dict],
    run_report: dict
) -> None:
    od = Path(output_dir)
    od.mkdir(parents=True, exist_ok=True)
    
    # 1. urls.csv containing only validated selected URLs
    # Columns required:
    # url,platform,video_id,category,trend_score,device_confidence,category_confidence,trending_classification,source,retrieved_at,analysis_reason
    csv_path = od / "urls.csv"
    csv_fields = [
        "url", "platform", "video_id", "category", "trend_score",
        "device_confidence", "category_confidence", "trending_classification",
        "source", "retrieved_at", "analysis_reason"
    ]
    
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        for c in candidates:
            writer.writerow({
                "url": c.get("url"),
                "platform": c.get("platform"),
                "video_id": c.get("video_id"),
                "category": c.get("category"),
                "trend_score": c.get("trend_score"),
                "device_confidence": c.get("device_confidence"),
                "category_confidence": c.get("category_confidence"),
                "trending_classification": c.get("trending_classification"),
                "source": c.get("source"),
                "retrieved_at": c.get("retrieved_at"),
                "analysis_reason": c.get("analysis_reason")
            })
            
    # 2. analysis.json
    analysis_path = od / "analysis.json"
    with analysis_path.open("w", encoding="utf-8") as f:
        json.dump(candidates, f, indent=2, ensure_ascii=False)
        
    # 3. run_report.json
    report_path = od / "run_report.json"
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(run_report, f, indent=2, ensure_ascii=False)
