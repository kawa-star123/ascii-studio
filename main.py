import os
import sys
import time
import glob
import random
import shutil
import subprocess
import tempfile
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import Qt, QTimer, QThread, Signal, QUrl, QSize, QPointF
from PySide6.QtGui import (
    QKeySequence, QShortcut, QPainter, QColor, QFont, QFontMetrics,
    QAction, QPen, QPainterPath
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QFileDialog, QComboBox, QSlider, QFrame,
    QSplitter, QStatusBar, QTabWidget, QCheckBox, QProgressBar,
    QSpinBox, QStyle, QColorDialog
)


def find_ffmpeg():
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass

    sys_exe = shutil.which("ffmpeg")
    if sys_exe and os.path.exists(sys_exe):
        return sys_exe

    search_dirs = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            search_dirs.append(meipass)
            search_dirs.append(os.path.join(meipass, "imageio_ffmpeg", "binaries"))
        search_dirs.append(os.path.dirname(sys.executable))
    else:
        search_dirs.append(os.path.dirname(os.path.abspath(__file__)))

    for d in search_dirs:
        if not d or not os.path.isdir(d):
            continue
        for pat in ("ffmpeg*.exe", "ffmpeg"):
            matches = glob.glob(os.path.join(d, pat))
            if matches:
                return matches[0]
    return None


FFMPEG_EXE = find_ffmpeg()

STYLES = {
    "Standard ASCII": (" .:-=+*#%@8B$", 0.50),
    "Dense ASCII": (" .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$", 0.50),
    "Block": (" ░▒▓█", 0.50),
    "Braille": ("⠀⠂⠆⠖⠶⠷⠿⣿", 0.50),
    "Kanji": (" ・一十木森鬱", 1.00),
}

COLORS = {
    "Source RGB": None,
    "Crimson": "#FF2A2A",
    "Matrix Green": "#00FF41",
    "Monochrome": "#E6E6E6",
    "Amber": "#FFB000",
    "Cyan": "#00E5FF",
    "Custom": "#FF0088",
}

# Preset: (cols, font_px, preset_name, crf, denoise_default)
QUALITY_PRESETS = {
    "Low": (75, 11, "ultrafast", "24", False),
    "Medium": (110, 14, "veryfast", "19", False),
    "High": (145, 16, "fast", "16", False),
    "Max": (190, 20, "slow", "15", True),
}

RENDER_PRAISE_LINES = [
    "I really love ASCII too, honestly, turning raw video into pure text never gets old!",
    "Oh, I just want to ASCII everything right now—even my grocery list would look cooler like this.",
    "Notch-era splash energy: 100% character grid, 0% excuses, still somehow legible!",
    "Every single pixel is negotiating a treaty with Consolas right now—please hold!",
    "Warning: may cause sudden urges to rewatch old demos at 2 AM in a dark room.",
    "Somewhere a GPU is wondering why it is watching letters do all the heavy lifting.",
    "RGB characters hitting that sweet spot between terminal nostalgia and actual cinema!",
    "Built for people who think a frame buffer is just a polite suggestion.",
    "Still faster than hand-typing every frame in Notepad—probably!",
    "If it looks slightly cursed up close, step back three meters and call it avant-garde.",
    "Audio muxed, edges sharpened, vibes aggressively monochrome-or-full-color!",
    "Almost there—the characters are practicing their best poses before the final cut.",
]

BLANK_CHARS = (" ", "\u3000", "⠀")

QSS = """
QMainWindow, QWidget {
    background-color: #1B1B1B;
    color: #D4D4D4;
    font-family: 'Segoe UI', 'Yu Gothic UI', sans-serif;
    font-size: 14px;
}
QMenuBar {
    background-color: #161616;
    color: #CCCCCC;
    border-bottom: 1px solid #2A2A2A;
    padding: 3px 6px;
    font-size: 14px;
}
QMenuBar::item {
    padding: 5px 12px;
    background: transparent;
}
QMenuBar::item:selected {
    background-color: #2E2E2E;
    color: #FFFFFF;
}
QMenu {
    background-color: #222222;
    color: #D4D4D4;
    border: 1px solid #383838;
    font-size: 14px;
}
QMenu::item {
    padding: 7px 26px 7px 16px;
}
QMenu::item:selected {
    background-color: #363636;
    color: #FFFFFF;
}
QSplitter::handle {
    background-color: #121212;
    width: 6px;
}
QSplitter::handle:hover {
    background-color: #3A3A3A;
}
QFrame#TransportBar {
    background-color: #202020;
    border-top: 1px solid #2E2A2A;
}
QTabWidget::pane {
    background-color: #222222;
    border-left: 1px solid #2E2E2E;
    border-top: 1px solid #2E2E2E;
}
QTabBar::tab {
    background-color: #1A1A1A;
    color: #8E8E8E;
    padding: 9px 18px;
    border: none;
    border-right: 1px solid #262626;
    font-size: 14px;
}
QTabBar::tab:selected {
    background-color: #222222;
    color: #FFFFFF;
    border-top: 2px solid #D4D4D4;
}
QLabel#Section {
    color: #A8A8A8;
    font-size: 13px;
    font-weight: 600;
    padding-top: 12px;
    padding-bottom: 5px;
    border-bottom: 1px solid #2E2E2E;
}
QLabel#MonoVal {
    font-family: 'Cascadia Mono', 'Consolas', monospace;
    font-size: 13px;
    color: #C4C4C4;
}
QLabel#Praise {
    color: #E0E0E0;
    font-size: 13px;
    font-style: italic;
    padding: 8px 10px;
    background-color: #181818;
    border: 1px solid #303030;
    border-radius: 3px;
}
QLabel#Timecode {
    font-family: 'Cascadia Mono', 'Consolas', monospace;
    font-size: 14px;
    color: #E8E8E8;
    background-color: #141414;
    border: 1px solid #2F2F2F;
    border-radius: 3px;
    padding: 4px 10px;
}
QPushButton {
    background-color: #2D2D2D;
    color: #E6E6E6;
    border: 1px solid #3D3D3D;
    border-radius: 3px;
    padding: 7px 14px;
    font-size: 14px;
}
QPushButton:hover {
    background-color: #383838;
    border-color: #555555;
}
QPushButton:pressed {
    background-color: #232323;
}
QPushButton:disabled {
    background-color: #222222;
    color: #5C5C5C;
    border-color: #2C2C2C;
}
QPushButton#RenderBtn {
    background-color: #3A3A3A;
    border: 1px solid #666666;
    color: #FFFFFF;
    font-weight: 600;
    padding: 9px 14px;
    font-size: 14px;
}
QPushButton#RenderBtn:hover {
    background-color: #4A4A4A;
    border-color: #888888;
}
QPushButton#RenderBtn:disabled {
    background-color: #242424;
    border-color: #2E2E2E;
    color: #666666;
}
QComboBox, QSpinBox {
    background-color: #171717;
    border: 1px solid #353535;
    border-radius: 3px;
    padding: 6px 10px;
    color: #E6E6E6;
    font-size: 14px;
}
QComboBox:hover, QSpinBox:hover {
    border-color: #555555;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QSlider::groove:horizontal {
    height: 5px;
    background: #141414;
    border: 1px solid #2E2E2E;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #9E9E9E;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #E6E6E6;
    width: 12px;
    height: 16px;
    margin: -6px 0;
    border-radius: 2px;
}
QSlider::handle:horizontal:hover {
    background: #FFFFFF;
}
QProgressBar {
    background-color: #141414;
    border: 1px solid #333333;
    border-radius: 3px;
    text-align: center;
    height: 22px;
    color: #E6E6E6;
    font-family: 'Cascadia Mono', 'Consolas', monospace;
    font-size: 13px;
}
QProgressBar::chunk {
    background-color: #8E8E8E;
}
QStatusBar {
    background-color: #161616;
    color: #9A9A9A;
    border-top: 1px solid #2A2A2A;
    font-size: 13px;
}
"""


