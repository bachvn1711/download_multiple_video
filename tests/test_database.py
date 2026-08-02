from video_downloader.database.database import Database


def test_database_upsert(tmp_path) -> None:
    database = Database(tmp_path / "history.db")
    database.upsert({"original_url": "u", "resolved_url": "u", "platform": "TikTok", "video_id": "1", "status": "Completed"})
    assert database.find("TikTok", "1")["status"] == "Completed"
    database.close()

