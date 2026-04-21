#!/usr/bin/env python3
"""PySide6 GUI: YouTube URLs + local media → karaoke / guide outputs."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import traceback
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QSettings, QThread, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from karaoke_pipeline import KaraokeJobOptions, run_karaoke_job, sanitize_job_slug
from update_checker import check_for_update, get_current_version
from youtube_download import download_youtube_video, yt_dlp_argv0


class UpdateCheckWorker(QObject):
    update_found = Signal(str)  # emits latest_tag when an update is available

    def __init__(self, current_version: str, settings: QSettings) -> None:
        super().__init__()
        self._version = current_version
        self._settings = settings

    @Slot()
    def run(self) -> None:
        available, latest = check_for_update(self._version, settings=self._settings)
        if available and latest:
            self.update_found.emit(latest)


def unique_job_subdir(output_root: Path, base: str) -> str:
    """Return ``base`` or ``base_2``, ``base_3``, … so ``output_root / name`` does not exist."""
    base = sanitize_job_slug(base)
    if not (output_root / base).exists():
        return base
    n = 2
    while (output_root / f"{base}_{n}").exists():
        n += 1
    return f"{base}_{n}"


class Worker(QObject):
    log_line = Signal(str)
    job_finished = Signal(str, bool)
    all_done = Signal()

    def __init__(
        self,
        urls: list[str],
        files: list[Path],
        output_root: Path,
        karaoke_video: bool,
        guide_video: bool,
        karaoke_audio: bool,
        guide_audio: bool,
        guide_vocal_percent: int,
        keep_intermediates: bool,
    ):
        super().__init__()
        self.urls = urls
        self.files = files
        self.output_root = output_root
        self.karaoke_video = karaoke_video
        self.guide_video = guide_video
        self.karaoke_audio = karaoke_audio
        self.guide_audio = guide_audio
        self.guide_vocal_percent = guide_vocal_percent
        self.keep_intermediates = keep_intermediates
        self._cancel = False

    def request_cancel(self) -> None:
        self._cancel = True

    def _log(self, msg: str) -> None:
        self.log_line.emit(msg)

    @Slot()
    def run(self) -> None:
        out = self.output_root
        out.mkdir(parents=True, exist_ok=True)

        if not any(
            [
                self.karaoke_video,
                self.guide_video,
                self.karaoke_audio,
                self.guide_audio,
            ]
        ):
            self.log_line.emit("No output types selected.")
            self.all_done.emit()
            return

        for url in self.urls:
            if self._cancel:
                break
            url = url.strip()
            if not url:
                continue
            self.log_line.emit(f"--- URL: {url[:80]}...")
            scratch = Path(tempfile.mkdtemp(prefix="yt_", dir=out))
            try:
                vid = download_youtube_video(url, scratch, log=self._log)
                if not vid:
                    self.job_finished.emit(url, False)
                    continue
                subdir = unique_job_subdir(out, vid.stem)
                opts = KaraokeJobOptions(
                    output_root=out,
                    output_karaoke_video=self.karaoke_video,
                    output_guide_video=self.guide_video,
                    output_karaoke_audio=self.karaoke_audio,
                    output_guide_audio=self.guide_audio,
                    guide_vocal_percent=self.guide_vocal_percent,
                    keep_intermediates=self.keep_intermediates,
                    job_subdir=subdir,
                )
                res = run_karaoke_job(vid, opts, log=self._log)
                self.job_finished.emit(url, res.ok)
            except Exception as e:
                self.log_line.emit(str(e))
                self.log_line.emit(traceback.format_exc())
                self.job_finished.emit(url, False)
            finally:
                shutil.rmtree(scratch, ignore_errors=True)

        for fp in self.files:
            if self._cancel:
                break
            fp = fp.resolve()
            label = str(fp)
            self.log_line.emit(f"--- File: {fp.name}")
            try:
                subdir = unique_job_subdir(out, fp.stem)
                opts = KaraokeJobOptions(
                    output_root=out,
                    output_karaoke_video=self.karaoke_video,
                    output_guide_video=self.guide_video,
                    output_karaoke_audio=self.karaoke_audio,
                    output_guide_audio=self.guide_audio,
                    guide_vocal_percent=self.guide_vocal_percent,
                    keep_intermediates=self.keep_intermediates,
                    job_subdir=subdir,
                )
                res = run_karaoke_job(fp, opts, log=self._log)
                self.job_finished.emit(label, res.ok)
            except Exception as e:
                self.log_line.emit(str(e))
                self.log_line.emit(traceback.format_exc())
                self.job_finished.emit(label, False)

        self.all_done.emit()


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Karaoke / guide track")
        self.resize(720, 640)

        self.settings = QSettings("yt-playlist", "karaoke_gui")
        self._thread: Optional[QThread] = None
        self._worker: Optional[Worker] = None
        self._update_thread: Optional[QThread] = None
        self._update_worker: Optional[UpdateCheckWorker] = None

        root = QVBoxLayout(self)

        url_box = QGroupBox("YouTube URLs (one per line)")
        url_l = QVBoxLayout(url_box)
        self.url_edit = QPlainTextEdit()
        self.url_edit.setPlaceholderText("https://www.youtube.com/watch?v=...")
        url_l.addWidget(self.url_edit)
        root.addWidget(url_box)

        file_row = QHBoxLayout()
        self.file_list = QPlainTextEdit()
        self.file_list.setReadOnly(True)
        self.file_list.setMaximumHeight(100)
        self.file_list.setPlaceholderText("No files added")
        btn_add_files = QPushButton("Add files…")
        btn_add_files.clicked.connect(self._add_files)
        file_row.addWidget(self.file_list, 1)
        file_row.addWidget(btn_add_files, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(file_row)

        opt_box = QGroupBox("Outputs")
        og = QGridLayout(opt_box)
        self.cb_karaoke_video = QCheckBox("Karaoke video (instrumental)")
        self.cb_guide_video = QCheckBox("Guide video (instrumental + quiet vocals)")
        self.cb_karaoke_audio = QCheckBox("Karaoke audio (.mp3)")
        self.cb_guide_audio = QCheckBox("Guide audio (.mp3)")
        self.cb_keep = QCheckBox("Keep stems / intermediates")
        self.cb_karaoke_video.setChecked(True)
        og.addWidget(self.cb_karaoke_video, 0, 0)
        og.addWidget(self.cb_guide_video, 0, 1)
        og.addWidget(self.cb_karaoke_audio, 1, 0)
        og.addWidget(self.cb_guide_audio, 1, 1)
        og.addWidget(self.cb_keep, 2, 0, 1, 2)
        root.addWidget(opt_box)

        guide_row = QHBoxLayout()
        guide_row.addWidget(QLabel("Guide vocal level (%):"))
        self.spin_vocal = QSpinBox()
        self.spin_vocal.setRange(1, 100)
        self.spin_vocal.setValue(15)
        guide_row.addWidget(self.spin_vocal)
        guide_row.addStretch()
        root.addLayout(guide_row)

        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Output folder:"))
        self.out_edit = QLineEdit()
        default_out = Path.home() / "Movies" / "KaraokeOut"
        self.out_edit.setText(
            self.settings.value("output_dir", str(default_out), str)
        )
        btn_out = QPushButton("Browse…")
        btn_out.clicked.connect(self._browse_out)
        out_row.addWidget(self.out_edit, 1)
        out_row.addWidget(btn_out)
        root.addLayout(out_row)

        btn_row = QHBoxLayout()
        self.btn_start = QPushButton("Start")
        self.btn_start.clicked.connect(self._start)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel)
        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addStretch()
        root.addLayout(btn_row)

        # Update banner (hidden until an update is detected)
        self._update_banner = QWidget()
        self._update_banner.setStyleSheet(
            "background:#fffbcc; border:1px solid #e6d800; border-radius:4px; padding:2px;"
        )
        banner_row = QHBoxLayout(self._update_banner)
        banner_row.setContentsMargins(8, 4, 8, 4)
        self._update_label = QLabel()
        self._update_label.setOpenExternalLinks(False)
        btn_dismiss = QPushButton("×")
        btn_dismiss.setFixedSize(20, 20)
        btn_dismiss.setFlat(True)
        btn_dismiss.clicked.connect(self._update_banner.hide)
        banner_row.addWidget(self._update_label, 1)
        banner_row.addWidget(btn_dismiss)
        self._update_banner.hide()
        root.addWidget(self._update_banner)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        root.addWidget(self.log, 1)

        self._file_paths: list[Path] = []

        # Start update check in the background after the window is constructed
        self._start_update_check()

    def _start_update_check(self) -> None:
        current = get_current_version()
        self._update_thread = QThread()
        self._update_worker = UpdateCheckWorker(current, self.settings)
        self._update_worker.moveToThread(self._update_thread)
        self._update_thread.started.connect(self._update_worker.run)
        self._update_worker.update_found.connect(self._on_update_found)
        self._update_worker.update_found.connect(self._update_thread.quit)
        self._update_thread.finished.connect(self._update_thread.deleteLater)
        self._update_thread.start()

    @Slot(str)
    def _on_update_found(self, latest: str) -> None:
        self._update_label.setText(
            f"Update available ({latest}) — re-run install.sh to upgrade"
        )
        self._update_banner.show()

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Video or audio",
            "",
            "Media (*.mp4 *.mkv *.mov *.webm *.m4v *.mp3 *.m4a *.wav *.flac *.ogg);;All (*.*)",
        )
        for p in paths:
            path = Path(p)
            if path not in self._file_paths:
                self._file_paths.append(path)
        self.file_list.setPlainText("\n".join(str(p) for p in self._file_paths))

    def _browse_out(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Output folder", self.out_edit.text())
        if d:
            self.out_edit.setText(d)

    def _start(self) -> None:
        if self._thread and self._thread.isRunning():
            return

        urls = [u.strip() for u in self.url_edit.toPlainText().splitlines() if u.strip()]
        if not urls and not self._file_paths:
            QMessageBox.warning(self, "Nothing to do", "Add at least one URL or file.")
            return

        out = Path(self.out_edit.text().strip() or str(Path.home() / "Movies" / "KaraokeOut"))
        self.settings.setValue("output_dir", str(out))

        if not shutil.which("ffmpeg"):
            QMessageBox.critical(self, "ffmpeg", "ffmpeg not found in PATH.")
            return
        if urls:
            ytdlp_ok = False
            try:
                r = subprocess.run(
                    yt_dlp_argv0() + ["--version"],
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
                ytdlp_ok = r.returncode == 0
            except (FileNotFoundError, subprocess.TimeoutExpired):
                pass
            if not ytdlp_ok:
                QMessageBox.critical(
                    self,
                    "yt-dlp",
                    "yt-dlp is not available for this Python (needed for URLs).\n\n"
                    "In the project folder: python3 -m pip install -r requirements.txt",
                )
                return

        self.btn_start.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.log.clear()

        self._thread = QThread()
        self._worker = Worker(
            urls=urls,
            files=list(self._file_paths),
            output_root=out,
            karaoke_video=self.cb_karaoke_video.isChecked(),
            guide_video=self.cb_guide_video.isChecked(),
            karaoke_audio=self.cb_karaoke_audio.isChecked(),
            guide_audio=self.cb_guide_audio.isChecked(),
            guide_vocal_percent=self.spin_vocal.value(),
            keep_intermediates=self.cb_keep.isChecked(),
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.log_line.connect(self._append_log)
        self._worker.job_finished.connect(self._on_job_finished)
        self._worker.all_done.connect(self._on_all_done)
        self._thread.start()

    def _append_log(self, line: str) -> None:
        self.log.appendPlainText(line)

    def _on_job_finished(self, label: str, ok: bool) -> None:
        status = "OK" if ok else "FAILED"
        self.log.appendPlainText(f"=== {status}: {label[:120]}")

    @Slot()
    def _on_all_done(self) -> None:
        self.btn_start.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        if self._thread:
            self._thread.quit()
            self._thread.wait()
            self._thread = None
        self._worker = None
        self.log.appendPlainText("All jobs finished.")

    def _cancel(self) -> None:
        if self._worker:
            self._worker.request_cancel()
            self.log.appendPlainText("Cancel requested (stops after current job)…")


def main() -> None:
    app = QApplication([])
    w = MainWindow()
    w.show()
    app.exec()


if __name__ == "__main__":
    main()
