from __future__ import annotations

from pathlib import Path
import csv
from typing import Iterable, Mapping
from openpyxl import Workbook


REPORT_COLUMNS = ["Original row number", "Original URL", "Detected platform", "Download status", "Local file path", "File name", "File size", "Duration", "Download start time", "Download completion time", "Error message", "Number of retry attempts"]


def export_report(rows: Iterable[Mapping[str, object]], path: str | Path) -> None:
    target = Path(path)
    data = [{column: row.get(column, "") for column in REPORT_COLUMNS} for row in rows]
    if target.suffix.lower() == ".csv":
        with target.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=REPORT_COLUMNS)
            writer.writeheader(); writer.writerows(data)
        return
    workbook = Workbook(); sheet = workbook.active; sheet.title = "Download Report"
    sheet.append(REPORT_COLUMNS)
    for row in data: sheet.append([row[column] for column in REPORT_COLUMNS])
    workbook.save(target)

