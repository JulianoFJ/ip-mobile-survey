"""Leitura mínima de caixas ISO BMFF (MP4/MOV) para achar trilhas de telemetria.

Lê só a árvore `moov` (pequena) e as tabelas de amostras de cada trilha. Os dados das
amostras são lidos sob demanda, por deslocamento no arquivo, sem carregar o vídeo.
Edit lists (`elst`) são ignoradas: nas câmeras 360 testadas a telemetria começa junto do vídeo.
"""

import struct
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import BinaryIO

_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"dinf", b"edts", b"udta"}
_MP4_EPOCH = datetime(1904, 1, 1, tzinfo=UTC)


class Mp4Error(ValueError):
    """Arquivo MP4 malformado ou sem o que se procura."""


@dataclass(frozen=True, slots=True)
class Sample:
    """Amostra de uma trilha: onde está no arquivo e quando começa."""

    offset: int
    size: int
    t_s: float
    duration_s: float


@dataclass(frozen=True, slots=True)
class Track:
    """Trilha do MP4."""

    track_id: int
    handler: str  # 'vide', 'soun', 'meta', 'camm'...
    format: str  # tipo da primeira entrada do stsd: 'avc1', 'hvc1', 'camm', 'gpmd'...
    timescale: int
    samples: tuple[Sample, ...]


@dataclass(frozen=True, slots=True)
class Movie:
    """O que interessa do `moov`."""

    creation_utc: datetime | None
    duration_s: float
    tracks: tuple[Track, ...]

    def find(self, fmt: str) -> Track | None:
        """Primeira trilha cujo formato de amostra é `fmt`."""
        return next((t for t in self.tracks if t.format == fmt), None)


def _boxes(buf: bytes, start: int = 0, end: int | None = None) -> Iterator[tuple[bytes, int, int]]:
    """Caixas em `buf[start:end]`: (tipo, início do conteúdo, fim)."""
    end = len(buf) if end is None else end
    pos = start
    while pos + 8 <= end:
        size, kind = struct.unpack_from(">I4s", buf, pos)
        header = 8
        if size == 1:
            if pos + 16 > end:
                msg = "caixa com tamanho de 64 bits truncada"
                raise Mp4Error(msg)
            (size,) = struct.unpack_from(">Q", buf, pos + 8)
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            msg = f"caixa {kind!r} com tamanho inválido ({size}) em {pos}"
            raise Mp4Error(msg)
        yield kind, pos + header, pos + size
        pos += size


def _read_moov(f: BinaryIO) -> bytes:
    """Procura a caixa `moov` no nível de cima do arquivo e devolve seu conteúdo inteiro."""
    f.seek(0, 2)
    file_end = f.tell()
    pos = 0
    while pos + 8 <= file_end:
        f.seek(pos)
        head = f.read(16)
        size, kind = struct.unpack_from(">I4s", head, 0)
        header = 8
        if size == 1:
            (size,) = struct.unpack_from(">Q", head, 8)
            header = 16
        elif size == 0:
            size = file_end - pos
        if size < header:
            msg = f"caixa {kind!r} com tamanho inválido no nível de cima"
            raise Mp4Error(msg)
        if kind == b"moov":
            f.seek(pos + header)
            return f.read(size - header)
        pos += size
    msg = "arquivo sem caixa moov"
    raise Mp4Error(msg)


def _child(buf: bytes, start: int, end: int, kind: bytes) -> tuple[int, int] | None:
    for k, s, e in _boxes(buf, start, end):
        if k == kind:
            return s, e
    return None


def _path(buf: bytes, start: int, end: int, *kinds: bytes) -> tuple[int, int] | None:
    span: tuple[int, int] | None = (start, end)
    for k in kinds:
        if span is None:
            return None
        span = _child(buf, span[0], span[1], k)
    return span


def _time_header(buf: bytes, s: int) -> tuple[int, int, int]:
    """(criação, timescale, duração) de mvhd/mdhd."""
    version = buf[s]
    if version == 1:
        creation, _mod, timescale, duration = struct.unpack_from(">QQIQ", buf, s + 4)
    else:
        creation, _mod, timescale, duration = struct.unpack_from(">IIII", buf, s + 4)
    return creation, timescale, duration


