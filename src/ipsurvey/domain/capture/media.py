"""Imagens que entram no pipeline: quadros extraídos de vídeo e fotos com GPS."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ExtractedImage:
    """Quadro gravado em disco a partir do vídeo."""

    index: int
    file: Path
    sha256: str
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class GeoPhoto:
    """Foto 360° com posição e instante (EXIF)."""

    path: Path
    utc: datetime
    lat: float
    lon: float
    alt_m: float | None
    width: int
    height: int
    dual_fisheye: bool = False
