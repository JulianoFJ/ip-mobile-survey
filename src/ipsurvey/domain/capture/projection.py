"""Verificação da projeção da imagem: equirretangular de verdade ou olho de peixe duplo.

Câmeras de duas lentes (Insta360 X3, Gear 360) gravam as duas imagens olho de peixe lado a
lado, também em 2:1. Sem a costura (Insta360 Studio), a imagem tem a proporção certa e a
geometria errada, e tudo o que sai dela é lixo. Foi o que aconteceu com uma sequência pública
do Panoramax marcada como 360°.

O teste procura a **borda dos círculos de lente** (centros em H/2 e 3H/2, diâmetro de 1 a 1,08
vez a altura; no Gear 360 os círculos passam da altura e saem cortados): em cada setor angular,
um anel logo dentro do raio tem cena e um anel logo fora é preto. Num equirretangular não existe
esse degrau circular, nem de dia (os cantos têm céu e chão) nem de noite (o anel de dentro também
é escuro). Reflexos e a mão do operador estragam alguns setores, por isso basta a maioria.

Validado em 03/12/2026: 120 de 120 fotos do Gear 360 (Salvador, Panoramax) marcadas, nenhuma das
204 fotos equirretangulares do golden marcada.
"""

import numpy as np
from numpy.typing import NDArray

_DARK = 24  # nível de cinza abaixo do qual o pixel conta como preto
_STEP = 25.0  # degrau mínimo (dentro − fora) num setor
_SECTORS = 16
_MIN_SECTOR_PX = 12
_MIN_SECTOR_FRACTION = 0.6


def outside_circles_mask(height: int, width: int, margin: float = 1.04) -> NDArray[np.bool_]:
    """Pixels fora dos dois círculos de lente (com folga `margin` no raio)."""
    yy, xx = np.mgrid[0:height, 0:width]
    r = margin * height / 2
    c1 = (xx - height / 2) ** 2 + (yy - height / 2) ** 2 > r * r
    c2 = (xx - 3 * height / 2) ** 2 + (yy - height / 2) ** 2 > r * r
    out: NDArray[np.bool_] = c1 & c2
    return out


def _ring_steps(gray: NDArray[np.uint8], cx: float, outside: NDArray[np.bool_]) -> list[bool]:
    h, w = gray.shape
    big_r = h / 2
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot(xx - cx, yy - big_r) / big_r
    theta = np.arctan2(yy - big_r, xx - cx)
    sector = ((theta + np.pi) / (2 * np.pi) * _SECTORS).astype(int) % _SECTORS
    inner = (r >= 0.80) & (r <= 0.95)
    outer = (r >= 1.10) & (r <= 1.35) & outside
    steps: list[bool] = []
    for k in range(_SECTORS):
        o = gray[outer & (sector == k)]
        i = gray[inner & (sector == k)]
        if o.size < _MIN_SECTOR_PX or i.size < _MIN_SECTOR_PX:
            continue
        steps.append(
            float(np.median(o)) < _DARK and float(np.median(i)) - float(np.median(o)) >= _STEP
        )
    return steps


def looks_dual_fisheye(gray: NDArray[np.uint8]) -> bool:
    """Indica se uma imagem 2:1 em tons de cinza parece olho de peixe duplo não costurado.

    Use uma versão reduzida (por exemplo, 512 × 256): o teste é por região, não por detalhe.
    """
    h, w = gray.shape
    if w != 2 * h or h < 32:
        return False
    outside = outside_circles_mask(h, w, margin=1.08)
    steps = _ring_steps(gray, h / 2, outside) + _ring_steps(gray, 3 * h / 2, outside)
    return bool(steps) and sum(steps) / len(steps) >= _MIN_SECTOR_FRACTION