def _samples(buf: bytes, s: int, e: int, timescale: int) -> tuple[Sample, ...]:
    """Monta a lista de amostras a partir de stts, stsc, stsz e stco/co64."""
    stts = _child(buf, s, e, b"stts")
    stsc = _child(buf, s, e, b"stsc")
    stsz = _child(buf, s, e, b"stsz")
    stco = _child(buf, s, e, b"stco")
    co64 = _child(buf, s, e, b"co64")
    if stts is None or stsc is None or stsz is None or (stco is None and co64 is None):
        msg = "tabela de amostras incompleta"
        raise Mp4Error(msg)

    (n,) = struct.unpack_from(">I", buf, stts[0] + 4)
    deltas: list[int] = []
    for i in range(n):
        count, delta = struct.unpack_from(">II", buf, stts[0] + 8 + 8 * i)
        deltas.extend([delta] * count)

    fixed, count = struct.unpack_from(">II", buf, stsz[0] + 4)
    sizes = (
        [fixed] * count
        if fixed
        else list(struct.unpack_from(f">{count}I", buf, stsz[0] + 12) if count else ())
    )

    if co64 is not None:
        (nc,) = struct.unpack_from(">I", buf, co64[0] + 4)
        chunks = list(struct.unpack_from(f">{nc}Q", buf, co64[0] + 8))
    else:
        assert stco is not None
        (nc,) = struct.unpack_from(">I", buf, stco[0] + 4)
        chunks = list(struct.unpack_from(f">{nc}I", buf, stco[0] + 8))

    (nr,) = struct.unpack_from(">I", buf, stsc[0] + 4)
    runs = [struct.unpack_from(">III", buf, stsc[0] + 8 + 12 * i)[:2] for i in range(nr)]

    out: list[Sample] = []
    k = 0
    t = 0
    for r, (first, per_chunk) in enumerate(runs):
        last = runs[r + 1][0] - 1 if r + 1 < len(runs) else len(chunks)
        for chunk in range(first, last + 1):
            off = chunks[chunk - 1]
            for _ in range(per_chunk):
                if k >= len(sizes):
                    break
                d = deltas[k] if k < len(deltas) else 0
                out.append(Sample(off, sizes[k], t / timescale, d / timescale))
                off += sizes[k]
                t += d
                k += 1
    return tuple(out)


def read_movie(path: Path) -> Movie:
    """Lê a estrutura do MP4 em `path`.

    Raises:
        Mp4Error: Se o arquivo não tem `moov` ou as caixas estão malformadas.
    """
    with path.open("rb") as f:
        moov = _read_moov(f)
    creation: datetime | None = None
    duration_s = 0.0
    mvhd = _child(moov, 0, len(moov), b"mvhd")
    if mvhd is not None:
        c, ts, dur = _time_header(moov, mvhd[0])
        creation = _MP4_EPOCH + timedelta(seconds=c) if c else None
        duration_s = dur / ts if ts else 0.0
    tracks: list[Track] = []
    for kind, s, e in _boxes(moov):
        if kind != b"trak":
            continue
        tkhd = _child(moov, s, e, b"tkhd")
        track_id = 0
        if tkhd is not None:
            track_id = struct.unpack_from(">I", moov, tkhd[0] + (20 if moov[tkhd[0]] == 1 else 12))[
                0
            ]
        mdia = _child(moov, s, e, b"mdia")
        if mdia is None:
            continue
        mdhd = _child(moov, *mdia, b"mdhd")
        hdlr = _child(moov, *mdia, b"hdlr")
        stbl = _path(moov, *mdia, b"minf", b"stbl")
        if mdhd is None or hdlr is None or stbl is None:
            continue
        _, timescale, _ = _time_header(moov, mdhd[0])
        handler = moov[hdlr[0] + 8 : hdlr[0] + 12].decode("latin-1")
        stsd = _child(moov, *stbl, b"stsd")
        fmt = ""
        if stsd is not None and struct.unpack_from(">I", moov, stsd[0] + 4)[0] > 0:
            fmt = moov[stsd[0] + 12 : stsd[0] + 16].decode("latin-1")
        tracks.append(
            Track(track_id, handler, fmt, timescale, _samples(moov, *stbl, timescale or 1))
        )
    return Movie(creation, duration_s, tuple(tracks))


def read_samples(path: Path, track: Track) -> Iterator[tuple[Sample, bytes]]:
    """Lê os dados de cada amostra da trilha, em ordem."""
    with path.open("rb") as f:
        for smp in track.samples:
            f.seek(smp.offset)
            data = f.read(smp.size)
            if len(data) != smp.size:
                msg = f"amostra truncada em {smp.offset}"
                raise Mp4Error(msg)
            yield smp, data
