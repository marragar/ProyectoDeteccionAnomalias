# api/AnomalyApi.py
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import os
import cv2
import shutil
from threading import Lock
import time

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import base64
import io
import numpy as np
from PIL import Image
from logger import logger

from typing import List, Optional, Callable
from datetime import datetime
from collections import deque  # <-- cola para resultados

from services.AnomalyDetect import AnomalyDetect
from schemas.ResultModel import ResultModel
from schemas.result import Result


# -------- UTILIDAD: comprobar si es imagen --------
def _is_image_file(path: str) -> bool:
    return path.lower().endswith((".jpg", ".jpeg", ".png"))


# -------- MODELO PARA RESULTADOS DEL WATCHDOG --------
class WatchResultModel(ResultModel):
    id: int
    filename: str
    created_at: datetime


# -------- WATCHDOG HANDLER --------
class ImageFolderHandler(FileSystemEventHandler):
    """
    Manejador de eventos para watchdog: cuando se crea una imagen en la carpeta observada,
    se la pasa al detector, se notifica el resultado y se mueve la imagen
    a la carpeta correspondiente (correcta / errónea).
    """

    def __init__(
        self,
        detector: AnomalyDetect,
        on_result: Callable[[Result, str], None],
        correct_dir: str,
        error_dir: str,
    ):
        super().__init__()
        self.detector = detector
        self.on_result = on_result  # callback hacia la API para guardar el resultado
        self.correct_dir = correct_dir
        self.error_dir = error_dir
    def on_created(self, event):
            if event.is_directory:
                return
            self._process_image(event.src_path)

        # Si quisierais también procesar modificaciones, se podría activar:
    # def on_modified(self, event):
    #         if event.is_directory:
    #             return
    #         self._process_image(event.src_path)
    def _process_image(self, path: str):
        if not _is_image_file(path):
            return

        time.sleep(3)
        try:
            logger.info("[WATCHDOG] Imagen detectada: {path}")
            result = self.detector.predict(path)

            # Notificar el resultado a la API para que lo almacene
            self.on_result(result, path)

            # Decidir a qué carpeta mover la imagen
            is_anomaly = result.get_is_anomaly()
            if is_anomaly:
                dest_root = self.error_dir   # carpeta "errónea"
            else:
                dest_root = self.correct_dir  # carpeta "correcta"

            os.makedirs(dest_root, exist_ok=True)
            dest_path = os.path.join(dest_root, os.path.basename(path))

            # Mover la imagen procesada para que no se siga analizando
            try:
                shutil.move(path, dest_path)
                logger.info(f"[WATCHDOG] Imagen movida a: {dest_path}")
            except Exception as move_err:
                logger.error(f"[WATCHDOG] Error al mover {path} -> {dest_path}: {move_err}")

            logger.info(
                f"[WATCHDOG] Resultado -> "
                f"name={result.get_name()}, "
                f"isAnomaly={result.get_is_anomaly()}, "
                f"confidence={result.get_confidence()}"
            )
        except Exception as e:
            logger.error(f"[WATCHDOG] Error procesando {path}: {e}")

        


