# AnomalIA — Detección de anomalías en piezas industriales

Sistema de inspección visual que recibe imágenes de piezas industriales y determina si son **normales** o **anómalas**, devolviendo un nivel de confianza y un **mapa de calor** que señala la zona sospechosa de la pieza.

Proyecto desarrollado en grupo para la asignatura de Dirección de Proyectos (Grupo 1), en colaboración con Antolin. **Ganador del reto Antolin-FACYL 2025.**

---

## Mi contribución: el modelo de detección de anomalías

Dentro del grupo me encargué de la **producción del modelo de detección de anomalías**: entrenamiento de las redes, alineación y procesado de las imágenes, y la lógica que combina las predicciones. El resto del repositorio (API, frontend, despliegue con Docker y CI) lo desarrollaron los demás miembros del grupo.

El código de esta parte está en:

| Archivo | Contenido |
|---|---|
| `backend/services/AnomalyDetect.py` | Orquestación: preprocesado, ejecución de los 5 modelos y ensemble |
| `backend/services/piece_aliner.py` | Alineación de la pieza mediante *Shape Context* |
| `backend/services/mascara_464x496.png` | Máscara de referencia de la pieza para la alineación |
| `backend/models/anomaly_detector_*.py` | Wrappers de inferencia de cada modelo |
| `backend/models/patchcore.py` | Utilidades de PatchCore (heatmap y overlays) |
| `backend/nets/` | Pesos entrenados y metadatos de cada modelo |

### Visión general del pipeline

```
                     ┌──────────────────────────────────────────────┐
                     │  Clasificadores supervisados (TensorFlow)    │
                     │  resize 224×224 · normalización [0,1]        │
                ┌───►│  DenseNet201 · ResNet50V2 · ResNet101V2 ·    ├──► Ensemble ──► Normal / Anomalía
                │    │  ResNet152V2                                 │    (OR)          + confianza
 Imagen 464×496 ┤    └──────────────────────────────────────────────┘
                │    ┌──────────────────┐   ┌──────────────────────┐
                └───►│ Alineación       ├──►│ PatchCore (anomalib) ├──► Mapa de calor
                     │ Shape Context    │   │ no supervisado       │
                     │ + recorte 30 px  │   └──────────────────────┘
                     └──────────────────┘
```

Cada imagen pasa por dos ramas en paralelo:

1. **Cuatro clasificadores supervisados** deciden si la pieza es anómala.
2. **PatchCore**, sobre la imagen previamente alineada, genera el mapa de calor que localiza la anomalía.

### Los cinco modelos

#### 1–4. Clasificadores supervisados (DenseNet201, ResNet50V2, ResNet101V2, ResNet152V2)

Los cuatro comparten la misma arquitectura de *transfer learning*: una red preentrenada en ImageNet, **congelada**, como extractor de características, y una cabeza de clasificación binaria entrenada con imágenes etiquetadas como `Normal` / `Anomaly`:

```
Backbone (ImageNet, congelado)
→ GlobalAveragePooling2D
→ Dropout(0.3)
→ Dense(256, relu)
→ Dropout(0.2)
→ Dense(128, relu)
→ Dense(1, sigmoid)      # probabilidad de anomalía
```

- **Entrada:** imagen RGB redimensionada a 224×224 y normalizada a [0, 1].
- **Salida:** probabilidad de anomalía; se considera anómala si supera el umbral de **0.5**.
- **Confianza:** `p` si es anómala, `1 − p` si es normal.

Se usan cuatro backbones distintos (dos familias y tres profundidades de ResNet) para que el ensemble combine modelos que "ven" la pieza de forma diferente y así reducir los falsos negativos.

Los cuatro modelos alcanzaron un **100 % de acierto en los conjuntos de validación y test**. Métricas sobre el conjunto de test (1000 imágenes), según los metadatos exportados en `backend/nets/*_metadata.json`:

