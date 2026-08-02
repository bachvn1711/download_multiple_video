from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request
from werkzeug.datastructures import FileStorage

from video_downloader.sources.excel_reader import read_urls
from video_downloader.utils.validators import detect_platform, normalize_url
from video_downloader.web.service import DownloadService


def parse_links(text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in text.splitlines():
        value = line.strip()
        if not value:
            continue
        if value in seen:
            entries.append({"url": value, "platform": "Unknown", "status": "Duplicate", "error": ""})
            continue
        seen.add(value)
        try:
            platform = detect_platform(normalize_url(value))
            if platform == "Unknown":
                raise ValueError("Unsupported platform")
            entries.append({"url": value, "platform": platform, "status": "Queued", "error": ""})
        except (ValueError, TypeError) as exc:
            entries.append({"url": value, "platform": "Unknown", "status": "Invalid", "error": str(exc)})
    return entries


def parse_upload(upload: FileStorage) -> list[dict[str, Any]]:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        content = upload.read()
        path = Path.cwd() / f"_upload_{suffix.lstrip('.')}"
        try:
            path.write_bytes(content)
            return [
                {"url": row.original_url, "platform": row.platform, "status": row.status, "error": row.error}
                for row in read_urls(path)
            ]
        finally:
            path.unlink(missing_ok=True)
    if suffix == ".csv":
        content = upload.read()
        path = Path.cwd() / "_upload_.csv"
        try:
            path.write_bytes(content)
            return [
                {"url": row.original_url, "platform": row.platform, "status": row.status, "error": row.error}
                for row in read_urls(path)
            ]
        finally:
            path.unlink(missing_ok=True)
    text = upload.read().decode("utf-8-sig", errors="replace")
    return parse_links(text)


def create_app(service: DownloadService | None = None) -> Flask:
    app = Flask(__name__)
    app.config["SERVICE"] = service or DownloadService()
    package_dir = Path(__file__).resolve().parent

    @app.get("/")
    def index() -> str:
        return (package_dir / "templates" / "index.html").read_text(encoding="utf-8")

    @app.post("/api/parse")
    def parse() -> Any:
        if request.files.get("file"):
            entries = parse_upload(request.files["file"])
        else:
            entries = parse_links((request.get_json(silent=True) or {}).get("text", ""))
        return jsonify({"entries": entries})

    @app.post("/api/start")
    def start() -> Any:
        body = request.get_json(silent=True) or {}
        entries = body.get("entries", [])
        if not isinstance(entries, list) or not entries:
            return jsonify({"error": "No valid links to download"}), 400
        output_folder = str(body.get("output_folder") or Path.cwd() / "output")
        options = {
            "quality": str(body.get("quality", "best")),
            "retries": int(body.get("retries", 3)),
            "timeout": int(body.get("timeout", 30)),
        }
        service = app.config["SERVICE"]
        for entry in entries:
            if entry.get("status") != "Queued":
                continue
            service.add(entry["url"], entry.get("platform", "Unknown"), output_folder, options)
        return jsonify({"jobs": service.status()})

    @app.get("/api/status")
    def status() -> Any:
        return jsonify({"jobs": app.config["SERVICE"].status()})

    @app.post("/api/cancel")
    def cancel() -> Any:
        body = request.get_json(silent=True) or {}
        job_id = body.get("id")
        if job_id:
            app.config["SERVICE"].cancel(str(job_id))
        else:
            app.config["SERVICE"].cancel_all()
        return jsonify({"jobs": app.config["SERVICE"].status()})

    return app


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run the video downloader web UI")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", default=5000, type=int, help="Port (default: 5000)")
    parser.add_argument("--debug", action="store_true", help="Enable Flask debug mode")
    parser.add_argument("--workers", default=4, type=int, help="Maximum concurrent downloads")
    args = parser.parse_args()
    app = create_app(DownloadService(max_workers=args.workers))
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True)


if __name__ == "__main__":
    main()
