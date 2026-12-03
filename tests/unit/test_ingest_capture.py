"""Caso de uso de ingestão com leitores falsos (sem vídeo nem rede)."""

import math
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from ipsurvey.adapters.sources.sensors import YamlSensorProfiles
from ipsurvey.application.use_cases.ingest_capture import IngestCapture
from ipsurvey.domain.cadastre import LocalFrame
from ipsurvey.domain.capture import (
    ExtractedImage,
    GeoPhoto,
    GpsFix,
    IngestManifest,
    IngestParams,
    MediaInfo,
    TelemetrySource,
    TelemetryTrack,
    Timeline,
)
from ipsurvey.domain.errors import DataValidationError

T0 = datetime(2026, 5, 14, 18, 0, 0, tzinfo=UTC)
FRAME = LocalFrame(-12.93, -38.49)
SHA = "a" * 64


def fx(t: float, y: float) -> GpsFix:
    lat, lon = FRAME.to_latlon(0.0, y)
    return GpsFix(t, lat, lon)


class FakeVideo:
    def __init__(self, times: list[float], w: int = 5760, h: int = 2880) -> None:
        self.times, self.w, self.h = times, w, h
        self.asked: list[int] = []
        self.fisheye: bool | None = False

    def probe(self, path: Path) -> MediaInfo:
        return MediaInfo(
            width=self.w,
            height=self.h,
            duration_s=self.times[-1],
            n_frames=len(self.times),
            start_utc=T0,
            dual_fisheye=self.fisheye,
        )

    def frame_times(self, path: Path) -> list[float]:
        return self.times

    def extract(
        self, path: Path, indices: Sequence[int], dest: Path, *, max_width: int | None, quality: int
    ) -> list[ExtractedImage]:
        self.asked = list(indices)
        return [ExtractedImage(i, dest / f"q{i:06d}.jpg", SHA, self.w, self.h) for i in indices]


class FakeTelemetry:
    def __init__(self, track: TelemetryTrack) -> None:
        self.track = track

    def read(self, path: Path) -> TelemetryTrack:
        return self.track


class FakePhotos:
    def __init__(self, photos: dict[Path, GeoPhoto]) -> None:
        self.photos = photos

    def read(self, path: Path) -> GeoPhoto:
        return self.photos[path]


def make(
    video: FakeVideo, track: TelemetryTrack, photos: FakePhotos | None = None
) -> IngestCapture:
    return IngestCapture(
        video=video,
        embedded_telemetry=FakeTelemetry(track),
        gpx=FakeTelemetry(track),
        photos=photos or FakePhotos({}),
        profiles=YamlSensorProfiles(),
        hash_file=lambda p: (SHA, 123),
        pipeline_version="0.1.0",
        clock=lambda: T0,
        new_id=lambda: UUID(int=7),
    )


def camm_track(n: int = 21, v: float = 10.0) -> TelemetryTrack:
    return TelemetryTrack(
        TelemetrySource.CAMM, Timeline.MEDIA, tuple(fx(float(t), v * t) for t in range(n))
    )


def test_video_com_telemetria_embutida(tmp_path: Path) -> None:
    video = FakeVideo([k / 30 for k in range(30 * 20 + 1)])
    m = make(video, camm_track()).ingest_video(
        Path("v.mp4"), tmp_path, IngestParams(sensor_profile="insta360-x3", spacing_m=5.0)
    )
    assert m.kind == "video"
    assert m.run_id == UUID(int=7)
    assert len(m.frames) == 41  # 200 m a cada 5 m
    assert m.frames[0].file == "quadros/q000000.jpg"
    assert m.frames[1].index == 15  # 5 m a 10 m/s = 0,5 s = 15 quadros
    assert video.asked == [f.index for f in m.frames]
    assert all(
        f.heading_deg is not None and min(f.heading_deg, 360 - f.heading_deg) < 1e-6
        for f in m.frames
    )
    assert m.trajectory.source is TelemetrySource.CAMM
    assert m.params_sha256 == m.params.digest()
    assert m.warnings == ()
    assert [i.role for i in m.inputs] == ["video"]


