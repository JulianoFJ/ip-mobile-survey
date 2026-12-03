"""Montador de MP4 mínimo para testes: uma trilha de metadados com amostras dadas."""

import struct
from datetime import UTC, datetime
from pathlib import Path

MP4_EPOCH = datetime(1904, 1, 1, tzinfo=UTC)


def box(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), kind) + payload


def full(kind: bytes, payload: bytes, version: int = 0) -> bytes:
    return box(kind, bytes([version, 0, 0, 0]) + payload)


def write_metadata_mp4(
    path: Path,
    fmt: bytes,
    samples: list[bytes],
    *,
    timescale: int = 1000,
    delta: int = 1000,
    creation: datetime | None = None,
    co64: bool = False,
    chunk_size: int = 2,
) -> None:
    """MP4 com uma trilha `meta` de formato `fmt` e uma amostra a cada `delta` unidades.

    As amostras vão em chunks de `chunk_size`, para exercitar o stsc.
    """
    ftyp = box(b"ftyp", b"isom" + struct.pack(">I", 0) + b"isom")
    data = b"".join(samples)
    mdat_header = 8
    data_start = len(ftyp) + mdat_header
    offsets = []
    pos = data_start
    for i in range(0, len(samples), chunk_size):
        offsets.append(pos)
        pos += sum(len(s) for s in samples[i : i + chunk_size])
    secs = int(((creation or MP4_EPOCH) - MP4_EPOCH).total_seconds())
    n = len(samples)
    mvhd = full(b"mvhd", struct.pack(">IIII", secs, secs, timescale, n * delta) + b"\0" * 80)
    tkhd = full(b"tkhd", struct.pack(">III", secs, secs, 1) + b"\0" * 68)
    mdhd = full(b"mdhd", struct.pack(">IIII", secs, secs, timescale, n * delta) + b"\0" * 4)
    hdlr = full(b"hdlr", b"\0" * 4 + b"meta" + b"\0" * 12 + b"telemetria\0")
    entry = box(fmt, b"\0" * 6 + struct.pack(">H", 1))
    stsd = full(b"stsd", struct.pack(">I", 1) + entry)
    stts = full(b"stts", struct.pack(">III", 1, n, delta))
    stsc = full(b"stsc", struct.pack(">IIII", 1, 1, chunk_size, 1))
    stsz = full(
        b"stsz", struct.pack(">II", 0, n) + b"".join(struct.pack(">I", len(s)) for s in samples)
    )
    if co64:
        stco = full(
            b"co64",
            struct.pack(">I", len(offsets)) + b"".join(struct.pack(">Q", o) for o in offsets),
        )
    else:
        stco = full(
            b"stco",
            struct.pack(">I", len(offsets)) + b"".join(struct.pack(">I", o) for o in offsets),
        )
    stbl = box(b"stbl", stsd + stts + stsc + stsz + stco)
    minf = box(b"minf", stbl)
    mdia = box(b"mdia", mdhd + hdlr + minf)
    trak = box(b"trak", tkhd + mdia)
    moov = box(b"moov", mvhd + trak)
    path.write_bytes(ftyp + box(b"mdat", data) + moov)


# ---------------------------------------------------------------- CAMM
def camm5(lat: float, lon: float, alt: float) -> bytes:
    return struct.pack("<HH3d", 0, 5, lat, lon, alt)


def camm6(lat: float, lon: float, alt: float, fix: int = 3, h_acc: float = 2.5) -> bytes:
    return struct.pack("<HHdiddfffffff", 0, 6, 1.4e9, fix, lat, lon, alt, h_acc, 4.0, 0, 0, 0, 0)


def camm_gyro() -> bytes:
    return struct.pack("<HH3f", 0, 2, 0.1, 0.2, 0.3)


# ---------------------------------------------------------------- GPMF
def klv(key: bytes, kind: bytes, size: int, repeat: int, data: bytes) -> bytes:
    out = key + kind + bytes([size]) + struct.pack(">H", repeat) + data
    return out + b"\0" * (-len(data) % 4)


def nest(key: bytes, items: list[bytes]) -> bytes:
    body = b"".join(items)
    return klv(key, b"\0", 1, len(body), body)


def gpmf_gps5(rows: list[tuple[float, float, float]], fix: int = 3, dop: float = 1.5) -> bytes:
    scal = (10_000_000, 10_000_000, 1000, 1000, 100)
    data = b"".join(
        struct.pack(">5i", round(la * scal[0]), round(lo * scal[1]), round(al * scal[2]), 0, 0)
        for la, lo, al in rows
    )
    strm = nest(
        b"STRM",
        [
            klv(b"STNM", b"c", 1, 3, b"GPS"),
            klv(b"GPSF", b"L", 4, 1, struct.pack(">I", fix)),
            klv(b"GPSP", b"S", 2, 1, struct.pack(">H", round(dop * 100))),
            klv(b"SCAL", b"l", 4, 5, struct.pack(">5i", *scal)),
            klv(b"GPS5", b"l", 20, len(rows), data),
        ],
    )
    accl = nest(b"STRM", [klv(b"ACCL", b"s", 6, 1, struct.pack(">3h", 1, 2, 3))])
    return nest(b"DEVC", [klv(b"DVNM", b"c", 1, 4, b"Max "), accl, strm])


def gpmf_gps9(rows: list[tuple[float, float, float, int]]) -> bytes:
    scal = (10_000_000, 10_000_000, 1000, 1000, 100, 1, 1000, 100, 1)
    data = b"".join(
        struct.pack(
            ">7i2H",
            round(la * scal[0]),
            round(lo * scal[1]),
            round(al * 1000),
            0,
            0,
            9000,
            1000,
            120,
            fix,
        )
        for la, lo, al, fix in rows
    )
    strm = nest(
        b"STRM",
        [
            klv(b"TYPE", b"c", 1, 9, b"lllllllSS"),
            klv(b"SCAL", b"l", 4, 9, struct.pack(">9i", *scal)),
            klv(b"GPS9", b"?", 32, len(rows), data),
        ],
    )
    return nest(b"DEVC", [strm])
