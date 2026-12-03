"""Trajetória da câmera e seleção de quadros por distância (ADR 0009, issue #43).

A trajetória sai dos fixes GPS na linha do tempo da mídia, num referencial local em metros
(x leste, y norte). Três cuidados:

- **saltos:** um fix que exigiria velocidade acima de `max_speed_mps` em relação ao último
  aceito é descartado (GPS de consumo dá saltos em cânions urbanos);
- **paradas:** trechos entre fixes abaixo de `min_speed_mps` e com passo menor que
  `jitter_m` não somam distância. Sem isso, o tremor do GPS com o carro parado num semáforo
  "anda" e gera quadros repetidos. O passo mínimo evita tratar como parada uma sequência de
  fotos a pé (5 m a cada 14 s dão 0,4 m/s);
- **rumo:** vem do deslocamento numa janela de distância (padrão ±5 m), não de dois fixes
  vizinhos, que são ruidosos demais a baixa velocidade.

A distância acumulada `along_m` é a coordenada que escolhe os quadros: um a cada `spacing_m`.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ipsurvey.domain.cadastre import LocalFrame
from ipsurvey.domain.capture.telemetry import GpsFix

FloatArray = NDArray[np.float64]
_EPS_M = 1e-6  # tolerância de arredondamento no espaçamento


@dataclass(frozen=True, slots=True)
class FramePose:
    """Pose estimada da câmera num quadro escolhido.

    Attributes:
        index: Índice do quadro na mídia (ordem de apresentação) ou da foto na sequência.
        t_s: Instante na linha do tempo da mídia.
        lat: Latitude interpolada.
        lon: Longitude interpolada.
        x: Leste no referencial local (m).
        y: Norte no referencial local (m).
        along_m: Distância percorrida desde o início da trajetória (m), sem as paradas.
        heading_rad: Rumo de deslocamento (rad, horário a partir do norte), ou NaN se a
            trajetória não andou o suficiente em volta do quadro.
        speed_mps: Velocidade (m/s).
        accuracy_m: Incerteza horizontal do fix mais próximo, se a fonte informa.
    """

    index: int
    t_s: float
    lat: float
    lon: float
    x: float
    y: float
    along_m: float
    heading_rad: float
    speed_mps: float
    accuracy_m: float | None


@dataclass(frozen=True, slots=True)
class FrameSelection:
    """Resultado da seleção de quadros, com os motivos de descarte contados."""

    poses: tuple[FramePose, ...]
    outside_track: int
    stopped_or_close: int


class Trajectory:
    """Trajetória interpolável em tempo e distância."""

    def __init__(
        self,
        fixes: Sequence[GpsFix],
        *,
        max_speed_mps: float = 40.0,
        min_speed_mps: float = 0.5,
        jitter_m: float = 2.0,
    ) -> None:
        """Monta a trajetória.

        Args:
            fixes: Fixes na linha do tempo da mídia, em qualquer ordem.
            max_speed_mps: Acima disso, o fix é tratado como salto e descartado.
            min_speed_mps: Abaixo disso, o trecho é parada e não soma distância...
            jitter_m: ...a menos que o passo entre os fixes passe disso.

        Raises:
            ValueError: Se sobrarem menos de 2 fixes válidos.
        """
        ordered = sorted(fixes, key=lambda f: f.t_s)
        if not ordered:
            msg = "trajetória precisa de ao menos 2 fixes"
            raise ValueError(msg)
        self.frame = LocalFrame(ordered[0].lat, ordered[0].lon)
        kept: list[GpsFix] = []
        kept_xy: list[tuple[float, float]] = []
        dropped = 0
        for f in ordered:
            xy = self.frame.to_xy(f.lat, f.lon)
            if kept:
                dt = f.t_s - kept[-1].t_s
                if dt <= 0:
                    dropped += 1
                    continue
                if math.dist(xy, kept_xy[-1]) / dt > max_speed_mps:
                    dropped += 1
                    continue
            kept.append(f)
            kept_xy.append(xy)
        if len(kept) < 2:
            msg = "trajetória precisa de ao menos 2 fixes válidos"
            raise ValueError(msg)
        self.fixes = tuple(kept)
        self.dropped = dropped
        self.t: FloatArray = np.array([f.t_s for f in kept], dtype=np.float64)
        self.x: FloatArray = np.array([p[0] for p in kept_xy], dtype=np.float64)
        self.y: FloatArray = np.array([p[1] for p in kept_xy], dtype=np.float64)
        step = np.hypot(np.diff(self.x), np.diff(self.y))
        moving = (step / np.diff(self.t) >= min_speed_mps) | (step >= jitter_m)
        self.along: FloatArray = np.concatenate([[0.0], np.cumsum(np.where(moving, step, 0.0))])

    @property
    def length_m(self) -> float:
        """Distância percorrida, sem as paradas."""
        return float(self.along[-1])

    @property
    def duration_s(self) -> float:
        """Duração coberta pelos fixes."""
        return float(self.t[-1] - self.t[0])

    def covers(self, t_s: FloatArray) -> NDArray[np.bool_]:
        """Quais instantes estão dentro do intervalo dos fixes (sem extrapolar)."""
        inside: NDArray[np.bool_] = (t_s >= self.t[0]) & (t_s <= self.t[-1])
        return inside

    def position(self, t_s: FloatArray) -> tuple[FloatArray, FloatArray]:
        """Posição (x, y) interpolada linearmente no tempo."""
        return np.interp(t_s, self.t, self.x), np.interp(t_s, self.t, self.y)

    def along_at(self, t_s: FloatArray) -> FloatArray:
        """Distância acumulada nos instantes dados."""
        return np.interp(t_s, self.t, self.along)

    def speed(self, t_s: FloatArray, window_s: float = 1.0) -> FloatArray:
        """Velocidade média numa janela de ±`window_s` em torno de cada instante."""
        a = self.along_at(t_s - window_s)
        b = self.along_at(t_s + window_s)
        span = np.clip(t_s + window_s, self.t[0], self.t[-1]) - np.clip(
            t_s - window_s, self.t[0], self.t[-1]
        )
        return np.divide(b - a, span, out=np.zeros_like(span), where=span > 0)

    def heading(self, t_s: FloatArray, window_m: float = 5.0) -> FloatArray:
        """Rumo do deslocamento entre `along - window_m` e `along + window_m`.

        Nas pontas a janela é cortada. NaN quando o trecho útil fica abaixo de `window_m`.
        """
        s = self.along_at(t_s)
        s0 = np.clip(s - window_m, 0.0, self.length_m)
        s1 = np.clip(s + window_m, 0.0, self.length_m)
        # along é não decrescente; com paradas há patamares, e o interp pega a borda do patamar.
        x0, y0 = self._xy_at_along(s0)
        x1, y1 = self._xy_at_along(s1)
        dx, dy = x1 - x0, y1 - y0
        out = np.arctan2(dx, dy)
        out[np.hypot(dx, dy) < window_m] = np.nan
        return out

    def _xy_at_along(self, s: FloatArray) -> tuple[FloatArray, FloatArray]:
        # Pontos únicos de `along` (o primeiro de cada patamar) para o interp ser bem definido.
        uniq, first = np.unique(self.along, return_index=True)
        return np.interp(s, uniq, self.x[first]), np.interp(s, uniq, self.y[first])

    def nearest_accuracy(self, t_s: float) -> float | None:
        """Incerteza horizontal do fix mais próximo no tempo."""
        i = int(np.argmin(np.abs(self.t - t_s)))
        return self.fixes[i].accuracy_m

    def select_frames(
        self,
        frame_times: Sequence[float] | FloatArray,
        *,
        spacing_m: float = 3.0,
    ) -> FrameSelection:
        """Escolhe quadros espaçados de pelo menos `spacing_m` ao longo da trajetória.

        O primeiro quadro coberto pelos fixes entra; depois, entra o primeiro quadro cuja
        distância acumulada passa a do último escolhido em `spacing_m`. Quadros fora do
        intervalo dos fixes ficam de fora (não se extrapola posição).

        Args:
            frame_times: Instante de cada quadro na linha do tempo da mídia, em ordem.
            spacing_m: Espaçamento mínimo entre quadros escolhidos.

        Raises:
            ValueError: Se `spacing_m` não é positivo ou os instantes não estão em ordem.
        """
        if spacing_m <= 0:
            msg = "spacing_m deve ser positivo"
            raise ValueError(msg)
        times = np.asarray(frame_times, dtype=np.float64)
        if times.size and np.any(np.diff(times) < 0):
            msg = "frame_times deve estar em ordem crescente"
            raise ValueError(msg)
        inside = self.covers(times)
        s = self.along_at(times)
        chosen: list[int] = []
        last = -math.inf
        for j in np.flatnonzero(inside).tolist():
            if s[j] - last >= spacing_m - _EPS_M or not chosen:
                chosen.append(j)
                last = float(s[j])
        idx = np.array(chosen, dtype=np.int64)
        tt = times[idx]
        x, y = self.position(tt)
        hd = self.heading(tt)
        sp = self.speed(tt)
        poses = []
        for k, i in enumerate(chosen):
            lat, lon = self.frame.to_latlon(float(x[k]), float(y[k]))
            poses.append(
                FramePose(
                    index=i,
                    t_s=float(tt[k]),
                    lat=lat,
                    lon=lon,
                    x=float(x[k]),
                    y=float(y[k]),
                    along_m=float(s[i]),
                    heading_rad=float(hd[k]),
                    speed_mps=float(sp[k]),
                    accuracy_m=self.nearest_accuracy(float(tt[k])),
                )
            )
        n_inside = int(inside.sum())
        return FrameSelection(
            poses=tuple(poses),
            outside_track=int(times.size - n_inside),
            stopped_or_close=n_inside - len(chosen),
        )
