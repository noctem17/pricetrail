"""Hilo en segundo plano que captura precios periódicamente."""

import logging
import threading
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class PriceScheduler:
    """Ejecuta una captura de precios cada ``interval_minutes`` en un hilo daemon.

    * Un ``threading.Event`` permite detener el hilo sin esperar el intervalo completo.
    * Un ``threading.Lock`` evita que una captura manual (botón "Actualizar ahora")
      se ejecute al mismo tiempo que la captura automática.
    """

    def __init__(self, app, capture_job, interval_minutes: float, run_on_start: bool = False):
        self.app = app
        self.capture_job = capture_job
        self.interval = timedelta(minutes=interval_minutes)
        self.run_on_start = run_on_start
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self.last_run: datetime | None = None
        self.next_run: datetime | None = None
        self.last_summary: dict | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def busy(self) -> bool:
        return self._lock.locked()

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="price-scheduler", daemon=True)
        self._thread.start()
        logger.info("Planificador iniciado (cada %s)", self.interval)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def run_now(self) -> dict | None:
        """Ejecuta una captura inmediata. Retorna ``None`` si ya hay una en curso."""
        if not self._lock.acquire(blocking=False):
            return None
        try:
            with self.app.app_context():
                summary = self.capture_job()
            self.last_run = datetime.now()
            self.last_summary = summary.to_dict()
            return self.last_summary
        except Exception:
            logger.exception("La captura de precios falló")
            raise
        finally:
            self._lock.release()

    def run_in_background(self) -> bool:
        """Lanza una captura en otro hilo para no bloquear la petición HTTP."""
        if self.busy:
            return False
        threading.Thread(target=self._safe_run, name="price-capture-manual", daemon=True).start()
        return True

    def _loop(self) -> None:
        if not self.run_on_start:
            self.next_run = datetime.now() + self.interval
            if self._stop.wait(self.interval.total_seconds()):
                return
        while not self._stop.is_set():
            self._safe_run()
            self.next_run = datetime.now() + self.interval
            if self._stop.wait(self.interval.total_seconds()):
                break

    def _safe_run(self) -> None:
        try:
            self.run_now()
        except Exception:
            pass  # ya quedó registrado en el log; el hilo debe seguir vivo
