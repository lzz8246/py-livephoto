import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
from moviepy.editor import AudioFileClip, VideoFileClip
from PyQt5.QtCore import QPoint, QRect, QSize, Qt
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QDoubleSpinBox,
    QVBoxLayout,
    QWidget,
)


@dataclass
class CropSelection:
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def width(self) -> int:
        return self.x2 - self.x1

    @property
    def height(self) -> int:
        return self.y2 - self.y1


class CropLabel(QLabel):
    """Label that supports dragging a rubber band to select a crop rectangle."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 180)
        self.setAlignment(Qt.AlignCenter)
        self._rubber_band = None
        self._origin: Optional[QPoint] = None
        self._pixmap_size: Optional[QRect] = None

    def set_frame(self, pixmap: QPixmap):
        self.setPixmap(pixmap)
        self.setFixedSize(pixmap.size())
        self._pixmap_size = pixmap.rect()
        self.clear_selection()

    def clear_selection(self):
        if self._rubber_band:
            self._rubber_band.hide()
            self._rubber_band = None
        self._origin = None

    def mousePressEvent(self, event):
        if not self.pixmap():
            return
        self._origin = event.pos()
        if not self._rubber_band:
            from PyQt5.QtWidgets import QRubberBand

            self._rubber_band = QRubberBand(QRubberBand.Rectangle, self)
        self._rubber_band.setGeometry(QRect(self._origin, QSize(1, 1)))
        self._rubber_band.show()

    def mouseMoveEvent(self, event):
        if self._rubber_band and self._origin:
            rect = QRect(self._origin, event.pos()).normalized()
            self._rubber_band.setGeometry(rect)

    def mouseReleaseEvent(self, event):
        if self._rubber_band and self._origin:
            rect = QRect(self._origin, event.pos()).normalized()
            self._rubber_band.setGeometry(rect)

    def get_crop(self) -> Optional[CropSelection]:
        if not self._rubber_band or not self._pixmap_size:
            return None

        selection = self._rubber_band.geometry().intersected(self._pixmap_size)
        if selection.width() < 2 or selection.height() < 2:
            return None

        return CropSelection(
            x1=selection.left(),
            y1=selection.top(),
            x2=selection.right(),
            y2=selection.bottom(),
        )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live Photo Maker")
        self.resize(960, 640)
        self.video_path: Optional[Path] = None
        self.duration: float = 0.0

        central = QWidget()
        layout = QGridLayout()
        central.setLayout(layout)
        self.setCentralWidget(central)

        # File selectors
        self.video_edit = QLineEdit()
        browse_video = QPushButton("选择视频…")
        browse_video.clicked.connect(self._browse_video)

        self.audio_edit = QLineEdit()
        browse_audio = QPushButton("选择音频…")
        browse_audio.clicked.connect(self._browse_audio)

        file_box = QGroupBox("输入文件")
        file_layout = QGridLayout()
        file_layout.addWidget(QLabel("视频"), 0, 0)
        file_layout.addWidget(self.video_edit, 0, 1)
        file_layout.addWidget(browse_video, 0, 2)
        file_layout.addWidget(QLabel("自定义音频"), 1, 0)
        file_layout.addWidget(self.audio_edit, 1, 1)
        file_layout.addWidget(browse_audio, 1, 2)
        file_box.setLayout(file_layout)

        # Timing controls
        timing_box = QGroupBox("剪辑")
        timing_layout = QGridLayout()
        timing_box.setLayout(timing_layout)
        self.start_spin = self._build_time_spin()
        self.end_spin = self._build_time_spin()
        self.cover_spin = self._build_time_spin()

        timing_layout.addWidget(QLabel("开始时间 (秒)"), 0, 0)
        timing_layout.addWidget(self.start_spin, 0, 1)
        timing_layout.addWidget(QLabel("结束时间 (秒)"), 1, 0)
        timing_layout.addWidget(self.end_spin, 1, 1)
        timing_layout.addWidget(QLabel("封面帧时间 (秒)"), 2, 0)
        timing_layout.addWidget(self.cover_spin, 2, 1)

        # Audio choice
        audio_box = QGroupBox("音频")
        audio_layout = QHBoxLayout()
        audio_box.setLayout(audio_layout)
        self.audio_group = QButtonGroup(self)
        self.radio_original = QRadioButton("使用视频原音频")
        self.radio_custom = QRadioButton("使用自定义音频")
        self.radio_original.setChecked(True)
        self.audio_group.addButton(self.radio_original)
        self.audio_group.addButton(self.radio_custom)
        audio_layout.addWidget(self.radio_original)
        audio_layout.addWidget(self.radio_custom)

        # Crop preview
        self.crop_label = CropLabel()
        crop_box = QGroupBox("裁剪 (拖拽选择矩形)")
        crop_layout = QVBoxLayout()
        crop_layout.addWidget(self.crop_label)
        crop_box.setLayout(crop_layout)

        load_frame_btn = QPushButton("载入帧进行裁剪预览")
        load_frame_btn.clicked.connect(self._load_frame_preview)
        export_btn = QPushButton("导出 Live Photo")
        export_btn.clicked.connect(self._export)

        layout.addWidget(file_box, 0, 0)
        layout.addWidget(timing_box, 1, 0)
        layout.addWidget(audio_box, 2, 0)
        layout.addWidget(crop_box, 0, 1, 3, 1)
        layout.addWidget(load_frame_btn, 3, 0)
        layout.addWidget(export_btn, 3, 1)

    def _build_time_spin(self) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(0.0, 3600.0)
        spin.setDecimals(3)
        spin.setSingleStep(0.1)
        return spin

    def _browse_video(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择视频", "", "视频文件 (*.mp4 *.mov *.mkv *.avi)")
        if path:
            self.video_edit.setText(path)
            self._load_video_info(Path(path))

    def _browse_audio(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择音频", "", "音频文件 (*.mp3 *.wav *.m4a *.aac)")
        if path:
            self.audio_edit.setText(path)
            self.radio_custom.setChecked(True)

    def _load_video_info(self, path: Path):
        try:
            with VideoFileClip(str(path)) as clip:
                self.duration = float(clip.duration)
        except Exception as exc:
            QMessageBox.critical(self, "加载失败", f"无法加载视频: {exc}")
            return

        self.video_path = path
        self.start_spin.setMaximum(self.duration)
        self.end_spin.setMaximum(self.duration)
        self.cover_spin.setMaximum(self.duration)
        self.end_spin.setValue(self.duration)
        self.cover_spin.setValue(min(1.0, self.duration))
        self.statusBar().showMessage(f"视频时长: {self.duration:.2f} 秒")

    def _load_frame_preview(self):
        if not self.video_path:
            QMessageBox.warning(self, "未选择视频", "请先选择一个视频文件。")
            return

        timestamp = min(max(self.cover_spin.value(), 0.0), self.duration or 0)
        try:
            with VideoFileClip(str(self.video_path)) as clip:
                timestamp = min(timestamp, float(clip.duration))
                frame = clip.get_frame(timestamp)
        except Exception as exc:
            QMessageBox.critical(self, "加载帧失败", f"无法读取视频帧: {exc}")
            return

        pixmap = self._frame_to_pixmap(frame)
        self.crop_label.set_frame(pixmap)
        self.statusBar().showMessage("拖拽选择裁剪区域，留空则不裁剪。")

    def _frame_to_pixmap(self, frame: np.ndarray) -> QPixmap:
        h, w, _ = frame.shape
        image = QImage(frame.data, w, h, 3 * w, QImage.Format_RGB888)
        return QPixmap.fromImage(image).scaled(640, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def _export(self):
        if not self.video_path:
            QMessageBox.warning(self, "未选择视频", "请先选择一个视频文件。")
            return

        start = max(0.0, self.start_spin.value())
        end = self.end_spin.value() or start
        if end <= start:
            QMessageBox.warning(self, "时间范围不正确", "结束时间必须大于开始时间。")
            return

        save_path, _ = QFileDialog.getSaveFileName(
            self, "保存 Live Photo 视频", str(self.video_path.with_suffix("_live.mov")), "MOV 视频 (*.mov)"
        )
        if not save_path:
            return

        try:
            self._process_video(Path(save_path), start, end)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))
            return

        QMessageBox.information(self, "完成", "Live Photo 已导出，包括视频和封面图像。")

    def _process_video(self, output_path: Path, start: float, end: float):
        crop_selection = self.crop_label.get_crop()
        use_custom_audio = self.radio_custom.isChecked() and self.audio_edit.text().strip()

        with VideoFileClip(str(self.video_path)).subclip(start, end) as clip:
            working_clip = clip

            # Apply crop if selected
            if crop_selection and self.crop_label.pixmap():
                pixmap_rect = self.crop_label.pixmap().rect()
                frame_w, frame_h = clip.size
                scale_x = frame_w / pixmap_rect.width()
                scale_y = frame_h / pixmap_rect.height()
                x1 = int(crop_selection.x1 * scale_x)
                y1 = int(crop_selection.y1 * scale_y)
                x2 = int(crop_selection.x2 * scale_x)
                y2 = int(crop_selection.y2 * scale_y)
                working_clip = working_clip.crop(x1=x1, y1=y1, x2=x2, y2=y2)

            # Handle audio
            if use_custom_audio:
                audio_path = Path(self.audio_edit.text().strip())
                if not audio_path.exists():
                    raise FileNotFoundError(f"找不到音频文件: {audio_path}")
                with AudioFileClip(str(audio_path)) as audio:
                    audio = audio.subclip(0, working_clip.duration)
                    working_clip = working_clip.set_audio(audio)
            elif self.radio_original.isChecked():
                working_clip = working_clip.set_audio(clip.audio)
            else:
                working_clip = working_clip.without_audio()

            # Export video
            output_path.parent.mkdir(parents=True, exist_ok=True)
            working_clip.write_videofile(
                str(output_path),
                codec="libx264",
                audio_codec="aac",
                temp_audiofile=str(output_path.with_suffix(".temp-audio.m4a")),
                remove_temp=True,
            )

            cover_time = min(max(self.cover_spin.value(), 0.0), working_clip.duration)
            cover_frame = working_clip.get_frame(cover_time)

        cover_image = self._frame_to_pixmap(cover_frame).toImage()
        cover_path = output_path.with_name(f"{output_path.stem}_cover.jpg")
        cover_image.save(str(cover_path), "JPEG")


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
