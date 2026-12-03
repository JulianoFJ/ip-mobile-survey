"""Caso de uso: ingerir uma captura 360° (P0–P3, ADR 0009, issues #42 e #43).

Vídeo: lê a telemetria (embutida ou GPX), alinha com a linha do tempo do vídeo, monta a
trajetória, escolhe um quadro a cada `spacing_m` e grava esses quadros como JPEG.
Fotos: lê posição e instante de cada foto e escolhe as fotos do mesmo jeito, sem copiá-las.

Nos dois casos devolve o manifesto da execução. Quem chama decide onde gravá-lo.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

from ipsurvey.application.ports import (
    PhotoReader,
    SensorProfileSource,
    TelemetryReader,
    VideoReader,
)
from ipsurvey.domain.capture import (
    FramePose,
    FrameRecord,
    FrameSelection,
    GeoPhoto,
    GpsFix,
    IngestManifest,
    IngestParams,
    InputFile,
    MediaInfo,
    SensorProfile,
    TelemetrySource,
    TelemetryTrack,
    Trajectory,
    TrajectoryStats,
    align_to_media,
)
from ipsurvey.domain.errors import DataValidationError

FRAMES_DIR = "quadros"
_EQUIRECT_RATIO = 2.0
_MIN_COVERAGE = 0.8

FileHasher = Callable[[Path], tuple[str, int]]


def _heading_deg(rad: float) -> float | None:
    return None if math.isnan(rad) else math.degrees(rad) % 360.0


def _record(pose: FramePose, file: str, sha256: str, width: int, height: int) -> FrameRecord:
    return FrameRecord(
        index=pose.index,
        file=file,
        sha256=sha256,
        width=width,
        height=height,
        t_s=pose.t_s,
        lat=pose.lat,
        lon=pose.lon,
        along_m=pose.along_m,
        heading_deg=_heading_deg(pose.heading_rad),
        speed_mps=max(pose.speed_mps, 0.0),
        accuracy_m=pose.accuracy_m,
    )


def _stats(track_source: TelemetrySource, discarded: int, traj: Trajectory) -> TrajectoryStats:
    return TrajectoryStats(
        source=track_source,
        n_fixes=len(traj.fixes),
        discarded_by_reader=discarded,
        dropped_as_jumps=traj.dropped,
        length_m=traj.length_m,
        duration_s=traj.duration_s,
    )


def _check_profile(
    profile: SensorProfile, width: int, height: int, *, dual_fisheye: bool | None
) -> list[str]:
    warnings: list[str] = []
    if abs(width / height - _EQUIRECT_RATIO) > 0.01:
        msg = f"imagem {width}×{height} não é equirretangular 2:1"
        raise DataValidationError(msg)
    if dual_fisheye:
        msg = (
            "a imagem parece olho de peixe duplo, sem costura (duas lentes lado a lado). "
            "Exporte em equirretangular (Insta360 Studio, GoPro Player) antes de ingerir"
        )
        raise DataValidationError(msg)
    if (width, height) != (profile.width, profile.height):
        warnings.append(
            f"resolução {width}×{height} diferente da do perfil {profile.id} "
            f"({profile.width}×{profile.height})"
        )
    return warnings


def _coverage_warnings(sel: FrameSelection, n_frames: int, traj: Trajectory) -> list[str]:
    warnings: list[str] = []
    if n_frames and sel.outside_track / n_frames > 1 - _MIN_COVERAGE:
        warnings.append(
            f"a trilha GPS cobre só {100 * (1 - sel.outside_track / n_frames):.0f}% dos quadros: "
            "confira a defasagem de relógio e o início do vídeo"
        )
    if traj.dropped:
        warnings.append(f"{traj.dropped} posições descartadas como salto de GPS")
    if not sel.poses:
        warnings.append("nenhum quadro escolhido")
    return warnings


@dataclass(frozen=True)
class IngestCapture:
    """Ingestão de vídeo ou sequência de fotos 360°."""

    video: VideoReader
    embedded_telemetry: TelemetryReader
    gpx: TelemetryReader
    photos: PhotoReader
    profiles: SensorProfileSource
    hash_file: FileHasher
    pipeline_version: str
    clock: Callable[[], datetime]
    new_id: Callable[[], UUID]

    def _trajectory(self, fixes: Sequence[GpsFix], params: IngestParams) -> Trajectory:
        try:
            return Trajectory(
                fixes, max_speed_mps=params.max_speed_mps, min_speed_mps=params.min_speed_mps
            )
        except ValueError as e:
            raise DataValidationError(str(e)) from e

    def ingest_video(
        self,
        video_path: Path,
        out_dir: Path,
        params: IngestParams,
        gpx_path: Path | None = None,
    ) -> IngestManifest:
        """Ingere um vídeo 360° equirretangular.

        Raises:
            DataValidationError: Vídeo não equirretangular, telemetria ausente ou trilha que
                não cobre o vídeo.
        """
        profile = self.profiles.get(params.sensor_profile)
        info: MediaInfo = self.video.probe(video_path)
        warnings = _check_profile(profile, info.width, info.height, dual_fisheye=info.dual_fisheye)
        try:
            track: TelemetryTrack = (
                self.gpx.read(gpx_path) if gpx_path else self.embedded_telemetry.read(video_path)
            )
            if track.source not in profile.telemetry:
                warnings.append(f"telemetria {track.source} não prevista no perfil {profile.id}")
            fixes = align_to_media(
                track, params.media_start_utc or info.start_utc, params.clock_offset_s
            )
        except ValueError as e:
            raise DataValidationError(str(e)) from e
        traj = self._trajectory(fixes, params)
        times = self.video.frame_times(video_path)
        sel = traj.select_frames(times, spacing_m=params.spacing_m)
        warnings += _coverage_warnings(sel, len(times), traj)
        if not sel.poses:
            msg = "a trilha GPS não cobre nenhum quadro do vídeo: confira a defasagem de relógio"
            raise DataValidationError(msg)

        images = self.video.extract(
            video_path,
            [p.index for p in sel.poses],
            out_dir / FRAMES_DIR,
            max_width=params.max_width,
            quality=params.jpeg_quality,
        )
        by_index = {img.index: img for img in images}
        missing = [p.index for p in sel.poses if p.index not in by_index]
        if missing:
            warnings.append(f"{len(missing)} quadros escolhidos não foram decodificados")
        frames = tuple(
            _record(
                p,
                by_index[p.index].file.relative_to(out_dir).as_posix(),
                by_index[p.index].sha256,
                by_index[p.index].width,
                by_index[p.index].height,
            )
            for p in sel.poses
            if p.index in by_index
        )
        inputs = [self._input(video_path, "video")]
        if gpx_path:
            inputs.append(self._input(gpx_path, "telemetry"))
        return IngestManifest(
            run_id=self.new_id(),
            pipeline_version=self.pipeline_version,
            created_at=self.clock(),
            kind="video",
            inputs=tuple(inputs),
            params=params,
            params_sha256=params.digest(),
            media=info,
            trajectory=_stats(track.source, track.discarded, traj),
            frames=frames,
            frames_outside_track=sel.outside_track,
            frames_stopped_or_close=sel.stopped_or_close,
            warnings=tuple(warnings),
        )

    def ingest_photos(self, paths: Sequence[Path], params: IngestParams) -> IngestManifest:
        """Ingere uma sequência de fotos 360° com GPS no EXIF.

        As fotos não são copiadas: o manifesto aponta para elas, com o hash de cada uma.

        Raises:
            DataValidationError: Fotos sem GPS, não equirretangulares ou menos de 2 posições.
        """
        profile = self.profiles.get(params.sensor_profile)
        try:
            photos: list[GeoPhoto] = sorted(
                (self.photos.read(p) for p in paths), key=lambda g: g.utc
            )
        except ValueError as e:
            raise DataValidationError(str(e)) from e
        if len(photos) < 2:
            msg = "a sequência precisa de ao menos 2 fotos com GPS"
            raise DataValidationError(msg)
        warnings = _check_profile(
            profile,
            photos[0].width,
            photos[0].height,
            dual_fisheye=any(g.dual_fisheye for g in photos),
        )
        t0 = photos[0].utc
        # Posição e instante vêm do mesmo EXIF: a defasagem de relógio não se aplica.
        times = [(g.utc - t0).total_seconds() for g in photos]
        fixes = [
            GpsFix(t_s=t, lat=g.lat, lon=g.lon, alt_m=g.alt_m)
            for t, g in zip(times, photos, strict=True)
        ]
        traj = self._trajectory(fixes, params)
        sel = traj.select_frames(times, spacing_m=params.spacing_m)
        warnings += _coverage_warnings(sel, len(times), traj)
        hashed = [self.hash_file(g.path) for g in photos]
        frames = tuple(
            _record(
                p,
                photos[p.index].path.as_posix(),
                hashed[p.index][0],
                photos[p.index].width,
                photos[p.index].height,
            )
            for p in sel.poses
        )
        inputs = tuple(
            InputFile(path=g.path.as_posix(), role="photo", sha256=sha, bytes=size)
            for g, (sha, size) in zip(photos, hashed, strict=True)
        )
        return IngestManifest(
            run_id=self.new_id(),
            pipeline_version=self.pipeline_version,
            created_at=self.clock(),
            kind="photos",
            inputs=inputs,
            params=params,
            params_sha256=params.digest(),
            trajectory=_stats(TelemetrySource.EXIF, 0, traj),
            frames=frames,
            frames_outside_track=sel.outside_track,
            frames_stopped_or_close=sel.stopped_or_close,
            warnings=tuple(warnings),
        )

    def _input(self, path: Path, role: str) -> InputFile:
        sha, size = self.hash_file(path)
        return InputFile.model_validate(
            {"path": path.as_posix(), "role": role, "sha256": sha, "bytes": size}
        )
