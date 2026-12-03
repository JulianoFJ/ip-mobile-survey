"""Fotos 360° com GPS no EXIF (timelapse da Insta360 X3 e da GoPro Max, Panoramax).

O instante vem do GPS (`GPSDateStamp` + `GPSTimeStamp`, em UTC). Sem ele, cai no
`DateTimeOriginal` com o fuso de `OffsetTimeOriginal`; sem fuso, a foto é recusada, porque
hora local sem fuso não alinha com nada.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from ipsurvey.domain.capture import GeoPhoto, looks_dual_fisheye

_GPS_IFD = 0x8825
_EXIF_IFD = 0x8769
_DATETIME_ORIGINAL = 36867
_OFFSET_TIME_ORIGINAL = 36881


class PhotoMetadataError(ValueError):
    """Foto sem posição ou sem instante utilizável."""


def _deg(value: Any, ref: str) -> float:
    d, m, s = (float(v) for v in value)
    out = d + m / 60 + s / 3600
    return -out if ref in ("S", "W") else out


def _gps_utc(gps: Any) -> datetime | None:
    date, hms = gps.get(29), gps.get(7)
    if not date or not hms:
        return None
    h, m, s = (float(v) for v in hms)
    base = datetime.strptime(str(date).strip(), "%Y:%m:%d").replace(tzinfo=UTC)
    return base + timedelta(hours=h, minutes=m, seconds=s)


def _exif_utc(exif: Any) -> datetime | None:
    sub = exif.get_ifd(_EXIF_IFD)
    raw, off = sub.get(_DATETIME_ORIGINAL), sub.get(_OFFSET_TIME_ORIGINAL)
    if not raw or not off:
        return None
    return datetime.strptime(f"{raw} {off}", "%Y:%m:%d %H:%M:%S %z").astimezone(UTC)


class ExifPhotoReader:
    """Lê posição e instante do EXIF com Pillow."""

    def read(self, path: Path) -> GeoPhoto:
        """Metadados da foto.

        Raises:
            PhotoMetadataError: Se faltam coordenadas ou instante com fuso.
        """
        from PIL import Image

        with Image.open(path) as img:
            exif = img.getexif()
            width, height = img.size
            img.draft("L", (width // 8, height // 8))  # JPEG: decodifica já reduzida
            gray = img.convert("L").resize((512, 256))
            fisheye = looks_dual_fisheye(np.asarray(gray, dtype=np.uint8))
        gps = exif.get_ifd(_GPS_IFD)
        if not gps or 2 not in gps or 4 not in gps:
            msg = f"{path.name}: sem coordenadas GPS no EXIF"
            raise PhotoMetadataError(msg)
        lat = _deg(gps[2], str(gps.get(1, "N")))
        lon = _deg(gps[4], str(gps.get(3, "E")))
        alt = float(gps[6]) * (-1 if gps.get(5) == 1 else 1) if 6 in gps else None
        utc = _gps_utc(gps) or _exif_utc(exif)
        if utc is None:
            msg = f"{path.name}: sem instante em UTC (GPS ou DateTimeOriginal com fuso)"
            raise PhotoMetadataError(msg)
        return GeoPhoto(path, utc, lat, lon, alt, width, height, fisheye)
