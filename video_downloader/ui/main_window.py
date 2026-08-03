from __future__ import annotations

from pathlib import Path
from PySide6.QtCore import QThread, Signal, QObject
from PySide6.QtWidgets import QMainWindow, QWidget, QTabWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QFileDialog, QTableWidget, QTableWidgetItem, QLabel, QComboBox, QSpinBox, QMessageBox
from video_downloader.sources.excel_reader import read_urls, ImportedURL
from video_downloader.reports.report_generator import export_report
from video_downloader.downloader.download_worker import ChannelVideo, DownloadWorker, download_video, scan_public_channel
from video_downloader.downloader.error_classifier import AUTHENTICATION_REQUIRED, COOKIES_REQUIRED, classify_extraction_error


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__(); self.setWindowTitle("Multi-Platform Video Downloader"); self.resize(1100, 700); self.rows: list[ImportedURL] = []; self.threads: list[QThread] = []; self.channel_videos: list[ChannelVideo] = []
        tabs = QTabWidget(); tabs.addTab(self._excel_tab(), "Excel URL Download"); tabs.addTab(self._channel_tab(), "Channel Download"); self.setCentralWidget(tabs)

    def _excel_tab(self) -> QWidget:
        widget = QWidget(); layout = QVBoxLayout(widget); controls = QHBoxLayout()
        upload = QPushButton("Upload Excel"); upload.clicked.connect(self._import); controls.addWidget(upload)
        self.output = QLineEdit(str(Path.cwd() / "output")); controls.addWidget(self.output)
        choose = QPushButton("Output folder"); choose.clicked.connect(self._choose_folder); controls.addWidget(choose)
        self.quality = QComboBox(); self.quality.addItems(["Best available", "1080p or lower", "720p or lower", "Audio only"]); controls.addWidget(self.quality)
        self.concurrent = QSpinBox(); self.concurrent.setRange(1, 8); self.concurrent.setValue(1); controls.addWidget(QLabel("Concurrent")); controls.addWidget(self.concurrent)
        layout.addLayout(controls)
        # Cookies file row — required for Douyin and other cookie-gated platforms
        cookies_row = QHBoxLayout()
        cookies_row.addWidget(QLabel("Cookies file (for Douyin etc.):"))
        self.cookiefile = QLineEdit(); self.cookiefile.setPlaceholderText("Optional — Netscape cookies.txt exported from your browser")
        cookies_row.addWidget(self.cookiefile)
        choose_cookies = QPushButton("Browse…"); choose_cookies.clicked.connect(self._choose_cookiefile); cookies_row.addWidget(choose_cookies)
        layout.addLayout(cookies_row)
        actions = QHBoxLayout()
        for text, slot in [("Start", self._start), ("Pause", self._pause), ("Cancel", self._cancel), ("Retry failed", self._retry), ("Export report", self._export)]:
            button = QPushButton(text); button.clicked.connect(slot); actions.addWidget(button)
        layout.addLayout(actions); self.table = QTableWidget(0, 9); self.table.setHorizontalHeaderLabels(["Row", "URL", "Platform", "Status", "Progress", "Speed", "ETA", "File name", "Error"]); layout.addWidget(self.table); return widget

    def _channel_tab(self) -> QWidget:
        widget = QWidget(); layout = QVBoxLayout(widget); controls = QHBoxLayout()
        self.channel_url = QLineEdit(); self.channel_url.setPlaceholderText("Public TikTok, Facebook, or Douyin profile URL"); controls.addWidget(self.channel_url)
        controls.addWidget(QLabel("Max videos")); self.channel_limit = QSpinBox(); self.channel_limit.setRange(1, 1000); self.channel_limit.setValue(100); controls.addWidget(self.channel_limit)
        controls.addWidget(QLabel("Quality")); self.channel_quality = QComboBox(); self.channel_quality.addItems(["Best available", "1080p or lower", "720p or lower", "Audio only"]); controls.addWidget(self.channel_quality)
        scan = QPushButton("Scan channel"); scan.clicked.connect(self._scan); controls.addWidget(scan); download = QPushButton("Download listed"); download.clicked.connect(self._download_listed); controls.addWidget(download); layout.addLayout(controls)
        output_row = QHBoxLayout(); output_row.addWidget(QLabel("Output folder")); self.channel_output = QLineEdit(str(Path.cwd() / "output")); output_row.addWidget(self.channel_output); choose = QPushButton("Browse"); choose.clicked.connect(self._choose_channel_folder); output_row.addWidget(choose); layout.addLayout(output_row)
        layout.addWidget(QLabel("Public extractors only. The account owner must have rights to the listed videos. Login, CAPTCHA, private content, DRM, and security-control bypass are not supported.")); self.channel_table = QTableWidget(0, 6); self.channel_table.setHorizontalHeaderLabels(["Title", "Video URL", "Upload date", "Duration", "Thumbnail", "Status"]); layout.addWidget(self.channel_table); return widget

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select output folder")
        if folder: self.output.setText(folder)

    def _choose_channel_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select channel output folder")
        if folder: self.channel_output.setText(folder)

    def _choose_cookiefile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select cookies.txt", "", "Text files (*.txt);;All files (*)")
        if path: self.cookiefile.setText(path)

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open URL file", "", "Excel/CSV (*.xlsx *.xlsm *.csv)")
        if not path: return
        try: self.rows = read_urls(path)
        except Exception as exc: QMessageBox.critical(self, "Import failed", str(exc)); return
        self.table.setRowCount(len(self.rows))
        for index, row in enumerate(self.rows):
            values = [row.row_number, row.original_url, row.platform, row.status, "", "", "", "", row.error]
            for column, value in enumerate(values): self.table.setItem(index, column, QTableWidgetItem(str(value)))

    def _start(self) -> None:
        cookiefile = self.cookiefile.text().strip()
        for index, row in enumerate(self.rows):
            if row.status not in {"Queued", "Retry"}: continue
            opts = {"quality": "audio" if self.quality.currentIndex() == 3 else "best"}
            if cookiefile:
                opts["cookiefile"] = cookiefile
            thread = QThread(self); worker = DownloadWorker(row.original_url, self.output.text(), opts); worker.moveToThread(thread); thread.started.connect(worker.run); worker.progress.connect(lambda data, i=index: self._progress(i, data)); worker.finished.connect(lambda data, i=index: self._done(i, data)); worker.failed.connect(lambda error, i=index: self._failed(i, error)); worker.finished.connect(thread.quit); worker.failed.connect(thread.quit); thread.finished.connect(worker.deleteLater); thread.finished.connect(thread.deleteLater); self.threads.append(thread); self._set_status(index, "Downloading"); thread.start()

    def _set_status(self, row: int, status: str, error: str = "") -> None:
        self.table.item(row, 3).setText(status); self.table.item(row, 8).setText(error)
    def _progress(self, row: int, data: dict[str, object]) -> None: self.table.item(row, 4).setText(str(data.get("_percent_str", ""))); self.table.item(row, 5).setText(str(data.get("_speed_str", ""))); self.table.item(row, 6).setText(str(data.get("_eta", "")))
    def _done(self, row: int, data: dict[str, object]) -> None: self._set_status(row, "Completed"); self.table.item(row, 7).setText(Path(str(data.get("path", ""))).name)
    def _failed(self, row: int, error: str) -> None: self._set_status(row, error if error in {AUTHENTICATION_REQUIRED, COOKIES_REQUIRED} else "Failed", error)
    def _pause(self) -> None: QMessageBox.information(self, "Pause", "Pause is applied between queued downloads; active yt-dlp jobs can be cancelled safely.")
    def _cancel(self) -> None: QMessageBox.information(self, "Cancel", "Cancel requested. Active jobs can finish their current extractor operation.")
    def _retry(self) -> None:
        for row in self.rows:
            if row.status == "Failed": self.rows[self.rows.index(row)] = ImportedURL(row.row_number, row.original_url, row.platform, "Retry")
        self._start()
    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export report", "download_report.xlsx", "Excel/CSV (*.xlsx *.csv)")
        if path: export_report([], path)
    def _scan(self) -> None:
        channel_url = self.channel_url.text().strip()
        if not channel_url:
            QMessageBox.warning(self, "Channel scan", "Enter a public channel URL.")
            return
        thread = QThread(self)
        worker = ChannelScanWorker(channel_url, self.channel_limit.value())
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.scanned.connect(self._show_channel_videos)
        worker.failed.connect(lambda error: QMessageBox.warning(self, "Channel scan", error))
        worker.scanned.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self.threads.append(thread)
        thread.start()

    def _show_channel_videos(self, videos: list[ChannelVideo]) -> None:
        self.channel_videos = videos
        self.channel_table.setRowCount(len(videos))
        for index, video in enumerate(videos):
            values = [video.title, video.url, video.upload_date, video.duration or "", video.thumbnail, "Listed"]
            for column, value in enumerate(values):
                self.channel_table.setItem(index, column, QTableWidgetItem(str(value)))

    def _download_listed(self) -> None:
        if not self.channel_videos:
            QMessageBox.warning(self, "Channel download", "Scan a public channel before downloading.")
            return
        thread = QThread(self)
        worker = ChannelDownloadWorker(self.channel_videos, self.channel_output.text(), self._quality_value(self.channel_quality))
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.video_started.connect(lambda index: self.channel_table.item(index, 5).setText("Downloading"))
        worker.video_completed.connect(lambda index: self.channel_table.item(index, 5).setText("Completed"))
        worker.video_failed.connect(lambda index, error: self.channel_table.item(index, 5).setText(error))
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self.threads.append(thread)
        thread.start()

    @staticmethod
    def _quality_value(combo: QComboBox) -> str:
        return ("best", "1080p", "720p", "audio")[combo.currentIndex()]


class ChannelScanWorker(QObject):
    scanned = Signal(list)
    failed = Signal(str)

    def __init__(self, channel_url: str, max_videos: int) -> None:
        super().__init__()
        self._channel_url = channel_url
        self._max_videos = max_videos

    @Slot()
    def run(self) -> None:
        try:
            self.scanned.emit(scan_public_channel(self._channel_url, self._max_videos))
        except Exception as exc:
            self.failed.emit(str(exc))


class ChannelDownloadWorker(QObject):
    video_started = Signal(int)
    video_completed = Signal(int)
    video_failed = Signal(int, str)
    finished = Signal()

    def __init__(self, videos: list[ChannelVideo], output_folder: str, quality: str) -> None:
        super().__init__()
        self._videos = videos
        self._output_folder = output_folder
        self._quality = quality

    @Slot()
    def run(self) -> None:
        for index, video in enumerate(self._videos):
            self.video_started.emit(index)
            try:
                download_video(video.url, self._output_folder, {"quality": self._quality})
            except Exception as exc:
                self.video_failed.emit(index, classify_extraction_error(str(exc)))
            else:
                self.video_completed.emit(index)
        self.finished.emit()
