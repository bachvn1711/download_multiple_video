from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from video_downloader.downloader.download_worker import download_video
from video_downloader.downloader.error_classifier import classify_extraction_error

QUEUED = "Queued"
DOWNLOADING = "Downloading"
COMPLETED = "Completed"
FAILED = "Failed"
CANCELLED = "Cancelled"
_TRANSIENT_TIKTOK_ERRORS = ("unexpected response from webpage request", "temporarily unavailable", "http error 429")


@dataclass
class Job:
    id: str
    url: str
    platform: str
    status: str = QUEUED
    progress: float = 0.0
    speed: str = ""
    eta: str = ""
    filename: str = ""
    error: str = ""


class DownloadService:
    """Run yt-dlp downloads in background threads shared by the web UI."""

    def __init__(self, max_workers: int = 4) -> None:
        self._max_workers = max(1, int(max_workers))
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._cancelled: set[str] = set()
        self._semaphore = threading.Semaphore(self._max_workers)

    def add(self, url: str, platform: str, output_folder: str | Path, options: dict[str, Any]) -> str:
        job = Job(id=uuid.uuid4().hex, url=url, platform=platform)
        with self._lock:
            self._jobs[job.id] = job
        thread = threading.Thread(target=self._run, args=(job.id, Path(output_folder), dict(options)), daemon=True)
        thread.start()
        return job.id

    def _run(self, job_id: str, output_folder: Path, options: dict[str, Any]) -> None:
        job = self._get(job_id)
        if job is None:
            return
        self._semaphore.acquire()
        try:
            if job_id in self._cancelled:
                job.status = CANCELLED
                return

            def hook(data: dict[str, object]) -> None:
                if job_id in self._cancelled:
                    raise RuntimeError("Cancelled by user")
                self._record_progress(job_id, data)

            job.status = DOWNLOADING
            result: dict[str, Any] | None = None
            for attempt in range(3):
                try:
                    result = download_video(job.url, output_folder, options, hook)
                    break
                except Exception as exc:
                    if attempt == 2 or not any(marker in str(exc).casefold() for marker in _TRANSIENT_TIKTOK_ERRORS):
                        raise
                    if job_id in self._cancelled:
                        raise RuntimeError("Cancelled by user") from exc
                    time.sleep(1.5 * (attempt + 1))
            if result is None:
                raise RuntimeError("Download ended without a result")
            if job_id in self._cancelled:
                job.status = CANCELLED
                return
            job.status = COMPLETED
            job.filename = Path(str(result.get("path", ""))).name
        except Exception as exc:
            if job_id in self._cancelled:
                job.status = CANCELLED
            else:
                job.status = FAILED
                job.error = classify_extraction_error(str(exc))
        finally:
            self._semaphore.release()

    def _record_progress(self, job_id: str, data: dict[str, object]) -> None:
        job = self._get(job_id)
        if job is None:
            return
        status = str(data.get("status", ""))
        total = data.get("total_bytes") or data.get("total_bytes_estimate")
        if status == "finished":
            job.progress = 100.0
        elif total:
            job.progress = round(100.0 * int(data.get("downloaded_bytes", 0)) / int(total), 1)
        speed = data.get("_speed_str")
        eta = data.get("_eta")
        if speed is not None:
            job.speed = str(speed)
        if eta is not None:
            job.eta = str(eta)

    def _get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def cancel(self, job_id: str) -> None:
        with self._lock:
            self._cancelled.add(job_id)

    def cancel_all(self) -> None:
        with self._lock:
            self._cancelled.update(self._jobs)

    def status(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "id": job.id,
                    "url": job.url,
                    "platform": job.platform,
                    "status": job.status,
                    "progress": job.progress,
                    "speed": job.speed,
                    "eta": job.eta,
                    "filename": job.filename,
                    "error": job.error,
                }
                for job in self._jobs.values()
            ]
