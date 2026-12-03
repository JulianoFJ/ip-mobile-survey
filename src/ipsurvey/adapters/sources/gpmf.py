"""Telemetria GPMF (GoPro Metadata Format) em trilha `gpmd` de MP4.

Especificação: https://github.com/gopro/gpmf-parser (README, "GPMF Deeper Dive").

Cada amostra da trilha é um bloco KLV: chave de 4 bytes, tipo (1 byte), tamanho da estrutura
(1 byte) e repetições (2 bytes), tudo big-endian, com os dados alinhados a 4 bytes. Tipo 0 é
aninhado (DEVC → STRM). O GPS vem em `GPS5` (lat, lon, alt, vel. 2D, vel. 3D; GoPro Max e
HERO5 a 10) ou `GPS9` (HERO11 em diante, com fixação e DOP por amostra), divididos por `SCAL`.
As N posições de uma amostra são distribuídas por igual na duração dela.
"""

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ipsurvey.adapters.sources.mp4 import Mp4Error, read_movie, read_samples
from ipsurvey.domain.capture import GpsFix, TelemetrySource, TelemetryTrack, Timeline

_NUMERIC = {
    "b": ">i1",
    "B": ">u1",
    "s": ">i2",
    "S": ">u2",
    "l": ">i4",
    "L": ">u4",
    "f": ">f4",
    "d": ">f8",
    "j": ">i8",
    "J": ">u8",
}
_MIN_FIX = 2  # 0 sem sinal, 2 = 2D, 3 = 3D
_GPS5_FIELDS = 5
_GPS9_FIELDS = 9


@dataclass(frozen=True, slots=True)
class Klv:
    """Um item KLV."""

    key: str
    type: str
    size: int
    repeat: int
    data: bytes


def parse_klv(buf: bytes, start: int = 0, end: int | None = None) -> list[Klv]:
    """Itens KLV de um nível (sem descer nos aninhados).

    Raises:
        Mp4Error: Se um item ultrapassa o fim do bloco.
    """
    end = len(buf) if end is None else end
    out: list[Klv] = []
    pos = start
    while pos + 8 <= end:
        key = buf[pos : pos + 4].decode("latin-1")
        kind = chr(buf[pos + 4])
        size = buf[pos + 5]
        (repeat,) = struct.unpack_from(">H", buf, pos + 6)
        length = size * repeat
        if pos + 8 + length > end:
            msg = f"item GPMF {key!r} ultrapassa o bloco"
            raise Mp4Error(msg)
        out.append(Klv(key, kind, size, repeat, buf[pos + 8 : pos + 8 + length]))
        pos += 8 + ((length + 3) & ~3)
    return out


def _numbers(item: Klv, type_def: str | None = None) -> np.ndarray:
    """Valores numéricos do item como matriz (repetições × campos)."""
    if item.type == "?":
        if not type_def:
            msg = f"{item.key}: tipo composto sem TYPE"
            raise Mp4Error(msg)
        dt = np.dtype([(f"f{i}", _NUMERIC[c]) for i, c in enumerate(type_def)])
        if dt.itemsize != item.size:
            msg = f"{item.key}: TYPE {type_def!r} não bate com o tamanho {item.size}"
            raise Mp4Error(msg)
        rec = np.frombuffer(item.data, dtype=dt, count=item.repeat)
        return np.stack([rec[n].astype(np.float64) for n in dt.names or ()], axis=1)
    code = _NUMERIC.get(item.type)
    if code is None:
        msg = f"{item.key}: tipo GPMF {item.type!r} não numérico"
        raise Mp4Error(msg)
    width = np.dtype(code).itemsize
    per = item.size // width
    arr = np.frombuffer(item.data, dtype=code, count=per * item.repeat).astype(np.float64)
    return arr.reshape(item.repeat, per)


def _scale(stream: dict[str, Klv], n_fields: int) -> np.ndarray:
    scal = stream.get("SCAL")
    if scal is None:
        return np.ones(n_fields)
    s = _numbers(scal).ravel()
    if s.size == 1:
        return np.full(n_fields, s[0])
    if s.size != n_fields:
        msg = f"SCAL com {s.size} valores para {n_fields} campos"
        raise Mp4Error(msg)
    return s


def _streams(payload: bytes) -> list[dict[str, Klv]]:
    """Cada STRM como dicionário chave → item (o último vence)."""
    out: list[dict[str, Klv]] = []
    for devc in parse_klv(payload):
        if devc.key != "DEVC" or devc.type != "\x00":
            continue
        for strm in parse_klv(devc.data):
            if strm.key == "STRM" and strm.type == "\x00":
                out.append({k.key: k for k in parse_klv(strm.data)})
    return out


def decode_gpmf(payload: bytes, t_s: float, duration_s: float) -> tuple[list[GpsFix], int]:
    """Fixes GPS de uma amostra GPMF.

    Returns:
        Os fixes e quantas posições foram descartadas (sem fixação ou coordenada nula).
    """
    fixes: list[GpsFix] = []
    discarded = 0
    for st in _streams(payload):
        if "GPS5" in st:
            vals = _numbers(st["GPS5"]) / _scale(st, _GPS5_FIELDS)
            fix = int(_numbers(st["GPSF"]).ravel()[0]) if "GPSF" in st else 3
            dop = float(_numbers(st["GPSP"]).ravel()[0]) / 100 if "GPSP" in st else None
            n = len(vals)
            for k, row in enumerate(vals):
                if fix < _MIN_FIX or (row[0] == 0 and row[1] == 0):
                    discarded += 1
                    continue
                fixes.append(
                    GpsFix(
                        t_s=t_s + duration_s * k / n,
                        lat=float(row[0]),
                        lon=float(row[1]),
                        alt_m=float(row[2]),
                        dop=dop,
                    )
                )
        elif "GPS9" in st:
            type_def = st["TYPE"].data.decode("latin-1").rstrip("\x00") if "TYPE" in st else None
            vals = _numbers(st["GPS9"], type_def) / _scale(st, _GPS9_FIELDS)
            n = len(vals)
            for k, row in enumerate(vals):
                if row[8] < _MIN_FIX or (row[0] == 0 and row[1] == 0):
                    discarded += 1
                    continue
                fixes.append(
                    GpsFix(
                        t_s=t_s + duration_s * k / n,
                        lat=float(row[0]),
                        lon=float(row[1]),
                        alt_m=float(row[2]),
                        dop=float(row[7]),
                    )
                )
    return fixes, discarded


class GpmfReader:
    """Lê a trilha GPMF de um MP4 da GoPro."""

    def read(self, path: Path) -> TelemetryTrack:
        """Trilha GPS na linha do tempo da mídia.

        Raises:
            Mp4Error: Se o arquivo não tem trilha GPMF ou ela não traz GPS com fixação.
        """
        movie = read_movie(path)
        track = movie.find("gpmd")
        if track is None:
            msg = f"{path.name}: sem trilha GPMF"
            raise Mp4Error(msg)
        fixes: list[GpsFix] = []
        discarded = 0
        for smp, data in read_samples(path, track):
            got, bad = decode_gpmf(data, smp.t_s, smp.duration_s)
            fixes.extend(got)
            discarded += bad
        if not fixes:
            msg = f"{path.name}: trilha GPMF sem posições GPS com fixação ({discarded} descartadas)"
            raise Mp4Error(msg)
        return TelemetryTrack(
            source=TelemetrySource.GPMF,
            timeline=Timeline.MEDIA,
            fixes=tuple(fixes),
            start_utc=movie.creation_utc,
            discarded=discarded,
        )
