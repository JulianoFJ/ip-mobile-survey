"""Telemetria GPS de uma captura e alinhamento com a linha do tempo da mídia (ADR 0009).

Duas linhas do tempo convivem:

- **mídia:** segundos desde o início do vídeo (o `pts` do quadro). CAMM e GPMF já vêm nela,
  porque a telemetria é uma trilha do próprio MP4;
- **UTC:** instantes absolutos. GPX e EXIF de fotos vêm nela.

`align_to_media` leva uma trilha UTC para a linha da mídia usando o início do vídeo em UTC e a
defasagem de relógio da captura (o relógio da câmera e o do GPS raramente concordam).
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum


class Timeline(StrEnum):
    """Linha do tempo de `GpsFix.t_s`."""

    MEDIA = "media"
    UTC = "utc"


class TelemetrySource(StrEnum):
    """Origem da trajetória."""

    CAMM = "camm"
    GPMF = "gpmf"
    GPX = "gpx"
    EXIF = "exif"


@dataclass(frozen=True, slots=True)
class GpsFix:
    """Uma posição GPS.

    Attributes:
        t_s: Segundos na linha do tempo da trilha (`TelemetryTrack.timeline`).
        lat: Latitude (graus, WGS 84 / SIRGAS 2000).
        lon: Longitude (graus).
        alt_m: Altitude elipsoidal (m), quando a fonte informa.
        accuracy_m: Incerteza horizontal 1σ (m), quando a fonte informa (CAMM tipo 6).
        dop: Diluição de precisão horizontal, quando a fonte informa (GPMF, GPX).
    """

    t_s: float
    lat: float
    lon: float
    alt_m: float | None = None
    accuracy_m: float | None = None
    dop: float | None = None


@dataclass(frozen=True, slots=True)
class TelemetryTrack:
    """Trilha GPS lida de uma fonte.

    Attributes:
        source: De onde veio.
        timeline: Linha do tempo de `t_s` nos fixes.
        fixes: Posições em ordem de tempo.
        start_utc: Instante UTC de `t_s = 0`. Obrigatório quando `timeline` é UTC.
        discarded: Quantos registros a leitura descartou (sem fixação, coordenada nula).
    """

    source: TelemetrySource
    timeline: Timeline
    fixes: tuple[GpsFix, ...]
    start_utc: datetime | None = None
    discarded: int = 0

    def __post_init__(self) -> None:
        """Valida a combinação de linha do tempo e instante inicial."""
        if self.timeline is Timeline.UTC and self.start_utc is None:
            msg = "trilha em UTC precisa de start_utc"
            raise ValueError(msg)
        if self.start_utc is not None and self.start_utc.utcoffset() is None:
            msg = "start_utc deve ter timezone"
            raise ValueError(msg)


def fixes_from_utc(
    points: Sequence[tuple[datetime, float, float, float | None, float | None]],
) -> tuple[datetime, tuple[GpsFix, ...]]:
    """Monta fixes em segundos desde o primeiro instante.

    Args:
        points: `(instante UTC, lat, lon, alt, dop)`, em qualquer ordem.

    Returns:
        O primeiro instante e os fixes ordenados, com `t_s` relativo a ele.
    """
    if not points:
        msg = "trilha sem pontos"
        raise ValueError(msg)
    ordered = sorted(points, key=lambda p: p[0])
    t0 = ordered[0][0]
    return t0, tuple(
        GpsFix(t_s=(t - t0).total_seconds(), lat=lat, lon=lon, alt_m=alt, dop=dop)
        for t, lat, lon, alt, dop in ordered
    )


def align_to_media(
    track: TelemetryTrack,
    media_start_utc: datetime | None,
    clock_offset_s: float = 0.0,
) -> tuple[GpsFix, ...]:
    """Fixes na linha do tempo da mídia.

    Args:
        track: Trilha lida.
        media_start_utc: Instante UTC do primeiro quadro do vídeo. Ignorado se a trilha já está
            na linha da mídia; obrigatório se está em UTC.
        clock_offset_s: Defasagem somada ao tempo da trilha: positiva quando o GPS está
            adiantado em relação ao vídeo.

    Raises:
        ValueError: Se a trilha está em UTC e falta o início do vídeo.
    """
    if track.timeline is Timeline.MEDIA:
        shift = -clock_offset_s
    else:
        if media_start_utc is None:
            msg = (
                "a trilha está em UTC (GPX/EXIF) e o vídeo não informa o instante de início; "
                "informe-o à parte"
            )
            raise ValueError(msg)
        assert track.start_utc is not None  # garantido por __post_init__
        shift = (track.start_utc - media_start_utc).total_seconds() - clock_offset_s
    return tuple(replace(f, t_s=f.t_s + shift) for f in track.fixes)
