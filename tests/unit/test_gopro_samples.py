"""GPMF em arquivos reais da GoPro (amostras do gopro/gpmf-parser, Apache-2.0).

Os arquivos não vão para o git. Para rodar:

    mkdir -p data/samples/gpmf && cd data/samples/gpmf && for f in max-360mode.mp4 hero8.mp4; do
      curl -sSLO https://raw.githubusercontent.com/gopro/gpmf-parser/main/samples/$f; done
"""

from pathlib import Path

import pytest

from ipsurvey.adapters.sources.gpmf import GpmfReader
from ipsurvey.adapters.sources.mp4 import Mp4Error

DIR = Path(__file__).resolve().parents[2] / "data" / "samples" / "gpmf"


def _sample(name: str) -> Path:
    f = DIR / name
    if not f.is_file():
        pytest.skip(f"amostra {name} ausente em {DIR}")
    return f


def test_gopro_max_360() -> None:
    tr = GpmfReader().read(_sample("max-360mode.mp4"))
    assert len(tr.fixes) == 211  # ~18 Hz em 11,6 s
    assert tr.fixes[0].lat == pytest.approx(33.126672, abs=1e-6)
    assert tr.fixes[0].lon == pytest.approx(-117.327306, abs=1e-6)
    assert tr.fixes[-1].t_s == pytest.approx(11.62, abs=0.05)


def test_hero8_sem_fixacao_e_recusado() -> None:
    with pytest.raises(Mp4Error, match="descartadas"):
        GpmfReader().read(_sample("hero8.mp4"))
