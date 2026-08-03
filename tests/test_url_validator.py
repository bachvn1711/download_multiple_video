from __future__ import annotations
import pytest
from video_downloader.pipeline.url_validator import clean_url, is_supported_domain, detect_pipeline_platform, extract_video_id, validate_url

def test_clean_url():
    assert clean_url("https://www.tiktok.com/@user/video/12345?utm_source=copy&_r=1") == "https://www.tiktok.com/@user/video/12345"
    assert clean_url("https://facebook.com/reel/98765?fbclid=AbC123&ref=sharing") == "https://facebook.com/reel/98765"

def test_is_supported_domain():
    assert is_supported_domain("https://tiktok.com/@test") is True
    assert is_supported_domain("https://v.douyin.com/abc") is True
    assert is_supported_domain("https://invalid.com/video") is False

def test_detect_pipeline_platform():
    assert detect_pipeline_platform("https://tiktok.com/@test") == "tiktok"
    assert detect_pipeline_platform("https://facebook.com/reel/123") == "facebook"
    assert detect_pipeline_platform("https://douyin.com/video/456") == "douyin"
    assert detect_pipeline_platform("https://example.com") == "unknown"

def test_extract_video_id():
    assert extract_video_id("https://www.tiktok.com/@username/video/7123456789012345678") == "7123456789012345678"
    assert extract_video_id("https://www.douyin.com/video/9876543210987654321") == "9876543210987654321"
    assert extract_video_id("https://www.facebook.com/reel/1122334455") == "1122334455"
