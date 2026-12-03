"""Todos os perfis de configs/sensors seguem o contrato (issue #7)."""

import pytest

from ipsurvey.adapters.sources.sensors import YamlSensorProfiles
from ipsurvey.domain.capture import GnssKind, TelemetrySource

PERFIS = YamlSensorProfiles()


@pytest.mark.parametrize("pid", PERFIS.ids())
def test_perfil_valido(pid: str) -> None:
    p = PERFIS.get(pid)
    assert p.id == pid
    assert p.width == 2 * p.height


def test_insta360_x3() -> None:
    p = PERFIS.get("insta360-x3")
    assert p.gnss is GnssKind.PHONE
    assert p.telemetry == (TelemetrySource.CAMM, TelemetrySource.GPX)


def test_perfil_inexistente_lista_os_existentes() -> None:
    with pytest.raises(KeyError, match="gopro-max"):
        PERFIS.get("nao-existe")
