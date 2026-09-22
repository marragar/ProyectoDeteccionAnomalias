import os
import numpy as np
import cv2
import matplotlib.pyplot as plt
import argparse

from logger import logger
from models.anomaly_detector_densenet201 import AnomalyDetectorDenseNet201
from models.anomaly_detector_resnet50v2 import AnomalyDetectorResNet50V2
from models.anomaly_detector_resnet101v2 import AnomalyDetectorResNet101V2
from models.anomaly_detector_resnet152v2 import AnomalyDetectorResNet152V2
from models.anomaly_detector_patchcore import AnomalyDetectorPatchCore 
from .piece_aliner import ShapeContextAligner

from schemas.result import Result  # Asegúrate que la clase Result esté implementada como la definiste

# --- CONTROL GLOBAL DE ALINEADO ---
APPLY_ALIGNMENT = False  # Pon a False si no quieres aplicar alineado
SAVE_HEATMAP_IMG = False

# --- UMBRALES PARA EVITAR ALINEACIÓN INNECESARIA ---
ROTATION_THRESHOLD_DEGREES = 1.2  # Menos de 2 grados
SCALE_THRESHOLD = 0.4         # Menos de 3% diferencia de escala

# Carpeta donde se guardarán los heatmaps generados por PatchCore (en modo carpeta)
HEATMAP_OUTPUT_DIR = "patchcore_heatmaps"


class AnomalyDetect:
    def __init__(self):
        self.models = [
            AnomalyDetectorDenseNet201(),
            AnomalyDetectorResNet50V2(),
            AnomalyDetectorResNet101V2(),
            AnomalyDetectorResNet152V2(),
            AnomalyDetectorPatchCore(),
        ]
        self.model_names = [
            "DenseNet201",
            "ResNet50V2",
            "ResNet101V2",
            "ResNet152V2",
            "PatchCore"
        ]
        logger.info("🏗️ Inicializando ShapeContextAligner...")
        self.aligner = ShapeContextAligner()
        logger.info("✅ Shape context aligner preparado.")

    def predict(self, img_path) -> Result:
        if not os.path.isfile(img_path):
            logger.error(f"❌ No se encontró la imagen '{img_path}'")
            return None

        origin_path = img_path

    
        img_pred = cv2.imread(img_path)
        temp_path = "_temp_used_for_pred.png"
        cv2.imwrite(temp_path, img_pred)

        logger.info("🔬 Prediciendo con todos los modelos...")
        results = []
        patchcore_heatmap_np = None  # Guardará el heatmap np.array de PatchCore
        for i, model in enumerate(self.models):
            if self.model_names[i] == "PatchCore":
                temp_path_patch = "_temp_used_for_pred_patch.png"
                
                try:
                    # Paso 1: Alinear y recortar (464×496 → 436×404)
                    _, img_cropped, metrics = self.aligner.align_and_capture(
                        img_path, 
                        show_steps=False,
                        crop_margin=30
                    )
                    
                    # Paso 2: Redimensionar a 224×224 (tamaño de entrenamiento)
                    # img_final = cv2.resize(img_cropped, (224, 224), interpolation=cv2.INTER_LINEAR)
                    
                    logger.info(f"[PatchCore] Imagen procesada: {img_cropped.shape} → ")
                    
                except Exception as e:
                    """ logger.error(f"⚠️ Error en alineación: {e}. Usando redimensión directa.")
                    img_original = cv2.imread(img_path)
                    img_final = cv2.resize(img_original, (224, 224), interpolation=cv2.INTER_LINEAR) """
                
                # Guardar temporal
                cv2.imwrite(temp_path_patch, img_cropped)
                
                # Detectar con PatchCore
                val = model.detect(temp_path_patch, return_overlay=True)
                patchcore_new_hetmap = val.get("overlay", None)
                
                
                # Guardar heatmap
                if SAVE_HEATMAP_IMG:
                    os.makedirs(HEATMAP_OUTPUT_DIR, exist_ok=True)
                    base_name = os.path.splitext(os.path.basename(origin_path))[0]
                    heatmap_filename = os.path.join(HEATMAP_OUTPUT_DIR, f"{base_name}_patchcore_heatmap.png")
                    cv2.imwrite(heatmap_filename, patchcore_new_hetmap)
                    logger.info(f"💾 Heatmap guardado: {heatmap_filename}")
                
                logger.info(f"[PatchCore] ✅ Heatmap generado")
                
                # Limpiar
                if os.path.exists(temp_path_patch):
                    os.remove(temp_path_patch)
            else:
                result = model.predict(temp_path)
                results.append(result)
                logger.info(f"[{self.model_names[i]}]    Clase: {result.get_name()}, "
                      f"Anomaly: {result.get_is_anomaly()}, "
                      f"Confianza: {result.get_confidence():.3f}")
        os.remove(temp_path)

        # Ensemble logic (solo sobre results de los modelos que SÍ deciden anomalía)
        ensemble_anomaly = any(r.get_is_anomaly() for r in results)
        if ensemble_anomaly:
            anomaly_confidences = [r.get_confidence() for r in results if r.get_is_anomaly()]
            ensemble_confidence = max(anomaly_confidences) if anomaly_confidences else 0.0
        else:
            ensemble_confidence = sum(r.get_confidence() for r in results) / len(results) if results else 0.0

        # PatchCore sigue siendo heatmap, NO afecta la decisión
        ensemble_result = Result(
            name=os.path.basename(origin_path),
            isAnomaly=ensemble_anomaly,
            confidence=ensemble_confidence,
            heatmap=patchcore_new_hetmap  # Ejemplo: asigna el heatmap sólo de PatchCore
        )

        logger.info("==================================================")
        if ensemble_anomaly:
            logger.info("🔴 ENSEMBLE: ANOMALÍA DETECTADA por al menos un modelo.")
        else:
            logger.info("🟢 ENSEMBLE: Normal (ningún modelo detecta anomalía).")
        logger.info(f"➡️ Resultado ENSEMBLE: {ensemble_result.str()}")
        logger.info("==================================================")
        return ensemble_result