# Dirección de Proyectos - Grupo 1 (Backend)

## Descripción
Backend con FastAPI que recibe imágenes de piezas industriales y devuelve si son anómalas o no, junto con un nivel de confianza.


## Estructura
app.py                  # Punto de entrada

models/Result.py        # Clase Result

schemas/ResultModel.py # Esquema Pydantic

services/AnomalyDetector.py    # Lógica IA

api/AnomalyApi.py      # Endpoints