class CheckBox(QCheckBox):
    """Crisp vector checkmark checkbox without solid fill."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._hovered = False
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        fm = self.fontMetrics()
        w = 28 + fm.horizontalAdvance(self.text()) + 8
        h = max(26, fm.height() + 8)
        return QSize(w, h)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        box_size = 17
        x = 1
        y = (self.height() - box_size) // 2

        if not self.isEnabled():
            bg = QColor("#1D1D1D")
            border = QColor("#3A3A3A")
            text_col = QColor("#5E5E5E")
        else:
            bg = QColor("#262626") if self.isChecked() else QColor("#141414")
            if self._hovered:
                border = QColor("#A8A8A8")
            elif self.isChecked():
                border = QColor("#CCCCCC")
            else:
                border = QColor("#555555")
            text_col = QColor("#DCDCDC")

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(x + 0.5, y + 0.5, box_size - 1, box_size - 1, 2, 2)

        if self.isChecked():
            path = QPainterPath()
            path.moveTo(QPointF(x + 3.8, y + 8.6))
            path.lineTo(QPointF(x + 7.2, y + 12.2))
            path.lineTo(QPointF(x + 13.4, y + 5.0))
            check_pen = QPen(QColor("#FFFFFF") if self.isEnabled() else QColor("#666666"), 2.1)
            check_pen.setCapStyle(Qt.RoundCap)
            check_pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(check_pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)

        painter.setPen(text_col)
        painter.setFont(self.font())
        text_rect = self.rect().adjusted(box_size + 10, 0, 0, 0)
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())


def convert_frame_to_ascii(frame_bgr, chars, aspect, cols, low_cut, spread, denoise, invert):
    h, w, _ = frame_bgr.shape
    new_h = max(1, int(cols * (h / w) * aspect))
    resized = cv2.resize(frame_bgr, (cols, new_h), interpolation=cv2.INTER_AREA)

    if denoise:
        resized = cv2.bilateralFilter(resized, 5, 30, 4)

    img = resized.astype(np.float32) * (1.0 / 255.0)
    light = np.maximum(np.maximum(img[:, :, 0], img[:, :, 1]), img[:, :, 2])[:, :, None]

    inv_spread = 1.0 / max(0.05, spread)
    t = np.clip((light - low_cut) * inv_spread, 0.0, 1.0)
    curve = t * t * (3.0 - 2.0 * t)
    img *= curve / (light + 1e-4)

    gray = img.mean(axis=2)
    if invert:
        gray = 1.0 - gray
        img = 1.0 - img

    max_idx = len(chars) - 1
    indices = np.clip((gray * max_idx).astype(np.int32), 0, max_idx)

    char_lut = np.array(list(chars))
    mapped = char_lut[indices]
    lines = ["".join(row) for row in mapped.tolist()]
    rgb_grid = np.clip(img[:, :, ::-1] * 255.0, 0, 255).astype(np.uint8)
    return lines, rgb_grid


def load_render_font(style_name, font_px):
    win_fonts = "C:/Windows/Fonts"
    if style_name in ("Kanji", "Braille", "Block"):
        candidates = [
            f"{win_fonts}/msgothic.ttc",
            f"{win_fonts}/meiryo.ttc",
            f"{win_fonts}/seguisym.ttf",
            f"{win_fonts}/consola.ttf",
        ]
    else:
        candidates = [
            f"{win_fonts}/consola.ttf",
            f"{win_fonts}/lucon.ttf",
            f"{win_fonts}/cour.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, font_px)
            except Exception:
                pass
    return ImageFont.load_default()


def render_ascii_to_bgr(art_lines, is_rgb, color_hex, rgb_grid, font, style_name):
    pad = 16
    if not is_rgb or rgb_grid is None:
        art_text = "\n".join(art_lines)
        dummy = Image.new("RGB", (10, 10), "#000000")
        draw = ImageDraw.Draw(dummy)
        bbox = draw.multiline_textbbox((0, 0), art_text, font=font, spacing=0)
        w = max(2, ((bbox[2] - bbox[0]) + pad * 2 + 1) & ~1)
        h = max(2, ((bbox[3] - bbox[1]) + pad * 2 + 1) & ~1)

        canvas = Image.new("RGB", (w, h), "#000000")
        draw = ImageDraw.Draw(canvas)
        draw.multiline_text((pad, pad), art_text, fill=color_hex, font=font, spacing=0)
        return cv2.cvtColor(np.array(canvas), cv2.COLOR_RGB2BGR)

    sample = "鬱" if style_name == "Kanji" else "M"
    dummy = Image.new("RGB", (10, 10), "#000000")
    d_draw = ImageDraw.Draw(dummy)
    char_w = max(1, int(round(d_draw.textlength(sample, font=font))))
    try:
        ascent, descent = font.getmetrics()
        line_h = max(1, ascent + descent)
    except Exception:
        tb = d_draw.textbbox((0, 0), sample, font=font)
        line_h = max(1, tb[3] - tb[1] + 2)

    rows = len(art_lines)
    cols = len(art_lines[0]) if rows > 0 else 1
    w = max(2, (cols * char_w + pad * 2 + 1) & ~1)
    h = max(2, (rows * line_h + pad * 2 + 1) & ~1)

    canvas = Image.new("RGB", (w, h), "#000000")
    draw = ImageDraw.Draw(canvas)

    y = pad
    for r_idx, line in enumerate(art_lines):
        row_rgb = rgb_grid[r_idx]
        c_idx = 0
        while c_idx < cols:
            ch = line[c_idx]
            if ch in BLANK_CHARS:
                c_idx += 1
                continue
            r, g, b = int(row_rgb[c_idx, 0]), int(row_rgb[c_idx, 1]), int(row_rgb[c_idx, 2])
            end = c_idx + 1
            while end < cols and line[end] not in BLANK_CHARS:
                if (int(row_rgb[end, 0]) == r and
                    int(row_rgb[end, 1]) == g and
                    int(row_rgb[end, 2]) == b):
                    end += 1
                else:
                    break
            draw.text((pad + c_idx * char_w, y), line[c_idx:end], fill=(r, g, b), font=font)
            c_idx = end
        y += line_h

    return cv2.cvtColor(np.array(canvas), cv2.COLOR_RGB2BGR)


def _render_frame_worker(args):
    frame_idx, frame_bgr, style_name, is_rgb, color_hex, cols, low_cut, spread, denoise, invert, render_font_px = args
    chars, aspect = STYLES[style_name]
    art_lines, rgb_grid = convert_frame_to_ascii(
        frame_bgr, chars, aspect, cols, low_cut, spread, denoise, invert
    )
    font = load_render_font(style_name, render_font_px)
    rendered = render_ascii_to_bgr(art_lines, is_rgb, color_hex, rgb_grid, font, style_name)
    return frame_idx, rendered


class AudioExtractWorker(QThread):
    finished_audio = Signal(int, str)

    def __init__(self, load_id, src_path):
        super().__init__()
        self.load_id = load_id
        self.src_path = src_path

    def run(self):
        ffmpeg = FFMPEG_EXE or find_ffmpeg()
        if not ffmpeg:
            self.finished_audio.emit(self.load_id, "")
            return

        fd, wav_path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            cmd = [
                ffmpeg, "-y",
                "-i", self.src_path,
                "-vn",
                "-ac", "2",
                "-ar", "44100",
                "-c:a", "pcm_s16le",
                wav_path,
            ]
            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            proc = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=creation_flags,
            )
            if proc.returncode == 0 and os.path.exists(wav_path) and os.path.getsize(wav_path) > 44:
                self.finished_audio.emit(self.load_id, wav_path)
            else:
                if os.path.exists(wav_path):
                    try:
                        os.remove(wav_path)
                    except OSError:
                        pass
                self.finished_audio.emit(self.load_id, "")
        except Exception:
            if os.path.exists(wav_path):
                try:
                    os.remove(wav_path)
                except OSError:
                    pass
            self.finished_audio.emit(self.load_id, "")


class SeekSlider(QSlider):
    seekStarted = Signal(int)
    seekMoved = Signal(int)
    seekFinished = Signal(int)

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self._dragging = False

    def _pos_to_val(self, x):
        if self.width() <= 0:
            return self.minimum()
        ratio = max(0.0, min(1.0, x / self.width()))
        return int(round(self.minimum() + ratio * (self.maximum() - self.minimum())))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self._dragging = True
            val = self._pos_to_val(event.position().x())
            self.setValue(val)
            self.seekStarted.emit(val)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self.isEnabled():
            val = self._pos_to_val(event.position().x())
            if val != self.value():
                self.setValue(val)
                self.seekMoved.emit(val)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            val = self._pos_to_val(event.position().x())
            self.setValue(val)
            self.seekFinished.emit(val)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class AsciiViewport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lines = []
        self.rgb_grid = None
        self.is_rgb = True
        self.color_hex = "#FFFFFF"
        self.zoom_pct = 100
        self.style_name = "Standard ASCII"
        self.setMinimumSize(320, 220)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)

        self._font_cache_key = None
        self._cached_font = None
        self._cached_char_w = 8
        self._cached_line_h = 14
        self._cached_ascent = 11

    def _get_font_metrics(self):
        key = self.style_name
        if self._font_cache_key != key:
            family = "MS Gothic" if self.style_name in ("Kanji", "Braille", "Block") else "Consolas"
            font = QFont(family)
            font.setPixelSize(16)
            font.setStyleHint(QFont.Monospace)
            fm = QFontMetrics(font)
            sample_char = "鬱" if self.style_name == "Kanji" else "M"
            self._cached_font = font
            self._cached_char_w = max(1, fm.horizontalAdvance(sample_char))
            self._cached_line_h = max(1, int(fm.height() * 0.94))
            self._cached_ascent = fm.ascent()
            self._font_cache_key = key
        return self._cached_font, self._cached_char_w, self._cached_line_h, self._cached_ascent

    def set_data(self, lines, rgb_grid, is_rgb, color_hex, zoom_pct, style_name):
        self.lines = lines
        self.rgb_grid = rgb_grid
        self.is_rgb = is_rgb
        self.color_hex = color_hex
        self.zoom_pct = zoom_pct
        self.style_name = style_name
        self.update()

    def set_style_only(self, is_rgb, color_hex, zoom_pct, style_name):
        self.is_rgb = is_rgb
        self.color_hex = color_hex
        self.zoom_pct = zoom_pct
        self.style_name = style_name
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#000000"))

        if not self.lines:
            font = QFont("Segoe UI", 14)
            painter.setFont(font)
            painter.setPen(QColor("#666666"))
            painter.drawText(self.rect(), Qt.AlignCenter, "Open a video or image from File > Open Media")
            return

        font, char_w, line_h, ascent = self._get_font_metrics()
        painter.setFont(font)

        cols = len(self.lines[0])
        rows = len(self.lines)
        content_w = max(1, char_w * cols)
        content_h = max(1, line_h * rows)

        margin = 8
        avail_w = max(10, self.width() - margin * 2)
        avail_h = max(10, self.height() - margin * 2)
        fit_scale = min(avail_w / content_w, avail_h / content_h) * (self.zoom_pct / 100.0)

        offset_x = (self.width() - content_w * fit_scale) * 0.5
        offset_y = (self.height() - content_h * fit_scale) * 0.5

        painter.save()
        painter.translate(offset_x, offset_y)
        painter.scale(fit_scale, fit_scale)

        if not self.is_rgb or self.rgb_grid is None:
            painter.setPen(QColor(self.color_hex))
            y = ascent
            for line in self.lines:
                painter.drawText(0, y, line)
                y += line_h
        else:
            y = ascent
            for r_idx, line in enumerate(self.lines):
                row_rgb = self.rgb_grid[r_idx]
                c_idx = 0
                while c_idx < cols:
                    ch = line[c_idx]
                    if ch in BLANK_CHARS:
                        c_idx += 1
                        continue
                    r = int(row_rgb[c_idx, 0])
                    g = int(row_rgb[c_idx, 1])
                    b = int(row_rgb[c_idx, 2])
                    end = c_idx + 1
                    while end < cols and line[end] not in BLANK_CHARS:
                        if (int(row_rgb[end, 0]) == r and
                            int(row_rgb[end, 1]) == g and
                            int(row_rgb[end, 2]) == b):
                            end += 1
                        else:
                            break
                    painter.setPen(QColor(r, g, b))
                    painter.drawText(c_idx * char_w, y, line[c_idx:end])
                    c_idx = end
                y += line_h

        painter.restore()


class Mp4ExportWorker(QThread):
    progress = Signal(int)
    status_msg = Signal(str)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, src_path, out_path, params):
        super().__init__()
        self.src_path = src_path
        self.out_path = out_path
        self.params = params
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        cap = cv2.VideoCapture(self.src_path)
        if not cap.isOpened():
            self.failed.emit("Failed to open source video.")
            return

        ffmpeg = FFMPEG_EXE or find_ffmpeg()
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        fps = self.params["fps"]
        _, _, preset, crf, _ = QUALITY_PRESETS.get(
            self.params.get("quality", "Medium"), (110, 14, "veryfast", "19", False)
        )

        ffmpeg_pipe = None
        pipe_stderr = tempfile.TemporaryFile()
        writer = None
        temp_video = None
        written = 0
        workers = max(1, min(4, (os.cpu_count() or 2) // 2))

        try:
            self.status_msg.emit("Rendering...")
            pending = {}
            next_write_idx = 0
            frame_idx = 0

            with ProcessPoolExecutor(max_workers=workers) as pool:
                in_flight = []
                while not self._cancel:
                    while len(in_flight) < workers * 2:
                        ret, frame = cap.read()
                        if not ret:
                            break
                        task = (
                            frame_idx,
                            frame,
                            self.params["style"],
                            self.params["is_rgb"],
                            self.params["color"],
                            self.params["cols"],
                            self.params["low_cut"],
                            self.params["spread"],
                            self.params["denoise"],
                            self.params["invert"],
                            self.params["render_font_px"],
                        )
                        in_flight.append(pool.submit(_render_frame_worker, task))
                        frame_idx += 1

                    if not in_flight:
                        break

                    done_fut = in_flight.pop(0)
                    r_idx, rendered = done_fut.result()
                    pending[r_idx] = rendered

                    while next_write_idx in pending:
                        img = pending.pop(next_write_idx)
                        rh, rw, _ = img.shape

                        if ffmpeg is not None and ffmpeg_pipe is None:
                            pipe_cmd = [
                                ffmpeg, "-y",
                                "-f", "rawvideo",
                                "-vcodec", "rawvideo",
                                "-s", f"{rw}x{rh}",
                                "-pix_fmt", "bgr24",
                                "-r", str(fps),
                                "-i", "-",
                                "-i", self.src_path,
                                "-map", "0:v:0",
                                "-map", "1:a:0?",
                                "-c:v", "libx264",
                                "-crf", crf,
                                "-preset", preset,
                                "-pix_fmt", "yuv420p",
                                "-c:a", "aac",
                                "-b:a", "192k",
                                "-ar", "44100",
                                "-ac", "2",
                                "-shortest",
                                "-movflags", "+faststart",
                                self.out_path,
                            ]
                            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                            ffmpeg_pipe = subprocess.Popen(
                                pipe_cmd,
                                stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL,
                                stderr=pipe_stderr,
                                creationflags=creation_flags,
                            )
                        elif ffmpeg is None and writer is None:
                            fd, temp_video = tempfile.mkstemp(suffix=".mp4")
                            os.close(fd)
                            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                            writer = cv2.VideoWriter(temp_video, fourcc, fps, (rw, rh))

                        if ffmpeg_pipe is not None:
                            ffmpeg_pipe.stdin.write(img.tobytes())
                        elif writer is not None:
                            writer.write(img)

                        next_write_idx += 1
                        written += 1
                        pct = int((written / total) * (95 if ffmpeg_pipe is not None else 100))
                        self.progress.emit(min(99, pct))

            cap.release()

            if ffmpeg_pipe is not None:
                self.status_msg.emit("Finalizing MP4...")
                try:
                    ffmpeg_pipe.stdin.close()
                except Exception:
                    pass
                try:
                    rc = ffmpeg_pipe.wait(timeout=120)
                except subprocess.TimeoutExpired:
                    ffmpeg_pipe.kill()
                    ffmpeg_pipe.wait()
                    pipe_stderr.close()
                    self.failed.emit("Encode timed out.")
                    return

                pipe_stderr.seek(0)
                err_text = pipe_stderr.read().decode("utf-8", errors="ignore").strip()
                pipe_stderr.close()

                if self._cancel:
                    if os.path.exists(self.out_path):
                        try:
                            os.remove(self.out_path)
                        except OSError:
                            pass
                    self.failed.emit("Render canceled.")
                    return

                if rc != 0:
                    err_lines = err_text.splitlines()
                    reason = err_lines[-1] if err_lines else "encode error"
                    self.failed.emit(f"Encode failed: {reason}")
                    return

                self.progress.emit(100)
                self.finished_ok.emit(self.out_path)
                return

            pipe_stderr.close()
            if writer is not None:
                writer.release()

            if self._cancel:
                if temp_video and os.path.exists(temp_video):
                    os.remove(temp_video)
                self.failed.emit("Render canceled.")
                return

            if temp_video and os.path.exists(temp_video):
                if os.path.exists(self.out_path):
                    try:
                        os.remove(self.out_path)
                    except OSError:
                        pass
                os.replace(temp_video, self.out_path)

            self.progress.emit(100)
            self.finished_ok.emit(f"{self.out_path} (NO AUDIO: ffmpeg not found)")
        except Exception as e:
            cap.release()
            if ffmpeg_pipe is not None:
                try:
                    ffmpeg_pipe.stdin.close()
                    ffmpeg_pipe.kill()
                except Exception:
                    pass
            try:
                pipe_stderr.close()
            except Exception:
                pass
            if writer is not None:
                writer.release()
            if temp_video and os.path.exists(temp_video):
                try:
                    os.remove(temp_video)
                except OSError:
                    pass
            self.failed.emit(f"Render error: {e}")


class AsciiStudioWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ASCII Studio")
        self.setStyleSheet(QSS)

        self.media_path = None
        self.cap = None
        self.is_video = False
        self.is_playing = False
        self.is_seeking = False
        self.was_playing_before_seek = False
        self.custom_color_hex = "#FF0088"
        self._syncing_quality = False

        self.current_frame = None
        self.current_art_lines = []
        self.current_rgb_grid = None
        self.current_frame_idx = 0
        self.total_frames = 0
        self.fps = 24.0
        self.play_origin_time = 0.0
        self.play_origin_frame = 0
        self.audio_clock_started = False
        self.export_worker = None
        self._praise_idx = -1

        self.has_audio = False
        self.audio_loaded = False
        self.temp_wav_path = None
        self._pending_audio_seek_ms = None
        self.media_load_id = 0
        self._audio_workers = []
        self.base_status_text = "Ready"

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.on_playback_tick)

        self.praise_timer = QTimer(self)
        self.praise_timer.setInterval(2600)
        self.praise_timer.timeout.connect(self._on_praise_tick)

        self._build_menu()
        self._build_ui()
        self._bind_shortcuts()

        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(self.sld_vol.value() / 100.0)
        self.audio_output.setMuted(False)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_output)
        self.player.mediaStatusChanged.connect(self._on_media_status_changed)
        self.player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.player.errorOccurred.connect(self._on_audio_error)

        self.apply_quality_preset("Medium")
        self.apply_viewport_style()
        self._apply_initial_window_geometry()

    def _apply_initial_window_geometry(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            self.resize(1280, 760)
            return
        avail = screen.availableGeometry()
        title_h = self.style().pixelMetric(QStyle.PM_TitleBarHeight)
        pad_x = 16
        pad_top = max(40, title_h + 12)
        pad_bottom = 14
        w = max(900, avail.width() - pad_x * 2)
        h = max(600, avail.height() - pad_top - pad_bottom)
        x = avail.x() + (avail.width() - w) // 2
        y = avail.y() + pad_top
        self.setGeometry(x, y, w, h)

    def _on_praise_tick(self):
        if len(RENDER_PRAISE_LINES) > 1:
            choices = [i for i in range(len(RENDER_PRAISE_LINES)) if i != self._praise_idx]
            self._praise_idx = random.choice(choices)
        else:
            self._praise_idx = 0
        msg = RENDER_PRAISE_LINES[self._praise_idx]
        self.lbl_praise.setText(f"Rendering... — {msg}")
        self.status.showMessage(f"Rendering...  |  {msg}")

    def _on_audio_error(self, error, error_string):
        if error != QMediaPlayer.NoError:
            self.audio_loaded = False
            self.audio_clock_started = False
            self._set_loading(False, "No Audio")
            self.status.showMessage(f"{self.base_status_text}  |  Audio error: {error_string}")

    def _release_audio(self):
        self.has_audio = False
        self.audio_loaded = False
        self.audio_clock_started = False
        self._pending_audio_seek_ms = None
        if self.player is not None:
            self.player.stop()
            self.player.setSource(QUrl())
        if self.temp_wav_path and os.path.exists(self.temp_wav_path):
            try:
                os.remove(self.temp_wav_path)
            except OSError:
                pass
        self.temp_wav_path = None

    def _cleanup_audio_worker(self, worker):
        if worker in self._audio_workers:
            self._audio_workers.remove(worker)

    def _sync_play_button_state(self):
        if not self.is_video or self.cap is None:
            self.btn_play.setEnabled(False)
            self.btn_play.setText("Play")
            return
        if self.load_bar.isVisible():
            self.btn_play.setEnabled(False)
            self.btn_play.setText("Loading...")
            return
        self.btn_play.setEnabled(True)
        self.btn_play.setText("Pause" if self.is_playing else "Play")

    def _set_loading(self, active, text=""):
        self.load_bar.setVisible(active)
        self.lbl_load.setText(text)
        self._sync_play_button_state()

    def _on_media_status_changed(self, status):
        if status in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia):
            self.audio_loaded = True
            self._set_loading(False, "Ready")
            self.status.showMessage(self.base_status_text)
            if self._pending_audio_seek_ms is not None and self.player is not None:
                ms = self._pending_audio_seek_ms
                self._pending_audio_seek_ms = None
                self.player.setPosition(ms)
                if self.is_playing and not self.is_seeking:
                    self.audio_output.setMuted(self.chk_mute.isChecked())
                    self.player.play()
        elif status == QMediaPlayer.EndOfMedia and self.is_playing:
            self.audio_clock_started = False
            self.play_origin_frame = 0
            self.play_origin_time = time.perf_counter()
            self.read_frame_at(0, sync_audio=False)
            self.player.setPosition(0)
            self.audio_output.setMuted(self.chk_mute.isChecked())
            self.player.play()

    def _on_playback_state_changed(self, state):
        if state == QMediaPlayer.PlayingState and self.is_playing:
            self.audio_clock_started = True
            self.play_origin_frame = self.current_frame_idx
            self.play_origin_time = time.perf_counter()
        elif state != QMediaPlayer.PlayingState:
            self.audio_clock_started = False

    def _on_audio_ready(self, load_id, wav_path):
        if load_id != self.media_load_id:
            if wav_path and os.path.exists(wav_path):
                try:
                    os.remove(wav_path)
                except OSError:
                    pass
            return

        self.audio_loaded = False
        self.audio_clock_started = False
        self.has_audio = True
        self.audio_output.setMuted(True)
        if wav_path:
            self.temp_wav_path = wav_path
            self.player.setSource(QUrl.fromLocalFile(os.path.abspath(wav_path)))
        else:
            self.player.setSource(QUrl.fromLocalFile(os.path.abspath(self.media_path)))

        self.lbl_load.setText("Buffering...")
        self._sync_play_button_state()

    def _build_menu(self):
        menubar = self.menuBar()
        file_menu = menubar.addMenu("File")

        act_open = QAction("Open Media...", self)
        act_open.setShortcut("Ctrl+O")
        act_open.triggered.connect(self.open_media)
        file_menu.addAction(act_open)

        file_menu.addSeparator()

        act_exit = QAction("Exit", self)
        act_exit.triggered.connect(self.close)
        file_menu.addAction(act_exit)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter)

        left_widget = QWidget()
        left_lay = QVBoxLayout(left_widget)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(0)

        self.viewport = AsciiViewport()
        left_lay.addWidget(self.viewport, 1)

        transport = QFrame()
        transport.setObjectName("TransportBar")
        tr_lay = QVBoxLayout(transport)
        tr_lay.setContentsMargins(14, 10, 14, 12)
        tr_lay.setSpacing(10)

        self.seek_slider = SeekSlider(Qt.Horizontal)
        self.seek_slider.setEnabled(False)
        self.seek_slider.seekStarted.connect(self.on_seek_start)
        self.seek_slider.seekMoved.connect(self.on_seek_move)
        self.seek_slider.seekFinished.connect(self.on_seek_end)
        tr_lay.addWidget(self.seek_slider)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(10)

        self.btn_open = QPushButton("Open")
        self.btn_open.clicked.connect(self.open_media)

        self.btn_play = QPushButton("Play")
        self.btn_play.setFixedWidth(90)
        self.btn_play.setEnabled(False)
        self.btn_play.clicked.connect(self.toggle_play)

        self.chk_mute = CheckBox("Mute")
        self.chk_mute.setChecked(False)
        self.chk_mute.stateChanged.connect(self.on_mute_change)

        self.sld_vol = QSlider(Qt.Horizontal)
        self.sld_vol.setRange(0, 100)
        self.sld_vol.setValue(80)
        self.sld_vol.setFixedWidth(100)
        self.sld_vol.valueChanged.connect(self.on_vol_change)

        self.load_bar = QProgressBar()
        self.load_bar.setRange(0, 0)
        self.load_bar.setFixedWidth(110)
        self.load_bar.setFixedHeight(14)
        self.load_bar.setTextVisible(False)
        self.load_bar.setVisible(False)

        self.lbl_load = QLabel("")
        self.lbl_load.setObjectName("MonoVal")

        self.lbl_tc = QLabel("00:00.00 / 00:00.00")
        self.lbl_tc.setObjectName("Timecode")

        ctrl_row.addWidget(self.btn_open)
        ctrl_row.addWidget(self.btn_play)
        ctrl_row.addSpacing(8)
        ctrl_row.addWidget(self.chk_mute)
        ctrl_row.addWidget(QLabel("Volume"))
        ctrl_row.addWidget(self.sld_vol)
        ctrl_row.addStretch()
        ctrl_row.addWidget(self.load_bar)
        ctrl_row.addWidget(self.lbl_load)
        ctrl_row.addSpacing(8)
        ctrl_row.addWidget(self.lbl_tc)
        tr_lay.addLayout(ctrl_row)

        left_lay.addWidget(transport)

        self.tabs = QTabWidget()
        self.tabs.setMinimumWidth(250)
        self.tabs.addTab(self._build_style_tab(), "Style")
        self.tabs.addTab(self._build_export_tab(), "Export")

        splitter.addWidget(left_widget)
        splitter.addWidget(self.tabs)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([940, 340])

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        if FFMPEG_EXE:
            self.status.showMessage("Ready")
        else:
            self.status.showMessage("Ready (ffmpeg not found)")

    def _section(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("Section")
        return lbl

    def _param_row(self, title, initial_val):
        row = QHBoxLayout()
        row.setContentsMargins(0, 4, 0, 0)
        lbl_name = QLabel(title)
        lbl_val = QLabel(initial_val)
        lbl_val.setObjectName("MonoVal")
        row.addWidget(lbl_name)
        row.addStretch()
        row.addWidget(lbl_val)
        return row, lbl_val

    def _slider(self, mn, mx, val, cb):
        s = QSlider(Qt.Horizontal)
        s.setRange(mn, mx)
        s.setValue(val)
        s.valueChanged.connect(cb)
        return s

    def _build_style_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 16)
        lay.setSpacing(8)

        lay.addWidget(self._section("Quality Preset"))
        self.cmb_quality_style = QComboBox()
        self.cmb_quality_style.addItems(QUALITY_PRESETS.keys())
        self.cmb_quality_style.setCurrentText("Medium")
        self.cmb_quality_style.currentTextChanged.connect(self.on_quality_changed)
        lay.addWidget(self.cmb_quality_style)

        lay.addWidget(self._section("Character Set"))
        self.cmb_style = QComboBox()
        self.cmb_style.addItems(STYLES.keys())
        self.cmb_style.currentTextChanged.connect(self.refresh_frame)
        lay.addWidget(self.cmb_style)

        lay.addWidget(self._section("Color"))
        self.cmb_color = QComboBox()
        self.cmb_color.addItems(COLORS.keys())
        self.cmb_color.setCurrentText("Source RGB")
        self.cmb_color.currentTextChanged.connect(self.apply_viewport_style)
        lay.addWidget(self.cmb_color)

        picker_row = QHBoxLayout()
        picker_row.setSpacing(8)
        self.lbl_swatch = QLabel()
        self.lbl_swatch.setFixedSize(28, 26)
        self.lbl_hex = QLabel("RGB")
        self.lbl_hex.setObjectName("MonoVal")
        self.btn_pick_color = QPushButton("Pick Color...")
        self.btn_pick_color.clicked.connect(self.pick_custom_color)
        picker_row.addWidget(self.lbl_swatch)
        picker_row.addWidget(self.lbl_hex)
        picker_row.addStretch()
        picker_row.addWidget(self.btn_pick_color)
        lay.addLayout(picker_row)

        r_zoom, self.lbl_zoom = self._param_row("Viewport Scale", "100%")
        lay.addLayout(r_zoom)
        self.sld_zoom = self._slider(40, 150, 100, self._on_zoom_change)
        lay.addWidget(self.sld_zoom)

        lay.addSpacing(6)
        self.chk_adv_style = CheckBox("Advanced Settings")
        self.chk_adv_style.setChecked(False)
        self.chk_adv_style.stateChanged.connect(self.on_advanced_toggled)
        lay.addWidget(self.chk_adv_style)

        self.adv_style_box = QWidget()
        adv_lay = QVBoxLayout(self.adv_style_box)
        adv_lay.setContentsMargins(0, 2, 0, 0)
        adv_lay.setSpacing(8)

        r_cols, self.lbl_cols = self._param_row("Columns", "110")
        adv_lay.addLayout(r_cols)
        self.sld_cols = self._slider(30, 260, 110, lambda v: self._upd(self.lbl_cols, str(v)))
        adv_lay.addWidget(self.sld_cols)

        r_low, self.lbl_low = self._param_row("Black Cut", "0.08")
        adv_lay.addLayout(r_low)
        self.sld_low = self._slider(0, 60, 8, lambda v: self._upd(self.lbl_low, f"{v/100:.2f}"))
        adv_lay.addWidget(self.sld_low)

        r_spread, self.lbl_spread = self._param_row("Spread", "0.74")
        adv_lay.addLayout(r_spread)
        self.sld_spread = self._slider(15, 100, 74, lambda v: self._upd(self.lbl_spread, f"{v/100:.2f}"))
        adv_lay.addWidget(self.sld_spread)

        self.chk_denoise = CheckBox("Bilateral Denoise")
        self.chk_denoise.setChecked(False)
        self.chk_denoise.stateChanged.connect(self.refresh_frame)
        adv_lay.addWidget(self.chk_denoise)

        self.chk_invert = CheckBox("Invert Luminance")
        self.chk_invert.stateChanged.connect(self.refresh_frame)
        adv_lay.addWidget(self.chk_invert)

        self.adv_style_box.setVisible(False)
        lay.addWidget(self.adv_style_box)

        lay.addStretch()
        return w

    def _build_export_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 16)
        lay.setSpacing(10)

        lay.addWidget(self._section("MP4 Render Settings"))

        lay.addWidget(QLabel("Quality Preset"))
        self.cmb_quality_export = QComboBox()
        self.cmb_quality_export.addItems(QUALITY_PRESETS.keys())
        self.cmb_quality_export.setCurrentText("Medium")
        self.cmb_quality_export.currentTextChanged.connect(self.on_quality_changed)
        lay.addWidget(self.cmb_quality_export)

        self.chk_adv_export = CheckBox("Advanced Settings")
        self.chk_adv_export.setChecked(False)
        self.chk_adv_export.stateChanged.connect(self.on_advanced_toggled)
        lay.addWidget(self.chk_adv_export)

        self.adv_export_box = QWidget()
        adv_lay = QVBoxLayout(self.adv_export_box)
        adv_lay.setContentsMargins(0, 2, 0, 0)
        adv_lay.setSpacing(8)

        adv_lay.addWidget(QLabel("Render Font Size (px)"))
        self.spn_render_font = QSpinBox()
        self.spn_render_font.setRange(8, 36)
        self.spn_render_font.setValue(14)
        adv_lay.addWidget(self.spn_render_font)

        adv_lay.addWidget(QLabel("Output FPS (0 = Source)"))
        self.spn_fps = QSpinBox()
        self.spn_fps.setRange(0, 60)
        self.spn_fps.setValue(0)
        adv_lay.addWidget(self.spn_fps)

        self.adv_export_box.setVisible(False)
        lay.addWidget(self.adv_export_box)

        lay.addSpacing(8)
        self.btn_export_mp4 = QPushButton("Render MP4")
        self.btn_export_mp4.setObjectName("RenderBtn")
        self.btn_export_mp4.setEnabled(False)
        self.btn_export_mp4.clicked.connect(self.start_mp4_export)
        lay.addWidget(self.btn_export_mp4)

        self.btn_cancel_export = QPushButton("Cancel")
        self.btn_cancel_export.setEnabled(False)
        self.btn_cancel_export.clicked.connect(self.cancel_mp4_export)
        lay.addWidget(self.btn_cancel_export)

        self.prog_bar = QProgressBar()
        self.prog_bar.setValue(0)
        lay.addWidget(self.prog_bar)

        self.lbl_praise = QLabel("")
        self.lbl_praise.setObjectName("Praise")
        self.lbl_praise.setWordWrap(True)
        self.lbl_praise.setVisible(False)
        lay.addWidget(self.lbl_praise)

        lay.addStretch()
        return w

    def apply_quality_preset(self, name):
        cols, font_px, _, _, denoise_default = QUALITY_PRESETS.get(
            name, QUALITY_PRESETS["Medium"]
        )
        self._syncing_quality = True
        self.cmb_quality_style.setCurrentText(name)
        self.cmb_quality_export.setCurrentText(name)
        self._syncing_quality = False

        self.sld_cols.setValue(cols)
        self.lbl_cols.setText(str(cols))
        self.spn_render_font.setValue(font_px)
        self.chk_denoise.setChecked(denoise_default)
        self.refresh_frame()

    def on_quality_changed(self, name):
        if self._syncing_quality:
            return
        self.apply_quality_preset(name)

    def on_advanced_toggled(self, _state):
        sender = self.sender()
        checked = bool(sender.isChecked()) if isinstance(sender, CheckBox) else False
        self.chk_adv_style.blockSignals(True)
        self.chk_adv_export.blockSignals(True)
        self.chk_adv_style.setChecked(checked)
        self.chk_adv_export.setChecked(checked)
        self.chk_adv_style.blockSignals(False)
        self.chk_adv_export.blockSignals(False)
        self.adv_style_box.setVisible(checked)
        self.adv_export_box.setVisible(checked)

    def _bind_shortcuts(self):
        QShortcut(QKeySequence(Qt.Key_Space), self, self.toggle_play)

    def get_active_color_state(self):
        key = self.cmb_color.currentText()
        if key == "Source RGB":
            return True, "#FFFFFF"
        if key == "Custom":
            return False, self.custom_color_hex
        return False, COLORS[key]

    def pick_custom_color(self):
        color = QColorDialog.getColor(QColor(self.custom_color_hex), self, "Select Color")
        if color.isValid():
            self.custom_color_hex = color.name().upper()
            COLORS["Custom"] = self.custom_color_hex
            self.cmb_color.blockSignals(True)
            self.cmb_color.setCurrentText("Custom")
            self.cmb_color.blockSignals(False)
            self.apply_viewport_style()

    def _upd(self, lbl, txt):
        lbl.setText(txt)
        self.refresh_frame()

    def _on_zoom_change(self, val):
        self.lbl_zoom.setText(f"{val}%")
        self.apply_viewport_style()

    def apply_viewport_style(self):
        is_rgb, color_hex = self.get_active_color_state()
        if is_rgb:
            self.lbl_swatch.setStyleSheet(
                "background-color: #6E6E6E; border: 1px solid #4A4A4A; border-radius: 2px;"
            )
            self.lbl_hex.setText("Source RGB")
        else:
            self.lbl_swatch.setStyleSheet(
                f"background-color: {color_hex}; border: 1px solid #3D3D3D; border-radius: 2px;"
            )
            self.lbl_hex.setText(color_hex)

        self.viewport.set_style_only(is_rgb, color_hex, self.sld_zoom.value(), self.cmb_style.currentText())

    def on_vol_change(self, val):
        self.audio_output.setVolume(val / 100.0)

    def on_mute_change(self, state):
        self.audio_output.setMuted(self.chk_mute.isChecked())

    def open_media(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Media", "",
            "Media (*.webm *.mp4 *.mov *.avi *.mkv *.png *.jpg *.jpeg)"
        )
        if not path:
            return

        self.media_load_id += 1
        load_id = self.media_load_id

        if self.cap:
            self.cap.release()
            self.cap = None
        self.timer.stop()
        self._release_audio()
        self.is_playing = False
        self.media_path = path

        ext = os.path.splitext(path)[1].lower()
        if ext in (".webm", ".mp4", ".mov", ".avi", ".mkv"):
            cap = cv2.VideoCapture(path)
            if not cap.isOpened():
                self._set_loading(False, "Failed")
                self.status.showMessage("Failed to open video.")
                return
            self.is_video = True
            self.cap = cap
            self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 24.0
            self.total_frames = max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
            w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self.current_frame_idx = 0

            self.seek_slider.setRange(0, max(0, self.total_frames - 1))
            self.seek_slider.setValue(0)
            self.seek_slider.setEnabled(True)
            self.btn_export_mp4.setEnabled(True)

            self.base_status_text = f"{os.path.basename(path)}  |  {w}x{h}  |  {self.fps:.2f} fps"
            self.read_frame_at(0, sync_audio=False)

            if FFMPEG_EXE:
                self._set_loading(True, "Loading...")
                worker = AudioExtractWorker(load_id, path)
                worker.finished_audio.connect(self._on_audio_ready)
                worker.finished.connect(lambda w_ref=worker: self._cleanup_audio_worker(w_ref))
                self._audio_workers.append(worker)
                worker.start()
            else:
                self.has_audio = True
                self.audio_loaded = False
                self._set_loading(True, "Buffering...")
                self.player.setSource(QUrl.fromLocalFile(os.path.abspath(path)))
        else:
            img = cv2.imread(path)
            if img is None:
                self._set_loading(False, "Failed")
                self.status.showMessage("Failed to open image.")
                return
            self.is_video = False
            self.current_frame = img
            h, w, _ = self.current_frame.shape
            self.seek_slider.setEnabled(False)
            self.btn_export_mp4.setEnabled(False)
            self.lbl_tc.setText("Image")
            self.refresh_frame()
            self._set_loading(False, "Ready")
            self.base_status_text = f"{os.path.basename(path)}  |  {w}x{h}"
            self.status.showMessage(self.base_status_text)

    def read_frame_at(self, idx, sync_audio=True):
        if not self.cap:
            return
        idx = max(0, min(idx, self.total_frames - 1))
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = self.cap.read()
        if ret:
            self.current_frame_idx = idx
            self.current_frame = frame
            if not self.is_seeking:
                self.seek_slider.blockSignals(True)
                self.seek_slider.setValue(idx)
                self.seek_slider.blockSignals(False)
            if sync_audio and self.has_audio and self.player is not None:
                pos_ms = int((idx / self.fps) * 1000)
                if self.audio_loaded:
                    self.player.setPosition(pos_ms)
                else:
                    self._pending_audio_seek_ms = pos_ms
            self.update_timecode()
            self.refresh_frame()

    def update_timecode(self):
        cur_s = self.current_frame_idx / self.fps
        tot_s = self.total_frames / self.fps
        fmt = lambda s: f"{int(s//60):02d}:{s%60:05.2f}"
        self.lbl_tc.setText(f"{fmt(cur_s)} / {fmt(tot_s)}")

    def toggle_play(self):
        if not self.is_video or not self.cap or not self.btn_play.isEnabled():
            return
        if self.is_playing:
            self.timer.stop()
            self._pending_audio_seek_ms = None
            self.audio_clock_started = False
            self.player.pause()
            self.is_playing = False
            self.btn_play.setText("Play")
        else:
            if self.current_frame_idx >= self.total_frames - 1:
                self.read_frame_at(0, sync_audio=False)
            self.play_origin_frame = self.current_frame_idx
            self.play_origin_time = time.perf_counter()
            self.audio_clock_started = False
            self.is_playing = True
            self.btn_play.setText("Pause")

            self.audio_output.setVolume(self.sld_vol.value() / 100.0)
            self.audio_output.setMuted(self.chk_mute.isChecked())
            pos_ms = int((self.current_frame_idx / self.fps) * 1000)
            if self.has_audio and self.audio_loaded:
                self.player.setPosition(pos_ms)
                self.player.play()
            elif self.has_audio:
                self._pending_audio_seek_ms = pos_ms

            self.timer.start(16)

    def on_playback_tick(self):
        if not self.is_video or not self.cap or self.is_seeking or not self.is_playing:
            return

        if self.has_audio and self.audio_loaded:
            pos_ms = self.player.position()
            if self.player.playbackState() != QMediaPlayer.PlayingState:
                return
            if not self.audio_clock_started and pos_ms <= 0 and self.current_frame_idx == 0:
                return
            target = int((pos_ms / 1000.0) * self.fps)
        else:
            elapsed = time.perf_counter() - self.play_origin_time
            target = self.play_origin_frame + int(elapsed * self.fps)

        if target >= self.total_frames or target == self.current_frame_idx:
            return

        diff = target - self.current_frame_idx
        if diff < 0:
            if abs(diff) >= 2:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, target)
                ret, frame = self.cap.read()
                if ret:
                    self.current_frame = frame
                    self.current_frame_idx = target
            else:
                return
        elif diff == 1:
            ret, frame = self.cap.read()
            if not ret:
                return
            self.current_frame = frame
            self.current_frame_idx = target
        elif diff <= 6:
            frame = None
            for _ in range(diff):
                ret, f = self.cap.read()
                if not ret:
                    break
                frame = f
            if frame is not None:
                self.current_frame = frame
                self.current_frame_idx = target
        else:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, target)
            ret, frame = self.cap.read()
            if ret:
                self.current_frame = frame
                self.current_frame_idx = target

        self.seek_slider.blockSignals(True)
        self.seek_slider.setValue(self.current_frame_idx)
        self.seek_slider.blockSignals(False)
        self.update_timecode()
        self.refresh_frame()

    def on_seek_start(self, val):
        self.is_seeking = True
        self.was_playing_before_seek = self.is_playing
        if self.is_playing:
            self.timer.stop()
            self._pending_audio_seek_ms = None
            self.audio_clock_started = False
            self.player.pause()
            self.is_playing = False
            self.btn_play.setText("Play")
        self.read_frame_at(val, sync_audio=False)

    def on_seek_move(self, val):
        self.read_frame_at(val, sync_audio=False)

    def on_seek_end(self, val):
        self.is_seeking = False
        self.read_frame_at(val, sync_audio=True)
        if self.was_playing_before_seek:
            self.toggle_play()

    def refresh_frame(self):
        if self.current_frame is None:
            return
        style_name = self.cmb_style.currentText()
        chars, aspect = STYLES[style_name]
        self.current_art_lines, self.current_rgb_grid = convert_frame_to_ascii(
            self.current_frame, chars, aspect,
            self.sld_cols.value(),
            self.sld_low.value() / 100.0,
            self.sld_spread.value() / 100.0,
            self.chk_denoise.isChecked(),
            self.chk_invert.isChecked()
        )
        is_rgb, color_hex = self.get_active_color_state()
        self.viewport.set_data(
            self.current_art_lines,
            self.current_rgb_grid,
            is_rgb,
            color_hex,
            self.sld_zoom.value(),
            style_name
        )

    def start_mp4_export(self):
        if not self.is_video or not self.media_path:
            return
        if self.is_playing:
            self.toggle_play()

        out_path, _ = QFileDialog.getSaveFileName(self, "Render MP4", "render.mp4", "MP4 Video (*.mp4)")
        if not out_path:
            return

        is_rgb, color_hex = self.get_active_color_state()
        out_fps = self.spn_fps.value() or self.fps
        params = {
            "style": self.cmb_style.currentText(),
            "is_rgb": is_rgb,
            "color": color_hex,
            "cols": self.sld_cols.value(),
            "low_cut": self.sld_low.value() / 100.0,
            "spread": self.sld_spread.value() / 100.0,
            "denoise": self.chk_denoise.isChecked(),
            "invert": self.chk_invert.isChecked(),
            "render_font_px": self.spn_render_font.value(),
            "fps": out_fps,
            "quality": self.cmb_quality_export.currentText(),
        }

        self.prog_bar.setValue(0)
        self.btn_export_mp4.setEnabled(False)
        self.btn_cancel_export.setEnabled(True)

        self._praise_idx = -1
        self.lbl_praise.setVisible(True)
        self._on_praise_tick()
        self.praise_timer.start()

        self.export_worker = Mp4ExportWorker(self.media_path, out_path, params)
        self.export_worker.progress.connect(self.prog_bar.setValue)
        self.export_worker.status_msg.connect(self._on_worker_status)
        self.export_worker.finished_ok.connect(self.on_export_done)
        self.export_worker.failed.connect(self.on_export_fail)
        self.export_worker.start()

    def _on_worker_status(self, msg):
        cur_praise = RENDER_PRAISE_LINES[max(0, self._praise_idx) % len(RENDER_PRAISE_LINES)]
        self.status.showMessage(f"{msg}  |  {cur_praise}")

    def cancel_mp4_export(self):
        if self.export_worker:
            self.export_worker.cancel()

    def on_export_done(self, path):
        self.praise_timer.stop()
        self.lbl_praise.setText("Done! Honestly, this ASCII cut looks way too good.")
        self.prog_bar.setValue(100)
        self.btn_export_mp4.setEnabled(True)
        self.btn_cancel_export.setEnabled(False)
        self.status.showMessage(f"Render complete: {path}")

    def on_export_fail(self, msg):
        self.praise_timer.stop()
        self.lbl_praise.setVisible(False)
        self.prog_bar.setValue(0)
        self.btn_export_mp4.setEnabled(True)
        self.btn_cancel_export.setEnabled(False)
        self.status.showMessage(msg)

    def closeEvent(self, event):
        self.timer.stop()
        self.praise_timer.stop()
        if self.export_worker is not None and self.export_worker.isRunning():
            self.export_worker.cancel()
            self.export_worker.wait(2000)
        for w in list(self._audio_workers):
            if w.isRunning():
                w.wait(1000)
        self._release_audio()
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        super().closeEvent(event)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    app = QApplication(sys.argv)
    win = AsciiStudioWindow()
    win.show()
    sys.exit(app.exec())