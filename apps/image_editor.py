"""Image Editor: the same edits on many pictures at once, with a live preview. Originals are never touched."""
import threading
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageOps

from . import image_tools as T
from .common import IMAGE_TYPES, data_url, image_files, load_settings, picture_info, remember

PREVIEW_SOURCE = 1400       # the preview works on a copy this big, to be quick
ZOOM_SOURCE = 4200          # and on this one when zoomed in and still, to be sharp
TILTED_SOURCE = 2200
MAX_ZOOM = 5


def _number(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _zoom(value):
    return min(MAX_ZOOM, max(1.0, _number(value, 1.0)))


def make_recipe(d):
    """What the screen sends -> an image_tools.Recipe."""
    size = T.RESOLUTIONS.get(d.get("resolution"))
    if d.get("resolution") == "Custom":
        w, h = int(_number(d.get("custom_w"))), int(_number(d.get("custom_h")))
        size = (w, h) if w > 0 and h > 0 else None
    position = d.get("position")             # the selected picture's cut, moved by hand
    anchor = tuple(position) if isinstance(position, (list, tuple)) and len(position) == 2 else d.get("anchor") or "Center"
    return T.Recipe(angle=_number(d.get("angle")), flip_h=bool(d.get("flip_h")), flip_v=bool(d.get("flip_v")),
                    ratio=T.RATIOS.get(d.get("ratio")), anchor=anchor, size=size, zoom=_zoom(d.get("zoom")),
                    fit=d.get("fit") or T.FIT_MODES[0], brightness=_number(d.get("brightness"), 100) / 100,
                    contrast=_number(d.get("contrast"), 100) / 100, saturation=_number(d.get("saturation"), 100) / 100,
                    sharpness=_number(d.get("sharpness"), 100) / 100)


class Api:
    def __init__(self, host):
        self._host = host
        self._lock = threading.Lock()
        self._path = None           # the selected picture, in a small copy for a fast preview
        self._source = None
        self._size = None
        self._sharp = None          # (path, a bigger copy), only once it's zoomed

    def state(self):
        return {"ratios": list(T.RATIOS), "anchors": list(T.ANCHORS), "resolutions": list(T.RESOLUTIONS) + ["Custom"],
                "fits": list(T.FIT_MODES), "formats": list(T.FORMATS), "max_zoom": MAX_ZOOM,
                "out": load_settings().get("images_output", str(Path.home() / "Downloads" / "Images edited"))}

    def choose(self):
        types = "Pictures (" + ";".join(f"*{e}" for e in IMAGE_TYPES) + ")"
        return self._host.ask_files(load_settings().get("images_input", ""), [types])

    def add(self, paths, known):
        """New pictures for the list. Their thumbnails arrive one by one as 'image.thumb'."""
        known, files = set(known), []
        for f in image_files(paths):
            if str(f) not in known:
                known.add(str(f))
                files.append({"path": str(f), "name": f.name})
        if files:
            remember("images_input", str(Path(files[0]["path"]).parent))
            threading.Thread(target=self._thumbs, args=(files,), daemon=True).start()
        return files

    def _thumbs(self, files):
        for f in files:
            try:
                w, h, thumb = picture_info(f["path"])
                self._host.emit("image.thumb", {"path": f["path"], "w": w, "h": h, "thumb": thumb})
            except Exception as e:
                self._host.emit("image.thumb", {"path": f["path"], "error": str(e)})

    def _load(self, path):
        if path != self._path:
            with Image.open(path) as img:
                w, h = img.size
                self._size = (h, w) if img.getexif().get(274) in (5, 6, 7, 8) else (w, h)   # phone pictures
                source = self._copy(img, PREVIEW_SOURCE)
            self._path, self._source, self._sharp = path, source, None

    @staticmethod
    def _copy(img, side):
        img.draft("RGB", (side, side))
        source = ImageOps.exif_transpose(img)
        source.thumbnail((side, side))
        source.load()
        return source

    def _zoom_source(self, tilted):
        """The selected picture in more detail, for a sharp preview when zoomed in. Tilting a big one is slow."""
        if max(self._size) <= PREVIEW_SOURCE: # type: ignore[union-attr]
            return self._source
        if self._sharp is None:
            with Image.open(self._path) as img: # type: ignore[union-attr]
                self._sharp = self._copy(img, ZOOM_SOURCE)
        if tilted and max(self._sharp.size) > TILTED_SOURCE:
            return ImageOps.contain(self._sharp, (TILTED_SOURCE, TILTED_SOURCE), Image.Resampling.BILINEAR)
        return self._sharp

    def preview(self, path, recipe, original, width, height, quick=False):
        """The selected picture with the edits, to fit in width x height. quick: while it's being moved or zoomed."""
        with self._lock:
            try:
                self._load(path)
            except Exception as e:
                self._path = self._source = self._sharp = None
                return {"error": f"Can't open this picture: {e}"}
            recipe = make_recipe(recipe)
            final = T.result_size(self._size, recipe)
            room, inner = T.cut_room(self._size, recipe), T.inner_part(self._size, recipe)
            if recipe.size and max(recipe.size) > 1000:      # type: ignore[union-attr] ; only the shape matters for a preview: keep it fast
                scale = 1000 / max(recipe.size) # type: ignore[union-attr]
                recipe = replace(recipe, size=(max(1, round(recipe.size[0] * scale)), max(1, round(recipe.size[1] * scale)))) # type: ignore[union-attr]
            box = max(int(width), 50), max(int(height), 50)
            try:
                if original or recipe.zoom <= 1:
                    result = self._source.copy() if original else T.apply(self._source, recipe) # type: ignore[union-attr]
                    result.thumbnail(box)
                else:                                        # the shape stays as big on screen as without zoom
                    result = T.apply(self._source if quick else self._zoom_source(recipe.angle % 90), recipe)
                    w, h = T.result_size(self._source.size, replace(recipe, zoom=1.0)) # type: ignore[union-attr]
                    fit = min(1, box[0] / w, box[1] / h)
                    result = result.resize((max(1, round(w * fit)), max(1, round(h * fit))),
                                           Image.Resampling.BILINEAR if quick else Image.Resampling.LANCZOS)
                return {"url": data_url(result), "original": self._size, "result": final,
                        "room": room, "inner": inner, "anchor": T.anchor_xy(recipe.anchor)}
            except Exception as e:
                return {"error": f"Can't apply these edits: {e}"}

    def choose_out(self, current):
        return self._host.ask_folder(current)

    def open_out(self, folder):
        return self._host.open_folder(folder)

    def save(self, paths, out, recipe, suffix, format_name, quality, positions=None, zooms=None):
        remember("images_output", out)
        positions = {p: tuple(xy) for p, xy in (positions or {}).items() if isinstance(xy, (list, tuple)) and len(xy) == 2}
        zooms = {p: _zoom(z) for p, z in (zooms or {}).items()}
        args = (paths, Path(out), make_recipe(recipe), suffix, T.FORMATS.get(format_name), int(quality), positions, zooms)
        threading.Thread(target=self._work, args=args, daemon=True).start()

    def convert(self, paths, out, format_name, quality):
        """Only a new format: no edits, same name (phone pictures are still turned the way they were taken)."""
        remember("images_output", out)
        args = (paths, Path(out), T.Recipe(), "", T.FORMATS.get(format_name) or ".jpg", int(quality), None, None)
        threading.Thread(target=self._work, args=args, daemon=True).start()

    def _work(self, paths, out, recipe, suffix, extension, quality, positions, zooms):
        emit = self._host.emit
        try:
            saved, failed = T.process_batch(paths, out, recipe, suffix, extension, quality,
                                            lambda i, n, name: emit("image.progress", {"i": i, "n": n, "name": name}),
                                            positions, zooms)
            emit("image.done", {"saved": len(saved), "folder": str(out), "failed": [{"name": n, "error": e} for n, e in failed]})
        except Exception as e:
            emit("image.error", f"The pictures could not be saved: {e}. Try another output folder.")
