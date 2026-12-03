"""Decodificação de vídeo 360° com PyAV (extra opcional `video`, ADR 0009).

Os quadros são lidos em ordem de apresentação. O índice de um quadro é a posição do seu `pts`
na lista ordenada de `pts` da trilha de vídeo, o mesmo usado por `frame_times`.
O instante zero é o início da trilha de vídeo, que é a linha do tempo da mídia da telemetria.

Licença: a wheel do PyAV traz o FFmpeg configurado como LGPL v3, mas inclui libx264 e libx265
(GPL). Aqui só se decodifica, com os decodificadores nativos do FFmpeg; o uso é interno no
servidor (§15.3 da especificação).
"""

import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from ipsurvey.domain.capture import ExtractedImage, MediaInfo, looks_dual_fisheye

_CHECK_SIZE = (512, 256)


def _open(path: Path) -> Any:
    try:
        import av
    except ImportError as e:  # pragma: no cover - depende do ambiente
        msg = "decodificar vídeo requer o extra `video`: uv sync --extra video"
        raise RuntimeError(msg) from e
    return av.open(str(path))


def _creation_utc(meta: dict[str, str]) -> datetime | None:
    raw = meta.get("creation_time")
    if not raw:
        return None
    try:
        t = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _sorted_pts(container: Any, stream: Any) -> list[int]:
    pts = {p.pts for p in container.demux(stream) if p.pts is not None}
    return sorted(pts)


class PyAVVideoReader:
    """Leitura de vídeo com PyAV."""

    def probe(self, path: Path) -> MediaInfo:
        """Dimensões, duração, número de quadros e instante de início."""
        with _open(path) as c:
            s = c.streams.video[0]
            if s.duration is not None and s.time_base is not None:
                duration = float(s.duration * s.time_base)
            else:
                duration = (c.duration or 0) / 1_000_000
            start = _creation_utc(dict(s.metadata)) or _creation_utc(dict(c.metadata))
            first = next(c.decode(s), None)
            fisheye = None
            if first is not None:
                gray = first.to_image().convert("L").resize(_CHECK_SIZE)
                fisheye = looks_dual_fisheye(np.asarray(gray, dtype=np.uint8))
            return MediaInfo(
                width=s.codec_context.width,
                height=s.codec_context.height,
                duration_s=duration,
                n_frames=int(s.frames or 0),
                start_utc=start,
                codec=s.codec_context.name,
                dual_fisheye=fisheye,
            )

    def frame_times(self, path: Path) -> list[float]:
        """Instante de cada quadro (s desde o início da trilha), em ordem."""
        with _open(path) as c:
            s = c.streams.video[0]
            pts = _sorted_pts(c, s)
            start = s.start_time if s.start_time is not None else (pts[0] if pts else 0)
            return [float((p - start) * s.time_base) for p in pts]

    def extract(
        self,
        path: Path,
        indices: Sequence[int],
        dest: Path,
        *,
        max_width: int | None,
        quality: int,
    ) -> list[ExtractedImage]:
        """Decodifica o vídeo uma vez e grava os quadros pedidos como JPEG."""
        from PIL import Image

        dest.mkdir(parents=True, exist_ok=True)
        with _open(path) as c:
            s = c.streams.video[0]
            pts = _sorted_pts(c, s)
        wanted = {pts[i]: i for i in indices if 0 <= i < len(pts)}
        out: list[ExtractedImage] = []
        if not wanted:
            return out
        with _open(path) as c:
            s = c.streams.video[0]
            s.thread_type = "AUTO"
            for frame in c.decode(s):
                i = wanted.pop(frame.pts, None)
                if i is None:
                    continue
                img = frame.to_image()
                if max_width and img.width > max_width:
                    h = round(img.height * max_width / img.width)
                    img = img.resize((max_width, h), Image.Resampling.LANCZOS)
                file = dest / f"q{i:06d}.jpg"
                tmp = file.with_suffix(".part")
                img.save(tmp, format="JPEG", quality=quality)
                tmp.replace(file)
                out.append(
                    ExtractedImage(
                        index=i,
                        file=file,
                        sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                        width=img.width,
                        height=img.height,
                    )
                )
                if not wanted:
                    break
        return sorted(out, key=lambda e: e.index)
