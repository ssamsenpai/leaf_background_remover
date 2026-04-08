import base64
import io
from pathlib import Path
from typing import Union

from PIL import Image
from rembg import new_session, remove as rembg_remove

TARGET_SIZE = (384, 384)

_SESSION = new_session("u2net")


def process_image(source: Union[Image.Image, str, bytes]) -> Image.Image:
    if isinstance(source, (bytes, bytearray)):
        raw_bytes = bytes(source)
    elif isinstance(source, (str, Path)):
        with open(source, "rb") as f:
            raw_bytes = f.read()
    elif isinstance(source, Image.Image):
        buf = io.BytesIO()
        source.save(buf, format="PNG")
        raw_bytes = buf.getvalue()
    else:
        raise TypeError(f"Unsupported source type: {type(source)}")

    result_bytes = rembg_remove(raw_bytes, session=_SESSION)
    rgba = Image.open(io.BytesIO(result_bytes)).convert("RGBA")

    # Crop to content
    bbox = rgba.split()[3].getbbox()
    if bbox:
        rgba = rgba.crop(bbox)

    # Composite on white
    white = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    white.paste(rgba, mask=rgba.split()[3])
    rgb = white.convert("RGB")

    # Fit inside 384x384 then center-pad
    rgb.thumbnail(TARGET_SIZE, Image.LANCZOS)
    canvas = Image.new("RGB", TARGET_SIZE, (255, 255, 255))
    canvas.paste(rgb, ((TARGET_SIZE[0] - rgb.width) // 2, (TARGET_SIZE[1] - rgb.height) // 2))

    return canvas


def get_image_base64(img: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def save_image(img: Image.Image, path: str) -> None:
    img.save(path)
