from video_downloader.utils.validators import detect_platform


def test_supported_domains() -> None:
    assert detect_platform("https://www.tiktok.com/@a/video/1") == "TikTok"
    assert detect_platform("https://fb.watch/abc") == "Facebook_Reels"
    assert detect_platform("https://www.douyin.com/video/1") == "Douyin"
    assert detect_platform("https://example.com/tiktok/video") == "Unknown"

