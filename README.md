# PriceTrail

**Monitor de historial de precios para descubrir si un descuento es real.**

Durante eventos como el Black Friday muchas tiendas anuncian grandes descuentos sobre un precio "antes" que nadie puede verificar. PriceTrail consulta periódicamente los precios reales de tiendas colombianas, guarda su historial, los compara entre tiendas y avisa cuando un precio baja de verdad… o cuando el descuento anunciado está inflado.

![Tablero de PriceTrail](documentation/evidence/dashboard.png)

## Objetivo

Ofrecer una aplicación web que registre el precio de productos a lo largo del tiempo en varias tiendas, muestre su evolución en gráficas y genere alertas útiles para decidir cuándo y dónde comprar.

## Funcionalidades

- **Precios reales de tiendas en línea.** Olímpica, Panamericana y Tiendas Jumbo se consultan mediante su catálogo público (VTEX) y Alkosto leyendo el HTML de la página del producto (web scraping). Los productos se identifican por su código EAN, así que el mismo producto se compara entre tiendas automáticamente.
- **Detector de descuentos inflados.** Compara el precio "antes" que anuncia la tienda con el precio más alto que el sistema ha registrado en cualquier tienda y calcula el descuento real.
- **Historial y gráficas.** Evolución del precio por tienda con el precio objetivo y el mínimo histórico, filtrable por rango de fechas.
- **Alertas.** Precio objetivo alcanzado, nuevo mínimo histórico, subida de precio y descuento inflado. Se guardan en la base de datos, se muestran en consola y, opcionalmente, se envían al celular por Telegram. Los descuentos inflados de una misma captura se agrupan en un solo resumen para no saturar al usuario.
- **Captura en segundo plano.** Un hilo programado actualiza los precios cada cierto intervalo; las consultas a las tiendas se hacen en paralelo.
- **CRUD de productos.** Crear, consultar, editar y eliminar productos seguidos, con su precio objetivo y sus URLs por tienda.
- **Importar y exportar.** Historial en CSV, catálogo en JSON y una copia JSON de cada captura en `data/captures/`.

## Tecnologías

Python 3.10+ · Flask · SQLAlchemy + SQLite · Requests · BeautifulSoup · `threading` y `concurrent.futures` · Chart.js · pytest

## Arquitectura

La aplicación sigue el patrón **Modelo-Vista-Controlador**:

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| Modelo | `app/models` | Entidades `Store`, `Product`, `Listing`, `PriceRecord`, `Alert` (SQLAlchemy) |
| Vista | `app/views` | Plantillas Jinja2, CSS y la gráfica en JavaScript |
| Controlador | `app/controllers` | Blueprints de Flask que reciben las peticiones y eligen la vista |

Los controladores delegan en una capa de **servicios** (`app/services`) y el acceso a datos pasa por **repositorios** (`app/repositories`). Las fuentes de precios usan el patrón **Estrategia** con una **Fábrica** (`app/sources`) y las notificaciones el patrón **Observador** (`app/notifiers`).

## Instalación

```bash
git clone https://github.com/noctem17/pricetrail.git pricetrail
cd pricetrail
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate
pip install -r requirements.txt
```

## Ejecución

```bash
python main.py seed              # carga las tiendas y productos de config/seed_products.json
python main.py import-captures   # (opcional) carga el historial guardado en data/captures
python main.py                   # inicia la aplicación en http://127.0.0.1:5000
```

Otros comandos:

| Comando | Descripción |
|---|---|
| `python main.py collect` | Captura los precios una vez (útil para tareas programadas) |
| `python main.py rebuild` | Arma la base de datos con el catálogo y las capturas guardadas, sin consultar las tiendas |
| `python scripts/compare_captures.py A.json B.json` | Compara dos capturas (por ejemplo, antes y durante el Black Friday) |
| `python main.py export` | Exporta historial (CSV) y catálogo (JSON) a `data/output/` |
| `python main.py import-csv archivo.csv` | Importa precios desde un CSV |
| `python -m pytest` | Ejecuta las pruebas |

La configuración (intervalo de captura, umbrales de alertas, notificaciones) está en `config/settings.json`.

### Alertas por Telegram (opcional)

1. Crea un bot con [@BotFather](https://t.me/BotFather) y copia su token.
2. Escríbele al bot y obtén tu `chat_id` en `https://api.telegram.org/bot<TOKEN>/getUpdates`.
3. Define las variables de entorno `PRICETRAIL_TELEGRAM_TOKEN` y `PRICETRAIL_TELEGRAM_CHAT_ID` y pon `"enabled": true` en la sección `notifications.telegram` de `config/settings.json`.

## Despliegue

- **Capturas automáticas:** el workflow `.github/workflows/collect.yml` corre en GitHub Actions a las 8:00, 14:00 y 20:00 (hora de Colombia). Reconstruye la base de datos con `rebuild`, captura los precios y guarda el JSON en `data/captures` con un commit. Las alertas se envían a Telegram si el repositorio tiene los *secrets* `PRICETRAIL_TELEGRAM_TOKEN` y `PRICETRAIL_TELEGRAM_CHAT_ID`.
- **Aplicación web:** el `Dockerfile` construye la imagen que se despliega en Railway. Al arrancar ejecuta `rebuild` y sirve la aplicación con gunicorn en el puerto `PORT`. Cada captura nueva en el repositorio genera un nuevo despliegue con los datos actualizados.

```bash
docker build -t pricetrail .
docker run -p 8000:8000 pricetrail   # http://127.0.0.1:8000
```

Variables de entorno opcionales: `PRICETRAIL_SECRET_KEY` (clave de sesión de Flask) y `PRICETRAIL_SCHEDULER=1` (activa el planificador interno en el contenedor).

## Estructura del repositorio

```
├── app/
│   ├── models/          Modelo: entidades SQLAlchemy
│   ├── views/           Vista: templates/ y static/
│   ├── controllers/     Controlador: rutas de Flask y API JSON
│   ├── services/        Lógica de negocio (captura, alertas, reportes, archivos, planificador)
│   ├── repositories/    Acceso a datos (patrón Repositorio)
│   ├── sources/         Fuentes de precios (patrón Estrategia)
│   └── notifiers/       Canales de notificación (patrón Observador)
├── config/              settings.json y catálogo inicial
├── data/
│   ├── captures/        Capturas reales de precios en JSON
│   ├── input/           Archivos para importar
│   └── output/          Exportaciones
├── documentation/       Informe, propuesta y evidencias
├── scripts/             Captura programada en Windows y comparación de capturas
├── tests/               Pruebas automáticas
├── main.py
├── wsgi.py              Entrada para gunicorn
├── Dockerfile
└── requirements.txt
```

## Ejemplos

**Comparación entre tiendas y descuento real de un producto**

![Detalle de producto](documentation/evidence/product_detail.png)

**Alertas generadas en una captura**

![Alertas](documentation/evidence/alerts.png)

## Estado del proyecto

En desarrollo activo. Captura precios reales desde el 19 de noviembre de 2026 y hoy sigue 32 productos en 4 tiendas.

Posibles mejoras:

- Más tiendas mediante la estrategia de lectura HTML (JSON-LD), por ejemplo Falabella.
- Notificaciones por correo electrónico.
- Cuentas de usuario con listas de seguimiento personales.
- Predicción de la mejor fecha de compra a partir del historial.
