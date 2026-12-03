"""Trajetória: alinhamento de tempo, saltos, paradas, rumo e seleção de quadros."""

import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ipsurvey.domain.cadastre import LocalFrame
from ipsurvey.domain.capture import (
    GpsFix,
    TelemetrySource,
    TelemetryTrack,
    Timeline,
    Trajectory,
    align_to_media,
)

LAT0, LON0 = -12.93, -38.49
FRAME = LocalFrame(LAT0, LON0)


def fix_xy(t: float, x: float, y: float, **kw: float) -> GpsFix:
    lat, lon = FRAME.to_latlon(x, y)
    return GpsFix(t_s=t, lat=lat, lon=lon, **kw)


def reta(v: float = 10.0, n: int = 31, rumo_deg: float = 0.0) -> list[GpsFix]:
    """Fixes a 1 Hz andando em linha reta a `v` m/s no rumo dado."""
    r = math.radians(rumo_deg)
    return [fix_xy(float(t), v * t * math.sin(r), v * t * math.cos(r)) for t in range(n)]


# ---------------------------------------------------------------- alinhamento
def test_alinha_trilha_da_midia_com_defasagem() -> None:
    tr = TelemetryTrack(TelemetrySource.CAMM, Timeline.MEDIA, (GpsFix(1.0, LAT0, LON0),))
    assert align_to_media(tr, None, clock_offset_s=0.3)[0].t_s == pytest.approx(0.7)


def test_alinha_trilha_utc_pelo_inicio_do_video() -> None:
    t0 = datetime(2026, 1, 1, 12, 0, 10, tzinfo=UTC)
    tr = TelemetryTrack(
        TelemetrySource.GPX, Timeline.UTC, (GpsFix(0.0, LAT0, LON0), GpsFix(5.0, LAT0, LON0)), t0
    )
    start = t0 - timedelta(seconds=4)
    out = align_to_media(tr, start, clock_offset_s=1.0)
    assert [f.t_s for f in out] == pytest.approx([3.0, 8.0])
    with pytest.raises(ValueError, match="início"):
        align_to_media(tr, None)


def test_trilha_utc_exige_inicio() -> None:
    with pytest.raises(ValueError, match="start_utc"):
        TelemetryTrack(TelemetrySource.GPX, Timeline.UTC, ())


# ---------------------------------------------------------------- trajetória
def test_comprimento_e_rumo_numa_reta() -> None:
    tr = Trajectory(reta(rumo_deg=90.0))
    assert tr.length_m == pytest.approx(300.0, rel=1e-6)
    hd = tr.heading(np.array([0.0, 15.0, 30.0]))
    assert np.degrees(hd) == pytest.approx([90.0, 90.0, 90.0], abs=1e-6)
    assert tr.speed(np.array([15.0])) == pytest.approx([10.0])


def test_salto_de_gps_descartado() -> None:
    fx = reta()
    fx[10] = fix_xy(10.0, 400.0, 100.0)  # 400 m de lado em 1 s
    tr = Trajectory(fx)
    assert tr.dropped == 1
    assert tr.length_m == pytest.approx(300.0, rel=1e-6)


def test_parada_nao_soma_distancia_nem_gera_quadros() -> None:
    # anda 100 m, fica 60 s parado com tremor de ±1 m, anda mais 100 m
    fx = [fix_xy(float(t), 0.0, 10.0 * t) for t in range(11)]
    rnd = np.random.default_rng(3)
    for k in range(1, 61):
        dx, dy = rnd.uniform(-0.2, 0.2, 2)
        fx.append(fix_xy(10.0 + k, float(dx), 100.0 + float(dy)))
    fx += [fix_xy(70.0 + t, 0.0, 100.0 + 10.0 * t) for t in range(1, 11)]
    tr = Trajectory(fx, min_speed_mps=0.5)
    assert tr.length_m == pytest.approx(200.0, abs=3.0)
    times = np.arange(0.0, 80.0, 1 / 30)  # vídeo a 30 qps
    sel = tr.select_frames(times, spacing_m=5.0)
    assert len(sel.poses) == pytest.approx(41, abs=2)
    parados = [p for p in sel.poses if 11.0 < p.t_s < 70.0]
    assert len(parados) <= 1
    # o rumo na parada continua o da via (janela por distância)
    assert all(
        abs(math.degrees(p.heading_rad)) < 5 for p in sel.poses if not math.isnan(p.heading_rad)
    )


def test_quadros_fora_da_trilha_nao_entram() -> None:
    tr = Trajectory(reta(n=11))  # cobre 0 a 10 s
    sel = tr.select_frames(np.arange(-5.0, 15.0, 0.5), spacing_m=10.0)
    assert sel.outside_track == 19  # 40 quadros, 21 entre 0 e 10 s
    assert all(0.0 <= p.t_s <= 10.0 for p in sel.poses)
    assert len(sel.poses) == 11


def test_pose_interpola_posicao_e_precisao() -> None:
    fx = [fix_xy(float(t), 0.0, 10.0 * t, accuracy_m=2.0 + t) for t in range(5)]
    tr = Trajectory(fx)
    sel = tr.select_frames([1.5, 3.5], spacing_m=1.0)
    p = sel.poses[0]
    assert (p.x, p.y) == pytest.approx((0.0, 15.0), abs=1e-6)
    assert p.accuracy_m in (3.0, 4.0)
    assert p.index == 0
    assert sel.poses[1].index == 1


def test_parametros_invalidos() -> None:
    tr = Trajectory(reta(n=3))
    with pytest.raises(ValueError, match="positivo"):
        tr.select_frames([0.0], spacing_m=0)
    with pytest.raises(ValueError, match="ordem"):
        tr.select_frames([1.0, 0.0])
    with pytest.raises(ValueError, match="2 fixes"):
        Trajectory([GpsFix(0.0, LAT0, LON0)])


@settings(max_examples=60, deadline=None)
@given(
    v=st.floats(1.0, 25.0),
    spacing=st.floats(1.0, 20.0),
    fps=st.sampled_from([1.0, 10.0, 30.0]),
    rumo=st.floats(0.0, 359.0),
)
def test_espacamento_respeitado(v: float, spacing: float, fps: float, rumo: float) -> None:
    tr = Trajectory(reta(v=v, n=61, rumo_deg=rumo))
    sel = tr.select_frames(np.arange(0.0, 60.0, 1 / fps), spacing_m=spacing)
    along = np.array([p.along_m for p in sel.poses])
    assert np.all(np.diff(along) >= spacing - 1e-6)
    assert np.all(np.diff([p.t_s for p in sel.poses]) > 0)
    # nenhum buraco maior que o espaçamento mais o passo entre quadros
    assert np.all(np.diff(along) <= spacing + v / fps + 1e-6)
