"""PyAV e EXIF com arquivos gerados no teste (pulam sem o extra `video`)."""

from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

av = pytest.importorskip("av")
Image = pytest.importorskip("PIL.Image")

from ipsurvey.adapters.sources.photos import ExifPhotoReader, PhotoMetadataError  # noqa: E402
from ipsurvey.adapters.sources.video import PyAVVideoReader  # noqa: E402


def _video(path: Path, n: int = 20, fps: int = 10) -> None:
    with av.open(str(path), "w", options={"movflags": "+faststart"}) as c:
        c.metadata["creation_time"] = "2026-05-14T18:00:00.000000Z"
        s = c.add_stream("mpeg4", rate=fps)
        s.width, s.height, s.pix_fmt = 64, 32, "yuv420p"
        for k in range(n):
            arr = np.full((32, 64, 3), k * 10 % 255, dtype=np.uint8)
            frame = av.VideoFrame.from_ndarray(arr, format="rgb24")
            frame.pts = k
            frame.time_base = Fraction(1, fps)
            for p in s.encode(frame):
                c.mux(p)
        for p in s.encode():
            c.mux(p)


def test_pyav_probe_tempos_e_extracao(tmp_path: Path) -> None:
    v = tmp_path / "v.mp4"
    _video(v)
    r = PyAVVideoReader()
    info = r.probe(v)
    assert (info.width, info.height) == (64, 32)
    assert info.start_utc == datetime(2026, 5, 14, 18, tzinfo=UTC)
    times = r.frame_times(v)
    assert len(times) == 20
    assert times[:3] == pytest.approx([0.0, 0.1, 0.2])
    out = r.extract(v, [0, 5, 19, 99], tmp_path / "q", max_width=32, quality=90)
    assert [e.index for e in out] == [0, 5, 19]
    assert (out[0].width, out[0].height) == (32, 16)
    assert out[1].file.name == "q000005.jpg"
    with Image.open(out[2].file) as im:  # quadro 19 é mais claro que o 0
        assert im.convert("L").getpixel((5, 5)) > 100


def _rat(x: float) -> tuple[float, float, float]:
    d = int(x)
    m = int((x - d) * 60)
    s = (x - d - m / 60) * 3600
    return (d, m, round(s, 4))


def test_exif_gps(tmp_path: Path) -> None:
    f = tmp_path / "p.jpg"
    img = Image.new("RGB", (200, 100))
    exif = img.getexif()
    gps = exif.get_ifd(0x8825)
    gps.update(
        {
            1: "S",
            2: _rat(12.93),
            3: "W",
            4: _rat(38.49),
            6: 4.5,
            7: (18.0, 14.0, 42.0),
            29: "2026:05:14",
        }
    )
    img.save(f, exif=exif)
    p = ExifPhotoReader().read(f)
    assert p.lat == pytest.approx(-12.93, abs=1e-6)
    assert p.lon == pytest.approx(-38.49, abs=1e-6)
    assert p.utc == datetime(2026, 5, 14, 18, 14, 42, tzinfo=UTC)
    assert (p.width, p.height) == (200, 100)


def test_exif_sem_gps(tmp_path: Path) -> None:
    f = tmp_path / "p.jpg"
    Image.new("RGB", (20, 10)).save(f)
    with pytest.raises(PhotoMetadataError, match="GPS"):
        ExifPhotoReader().read(f)
