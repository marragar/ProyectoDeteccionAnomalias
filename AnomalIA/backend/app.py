# app.py
from api.AnomalyApi import AnomalyAPI
# import uvicorn

# Crear instancia de la API
anomaly_api = AnomalyAPI()

# Exponer la app de FastAPI
app = anomaly_api.app
# uvicorn.run(app, host="0.0.0.0", port=8001)

