"""Pressure reader (inside Harvest): reads the pressure gauge on every photo; the person checks and corrects.

Reading runs in the background, one photo after another, and each result goes to the screen as it's ready.
"""
import threading
from pathlib import Path

import cv2
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from PIL import Image

from pricex.output import save_workbook

from . import fruit_count as F
from . import pressure_model as P
from .common import IMAGE_TYPES, data_url, image_files, load_settings, picture_info, remember

SHOWN = 1400            # the photo on screen is at most this big
CHECK = PatternFill("solid", fgColor="FFF2CC")


class Api:
    def __init__(self, host):
        self._host = host
        self._lock = threading.Lock()
        self._queue, self._running = [], False
        self._dials = {}        # path -> where the dial is in the photo

    def state(self):
        settings = load_settings()
        return {"out": settings.get("pressure_output", str(Path.home() / "Downloads" / "Fruit pressures")),
                "view": settings.get("harvest_view", "count"), "ready": P.available()}

    def show(self, view):
        """Harvest opens next time on what was used last: 'count' or 'pressure'."""
        remember("harvest_view", "pressure" if view == "pressure" else "count")

    def choose(self):
        types = "Pictures (" + ";".join(f"*{e}" for e in IMAGE_TYPES) + ")"
        return self._host.ask_files(load_settings().get("images_input", ""), [types])

    def add(self, paths, known):
        known, files = set(known), []
        for f in image_files(paths):
            if str(f) not in known:
                known.add(str(f))
                files.append({"path": str(f), "name": f.name})
        if files:
            remember("images_input", str(Path(files[0]["path"]).parent))
            self._start([f["path"] for f in files])
        return files

    def forget(self, paths):
        """Photos taken off the list: not read any more."""
        gone = set(paths)
        with self._lock:
            self._queue = [p for p in self._queue if p not in gone]
        for p in gone:
            self._dials.pop(p, None)

    def _start(self, paths):
        with self._lock:
            self._queue += paths
            if self._running:
                return
            self._running = True
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        while True:
            with self._lock:
                if not self._queue:
                    self._running = False
                    return
                path = self._queue.pop(0)
            self._host.emit("pressure.read", {"path": path, **self._read(path)})

    def _read(self, path):
        out = {"value": None, "doubt": "", "thumb": None}
        try:
            out["thumb"] = picture_info(path)[2]
            r = P.read(F.load_rgb(path))
        except Exception as e:
            return {**out, "doubt": f"Can't read this photo: {e}"}
        if r is None or r["value"] is None:
            return {**out, "doubt": "No gauge found in this photo: type the value, or take it again."}
        self._dials[path] = r["dial"]
        return {**out, "value": round(r["value"]), "doubt": r["doubt"]}

    def load(self, path):
        """What the screen shows: the photo, and the dial straightened (800 x 800) when it was found."""
        try:
            rgb = F.load_rgb(path)
            photo = Image.fromarray(rgb)
            photo.thumbnail((SHOWN, SHOWN))
            out = {"photo": data_url(photo, 88), "dial": None}
            if path in self._dials:
                H = np.linalg.inv(self._dials[path])
                flat = cv2.warpPerspective(rgb, H, (800, 800), flags=cv2.INTER_LINEAR, borderValue=(16, 17, 20))
                out["dial"] = data_url(Image.fromarray(flat), 90)
            return out
        except Exception as e:
            return {"error": f"Can't open {Path(path).name}: {e}"}

    def choose_out(self, current):
        return self._host.ask_folder(current)

    def open_out(self, folder):
        return self._host.open_folder(folder)

    def save(self, photos, out):
        remember("pressure_output", out)
        try:
            book = write_results(photos, out)
            return {"workbook": book.name, "n": len(photos)}
        except Exception as e:
            return {"error": f"Could not save: {e}"}


def write_results(photos, folder):
    """An Excel with the pressure of every photo, and their average, lowest and highest. Returns its path."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.active
    sheet.title = "Pressures"
    sheet.append(["Picture", "Pressure", "Read automatically", "Corrected by hand", "To check"])
    for p in photos:
        value, auto = p.get("value"), p.get("read")
        corrected = value is not None and value != auto
        check = p.get("doubt") if p.get("doubt") and not p.get("checked") and not corrected else ""
        sheet.append([p["name"], value, auto, "Yes" if corrected else None, check or None])
        if check:
            sheet.cell(sheet.max_row, 2).fill = CHECK
    last = sheet.max_row
    sheet.append([])
    for label, formula in (("Average", f"=ROUND(AVERAGE(B2:B{last}),1)"), ("Lowest", f"=MIN(B2:B{last})"),
                           ("Highest", f"=MAX(B2:B{last})"), ("Photos with a value", f"=COUNT(B2:B{last})")):
        sheet.append([label, formula])
        sheet.cell(sheet.max_row, 1).font = sheet.cell(sheet.max_row, 2).font = Font(bold=True)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for column, width in zip("ABCDE", (42, 12, 20, 20, 62)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"
    return save_workbook(book, folder / "Fruit pressures.xlsx")
