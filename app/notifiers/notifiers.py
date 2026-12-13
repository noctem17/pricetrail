"""Canales de notificación para las alertas (patrón Observador).

El servicio de alertas publica cada alerta en un ``NotificationCenter`` y
este la reenvía a todos los notificadores suscritos (consola, Telegram...).
Agregar un canal nuevo no requiere modificar el servicio de alertas.
"""

import logging
import os
from abc import ABC, abstractmethod

import requests

logger = logging.getLogger(__name__)


class Notifier(ABC):
    """Canal capaz de entregar un mensaje al usuario."""

    @abstractmethod
    def send(self, title: str, message: str) -> None:
        ...


class ConsoleNotifier(Notifier):
    def send(self, title: str, message: str) -> None:
        print(f"[ALERTA] {title}: {message}")


class TelegramNotifier(Notifier):
    """Envía la alerta al celular mediante un bot de Telegram."""

    API_URL = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self, token: str, chat_id: str, timeout: float = 10):
        self.token = token
        self.chat_id = chat_id
        self.timeout = timeout

    @classmethod
    def from_env(cls, token_env: str, chat_id_env: str) -> "TelegramNotifier | None":
        token, chat_id = os.getenv(token_env), os.getenv(chat_id_env)
        if not token or not chat_id:
            logger.warning("Telegram habilitado pero faltan las variables %s / %s", token_env, chat_id_env)
            return None
        return cls(token, chat_id)

    def send(self, title: str, message: str) -> None:
        response = requests.post(
            self.API_URL.format(token=self.token),
            json={"chat_id": self.chat_id, "text": f"🔔 {title}\n{message}"},
            timeout=self.timeout,
        )
        response.raise_for_status()


class NotificationCenter:
    """Sujeto observado: mantiene la lista de notificadores y les reenvía cada mensaje."""

    def __init__(self, notifiers: list[Notifier] | None = None):
        self._notifiers: list[Notifier] = list(notifiers or [])

    def subscribe(self, notifier: Notifier) -> None:
        self._notifiers.append(notifier)

    def publish(self, title: str, message: str) -> None:
        for notifier in self._notifiers:
            try:
                notifier.send(title, message)
            except Exception as error:  # un canal caído no debe detener a los demás
                logger.error("Falló el notificador %s: %s", type(notifier).__name__, error)

    @classmethod
    def from_settings(cls, settings) -> "NotificationCenter":
        center = cls()
        if settings.get("notifications.console", True):
            center.subscribe(ConsoleNotifier())
        if settings.get("notifications.telegram.enabled", False):
            telegram = TelegramNotifier.from_env(
                settings.get("notifications.telegram.token_env"),
                settings.get("notifications.telegram.chat_id_env"),
            )
            if telegram:
                center.subscribe(telegram)
        return center
