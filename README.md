# TRM Colombia

Pipeline ETL en Python y dashboard interactivo para explorar la Tasa Representativa del Mercado (TRM) en pesos colombianos por dólar estadounidense. La fuente oficial publica el valor por intervalos de vigencia. El pipeline convierte esos intervalos en una serie diaria para consultar la tasa de una fecha, comparar periodos y analizar su variación.

**[Abrir el dashboard en vivo](https://colombia-opendata-etl-dashboard.onrender.com)**. La aplicación está publicada en Render y puede consultarse desde cualquier navegador. [Última versión en GitHub](https://github.com/kai8024/colombia-opendata-etl-dashboard/releases/latest)

La Superintendencia Financiera de Colombia publica el conjunto `32sa-8pi3` en Datos Abiertos Colombia con licencia CC BY-SA 4.0. La API JSON de Socrata es pública y la aplicación la consulta sin clave. [Ficha del conjunto](https://www.datos.gov.co/Econom-a-y-Finanzas/Tasa-de-Cambio-Representativa-del-Mercado-TRM/32sa-8pi3) · [API JSON](https://www.datos.gov.co/resource/32sa-8pi3.json) · [Licencia de los datos](https://creativecommons.org/licenses/by-sa/4.0/)

## Arquitectura ETL

```mermaid
flowchart TD
    API["Datos Abiertos Colombia · API Socrata"] --> E["Extracción · requests"]
    TRIGGER["Primer acceso sin base, actualización manual o CLI"] --> ETL["run_pipeline.py"]
    ETL --> E
    E --> T["Transformación · Pandas"]
    T --> L["Carga transaccional"]
    L --> DB[("SQLite · trm_diaria")]
    DB --> DASH["Dashboard · Streamlit y Plotly"]
    DASH --> EXPORT["Descarga de las filas filtradas · CSV y Excel"]
```

1. **Extracción.** Consulta el historial paginado con orden estable, tiempos límite y reintentos ante errores transitorios.
2. **Transformación.** Normaliza fechas y unidades, descarta registros inválidos y expande cada intervalo válido a días calendario. Ante vigencias superpuestas se prioriza el inicio más reciente. Si varios registros comparten inicio, se conserva el de mayor fin de vigencia.
3. **Carga.** Reemplaza el historial en una transacción de SQLite y usa `fecha` como clave primaria. Si falla la carga, se conserva la última serie publicada.
4. **Visualización.** El dashboard inicia con los últimos 90 días disponibles y ofrece filtros por fecha y categoría. Muestra la evolución de la TRM y sus promedios móviles, la variación diaria y la TRM promedio de los días seleccionados de cada mes.

## Diccionario de datos

### Origen · Socrata

| Campo | Tipo en origen | Descripción |
| --- | --- | --- |
| `vigenciadesde` | Fecha y hora sin zona | Primer día de vigencia de la TRM. |
| `vigenciahasta` | Fecha y hora sin zona | Último día de vigencia, inclusive. |
| `valor` | Número | Pesos colombianos equivalentes a un dólar estadounidense. |
| `unidad` | Texto | Unidad monetaria del valor. Se admiten registros en `COP`. |

### Destino · `trm_diaria`

| Campo | Tipo SQLite | Descripción |
| --- | --- | --- |
| `fecha` | `TEXT` | Fecha calendario en formato `AAAA-MM-DD`. Clave primaria. |
| `trm_cop` | `REAL` | TRM vigente ese día, en COP por USD. |
| `promedio_movil_7d` | `REAL` | Media de los siete días calendario hasta la fecha, inclusive. Es nula si falta algún día de la ventana. |
| `promedio_movil_30d` | `REAL` | Media de los 30 días calendario hasta la fecha, inclusive. Es nula si falta algún día de la ventana. |
| `variacion_pct` | `REAL` | Cambio porcentual frente al día calendario anterior, calculado como `(TRM actual / TRM anterior - 1) × 100`. Es nulo si el día anterior carece de dato. |
| `categoria` | `TEXT` | `Alza`, `Baja`, `Sin cambio` o `Sin dato previo`, según la variación diaria. |

Los filtros delimitan las filas visibles y exportadas. La variación y los promedios móviles se calculan sobre la serie histórica completa.

## Ejecutar en local

Se requiere Python 3.11 o posterior y acceso HTTPS a Datos Abiertos Colombia. Ejecuta los comandos desde la raíz del repositorio.

```bash
git clone https://github.com/kai8024/colombia-opendata-etl-dashboard.git
cd colombia-opendata-etl-dashboard
```

### Windows · PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/dashboard.py
```

### macOS o Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app/dashboard.py
```

Abre [el dashboard local](http://localhost:8501). Si falta `data/analytics.db`, el primer acceso descarga y carga la serie. Para consultar la fuente en vivo, pulsa **Actualizar datos**. Los botones de descarga usan el rango y las categorías seleccionados.

### Pipeline y pruebas

Con el entorno virtual activado, ejecuta el ETL desde la terminal y verifica la transformación con `pytest`. El mismo comando del ETL se puede ejecutar desde un programador de tareas si se necesita una actualización periódica.

```bash
python run_pipeline.py
python -m pytest -q
```

En PowerShell puedes usar `.\.venv\Scripts\python.exe` en ambos comandos. El pipeline registra filas extraídas, vigencias válidas, días guardados y tiempo de ejecución. Devuelve un código distinto de cero si falla.

| Variable | Valor por defecto | Uso |
| --- | --- | --- |
| `ANALYTICS_DB_PATH` | `data/analytics.db` | Ruta alternativa del archivo SQLite. El proceso debe poder escribir en su directorio. |
| `LOG_LEVEL` | `INFO` | Nivel de log de Python. Usa `DEBUG` para ver los detalles de la paginación. |
| `PORT` | `8501` | Puerto HTTP cuando se ejecuta el contenedor. |

## Docker

```bash
docker build -t colombia-trm .
docker run --rm -p 127.0.0.1:8501:8501 colombia-trm
```

La imagen usa `python:3.11-slim` y ejecuta el dashboard con un usuario sin privilegios. El directorio `/app/data` admite escritura para ese usuario. Para conservar la base entre contenedores, usa un volumen de Docker en ese directorio.

## Despliegue

### Render

La instancia publicada utiliza el Dockerfile, la rama `main` y el plan Free de Render, con despliegue automático al recibir nuevos commits. La primera visita tras un periodo de inactividad puede tardar aproximadamente un minuto. [Dashboard público](https://colombia-opendata-etl-dashboard.onrender.com) · [Condiciones del plan gratuito](https://render.com/docs/free)

1. En Render, crea un **Web Service** y conecta este repositorio de GitHub desde **Git Provider**.
2. Selecciona la rama `main` y el lenguaje **Docker**. El `Dockerfile` está en la raíz.
3. Configura `/_stcore/health` como **Health Check Path** y despliega el servicio. El comando de la imagen escucha en `0.0.0.0` y usa el valor de `PORT` que asigna Render.
4. Abre la URL del servicio para inicializar la serie. [Guía de Docker en Render](https://render.com/docs/docker) · [Configuración de Web Services](https://render.com/docs/web-services)

Con el almacenamiento efímero de Render, la aplicación vuelve a generar SQLite si se pierde el archivo. Si el servicio tiene un disco persistente, configura `ANALYTICS_DB_PATH` dentro del punto de montaje y da permisos de escritura al usuario del contenedor (UID `10001`). [Discos persistentes de Render](https://render.com/docs/disks)

### Streamlit Community Cloud

1. En Streamlit Community Cloud, crea una app con el repositorio `kai8024/colombia-opendata-etl-dashboard`, la rama `main` y el archivo principal `app/dashboard.py`.
2. Selecciona Python 3.11 o una versión posterior compatible en **Advanced settings** y despliega. Community Cloud instala las dependencias desde `requirements.txt`. [Guía de despliegue](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Dependencias de la app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
3. Abre la URL de la app para iniciar el ETL. Community Cloud no garantiza la persistencia de archivos locales. Si desaparece SQLite, el dashboard vuelve a descargar la serie. [Almacenamiento SQLite en Community Cloud](https://docs.streamlit.io/develop/concepts/connections/connecting-to-data)