| Modelo | Épocas | Tiempo de entrenamiento | Accuracy | F1 | Test loss |
|---|---|---|---|---|---|
| DenseNet201 | 80 | 24.3 min | 1.00 | 1.00 | 0.0038 |
| ResNet50V2 | 76 | 12.5 min | 1.00 | 1.00 | 0.0102 |
| ResNet101V2 | 61 | 15.7 min | 1.00 | 1.00 | 0.0055 |
| ResNet152V2 | 56 | 20.5 min | 1.00 | 1.00 | 0.0061 |

El conjunto original tenía **400 imágenes** y se amplió con técnicas de **aumento de datos**, así que las 1000 de test incluyen imágenes generadas y sus métricas pueden ser optimistas.

El resultado más significativo es el de la prueba final del reto: **10 imágenes nuevas aportadas por la empresa**, que no se usaron en el entrenamiento. El sistema **acertó las 10**, y fue el único de los proyectos presentados que lo consiguió.

> **Dataset:** las imágenes de entrenamiento son propiedad de Antolin y el dataset es **privado**, por lo que no se incluye en el repositorio. Las imágenes de [`imagenes_ejemplo/`](imagenes_ejemplo/) son una pequeña muestra para probar el sistema.

#### 5. PatchCore (localización de la anomalía)

