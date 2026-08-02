from pathlib import Path
from openpyxl import Workbook
from video_downloader.sources.excel_reader import read_urls


def test_header_blanks_duplicates_and_invalid(tmp_path: Path) -> None:
    path = tmp_path / "input.xlsx"; workbook = Workbook(); sheet = workbook.active; sheet.append(["URL"]); sheet.append(["https://www.tiktok.com/@a/video/1"]); sheet.append([None]); sheet.append(["https://www.tiktok.com/@a/video/1"]); sheet.append(["not-url"]); workbook.save(path)
    rows = read_urls(path)
    assert [row.row_number for row in rows] == [2, 4, 5]
    assert rows[0].platform == "TikTok" and rows[1].status == "Duplicate" and rows[2].status == "Invalid"

