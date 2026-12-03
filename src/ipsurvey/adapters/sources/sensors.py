"""Perfis de sensor em `configs/sensors/<id>.yaml` (issue #7)."""

from pathlib import Path

import yaml

from ipsurvey.domain.capture import SensorProfile

DEFAULT_DIR = Path(__file__).resolve().parents[4] / "configs" / "sensors"


class YamlSensorProfiles:
    """Lê e valida perfis de sensor em YAML."""

    def __init__(self, directory: Path = DEFAULT_DIR) -> None:
        """Usa os perfis de `directory`."""
        self.directory = directory

    def get(self, profile_id: str) -> SensorProfile:
        """Perfil pelo id (nome do arquivo sem `.yaml`).

        Raises:
            KeyError: Se não existe o arquivo.
            pydantic.ValidationError: Se o conteúdo não segue o contrato.
        """
        path = self.directory / f"{profile_id}.yaml"
        if not path.is_file():
            known = ", ".join(sorted(p.stem for p in self.directory.glob("*.yaml")))
            msg = f"perfil de sensor {profile_id!r} não existe (há: {known})"
            raise KeyError(msg)
        return SensorProfile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))

    def ids(self) -> list[str]:
        """Ids dos perfis disponíveis."""
        return sorted(p.stem for p in self.directory.glob("*.yaml"))