# -------- API PRINCIPAL --------
class AnomalyAPI:
    def __init__(self):
        self.app = FastAPI(title="API de Detección de Anomalías")
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        self.detector = AnomalyDetect()
        # TODO: Comprobar si existe
        self.detector.predict("./images/load_image.png")

        # Carpeta GLOBAL a observar
        self.watch_dir = os.getenv("WATCH_DIR", "/app/watched_images")
        os.makedirs(self.watch_dir, exist_ok=True)

        # Carpetas para clasificar imágenes procesadas
        self.correct_dir = "correcta"
        self.error_dir = "erronea"
        os.makedirs(self.correct_dir, exist_ok=True)
        os.makedirs(self.error_dir, exist_ok=True)

        # Watchdog
        self.observer: Observer | None = None
        self.observer_lock = Lock()

        # Cola de resultados generados por watchdog (modo automático)
        self.watch_results = deque()
        self.watch_results_lock = Lock()
        self._watch_result_id = 0

        self._add_routes()

        # ---------- Almacenamiento interno de resultados de watchdog ----------
    def _store_watch_result(self, result: Result, image_path: str):

        heatmap_b64 = None
        try:
            heatmap = result.get_heatmap()
            if heatmap is not None:
                buf = io.BytesIO()
                Image.fromarray(heatmap).save(buf, format="PNG")
                heatmap_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        except:
            pass

        with self.watch_results_lock:
            self._watch_result_id += 1

            self.watch_results.clear()
            self.watch_results.append(
                {
                    "id": self._watch_result_id,
                    "filename": os.path.basename(image_path),
                    "name": result.get_name(),
                    "isAnomaly": result.get_is_anomaly(),
                    "confidence": result.get_confidence(),
                    "created_at": datetime.utcnow(),
                    "heatmap": heatmap_b64,
                }
            )

    def _add_routes(self):
        @self.app.get("/")
        def root():
            return {
                "message": "API de detección de anomalías lista",
                "watch_folder": os.path.abspath(self.watch_dir),
                "correct_folder": os.path.abspath(self.correct_dir),
                "error_folder": os.path.abspath(self.error_dir),
            }

        # ---------- MODO 1: subir y analizar una imagen ----------
        @self.app.post("/predict", response_model=ResultModel)
        async def predict(file: UploadFile = File(...)):
            try:
                if not file.filename:
                    raise HTTPException(status_code=400, detail="No se ha subido ningún archivo.")

                if not _is_image_file(file.filename):
                    raise HTTPException(
                        status_code=415,
                        detail="Formato de archivo no soportado. Usa .jpg, .jpeg o .png",
                    )

                os.makedirs("temp", exist_ok=True)
                temp_path = os.path.join("temp", file.filename)

                with open(temp_path, "wb") as buffer:
                    shutil.copyfileobj(file.file, buffer)

                try:
                    result = self.detector.predict(temp_path)
                except ValueError as ve:
                    raise HTTPException(status_code=422, detail=f"Error en el detector: {ve}")
                except Exception as e:
                    raise HTTPException(status_code=500, detail=f"Error interno del detector: {e}")
                finally:
                    # Aseguramos borrar el archivo temporal incluso si hay error en el detector
                    try:
                        if os.path.exists(temp_path):
                            os.remove(temp_path)
                    except Exception:
                        pass

                # Generar heatmap en base64
                heatmap = result.get_heatmap()
                buf = io.BytesIO()
                Image.fromarray(heatmap).save(buf, format="PNG")

                return ResultModel(
                    name=result.get_name(),
                    isAnomaly=result.get_is_anomaly(),
                    confidence=result.get_confidence(),
                    heatmap=base64.b64encode(buf.getvalue()).decode("ascii"),
                )

            except HTTPException:
                raise
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Error inesperado: {e}")

        # ---------- MODO 2: observar carpeta global con watchdog ----------

        @self.app.post("/watch/start")
        def start_watching():
            """
            Inicia la observación de la carpeta global `self.watch_dir`.
            """
            with self.observer_lock:
                if self.observer is not None and self.observer.is_alive():
                    raise HTTPException(
                        status_code=400,
                        detail="Ya hay una observación activa sobre la carpeta."
                    )

                event_handler = ImageFolderHandler(
                    self.detector,
                    self._store_watch_result,  # callback para guardar resultados
                    self.correct_dir,
                    self.error_dir,
                )
                observer = Observer()
                observer.schedule(event_handler, self.watch_dir, recursive=False)
                observer.daemon = True
                observer.start()

                self.observer = observer

            return {
                "message": "Observación iniciada",
                "folder": os.path.abspath(self.watch_dir),
            }

        @self.app.post("/watch/stop")
        def stop_watching():
            """
            Detiene la observación de la carpeta si está activa.
            """
            with self.observer_lock:
                if self.observer is None or not self.observer.is_alive():
                    raise HTTPException(
                        status_code=400,
                        detail="No hay ninguna observación activa que detener."
                    )

                self.observer.stop()
                self.observer.join(timeout=5)
                self.observer = None

            return {"message": "Observación detenida"}

        @self.app.get("/watch/status")
        def watch_status():
            """
            Devuelve si watchdog está activo o no.
            """
            active = self.observer is not None and self.observer.is_alive()
            return {
                "watching": active,
                "folder": os.path.abspath(self.watch_dir),
            }
               
        # ---------- Resultados del modo automático (watchdog) ----------
        # MODO "cola": cada llamada consume el resultado y lo elimina de la cola

        @self.app.get("/watch/results", response_model=List[WatchResultModel])
        def get_watch_results():
            """
            Devuelve y CONSUME el último resultado generado por watchdog.

            Siempre devolverá:
            - [] si no hay resultado pendiente
            - [resultado] si hay uno

            El resultado que se devuelve se elimina de la cola, así que
            no volverá a aparecer en llamadas posteriores.
            """
            results: List[WatchResultModel] = []

            with self.watch_results_lock:
                if self.watch_results:
                    r = self.watch_results.popleft()
                    results.append(
                        WatchResultModel(
                            id=r["id"],
                            filename=r["filename"],
                            name=r["name"],
                            isAnomaly=r["isAnomaly"],
                            confidence=r["confidence"],
                            created_at=r["created_at"],
                            heatmap=r["heatmap"],
                        )
                    )

            return results

