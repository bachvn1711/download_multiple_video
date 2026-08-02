import io
import threading
import time
from pathlib import Path

from video_downloader.web.server import create_app, parse_links
from video_downloader.web.service import DownloadService


def wait_for(condition, timeout: float = 5.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError("condition not met in time")


def test_parse_links() -> None:
    entries = parse_links("https://www.tiktok.com/@a/video/1\nnot-a-url\nhttps://www.tiktok.com/@a/video/1\n")
    assert entries[0]["platform"] == "TikTok" and entries[0]["status"] == "Queued"
    assert entries[1]["status"] == "Invalid"
    assert entries[2]["status"] == "Duplicate"


def test_parse_csv_upload() -> None:
    app = create_app(); client = app.test_client()
    resp = client.post("/api/parse", data={"file": (io.BytesIO(b"URL\nhttps://www.tiktok.com/@a/video/1\n"), "links.csv")}, content_type="multipart/form-data")
    assert resp.status_code == 200
    entries = resp.get_json()["entries"]
    assert entries[0]["platform"] == "TikTok" and entries[0]["status"] == "Queued"


def test_start_with_fake_service() -> None:
    class FakeService:
        def __init__(self) -> None:
            self.added: list[tuple[str, str, str, dict]] = []

        def add(self, url: str, platform: str, output_folder: str, options: dict) -> None:
            self.added.append((url, platform, output_folder, options))

        def status(self) -> list:
            return []

    app = create_app(FakeService()); client = app.test_client()
    resp = client.post("/api/start", json={"entries": [{"url": "https://www.tiktok.com/@a/video/1", "platform": "TikTok", "status": "Queued"}], "output_folder": "out", "quality": "best"})
    assert resp.status_code == 200
    assert app.config["SERVICE"].added[0][:2] == ("https://www.tiktok.com/@a/video/1", "TikTok")


def test_start_rejects_empty() -> None:
    app = create_app(); client = app.test_client()
    resp = client.post("/api/start", json={"entries": []})
    assert resp.status_code == 400


def test_service_completes(monkeypatch, tmp_path: Path) -> None:
    def fake(url: str, output_folder, options, progress_hook=None):
        if progress_hook:
            progress_hook({"status": "finished"})
        return {"path": str(tmp_path / "x.mp4"), "title": "t", "id": "1"}

    monkeypatch.setattr("video_downloader.web.service.download_video", fake)
    service = DownloadService(max_workers=1)
    job_id = service.add("https://www.tiktok.com/@a/video/1", "TikTok", tmp_path, {})
    wait_for(lambda: service._get(job_id).status == "Completed")
    job = service.status()[0]
    assert job["status"] == "Completed" and job["progress"] == 100.0


def test_service_failure_classified(monkeypatch, tmp_path: Path) -> None:
    def fake(url, output_folder, options, progress_hook=None):
        raise RuntimeError("login required")

    monkeypatch.setattr("video_downloader.web.service.download_video", fake)
    service = DownloadService(max_workers=1)
    job_id = service.add("https://www.tiktok.com/@a/video/1", "TikTok", tmp_path, {})
    wait_for(lambda: service._get(job_id).status == "Failed")
    assert service.status()[0]["error"] == "Authentication or platform access required"


def test_service_cancel(monkeypatch, tmp_path: Path) -> None:
    release = threading.Event()

    def fake(url, output_folder, options, progress_hook=None):
        release.wait(10)

    monkeypatch.setattr("video_downloader.web.service.download_video", fake)
    service = DownloadService(max_workers=1)
    job_id = service.add("https://www.tiktok.com/@a/video/1", "TikTok", tmp_path, {})
    wait_for(lambda: service._get(job_id).status == "Downloading")
    service.cancel(job_id)
    release.set()
    wait_for(lambda: service._get(job_id).status == "Cancelled")
    assert service.status()[0]["status"] == "Cancelled"


def test_index_renders() -> None:
    app = create_app(); client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Video Downloader" in resp.data
