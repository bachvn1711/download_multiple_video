from video_downloader.downloader.error_classifier import AUTHENTICATION_REQUIRED, classify_extraction_error


def test_authentication_and_platform_blocks_are_user_facing() -> None:
    assert classify_extraction_error("This video requires login") == AUTHENTICATION_REQUIRED
    assert classify_extraction_error("HTTP Error 403: Forbidden") == AUTHENTICATION_REQUIRED


def test_unrelated_errors_are_preserved() -> None:
    assert classify_extraction_error("Network timeout") == "Network timeout"
