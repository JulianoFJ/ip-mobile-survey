"""Contratos da ingestão: perfil de sensor, parâmetros, mídia e manifesto (ADR 0009).

O manifesto é o registro imutável de uma execução de ingestão: de onde vieram os quadros, com
que parâmetros, e o hash de cada arquivo. É o primeiro passo do manifesto de processamento
(REP-01 da avaliação técnica de 21/11/2026).
"""

import hashlib
import json
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field

from ipsurvey.domain.capture.telemetry import TelemetrySource
from ipsurvey.domain.models.core import AwareDatetime, Frozen, Sha256

MANIFEST_SCHEMA_VERSION = "0.1.0"


class CameraModel(StrEnum):
    """Projeção da imagem que o pipeline recebe."""

    EQUIRECTANGULAR = "equirectangular"


class GnssKind(StrEnum):
    """Origem da posição."""

    CAMERA = "camera"  # GPS interno da câmera (GoPro Max)
    PHONE = "phone"  # celular pareado (Insta360 X3 pelo aplicativo)
    REMOTE = "remote"  # controle remoto com GPS
    RTK = "rtk"


class SensorProfile(Frozen):
    """Perfil de um equipamento de captura (`configs/sensors/*.yaml`).

    Só o que é do equipamento. Altura e orientação da montagem mudam de campanha para campanha
    e ficam em `IngestParams`.
    """

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str = ""
    camera_model: CameraModel = CameraModel.EQUIRECTANGULAR
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    rolling_shutter: bool = True
    gnss: GnssKind
    gnss_rate_hz: float | None = Field(default=None, gt=0)
    antenna_offset_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
    telemetry: tuple[TelemetrySource, ...] = Field(
        min_length=1, description="Formatos de telemetria aceitos, em ordem de preferência"
    )
    notes: tuple[str, ...] = ()


class IngestParams(Frozen):
    """Parâmetros de uma ingestão. Entram no hash da execução."""

    sensor_profile: str
    spacing_m: float = Field(default=3.0, gt=0)
    clock_offset_s: float = 0.0
    min_speed_mps: float = Field(default=0.5, ge=0)
    max_speed_mps: float = Field(default=40.0, gt=0)
    camera_height_m: float = Field(default=1.9, gt=0)
    heading_offset_deg: float = Field(
        default=0.0,
        description="Azimute, no panorama, da frente do veículo (0 = centro da imagem)",
    )
    max_width: int | None = Field(default=None, gt=0, description="Reduz quadros mais largos")
    jpeg_quality: int = Field(default=92, ge=50, le=100)
    media_start_utc: AwareDatetime | None = Field(
        default=None, description="Força o início do vídeo em UTC (quando o arquivo não informa)"
    )

    def digest(self) -> str:
        """SHA-256 dos parâmetros em JSON canônico."""
        canon = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canon.encode()).hexdigest()


class MediaInfo(Frozen):
    """O que se sabe do vídeo sem decodificá-lo."""

    width: int = Field(gt=0)
    height: int = Field(gt=0)
    duration_s: float = Field(ge=0)
    n_frames: int = Field(ge=0)
    start_utc: AwareDatetime | None = None
    codec: str = ""
    dual_fisheye: bool | None = Field(
        default=None, description="Primeiro quadro parece olho de peixe duplo (não costurado)"
    )


class InputFile(Frozen):
    """Arquivo de entrada com hash."""

    path: str
    role: Literal["video", "telemetry", "photo"]
    sha256: Sha256
    bytes: int = Field(ge=0)


class FrameRecord(Frozen):
    """Um quadro escolhido, com a pose estimada."""

    index: int = Field(ge=0)
    file: str
    sha256: Sha256
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    t_s: float
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    along_m: float = Field(ge=0)
    heading_deg: float | None = Field(
        default=None, ge=0, lt=360, description="Rumo de deslocamento"
    )
    speed_mps: float = Field(ge=0)
    accuracy_m: float | None = Field(default=None, ge=0)


class TrajectoryStats(Frozen):
    """Resumo da trajetória usada."""

    source: TelemetrySource
    n_fixes: int = Field(ge=0)
    discarded_by_reader: int = Field(ge=0)
    dropped_as_jumps: int = Field(ge=0)
    length_m: float = Field(ge=0)
    duration_s: float = Field(ge=0)


class IngestManifest(Frozen):
    """Registro de uma execução de ingestão."""

    schema_version: str = MANIFEST_SCHEMA_VERSION
    run_id: UUID
    pipeline_version: str
    created_at: AwareDatetime
    kind: Literal["video", "photos"]
    inputs: tuple[InputFile, ...]
    params: IngestParams
    params_sha256: Sha256
    media: MediaInfo | None = None
    trajectory: TrajectoryStats
    frames: tuple[FrameRecord, ...]
    frames_outside_track: int = Field(ge=0)
    frames_stopped_or_close: int = Field(ge=0)
    warnings: tuple[str, ...] = ()

    @property
    def input_sha256(self) -> str:
        """Hash combinado das entradas (ordem fixa por papel e caminho)."""
        h = hashlib.sha256()
        for f in sorted(self.inputs, key=lambda f: (f.role, f.path)):
            h.update(f"{f.role}:{f.sha256}\n".encode())
        return h.hexdigest()
