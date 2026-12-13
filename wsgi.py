"""Punto de entrada para servidores WSGI de producción (gunicorn en el contenedor).

    gunicorn --workers 1 --threads 4 wsgi:app

Se usa un solo proceso porque el planificador y la captura manual viven en
hilos de ese proceso. El planificador interno solo se inicia si la variable
PRICETRAIL_SCHEDULER vale "1"; en el despliegue las capturas las hace GitHub Actions.
"""

import logging
import os

from app import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = create_app()

if os.getenv("PRICETRAIL_SCHEDULER") == "1":
    app.extensions["pricetrail_scheduler"].start()
