from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import csv
from openpyxl import load_workbook
from . import __name__
from video_downloader.utils.validators import detect_platform, normalize_url


@dataclass(frozen=True)
class ImportedURL:
    row_number: int
    original_url: str
    platform: str
    status: str
    error: str = ""


HEADERS = {"url", "link", "video url", "video link"}


def read_urls(path: str | Path) -> list[ImportedURL]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    if source.suffix.lower() == ".csv":
        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
    elif source.suffix.lower() in {".xlsx", ".xlsm"}:
        workbook = load_workbook(source, read_only=True, data_only=True)
        try:
            rows = [[cell for cell in row] for row in workbook.worksheets[0].iter_rows(min_col=1, max_col=1, values_only=True)]
        finally:
            workbook.close()
    else:
        raise ValueError("Only .xlsx, .xlsm, and .csv files are supported")
    if not rows:
        return []
    result: list[ImportedURL] = []
    seen: set[str] = set()
    start = 2 if str(rows[0][0] or "").strip().lower() in HEADERS else 1
    for row_number, row in enumerate(rows[start - 1:], start=start):
        value = str(row[0] or "").strip()
        if not value:
            continue
        if value in seen:
            result.append(ImportedURL(row_number, value, detect_platform(value), "Duplicate"))
            continue
        seen.add(value)
        try:
            platform = detect_platform(normalize_url(value))
            if platform == "Unknown":
                raise ValueError("Unsupported platform")
            result.append(ImportedURL(row_number, value, platform, "Queued"))
        except (ValueError, TypeError) as exc:
            result.append(ImportedURL(row_number, value, "Unknown", "Invalid", str(exc)))
    return result

