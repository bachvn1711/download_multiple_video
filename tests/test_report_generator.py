from video_downloader.reports.report_generator import export_report, REPORT_COLUMNS


def test_export_csv(tmp_path) -> None:
    path = tmp_path / "report.csv"; export_report([{"Original URL": "u", "Download status": "Failed"}], path)
    assert path.read_text(encoding="utf-8-sig").splitlines()[0].startswith("Original row number")

