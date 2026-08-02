from video_downloader.downloader.filename_manager import build_filename, output_path


def test_filename_sanitizes_path_traversal() -> None:
    name = build_filename("TikTok", "../user", "20240101", "1", 'a:b?c', "mp4")
    assert "/" not in name and "\\" not in name
    assert output_path("output", "TikTok", name).parts[-1] == name

