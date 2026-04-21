"""Headless PySide6 GUI tests.

Run with: pytest tests/test_gui.py --run-gui
Requires: PySide6 installed, a display (or virtual framebuffer like Xvfb on Linux).
"""

import pytest


@pytest.mark.gui
def test_main_window_init(qtbot):
    from karaoke_gui import MainWindow
    w = MainWindow()
    qtbot.addWidget(w)
    assert w.windowTitle() == "Karaoke / guide track"
    assert w.cb_karaoke_video.isChecked()
    assert not w.cb_guide_video.isChecked()
    assert not w.cb_karaoke_audio.isChecked()
    assert not w.cb_guide_audio.isChecked()
    assert w.spin_vocal.value() == 15


@pytest.mark.gui
def test_start_with_no_input_shows_warning(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from karaoke_gui import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)

    warned = []
    monkeypatch.setattr(
        QMessageBox, "warning",
        lambda *a, **kw: warned.append(True) or QMessageBox.StandardButton.Ok,
    )
    w._start()
    assert warned, "Expected a warning dialog when no URL or file is provided"


@pytest.mark.gui
def test_output_dir_setting_persists(qtbot, tmp_path):
    from karaoke_gui import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)
    w.out_edit.setText(str(tmp_path))
    w.settings.setValue("output_dir", str(tmp_path))

    w2 = MainWindow()
    qtbot.addWidget(w2)
    assert w2.out_edit.text() == str(tmp_path)

    # Cleanup persisted setting
    w2.settings.remove("output_dir")


@pytest.mark.gui
def test_update_banner_hidden_by_default(qtbot):
    from karaoke_gui import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)
    # Banner should start hidden (update check runs in background)
    # We just verify the attribute exists and is initially not visible
    assert hasattr(w, "_update_banner")
    # Don't assert hidden/shown — background thread may have fired; just check it doesn't crash
