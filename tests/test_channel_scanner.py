from video_downloader.downloader.download_worker import ChannelScanError, scan_public_channel


class FakeYDL:
    def __init__(self, options: dict[str, object]) -> None:
        self.options = options

    def __enter__(self) -> "FakeYDL":
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> bool:
        return False

    def extract_info(self, url: str, download: bool) -> dict[str, object]:
        assert url == "https://www.tiktok.com/@owner"
        assert download is False
        return {"entries": [{"webpage_url": "https://www.tiktok.com/@owner/video/1", "title": "Video", "id": "1", "upload_date": "20260803", "duration": 12}]}


def test_scan_public_channel_returns_public_entries(monkeypatch) -> None:
    monkeypatch.setattr("video_downloader.downloader.download_worker.yt_dlp.YoutubeDL", FakeYDL)

    videos = scan_public_channel("https://www.tiktok.com/@owner", max_videos=10)

    assert len(videos) == 1
    assert videos[0].url == "https://www.tiktok.com/@owner/video/1"


def test_scan_public_channel_accepts_generator_entries(monkeypatch) -> None:
    class GeneratorYDL(FakeYDL):
        def extract_info(self, url: str, download: bool) -> dict[str, object]:
            return {"entries": iter([{"webpage_url": "https://www.tiktok.com/@owner/video/2", "id": "2"}])}

    monkeypatch.setattr("video_downloader.downloader.download_worker.yt_dlp.YoutubeDL", GeneratorYDL)

    videos = scan_public_channel("https://www.tiktok.com/@owner")

    assert videos[0].video_id == "2"


def test_scan_public_channel_rejects_invalid_limit() -> None:
    try:
        scan_public_channel("https://www.tiktok.com/@owner", max_videos=0)
    except ValueError as exc:
        assert str(exc) == "max_videos must be an integer between 1 and 1000"
    else:
        raise AssertionError("Expected ValueError")


def test_scan_public_channel_rejects_redirect_wrapper() -> None:
    try:
        scan_public_channel("https://l.facebook.com/l.php?u=https%3A%2F%2Fv.douyin.com%2Fabc")
    except ValueError as exc:
        assert str(exc) == "Channel URL must be a direct TikTok, Facebook, or Douyin URL"
    else:
        raise AssertionError("Expected ValueError")


def test_scan_public_channel_rejects_missing_entries(monkeypatch) -> None:
    class EmptyYDL(FakeYDL):
        def extract_info(self, url: str, download: bool) -> dict[str, object]:
            return {"entries": []}

    monkeypatch.setattr("video_downloader.downloader.download_worker.yt_dlp.YoutubeDL", EmptyYDL)

    try:
        scan_public_channel("https://www.tiktok.com/@owner")
    except ChannelScanError as exc:
        assert str(exc) == "No downloadable public videos were returned by the platform extractor"
    else:
        raise AssertionError("Expected ChannelScanError")
