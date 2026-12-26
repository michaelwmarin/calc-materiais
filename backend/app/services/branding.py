"""Branding of the PDF reports: logo sanitizing and lookup of the project owner's brand."""

import io
import logging
import threading

from PIL import Image, ImageOps
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, undefer

from app.models.branding import UserBranding

logger = logging.getLogger("calcmateriais.branding")

# Decimal megabyte: the documented Caddy limit (1MB) is smaller than the nginx one (1m)
LOGO_MAX_BYTES = 1_000_000
LOGO_MAX_SIDE = 8_000
LOGO_MAX_PIXELS = 16_000_000
LOGO_BOX = (800, 400)

_SIGNATURES = {b"\x89PNG\r\n\x1a\n": "PNG", b"\xff\xd8\xff": "JPEG"}
_CONTENT_TYPES = {"PNG": "image/png", "JPEG": "image/jpeg"}
# A decoded image takes tens of megabytes: few at a time, whatever the number of requests
_decoding = threading.BoundedSemaphore(2)


class InvalidLogoError(ValueError):
    """The message is shown to the user."""


def process_logo(data: bytes) -> tuple[bytes, str]:
    """Rewrite an uploaded PNG or JPEG as a small and clean image; returns its bytes and content type.

    The type comes from the content, whatever the request declared. Only pixels are kept: metadata,
    comments, color profiles, extra frames and anything appended to the file are left behind.
    """
    kind = next((name for magic, name in _SIGNATURES.items() if data.startswith(magic)), None)
    if kind is None:
        raise InvalidLogoError("O arquivo não é uma imagem PNG ou JPEG.")
    with _decoding:
        try:
            # Reads only the header; the pixels are decoded after the size check
            with Image.open(io.BytesIO(data), formats=[kind]) as image:
                width, height = image.size
                if max(width, height) > LOGO_MAX_SIDE or width * height > LOGO_MAX_PIXELS:
                    raise InvalidLogoError(
                        "A imagem tem dimensões grandes demais. O limite é de 16 megapixels "
                        "e 8.000 pixels por lado."
                    )
                # JPEG only: decodes close to the final size, saving memory
                image.draft("RGB", (2 * LOGO_BOX[0], 2 * LOGO_BOX[0]))
                return _rewrite(image, kind), _CONTENT_TYPES[kind]
        except InvalidLogoError:
            raise
        except Image.DecompressionBombError as exc:
            raise InvalidLogoError("A imagem tem dimensões grandes demais.") from exc
        except Exception as exc:  # Pillow raises many types for a broken file
            logger.info("Logo recusada (%s)", type(exc).__name__)
            raise InvalidLogoError("Não foi possível ler a imagem. O arquivo pode estar corrompido.") from exc


def _rewrite(source: Image.Image, kind: str) -> bytes:
    image = ImageOps.exif_transpose(source)
    if image.mode.startswith("I"):
        # 16-bit grayscale: converting straight to 8 bits would clip almost everything to white
        image = image.convert("I").point(lambda value: value * (1 / 256)).convert("L")
    mode = "RGBA" if kind == "PNG" and image.has_transparency_data else "RGB"
    image = image.convert(mode)
    image.thumbnail(LOGO_BOX, Image.Resampling.LANCZOS)
    # A new image carries no metadata; compositing also clears the colors under transparent pixels
    clean = Image.new(mode, image.size)
    if mode == "RGBA":
        clean = Image.alpha_composite(clean, image)
    else:
        clean.paste(image)
    output = io.BytesIO()
    if kind == "PNG":
        clean.save(output, "PNG", optimize=True)
    else:
        clean.save(output, "JPEG", quality=90, optimize=True)
    return output.getvalue()


def load_report_branding(db: Session, owner_id: str) -> UserBranding | None:
    """Brand of the project owner, with the logo. A failure here never prevents the report."""
    try:
        with db.begin_nested():
            return db.get(UserBranding, owner_id, options=[undefer(UserBranding.logo_bytes)])
    except SQLAlchemyError as exc:
        logger.warning("Marca indisponível; o PDF sairá sem ela (%s)", type(exc).__name__)
        return None