def test_video_com_gpx_e_defasagem(tmp_path: Path) -> None:
    # GPX começa 2 s depois do vídeo; o relógio do GPS está 0,5 s adiantado
    g = TelemetryTrack(
        TelemetrySource.GPX,
        Timeline.UTC,
        tuple(fx(float(t), 10.0 * t) for t in range(11)),
        T0 + timedelta(seconds=2),
    )
    video = FakeVideo([k / 10 for k in range(150)])
    m = make(video, g).ingest_video(
        Path("v.mp4"),
        tmp_path,
        IngestParams(sensor_profile="insta360-x3", spacing_m=10.0, clock_offset_s=0.5),
        gpx_path=Path("t.gpx"),
    )
    assert m.frames[0].t_s == pytest.approx(1.5)
    assert [i.role for i in m.inputs] == ["video", "telemetry"]
    # trilha de 1,5 s a 11,5 s num vídeo de 15 s: cobre 67% dos quadros
    assert any("cobre só 67%" in w for w in m.warnings)


def test_trilha_que_nao_cobre_o_video(tmp_path: Path) -> None:
    far = TelemetryTrack(TelemetrySource.CAMM, Timeline.MEDIA, (fx(100.0, 0.0), fx(101.0, 10.0)))
    with pytest.raises(DataValidationError, match="defasagem"):
        make(FakeVideo([0.0, 1.0, 2.0]), far).ingest_video(
            Path("v.mp4"), tmp_path, IngestParams(sensor_profile="insta360-x3")
        )


def test_cobertura_parcial_gera_aviso(tmp_path: Path) -> None:
    video = FakeVideo([k / 10 for k in range(400)])  # 40 s de vídeo, trilha de 20 s
    m = make(video, camm_track()).ingest_video(
        Path("v.mp4"), tmp_path, IngestParams(sensor_profile="insta360-x3")
    )
    assert any("cobre só 50%" in w for w in m.warnings)


def test_rejeita_imagem_que_nao_e_2_por_1(tmp_path: Path) -> None:
    with pytest.raises(DataValidationError, match="2:1"):
        make(FakeVideo([0.0, 1.0], 1920, 1080), camm_track()).ingest_video(
            Path("v.mp4"), tmp_path, IngestParams(sensor_profile="insta360-x3")
        )


def test_rejeita_olho_de_peixe_duplo(tmp_path: Path) -> None:
    video = FakeVideo([0.0, 1.0])
    video.fisheye = True
    with pytest.raises(DataValidationError, match="olho de peixe"):
        make(video, camm_track()).ingest_video(
            Path("v.mp4"), tmp_path, IngestParams(sensor_profile="insta360-x3")
        )


def test_perfil_inexistente(tmp_path: Path) -> None:
    with pytest.raises(KeyError, match="insta360-x3"):
        make(FakeVideo([0.0]), camm_track()).ingest_video(
            Path("v.mp4"), tmp_path, IngestParams(sensor_profile="camera-x")
        )


def test_sequencia_de_fotos() -> None:
    fotos = {}
    for k in range(12):
        lat, lon = FRAME.to_latlon(0.0, 5.5 * k)
        p = Path(f"f{k:02d}.jpg")
        fotos[p] = GeoPhoto(p, T0 + timedelta(seconds=14 * k), lat, lon, 5.0, 7776, 3888)
    paths = list(fotos)[::-1]  # fora de ordem: a ordem vem do instante
    m = make(FakeVideo([0.0]), camm_track(), FakePhotos(fotos)).ingest_photos(
        paths, IngestParams(sensor_profile="insta360-x3", spacing_m=10.0)
    )
    assert m.kind == "photos"
    assert [f.file for f in m.frames] == [f"f{k:02d}.jpg" for k in (0, 2, 4, 6, 8, 10)]
    assert len(m.inputs) == 12
    assert m.trajectory.source is TelemetrySource.EXIF
    assert any("resolução" in w for w in m.warnings)
    assert math.isclose(m.frames[1].along_m, 11.0, abs_tol=1e-6)


def test_manifesto_em_json_ida_e_volta(tmp_path: Path) -> None:
    m = make(FakeVideo([k / 30 for k in range(300)]), camm_track()).ingest_video(
        Path("v.mp4"), tmp_path, IngestParams(sensor_profile="gopro-max", spacing_m=3.0)
    )
    again = IngestManifest.model_validate_json(m.model_dump_json())
    assert again == m
    assert len(again.input_sha256) == 64
    assert any("camm não prevista" in w for w in m.warnings)
