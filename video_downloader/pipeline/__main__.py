from __future__ import annotations
import argparse
import sys
import os
from datetime import datetime
from video_downloader.pipeline.schema import CandidateVideo, Metrics
from video_downloader.pipeline.providers.csv_provider import CsvDiscoveryProvider
from video_downloader.pipeline.providers.official_api_providers import (
    TikTokApiDiscoveryProvider,
    FacebookApiDiscoveryProvider,
    DouyinApiDiscoveryProvider
)
from video_downloader.pipeline.providers.web_search_provider import WebSearchDiscoveryProvider
from video_downloader.pipeline.analyzer import DeepSeekAnalyzer
from video_downloader.pipeline.scorer import compute_trend_score
from video_downloader.pipeline.deduplicator import deduplicate_candidates
from video_downloader.pipeline.output_writer import write_outputs

def main() -> int:
    parser = argparse.ArgumentParser(description="Two-Stage Candidate Discovery and DeepSeek Analysis Pipeline")
    parser.add_argument("--category", required=True, help="Category keyword to search/find")
    parser.add_argument("--platform", default="all", choices=["tiktok", "facebook", "douyin", "all"], help="Target platform")
    parser.add_argument("--limit", type=int, default=20, help="Max candidates per provider")
    parser.add_argument("--input", help="Optional input CSV containing URLs")
    parser.add_argument("--output-dir", default="outputs", help="Output directory path")
    parser.add_argument("--allow-unknown-domain", action="store_true", help="Allow unknown domains in URL validation")
    parser.add_argument("--follow-redirects", action="store_true", default=True, help="Follow redirects when validating URLs")
    parser.add_argument("--no-analysis", action="store_true", help="Skip DeepSeek LLM analysis stage")
    parser.add_argument("--dry-run", action="store_true", help="Do not write outputs to disk")
    
    args = parser.parse_args()
    
    # 1. Determine configured providers
    providers = []
    provider_names = []
    
    # CSV Provider if --input is supplied
    if args.input:
        providers.append(CsvDiscoveryProvider(args.input, allow_unknown_domain=args.allow_unknown_domain, follow_redirects=args.follow_redirects))
        provider_names.append("csv")
        
    # Official API providers if environment variables exist
    if os.environ.get("TIKTOK_API_KEY"):
        providers.append(TikTokApiDiscoveryProvider())
        provider_names.append("tiktok_api")
    if os.environ.get("FACEBOOK_ACCESS_TOKEN"):
        providers.append(FacebookApiDiscoveryProvider())
        provider_names.append("facebook_api")
    if os.environ.get("DOUYIN_API_KEY"):
        providers.append(DouyinApiDiscoveryProvider())
        provider_names.append("douyin_api")
        
    # Web search provider if SerpAPI key is configured
    if os.environ.get("SERPAPI_KEY"):
        providers.append(WebSearchDiscoveryProvider(allow_unknown_domain=args.allow_unknown_domain, follow_redirects=args.follow_redirects))
        provider_names.append("web_search")
        
    # If no providers are configured, terminate with the requested message
    if not providers:
        print("No real discovery source is configured. Provide --input urls.csv or configure an approved API/search provider.", file=sys.stderr)
        return 1
        
    print(f"Configured discovery providers: {', '.join(provider_names)}")
    
    # Run Discovery
    all_candidates: list[CandidateVideo] = []
    failures = []
    
    for provider in providers:
        try:
            candidates = provider.search(category=args.category, limit=args.limit, platform=args.platform)
            all_candidates.extend(candidates)
        except Exception as e:
            failures.append(f"Provider {provider.__class__.__name__} failed: {e}")
            
    # Deterministic Deduplication
    initial_count = len(all_candidates)
    deduped = deduplicate_candidates(all_candidates)
    deduped_count = len(deduped)
    print(f"Discovered {initial_count} candidates. Deduplicated to {deduped_count}.")
    
    # Analysis Phase
    analysis_results = []
    
    if args.no_analysis:
        # Generate dummy analysis data if LLM is skipped
        for c in deduped:
            analysis_results.append({
                "url": c.url,
                "category_relevance": 1.0,
                "device_confidence": 1.0,
                "reason": "Analysis skipped by request"
            })
    else:
        print("Running DeepSeek candidate analysis...")
        analyzer = DeepSeekAnalyzer()
        analysis_results = analyzer.analyze(args.category, deduped)
        
    # Merge and calculate final metrics/scores
    final_list = []
    for c in deduped:
        # Find matching analysis
        analysis = next((r for r in analysis_results if r["url"] == c.url), None)
        rel = analysis["category_relevance"] if analysis else 0.5
        conf = analysis["device_confidence"] if analysis else 0.5
        reason = analysis["reason"] if analysis else "No analysis data"
        
        trend_score = compute_trend_score(c, rel, conf)
        
        # Determine classification
        if trend_score >= 7.5:
            classification = "Highly Trending"
        elif trend_score >= 5.0:
            classification = "Trending"
        else:
            classification = "Normal"
            
        final_list.append({
            "url": c.url,
            "platform": c.platform,
            "video_id": c.video_id,
            "category": args.category,
            "trend_score": trend_score,
            "device_confidence": conf,
            "category_confidence": rel,
            "trending_classification": classification,
            "source": c.source,
            "retrieved_at": c.retrieved_at,
            "analysis_reason": reason
        })
        
    # Sort by trend_score descending
    final_list.sort(key=lambda x: x["trend_score"], reverse=True)
    
    # Compile report
    run_report = {
        "providers": provider_names,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "query": args.category,
        "failures": failures,
        "discovered_count": initial_count,
        "selected_count": len(final_list)
    }
    
    if not args.dry_run:
        write_outputs(args.output_dir, final_list, run_report)
        print(f"Outputs written to directory: {args.output_dir}")
        
    return 0

if __name__ == "__main__":
    sys.exit(main())
