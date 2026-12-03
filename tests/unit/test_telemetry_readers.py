"""Leitura de telemetria CAMM, GPMF e GPX, em arquivos sintéticos."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from mp4kit import (
    camm5,
    camm6,
    camm_gyro,
    gpmf_gps5,
    gpmf_gps9,
    write_metadata_mp4,
)

from ipsurvey.adapters.sources.camm import CammReader, decode_camm
from ipsurvey.adapters.sources.gpmf import GpmfReader, decode_gpmf
from ipsurvey.adapters.sources.gpx import GpxError, GpxReader, write_gpx
from ipsurvey.adapters.sources.mp4 import Mp4Error, read_movie
from ipsurvey.adapters.sources.telemetry import EmbeddedTelemetryReader
from ipsurvey.domain.capture import TelemetrySource, Timeline

T0 = datetime(2026, 5, 14, 18, 14, 42, tzinfo=UTC)


# ---------------------------------------------------------------- MP4
@pytest.mark.parametrize("co64", [False, True])
def test_mp4_tabela_de_amostras(tmp_path: Path, co64: bool) -> None:
    samples = [bytes([i]) * (10 + i) for i in range(5)]
    f = tmp_path / "m.mp4"
    write_metadata_mp4(f, b"camm", samples, timescale=90_000, delta=45_000, creation=T0, co64=co64)
    mv = read_movie(f)
    assert mv.creation_utc == T0
    tr = mv.find("camm")
    assert tr is not None
    assert tr.handler == "meta"
    assert [s.t_s for s in tr.samples] == pytest.approx([0, 0.5, 1.0, 1.5, 2.0])
    raw = f.read_bytes()
    assert [raw[s.offset : s.offset + s.size] for s in tr.samples] == samples


def test_mp4_sem_moov(tmp_path: Path) -> None:
    f = tmp_path / "x.mp4"
    f.write_bytes(b"\0\0\0\x10ftypisom\0\0\0\0")
    with pytest.raises(Mp4Error, match="moov"):
        read_movie(f)


# ---------------------------------------------------------------- CAMM
def test_camm_tipos_5_e_6_e_descartes(tmp_path: Path) -> None:
    samples = [
        camm_gyro() + camm5(-12.93, -38.49, 10.0),
        camm6(-12.931, -38.491, 11.0, fix=3, h_acc=3.5),
        camm6(-12.932, -38.492, 11.0, fix=0),  # sem fixação
        camm5(0.0, 0.0, 0.0),  # coordenada nula
    ]
    f = tmp_path / "c.mp4"
    write_metadata_mp4(f, b"camm", samples, creation=T0)
    tr = CammReader().read(f)
    assert tr.source is TelemetrySource.CAMM
    assert tr.timeline is Timeline.MEDIA
    assert tr.discarded == 2
    assert [(x.t_s, x.lat, x.lon) for x in tr.fixes] == [
        (0.0, -12.93, -38.49),
        (1.0, -12.931, -38.491),
    ]
    assert tr.fixes[1].accuracy_m == pytest.approx(3.5)
    assert tr.fixes[0].accuracy_m is None


def test_camm_tipo_desconhecido() -> None:
    with pytest.raises(Mp4Error, match="desconhecido"):
        decode_camm(b"\0\0\x09\0" + b"\0" * 12, 0.0)


# ---------------------------------------------------------------- GPMF
def test_gpmf_gps5_escala_e_tempo(tmp_path: Path) -> None:
    s1 = gpmf_gps5([(-19.9, -43.9, 850.0), (-19.90001, -43.90001, 850.5)])
    s2 = gpmf_gps5([(-19.90002, -43.90002, 851.0)] * 4)
    f = tmp_path / "g.mp4"
    write_metadata_mp4(f, b"gpmd", [s1, s2], timescale=1000, delta=1001)
    tr = GpmfReader().read(f)
    assert tr.source is TelemetrySource.GPMF
    assert len(tr.fixes) == 6
    assert tr.fixes[0].lat == pytest.approx(-19.9)
    assert tr.fixes[1].lon == pytest.approx(-43.90001)
    assert tr.fixes[1].alt_m == pytest.approx(850.5)
    assert tr.fixes[1].t_s == pytest.approx(0.5005)
    assert [x.t_s for x in tr.fixes[2:]] == pytest.approx([1.001, 1.25125, 1.5015, 1.75175])
    assert tr.fixes[0].dop == pytest.approx(1.5)


def test_gpmf_sem_fixacao_descarta() -> None:
    fixes, bad = decode_gpmf(gpmf_gps5([(-19.9, -43.9, 850.0)] * 3, fix=0), 0.0, 1.0)
    assert fixes == []
    assert bad == 3


def test_gpmf_gps9_tipo_composto() -> None:
    rows = [(-19.9, -43.9, 850.0, 3), (-19.91, -43.91, 851.0, 0), (-19.92, -43.92, 852.0, 2)]
    fixes, bad = decode_gpmf(gpmf_gps9(rows), 10.0, 0.3)
    assert bad == 1
    assert [(round(x.t_s, 3), x.lat) for x in fixes] == [
        (10.0, pytest.approx(-19.9)),
        (10.2, pytest.approx(-19.92)),
    ]
    assert fixes[0].dop == pytest.approx(1.2)


def test_auto_escolhe_trilha_e_explica_ausencia(tmp_path: Path) -> None:
    g = tmp_path / "g.mp4"
    write_metadata_mp4(g, b"gpmd", [gpmf_gps5([(-19.9, -43.9, 850.0)])])
    assert EmbeddedTelemetryReader().read(g).source is TelemetrySource.GPMF
    x = tmp_path / "x.mp4"
    write_metadata_mp4(x, b"tmcd", [b"\0\0\0\0"])
    with pytest.raises(Mp4Error, match="GPX"):
        EmbeddedTelemetryReader().read(x)


# ---------------------------------------------------------------- GPX
def test_gpx_ida_e_volta(tmp_path: Path) -> None:
    pts = [(T0 + timedelta(seconds=i), -12.93 + i * 1e-5, -38.49, 5.0) for i in range(5)]
    f = tmp_path / "t.gpx"
    write_gpx(f, pts[::-1])  # fora de ordem
    tr = GpxReader().read(f)
    assert tr.timeline is Timeline.UTC
    assert tr.start_utc == T0
    assert [x.t_s for x in tr.fixes] == pytest.approx([0, 1, 2, 3, 4])
    assert tr.fixes[2].lat == pytest.approx(-12.92998)


def test_gpx_1_0_sem_tempo_e_hdop(tmp_path: Path) -> None:
    f = tmp_path / "t.gpx"
    f.write_text(
        '<gpx version="1.0" xmlns="http://www.topografix.com/GPX/1/0"><trk><trkseg>'
        '<trkpt lat="-12.9" lon="-38.4"><ele>3</ele></trkpt>'
        '<trkpt lat="-12.9" lon="-38.4">'
        "<time>2026-05-14T18:14:42-03:00</time><hdop>1.2</hdop></trkpt>"
        "</trkseg></trk></gpx>"
    )
    tr = GpxReader().read(f)
    assert tr.discarded == 1
    assert tr.start_utc == datetime(2026, 5, 14, 21, 14, 42, tzinfo=UTC)
    assert tr.fixes[0].dop == pytest.approx(1.2)


def test_gpx_invalido(tmp_path: Path) -> None:
    f = tmp_path / "t.gpx"
    f.write_text("<gpx><trk>")
    with pytest.raises(GpxError):
        GpxReader().read(f)
