"""Carga y guardado de la configuración de la aplicación en JSON."""

import copy
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SETTINGS_PATH = BASE_DIR / "config" / "settings.json"


class Settings:
    """Envuelve el archivo ``config/settings.json``.

    Permite leer valores con notación de puntos (``"scheduler.interval_minutes"``),
    resolver rutas relativas al proyecto y guardar cambios de vuelta en disco.
    """

    def __init__(self, path: Path | str = DEFAULT_SETTINGS_PATH):
        self.path = Path(path)
        self._data = self._load()

    def _load(self) -> dict:
        try:
            with self.path.open(encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError as error:
            raise RuntimeError(f"No se encontró el archivo de configuración: {self.path}") from error
        except json.JSONDecodeError as error:
            raise RuntimeError(f"El archivo de configuración no es JSON válido: {error}") from error

    def get(self, dotted_key: str, default=None):
        """Retorna un valor usando claves separadas por puntos."""
        value = self._data
        for key in dotted_key.split("."):
            if not isinstance(value, dict) or key not in value:
                return default
            value = value[key]
        return value

    def set(self, dotted_key: str, value) -> None:
        """Modifica un valor en memoria (usar ``save`` para persistirlo)."""
        keys = dotted_key.split(".")
        target = self._data
        for key in keys[:-1]:
            target = target.setdefault(key, {})
        target[keys[-1]] = value

    def path_for(self, dotted_key: str) -> Path:
        """Convierte una ruta relativa de la configuración en una ruta absoluta."""
        return BASE_DIR / self.get(dotted_key)

    def as_dict(self) -> dict:
        return copy.deepcopy(self._data)

    def save(self) -> None:
        with self.path.open("w", encoding="utf-8") as file:
            json.dump(self._data, file, indent=2, ensure_ascii=False)
            file.write("\n")
