"""Composição de dependências: o ÚNICO lugar que liga portas a adaptadores."""

from dataclasses import dataclass
from datetime import UTC, datetime

from uuid6 import uuid7

from ipsurvey import PIPELINE_VERSION
from ipsurvey.adapters.export.xlsx import XlsxInspectionSheetWriter
from ipsurvey.adapters.sources.files import sha256_file
from ipsurvey.adapters.sources.gpx import GpxReader
from ipsurvey.adapters.sources.photos import ExifPhotoReader
from ipsurvey.adapters.sources.sensors import YamlSensorProfiles
from ipsurvey.adapters.sources.telemetry import EmbeddedTelemetryReader
from ipsurvey.adapters.sources.video import PyAVVideoReader
from ipsurvey.application.use_cases.export_inspection import ExportInspection
from ipsurvey.application.use_cases.ingest_capture import IngestCapture
from ipsurvey.logging import configure_logging
from ipsurvey.settings import Settings, get_settings


@dataclass(frozen=True)
class Container:
    """Dependências resolvidas para um processo (API, CLI ou worker)."""

    settings: Settings
    export_inspection: ExportInspection
    ingest_capture: IngestCapture
    sensor_profiles: YamlSensorProfiles


def build_container(settings: Settings | None = None) -> Container:
    """Monta o container e configura logs."""
    s = settings or get_settings()
    configure_logging(s.log_level, json=s.log_json)
    profiles = YamlSensorProfiles()
    return Container(
        settings=s,
        export_inspection=ExportInspection(XlsxInspectionSheetWriter()),
        ingest_capture=IngestCapture(
            video=PyAVVideoReader(),
            embedded_telemetry=EmbeddedTelemetryReader(),
            gpx=GpxReader(),
            photos=ExifPhotoReader(),
            profiles=profiles,
            hash_file=sha256_file,
            pipeline_version=PIPELINE_VERSION,
            clock=lambda: datetime.now(UTC),
            new_id=uuid7,
        ),
        sensor_profiles=profiles,
    )
