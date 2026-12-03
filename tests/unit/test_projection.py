"""Olho de peixe duplo × equirretangular."""

import numpy as np
import pytest

from ipsurvey.domain.capture import looks_dual_fisheye
from ipsurvey.domain.capture.projection import outside_circles_mask

H, W = 256, 512


def fisheye(scene: int = 140) -> np.ndarray:
    img = np.full((H, W), scene, dtype=np.uint8)
    img[outside_circles_mask(H, W, margin=1.0)] = 5
    return img


def equirect() -> np.ndarray:
    # céu claro em cima, chão médio embaixo, faixa de prédios no meio
    img = np.zeros((H, W), dtype=np.uint8)
    img[: H // 2] = 200
    img[H // 2 :] = 90
    img[H // 2 - 20 : H // 2 + 10, ::7] = 30
    return img


def test_olho_de_peixe_duplo_detectado() -> None:
    assert looks_dual_fisheye(fisheye())


def test_equirretangular_passa() -> None:
    assert not looks_dual_fisheye(equirect())


def test_panorama_noturno_nao_e_confundido() -> None:
    assert not looks_dual_fisheye(np.full((H, W), 10, dtype=np.uint8))
    assert not looks_dual_fisheye(fisheye(scene=20))  # cena escura demais para decidir


@pytest.mark.parametrize("shape", [(256, 256), (16, 32)])
def test_formatos_fora_do_caso(shape: tuple[int, int]) -> None:
    assert not looks_dual_fisheye(np.zeros(shape, dtype=np.uint8))
