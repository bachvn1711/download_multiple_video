# Multi-Platform Video Downloader

Cross-platform PySide6 desktop application for downloading publicly accessible videos supported by yt-dlp from TikTok, Facebook, and Douyin URLs.

## Install and run

Install Python 3.11+, FFmpeg, and dependencies:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
python -m video_downloader.app
```

On Windows use `.venv\\Scripts\\pip.exe` and `.venv\\Scripts\\python.exe`. FFmpeg must be on `PATH` or configured in the settings implementation before merging separate video/audio streams.

## Web UI (browser)

A browser-based UI lets you paste a list of links or drop a `.csv` / `.xlsx` file, then start, monitor, and cancel downloads without installing the desktop app:

```bash
.venv/bin/python -m video_downloader.web.server --port 5000
```

On Windows use `.venv\\Scripts\\python.exe -m video_downloader.web.server`. Open http://127.0.0.1:5000. Optional flags: `--host`, `--port`, `--debug`, and `--workers N` to cap concurrent downloads (default 4).

The Excel tab accepts `.xlsx`, `.xlsm`, and `.csv`, reads column A, preserves source row numbers, labels invalid and duplicate rows, and exports reports as Excel or CSV. The channel tab is intentionally conservative: public channel enumeration is extractor-dependent and must be provided by yt-dlp; unavailable listings are reported rather than bypassed.

## Compliance and limitations

Use only public content for which you have permission. This project does not implement login, cookie handling, CAPTCHA bypass, DRM circumvention, private-account access, paywall bypass, or other access-control circumvention. Platform extractors, regional availability, channel listing, and Terms of Service can change independently of this application.

Downloads run in Qt worker threads. yt-dlp handles resumable transfers and extractor retries. SQLite history schema is initialized locally, and no URLs or media are uploaded to a service. Official TikTok, Facebook, and Douyin credentials are optional; they do not enable unrestricted downloading. A blocked or authentication-required public URL is marked `Authentication or platform access required` and remaining downloads continue.

## Tests

```bash
pytest -q
```

## Verification status

Automated core tests cover Excel parsing, platform policy detection, safe filenames, SQLite upsert/history, and report CSV export. Real downloads and channel scans are not run in tests because they depend on live third-party services. A production release should additionally exercise the manual test plan from the specification against permitted public URLs, with network and FFmpeg available.
