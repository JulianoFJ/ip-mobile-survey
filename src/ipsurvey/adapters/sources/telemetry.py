"""Escolha da fonte de telemetria embutida no MP4 (CAMM ou GPMF)."""

from pathlib import Path

from ipsurvey.adapters.sources.camm import CammReader
from ipsurvey.adapters.sources.gpmf import GpmfReader
from ipsurvey.adapters.sources.mp4 import Mp4Error, read_movie
from ipsurvey.domain.capture import TelemetryTrack


class EmbeddedTelemetryReader:
    """Lê a telemetria embutida no vídeo: CAMM se houver, senão GPMF."""

    def read(self, path: Path) -> TelemetryTrack:
        """Trilha GPS na linha do tempo da mídia.

        Raises:
            Mp4Error: Se o vídeo não tem trilha CAMM nem GPMF (use um GPX à parte).
        """
        movie = read_movie(path)
        if movie.find("camm") is not None:
            return CammReader().read(path)
        if movie.find("gpmd") is not None:
            return GpmfReader().read(path)
        formats = ", ".join(sorted({t.format for t in movie.tracks if t.format})) or "nenhuma"
        msg = (
            f"{path.name}: sem telemetria embutida (trilhas: {formats}). "
            "Informe um GPX gravado junto com o vídeo."
        )
        raise Mp4Error(msg)
