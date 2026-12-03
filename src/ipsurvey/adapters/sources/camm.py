"""Telemetria CAMM (Camera Motion Metadata, Google Street View) em trilha de MP4.

Especificação: https://developers.google.com/streetview/publish/camm-spec

Cada amostra da trilha `camm` traz um ou mais pacotes, em little-endian:
`uint16 reservado, uint16 tipo, dados`. Interessam os tipos 5 (lat, lon, alt em double) e
6 (GPS completo, com tipo de fixação e precisão horizontal). O instante de cada pacote é o
da amostra no MP4, isto é, a linha do tempo da mídia.
"""

import struct
from pathlib import Path

from ipsurvey.adapters.sources.mp4 import Mp4Error, read_movie, read_samples
from ipsurvey.domain.capture import GpsFix, TelemetrySource, TelemetryTrack, Timeline

# Tamanho dos dados (sem o cabeçalho de 4 bytes) por tipo de pacote.
_PAYLOAD = {0: 12, 1: 8, 2: 12, 3: 12, 4: 12, 5: 24, 6: 56, 7: 12}
_FIX_NONE = 0


def decode_camm(sample: bytes, t_s: float) -> tuple[list[GpsFix], int]:
    """Fixes GPS de uma amostra CAMM.

    Returns:
        Os fixes e quantos pacotes GPS foram descartados (sem fixação ou coordenada nula).

    Raises:
        Mp4Error: Se aparece um tipo de pacote desconhecido ou a amostra está truncada.
    """
    fixes: list[GpsFix] = []
    discarded = 0
    pos = 0
    while pos + 4 <= len(sample):
        _reserved, kind = struct.unpack_from("<HH", sample, pos)
        size = _PAYLOAD.get(kind)
        if size is None:
            msg = f"pacote CAMM de tipo desconhecido: {kind}"
            raise Mp4Error(msg)
        data = pos + 4
        if data + size > len(sample):
            msg = "pacote CAMM truncado"
            raise Mp4Error(msg)
        if kind == 5:
            lat, lon, alt = struct.unpack_from("<3d", sample, data)
            if lat == 0.0 and lon == 0.0:
                discarded += 1
            else:
                fixes.append(GpsFix(t_s=t_s, lat=lat, lon=lon, alt_m=alt))
        elif kind == 6:
            _gps_time, fix_type, lat, lon = struct.unpack_from("<didd", sample, data)
            alt, h_acc = struct.unpack_from("<2f", sample, data + 28)
            if fix_type == _FIX_NONE or (lat == 0.0 and lon == 0.0):
                discarded += 1
            else:
                fixes.append(
                    GpsFix(
                        t_s=t_s,
                        lat=lat,
                        lon=lon,
                        alt_m=float(alt),
                        accuracy_m=float(h_acc) if h_acc > 0 else None,
                    )
                )
        pos = data + size
    return fixes, discarded


class CammReader:
    """Lê a trilha CAMM de um MP4."""

    def read(self, path: Path) -> TelemetryTrack:
        """Trilha GPS na linha do tempo da mídia.

        Raises:
            Mp4Error: Se o arquivo não tem trilha CAMM ou ela não traz GPS.
        """
        movie = read_movie(path)
        track = movie.find("camm")
        if track is None:
            msg = f"{path.name}: sem trilha CAMM"
            raise Mp4Error(msg)
        fixes: list[GpsFix] = []
        discarded = 0
        for smp, data in read_samples(path, track):
            got, bad = decode_camm(data, smp.t_s)
            fixes.extend(got)
            discarded += bad
        if not fixes:
            msg = f"{path.name}: trilha CAMM sem posições GPS válidas ({discarded} descartadas)"
            raise Mp4Error(msg)
        return TelemetryTrack(
            source=TelemetrySource.CAMM,
            timeline=Timeline.MEDIA,
            fixes=tuple(fixes),
            start_utc=movie.creation_utc,
            discarded=discarded,
        )
