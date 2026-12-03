"""Trilha GPX (1.0 ou 1.1), de celular, controle remoto com GPS ou extraída do `.insv`.

Lida com `defusedxml` (GPX vem de fora). Pontos de trilha (`trkpt`) e de rota (`rtept`) com
`time` entram; sem `time` não há como alinhar com o vídeo, e o ponto é descartado.
"""

from datetime import UTC, datetime
from pathlib import Path

from defusedxml import ElementTree

from ipsurvey.domain.capture import TelemetrySource, TelemetryTrack, Timeline, fixes_from_utc


class GpxError(ValueError):
    """GPX ilegível ou sem pontos com tempo."""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_time(text: str) -> datetime:
    t = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=UTC)


class GpxReader:
    """Lê um arquivo GPX."""

    def read(self, path: Path) -> TelemetryTrack:
        """Trilha GPS em UTC.

        Raises:
            GpxError: Se o arquivo não é GPX válido ou não tem pontos com tempo.
        """
        try:
            root = ElementTree.parse(path).getroot()
        except ElementTree.ParseError as e:
            msg = f"{path.name}: GPX inválido ({e})"
            raise GpxError(msg) from e
        if root is None:
            msg = f"{path.name}: GPX vazio"
            raise GpxError(msg)
        pts: list[tuple[datetime, float, float, float | None, float | None]] = []
        discarded = 0
        for el in root.iter():
            if _local(el.tag) not in ("trkpt", "rtept"):
                continue
            child = {_local(c.tag): (c.text or "") for c in el}
            if "time" not in child:
                discarded += 1
                continue
            try:
                lat, lon = float(el.attrib["lat"]), float(el.attrib["lon"])
                t = _parse_time(child["time"])
            except (KeyError, ValueError):
                discarded += 1
                continue
            ele = float(child["ele"]) if child.get("ele") else None
            hdop = float(child["hdop"]) if child.get("hdop") else None
            pts.append((t.astimezone(UTC), lat, lon, ele, hdop))
        if not pts:
            msg = f"{path.name}: GPX sem pontos com tempo"
            raise GpxError(msg)
        t0, fixes = fixes_from_utc(pts)
        return TelemetryTrack(
            source=TelemetrySource.GPX,
            timeline=Timeline.UTC,
            fixes=fixes,
            start_utc=t0,
            discarded=discarded,
        )


def write_gpx(path: Path, points: list[tuple[datetime, float, float, float | None]]) -> None:
    """Grava uma trilha GPX 1.1 simples (usado para montar vídeos de teste)."""
    rows = []
    for t, lat, lon, ele in points:
        e = f"<ele>{ele:.2f}</ele>" if ele is not None else ""
        stamp = t.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        rows.append(f'<trkpt lat="{lat:.8f}" lon="{lon:.8f}">{e}<time>{stamp}</time></trkpt>')
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<gpx version="1.1" creator="ipsurvey" xmlns="http://www.topografix.com/GPX/1/1">'
        "<trk><trkseg>" + "".join(rows) + "</trkseg></trk></gpx>\n",
        encoding="utf-8",
    )