[PatchCore](https://arxiv.org/abs/2106.08265), implementado con **anomalib**, es un método **no supervisado**: se entrena solo con piezas normales, guarda un banco de memoria de características de *patches* y, en inferencia, mide lo lejos que está cada *patch* de la imagen de lo "normal". Eso produce un **mapa de anomalía** píxel a píxel.

En este sistema PatchCore **no participa en la decisión** normal/anómala: su función es **explicar** dónde está el defecto. El mapa se normaliza de forma dinámica (el 5 % de valores más altos ocupa la parte "caliente" de la escala), se colorea con el mapa `jet` y se superpone sobre la pieza con transparencia variable. Esa superposición es la imagen que ve el operario en el frontend.

Como PatchCore compara *patches* por posición, es muy sensible a que la pieza esté siempre en el mismo sitio. Por eso su entrada pasa antes por la alineación.

### Alineación de la pieza (Shape Context)

Las capturas pueden llegar con la pieza ligeramente desplazada, girada o a otra escala. `ShapeContextAligner` (`backend/services/piece_aliner.py`) la registra contra una **máscara de referencia** (`mascara_464x496.png`) antes de pasarla a PatchCore:

1. **Segmentación:** la imagen se pasa a escala de grises y se binariza con umbral invertido (240), separando la pieza del fondo blanco.
2. **Extracción del contorno:** se obtienen los contornos externos y se **descartan los tramos que tocan el borde de la imagen**, porque son cortes de la captura y no forma real de la pieza. Del contorno limpio se muestrean **200 puntos**.
3. **Descriptor Shape Context:** para cada punto se construye un histograma log-polar (6 bins de distancia logarítmica × 20 bins de ángulo) con la posición relativa del resto de puntos. Describe cómo se ve la forma "desde" ese punto.
4. **Emparejamiento:** se calcula la distancia coseno entre los descriptores de la pieza y los de la máscara, y se resuelve la asignación óptima punto a punto con el **algoritmo húngaro** (`linear_sum_assignment`).
5. **Estimación de la transformación:** con los pares emparejados se estima una transformación afín parcial (**traslación + rotación + escala uniforme**) con **RANSAC**, que descarta los emparejamientos erróneos.
6. **Warp y recorte:** la imagen se transforma al marco de referencia (464×496) y se recortan **30 px de cada borde** para eliminar las bandas negras que deja el warp. El resultado (404×436) es la entrada de PatchCore.

En cada alineación se registran el desplazamiento en píxeles, el ángulo de rotación y el factor de escala, lo que permite detectar capturas anómalas o mal posicionadas.

### Ensemble y resultado final

`AnomalyDetect.predict()` combina las salidas así:

- **Decisión:** la pieza es **anómala si al menos uno** de los cuatro clasificadores la marca como anómala (OR lógico). En inspección de calidad es preferible un falso positivo a dejar pasar una pieza defectuosa.
- **Confianza:**
  - Si es anómala, la **máxima** confianza entre los modelos que detectaron la anomalía.
  - Si es normal, la **media** de las confianzas de los cuatro modelos.
- **Mapa de calor:** el overlay generado por PatchCore.

El resultado se devuelve como un objeto `Result` (`nombre`, `isAnomaly`, `confidence`, `heatmap`).

### Imágenes de ejemplo

La carpeta [`imagenes_ejemplo/`](imagenes_ejemplo/) contiene capturas reales de la pieza (464×496) para probar el sistema:

| Normales | Anómalas |
|---|---|
| `normal1.png`, `normal2.png`, `normal18.png` | `anomaly2.png`, `anomaly17.png`, `anomaly38.png` |

| Normal | Anómala |
|---|---|
| ![Pieza normal](imagenes_ejemplo/normal1.png) | ![Pieza anómala](imagenes_ejemplo/anomaly2.png) |

Se pueden subir desde el modo manual del frontend o copiarlas en la carpeta vigilada en el modo automático.

---

## Resto del repositorio (desarrollado por el resto del grupo)

- **`backend/`**: API REST con **FastAPI** (`api/AnomalyApi.py`) que expone el detector:
  - `POST /predict`: analiza una imagen subida.
  - `POST /watch/start` · `POST /watch/stop` · `GET /watch/status` · `GET /watch/results`: **modo automático**, que con *watchdog* vigila una carpeta, analiza cada imagen nueva y la mueve a `correcta/` o `erronea/` según el resultado.
- **`project-antolin/`**: frontend en **React + Vite + Tailwind** con dos vistas: **manual** (subir una imagen y ver resultado y heatmap) y **automática** (monitorización en tiempo real de la carpeta vigilada).
- **Despliegue:** `Dockerfile` para cada parte, `docker-compose-build.yml` / `docker-compose-images.yml` y workflow de GitHub Actions (`.github/workflows/deploy_backend.yml`).
- **Configuración:** `.env` en la raíz con los puertos, los endpoints del frontend y las rutas a los pesos de los modelos.

## Estructura

```
AnomalIA/
├── backend/
│   ├── app.py                 # Punto de entrada FastAPI
│   ├── api/AnomalyApi.py      # Endpoints y modo automático (watchdog)
│   ├── services/              # AnomalyDetect (ensemble) + alineación
│   ├── models/                # Wrappers de los 5 modelos
│   ├── nets/                  # Pesos y metadatos entrenados
│   ├── schemas/               # Result y modelo Pydantic de respuesta
│   └── images/load_image.png  # Imagen de calentamiento al arrancar
├── project-antolin/           # Frontend React
├── imagenes_ejemplo/          # Imágenes de prueba
├── docker-compose-*.yml
└── .env
```

## Ejecución

### Con Docker

```bash
docker compose -f docker-compose-build.yml up --build
```

- Frontend: http://localhost:8080
- Backend: http://localhost:8000
- En modo automático, la carpeta vigilada es `watched_images/`, en la raíz del repositorio (montada en el contenedor).

### En local

**Backend** (Python 3.11 con las dependencias de `backend/requirements.txt`):

```bash
cd backend
pip install -r requirements.txt
WATCH_DIR=./watched_images uvicorn app:app --port 8000
```

`WATCH_DIR` indica la carpeta que vigila el modo automático. Si no se define, se usa `/app/watched_images`, la ruta dentro del contenedor. Al arrancar se cargan los cinco modelos y se hace una predicción de calentamiento, así que el primer arranque tarda un poco.

**Frontend** (Node 22). El `.env` está en la raíz del repositorio, así que hay que exportar las variables `VITE_*` antes de lanzar Vite:

```bash
cd project-antolin
npm ci
set -a; eval "$(grep -E '^VITE_' ../.env)"; set +a
npx vite --port 8080
```
