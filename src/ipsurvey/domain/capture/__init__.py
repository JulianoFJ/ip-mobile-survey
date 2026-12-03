"""Captura: telemetria, trajetória, seleção de quadros e manifesto de ingestão (ADR 0009)."""

from ipsurvey.domain.capture.media import ExtractedImage, GeoPhoto
from ipsurvey.domain.capture.models import (
    MANIFEST_SCHEMA_VERSION,
    CameraModel,
    FrameRecord,
    GnssKind,
    IngestManifest,
    IngestParams,
    InputFile,
    MediaInfo,
    SensorProfile,
    TrajectoryStats,
)
from ipsurvey.domain.capture.projection import looks_dual_fisheye
from ipsurvey.domain.capture.telemetry import (
    GpsFix,
    TelemetrySource,
    TelemetryTrack,
    Timeline,
    align_to_media,
    fixes_from_utc,
)
from ipsurvey.domain.capture.trajectory import FramePose, FrameSelection, Trajectory

__all__ = [
    "MANIFEST_SCHEMA_VERSION",
    "CameraModel",
    "ExtractedImage",
    "FramePose",
    "FrameRecord",
    "FrameSelection",
    "GeoPhoto",
    "GnssKind",
    "GpsFix",
    "IngestManifest",
    "IngestParams",
    "InputFile",
    "MediaInfo",
    "SensorProfile",
    "TelemetrySource",
    "TelemetryTrack",
    "Timeline",
    "Trajectory",
    "TrajectoryStats",
    "align_to_media",
    "fixes_from_utc",
    "looks_dual_fisheye",
]
