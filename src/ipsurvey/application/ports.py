"""Portas (interfaces) da aplicação. Implementações concretas ficam em `adapters/`."""

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import BinaryIO, Protocol
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

from ipsurvey.domain.cadastre import CadastrePoint, RoadWay
from ipsurvey.domain.capture import (
    ExtractedImage,
    GeoPhoto,
    MediaInfo,
    SensorProfile,
    TelemetryTrack,
)
from ipsurvey.domain.detection import Detection2D
from ipsurvey.domain.inspection import InspectionPoint
from ipsurvey.domain.models import Capture, PoleObservation


class ObjectStore(Protocol):
    """Armazenamento de objetos (S3/MinIO)."""

    def put(self, uri: str, data: BinaryIO) -> str:
        """Grava `data` em `uri` e devolve o SHA-256 do conteúdo."""
        ...

    def get(self, uri: str) -> BinaryIO:
        """Abre o objeto em `uri` para leitura."""
        ...

    def exists(self, uri: str) -> bool:
        """Indica se o objeto existe."""
        ...


class CaptureRepository(Protocol):
    """Persistência de capturas."""

    def add(self, capture: Capture) -> None:
        """Registra uma captura (idempotente por `raw_sha256`)."""
        ...

    def get(self, capture_id: UUID) -> Capture | None:
        """Busca uma captura pelo id."""
        ...


class PoleRepository(Protocol):
    """Persistência de observações de postes."""

    def add_many(self, observations: Iterable[PoleObservation]) -> None:
        """Grava observações (idempotente por `id`)."""
        ...

    def by_segment(self, segment_id: UUID) -> list[PoleObservation]:
        """Lista as observações de um segmento."""
        ...


class InspectionSheetWriter(Protocol):
    """Gera a planilha de inspeção (colunas B–AW da aba Simulações, ADR 0006)."""

    def write(self, points: Sequence[InspectionPoint], dest: BinaryIO) -> None:
        """Escreve uma linha por ponto em `dest`."""
        ...


class Detector(Protocol):
    """Detector de estruturas de IP numa imagem plana (RGB, uint8, H × W × 3)."""

    def detect(self, image: NDArray[np.uint8]) -> list[Detection2D]:
        """Detecta postes, braços e luminárias na imagem."""
        ...


class CadastreSource(Protocol):
    """Cadastro de IP ponto a ponto de um município (municipal ou BDGD)."""

    def points_in_bbox(
        self, ibge: str, south: float, west: float, north: float, east: float
    ) -> list[CadastrePoint]:
        """Pontos do município `ibge` dentro do retângulo (graus)."""
        ...


class RoadNetworkSource(Protocol):
    """Malha viária (eixos) de um mapa."""

    def ways_around(self, points: Sequence[tuple[float, float]], radius_m: float) -> list[RoadWay]:
        """Vias a até `radius_m` de qualquer um dos pontos (lat, lon)."""
        ...


class GroundSegmenter(Protocol):
    """Segmentação do chão numa imagem plana (RGB, uint8, H × W × 3)."""

    def segment(self, image: NDArray[np.uint8]) -> NDArray[np.uint8]:
        """Rótulos `GroundClass` por pixel (H × W, uint8)."""
        ...


class TelemetryReader(Protocol):
    """Lê uma trilha GPS (embutida no vídeo ou num arquivo à parte)."""

    def read(self, path: Path) -> TelemetryTrack:
        """Trilha lida de `path`."""
        ...


class VideoReader(Protocol):
    """Lê e decodifica vídeo 360° equirretangular."""

    def probe(self, path: Path) -> MediaInfo:
        """Dimensões, duração e instante de início, sem decodificar."""
        ...

    def frame_times(self, path: Path) -> list[float]:
        """Instante de cada quadro (s), em ordem de apresentação."""
        ...

    def extract(
        self,
        path: Path,
        indices: Sequence[int],
        dest: Path,
        *,
        max_width: int | None,
        quality: int,
    ) -> list[ExtractedImage]:
        """Grava em `dest` os quadros de índice `indices` como JPEG."""
        ...


class PhotoReader(Protocol):
    """Lê posição e instante de uma foto 360°."""

    def read(self, path: Path) -> GeoPhoto:
        """Metadados da foto em `path`."""
        ...


class SensorProfileSource(Protocol):
    """Perfis de sensor versionados (`configs/sensors`)."""

    def get(self, profile_id: str) -> SensorProfile:
        """Perfil pelo id."""
        ...
