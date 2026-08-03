from __future__ import annotations
import os
import json
from openai import OpenAI
from video_downloader.pipeline.schema import CandidateVideo

class DeepSeekAnalyzer:
    def __init__(self) -> None:
        self.api_key = os.environ.get("DEEPSEEK_API_KEY")
        # Initialize client only if key is configured, else fallback gracefully
        self.client = OpenAI(api_key=self.api_key, base_url="https://api.deepseek.com/v1") if self.api_key else None

    def analyze(self, category: str, candidates: list[CandidateVideo]) -> list[dict]:
        """
        Analyze category relevance and rank candidates.
        Returns a list of dicts: {"url": str, "category_relevance": float, "device_confidence": float, "reason": str}
        """
        if not self.client or not candidates:
            # Graceful fallback: Default values if analyzer is unavailable
            return [
                {
                    "url": c.url,
                    "category_relevance": 0.5,
                    "device_confidence": 0.5,
                    "reason": "DeepSeek API key not configured, default fallback applied" if not self.client else "No candidates to analyze"
                }
                for c in candidates
            ]

        results = []
        for candidate in candidates:
            prompt = f"""
            Analyze the following video candidate for relevance to the category: "{category}".
            
            Video Details:
            URL: {candidate.url}
            Platform: {candidate.platform}
            Title: {candidate.title}
            Snippet: {candidate.snippet}
            
            Provide your analysis in JSON format with the following structure:
            {{
                "category_relevance": <float between 0.0 and 1.0 indicating how relevant the video title/snippet is to the category>,
                "device_confidence": <float between 0.0 and 1.0 indicating confidence that this represents a high quality or trending device/product/setup>,
                "reason": "<explain why this candidate appears promising or is relevant to the category>"
            }}
            
            Do not include any other text in your response besides valid JSON.
            """
            
            try:
                response = self.client.chat.completions.create(
                    model="deepseek-chat",
                    messages=[
                        {"role": "system", "content": "You are a helpful video metadata analyzer. You only respond with JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.0,
                    response_format={"type": "json_object"}
                )
                
                content = response.choices[0].message.content
                data = json.loads(content)
                
                results.append({
                    "url": candidate.url,
                    "category_relevance": float(data.get("category_relevance", 0.5)),
                    "device_confidence": float(data.get("device_confidence", 0.5)),
                    "reason": str(data.get("reason", "Analyzed successfully"))
                })
            except Exception as e:
                # Handle individual candidate API errors gracefully
                results.append({
                    "url": candidate.url,
                    "category_relevance": 0.5,
                    "device_confidence": 0.5,
                    "reason": f"Analysis failed: {str(e)}"
                })

        return results
