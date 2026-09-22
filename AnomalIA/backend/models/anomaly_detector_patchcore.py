"""
Servicio Simplificado de Detección de Anomalías usando Anomalib
Autor: mramog04
Fecha: 2025-11-17
Versión: Corregida - Usa Engine de Anomalib
"""

from anomalib.models import Patchcore as PatchcoreModel
from anomalib.data import PredictDataset
from anomalib.engine import Engine
import torch
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Optional, Tuple, List
import logging
import matplotlib.pyplot as plt
from tqdm import tqdm
import json
import os

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

WEIGHTS_PATH = os.getenv('PATCHCORE_PATH_PESOS', 'nets/patchcore_model.ckpt')


class AnomalyDetectorPatchCore:
    """
    Detector simplificado de anomalías con Patchcore.
    Solo retorna heatmap y detección de anomalía.
    """
    
    def __init__(
        self, 
        checkpoint_path: str = WEIGHTS_PATH,
        device: str = "auto",
        image_size: tuple = (436, 404)
    ):
        """
        Inicializa el detector de anomalías.
        
        Args:
            checkpoint_path: Ruta al archivo .ckpt (default: "model.ckpt")
            device: 'cuda', 'cpu' o 'auto' (selección automática)
            image_size: Tamaño de imagen para el modelo (width, height)
        """
        self.checkpoint_path = checkpoint_path
        self.device = self._setup_device(device)
        self.image_size = image_size
        self.model = None
        self.threshold = None
        
        self._load_model()
        logger.info(f"✅ Detector inicializado correctamente")
    
    def _setup_device(self, device: str) -> str:
        """Configura el dispositivo de cómputo."""
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"🖥️  Usando dispositivo: {device.upper()}")
        return device
    
    def _load_model(self):
        """Carga el modelo usando la API de Anomalib."""
        try:
            logger.info(f"🔄 Cargando modelo desde: {self.checkpoint_path}")
            
            # Instanciar modelo correctamente
            self.model = PatchcoreModel()
            
            # El threshold se establecerá después de la primera predicción
            self.threshold = 0.5  # Default temporal
            
            logger.info(f"✅ Modelo cargado correctamente")
            
        except Exception as e:
            logger.error(f"❌ Error cargando modelo: {e}")
            raise
    
    def detect(self, image_path: str, return_overlay: bool = False, alpha: float = 0.6) -> Dict:
        """
        Detecta anomalías en una imagen.
        
        Args:
            image_path: Ruta a la imagen a analizar
            return_overlay: Si True, devuelve el heatmap superpuesto sobre la imagen original
            alpha: Transparencia del overlay (solo si return_overlay es True)
            
        Returns:
            Diccionario con:
                - is_anomaly: Boolean indicando si es anomalía
                - anomaly_score: Score de anomalía (0-1)
                - heatmap: Mapa de calor como numpy array (0-255)
                - anomaly_map: Mapa de anomalías normalizado (0-1)
                - pred_mask: Máscara de predicción binaria
                - image_path: Ruta de la imagen analizada
                - overlay: Heatmap superpuesto sobre la imagen original (si return_overlay es True)
        """
        try:
            # ✅ Crear dataset con preprocessing correcto
            dataset = PredictDataset(
                path=image_path, 
                image_size=self.image_size
            )
            
            # ✅ Usar Engine para predicción
            engine = Engine(accelerator=self.device)
            results = engine.predict(
                model=self.model, 
                dataset=dataset, 
                ckpt_path=self.checkpoint_path
            )
            
            if not results:
                raise RuntimeError("No se obtuvieron resultados de la predicción")
            
            pred = results[0]
            
            # ✅ Extraer datos correctamente
            anomaly_score = float(pred.pred_score)
            anomaly_map = np.array(pred.anomaly_map).squeeze()
            pred_label = int(pred.pred_label)
            pred_mask = np.array(pred.pred_mask).squeeze() if hasattr(pred, 'pred_mask') else None
            
            # ✅ Normalización dinámica por percentiles (como patchcore_model.py)
            threshold_percentile = np.percentile(anomaly_map, 95)
            anomaly_map_normalized = np.zeros_like(anomaly_map, dtype=np.float32)
            
            # Parte baja (fondo normal) -> 0 a 0.3
            low = anomaly_map < threshold_percentile
            if np.any(low):
                low_vals = anomaly_map[low]
                low_min, low_max = low_vals.min(), low_vals.max()
                if low_max > low_min:
                    anomaly_map_normalized[low] = 0.3 * (low_vals - low_min) / (low_max - low_min + 1e-8)
            
            # Parte alta (anomalías) -> 0.3 a 1.0
            high = anomaly_map >= threshold_percentile
            if np.any(high):
                high_vals = anomaly_map[high]
                high_min, high_max = threshold_percentile, high_vals.max()
                if high_max > high_min:
                    anomaly_map_normalized[high] = 0.3 + 0.7 * (high_vals - high_min) / (high_max - high_min + 1e-8)
            
            # Crear heatmap visual (0-255)
            heatmap = ((1.0 - anomaly_map_normalized) * 255).astype(np.uint8)
            
            # Determinar si es anomalía
            is_anomaly = bool(pred_label == 1) or (anomaly_score > self.threshold)
            
            result = {
                'is_anomaly': bool(is_anomaly),
                'anomaly_score': float(anomaly_score),
                'pred_label': int(pred_label),
                'heatmap': heatmap,                          # 0-255 para visualización
                'anomaly_map': anomaly_map_normalized,       # 0-1 normalizado
                'pred_mask': pred_mask,                      # Máscara binaria (si existe)
                'image_path': image_path
            }
            
            # Si se solicita el overlay, generarlo
            if return_overlay:
                image = cv2.imread(image_path)
                if image is None:
                    raise ValueError(f"No se pudo leer la imagen: {image_path}")
                
                # Redimensionar heatmap al tamaño de la imagen original
                heatmap_resized = cv2.resize(heatmap, (image.shape[1], image.shape[0]))
                heatmap_colored = cv2.applyColorMap(heatmap_resized, cv2.COLORMAP_JET)
                
                # Mezclar con la imagen original
                overlay = cv2.addWeighted(image, 1 - alpha, heatmap_colored, alpha, 0)

                result['overlay'] = overlay
            
            status = "🔴 ANOMALÍA" if is_anomaly else "🟢 NORMAL"
            logger.info(f"{status} | Score: {anomaly_score:.4f} | Label: {pred_label} | {Path(image_path).name}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Error detectando anomalía en {image_path}: {e}")
            import traceback
            traceback.print_exc()
            raise
        
    def detect_with_overlay(
        self, 
        image_path: str,
        alpha: float = 0.6,
        colormap: int = cv2.COLORMAP_JET
    ) -> Tuple[dict, np.ndarray]:
        """
        Detecta anomalías y genera imagen con overlay del heatmap.
        """
        # Detecta normalmente
        result = self.detect(image_path)
        
        # Lee imagen original
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"No se pudo leer la imagen: {image_path}")
        
        # Redimensiona heatmap al tamaño de la imagen original
        heatmap_resized = cv2.resize(result['heatmap'], (image.shape[1], image.shape[0]))
        heatmap_colored = cv2.applyColorMap(heatmap_resized, colormap)
        
        # Mezcla con la imagen original
        overlay = cv2.addWeighted(image, 1 - alpha, heatmap_colored, alpha, 0)
        
        return result, overlay
    
    def detect_and_save(
        self, 
        image_path: str, 
        output_path: Optional[str] = None,
        colormap: int = cv2.COLORMAP_JET
    ) -> Dict:
        """
        Detecta anomalías y guarda el heatmap automáticamente.
        
        Args:
            image_path: Ruta a la imagen
            output_path: Ruta para guardar heatmap (None = auto)
            colormap: Mapa de color de OpenCV (default: COLORMAP_JET)
            
        Returns:
            Diccionario con resultados de detección
        """
        # Detectar
        result = self.detect(image_path)
        
        # Generar nombre automático si no se especifica
        if output_path is None:
            filename = Path(image_path).stem
            output_path = f"{filename}_heatmap.png"
        
        # Aplicar colormap al heatmap
        heatmap_colored = cv2.applyColorMap(result['heatmap'], colormap)
        
        # Guardar
        cv2.imwrite(output_path, heatmap_colored)
        logger.info(f"💾 Heatmap guardado: {output_path}")
        
        result['heatmap_path'] = output_path
        
        return result
    
    def detect_with_contour(
        self,
        image_path: str,
        contour_color: Tuple[int, int, int] = (255, 0, 0),  # RGB: Rojo
        contour_thickness: int = 2,
        threshold_percentile: int = 95,
        draw_cross: bool = True
    ) -> Tuple[Dict, np.ndarray]:
        """
        🆕 Detecta anomalías y dibuja SOLO el contorno (estilo modelos antiguos).
        
        Args:
            image_path: Ruta a la imagen
            contour_color: Color del contorno en RGB (default: rojo)
            contour_thickness: Grosor del contorno
            threshold_percentile: Percentil para crear máscara binaria (95 = top 5%)
            draw_cross: Dibujar cruz en el punto más caliente
            
        Returns:
            Tupla (resultado_detección, imagen_con_contorno)
        """
        # Detectar
        result = self.detect(image_path)
        
        # Leer imagen original
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"No se pudo leer la imagen: {image_path}")
        
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Obtener anomaly_map normalizado
        anomaly_map = result['anomaly_map']
        
        # Redimensionar al tamaño de la imagen
        anomaly_map_resized = cv2.resize(
            anomaly_map,
            (image.shape[1], image.shape[0]),
            interpolation=cv2.INTER_LINEAR
        )
        
        # Crear máscara binaria usando percentil
        threshold_value = np.percentile(anomaly_map_resized, threshold_percentile)
        binary_mask = (anomaly_map_resized >= threshold_value).astype(np.uint8)
        
        # Encontrar contornos
        contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Dibujar contornos en la imagen
        result_image = image_rgb.copy()
        cv2.drawContours(result_image, contours, -1, contour_color, contour_thickness)
        
        # Dibujar cruz en el punto más caliente (opcional)
        if draw_cross and len(contours) > 0:
            # Encontrar el punto más caliente dentro del contorno más grande
            if contours:
                largest_contour = max(contours, key=cv2.contourArea)
                
                # Crear máscara solo del contorno más grande
                mask_largest = np.zeros_like(anomaly_map_resized)
                cv2.drawContours(mask_largest, [largest_contour], -1, 1, -1)
                
                # Encontrar punto más caliente dentro de este contorno
                masked_anomaly = anomaly_map_resized.copy()
                masked_anomaly[mask_largest == 0] = 0
                
                if masked_anomaly.max() > 0:
                    max_pos = np.unravel_index(np.argmax(masked_anomaly), masked_anomaly.shape)
                    hotspot_point = (max_pos[1], max_pos[0])  # (x, y) para OpenCV
                    
                    # Dibujar cruz
                    cross_size = 10
                    cv2.circle(result_image, hotspot_point, 3, contour_color, -1)
                    cv2.line(result_image,
                            (hotspot_point[0] - cross_size, hotspot_point[1]),
                            (hotspot_point[0] + cross_size, hotspot_point[1]),
                            contour_color, 2)
                    cv2.line(result_image,
                            (hotspot_point[0], hotspot_point[1] - cross_size),
                            (hotspot_point[0], hotspot_point[1] + cross_size),
                            contour_color, 2)
        
        logger.info(f"   🔴 {len(contours)} contorno(s) dibujado(s)")
        
        return result, result_image
    
    def detect_with_mask(
        self,
        image_path: str,
        mask_color: Tuple[int, int, int] = (255, 0, 0),
        mask_alpha: float = 0.5
    ) -> Tuple[Dict, np.ndarray]:
        """
        Detecta anomalías y genera imagen con máscara de predicción.
        
        Args:
            image_path: Ruta a la imagen
            mask_color: Color de la máscara en RGB (default: rojo)
            mask_alpha: Transparencia de la máscara
            
        Returns:
            Tupla (resultado_detección, imagen_con_máscara)
        """
        # Detectar
        result = self.detect(image_path)
        
        # Leer imagen original
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"No se pudo leer la imagen: {image_path}")
        
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Si hay máscara de predicción, usarla
        if result['pred_mask'] is not None:
            pred_mask = result['pred_mask']
            
            # Redimensionar máscara al tamaño de la imagen
            mask_resized = cv2.resize(
                pred_mask.astype(np.uint8),
                (image.shape[1], image.shape[0]),
                interpolation=cv2.INTER_NEAREST
            )
            
            # Crear overlay de máscara
            mask_overlay = np.zeros_like(image)
            mask_overlay[mask_resized > 0] = mask_color
            
            # Combinar con imagen original
            result_image = cv2.addWeighted(image, 1 - mask_alpha, mask_overlay, mask_alpha, 0)
            
            # Dibujar contorno de la máscara
            contours, _ = cv2.findContours(mask_resized, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(result_image, contours, -1, mask_color, 2)
            
        else:
            # Si no hay máscara, usar heatmap como fallback
            logger.warning("⚠️  No hay pred_mask disponible, usando heatmap")
            _, result_image = self.detect_with_overlay(image_path, alpha=mask_alpha)
        
        return result, result_image
    
    def save_overlay(
        self,
        image_path: str,
        output_path: Optional[str] = None,
        alpha: float = 0.6,
        colormap: int = cv2.COLORMAP_JET,
        add_text: bool = True
    ) -> Dict:
        """
        Genera y guarda imagen con overlay del heatmap.
        
        Args:
            image_path: Ruta a la imagen
            output_path: Ruta de salida (None = auto)
            alpha: Transparencia del overlay
            colormap: Mapa de color
            add_text: Agregar texto con resultado
            
        Returns:
            Diccionario con resultados
        """
        # Detectar y generar overlay
        result, overlay = self.detect_with_overlay(image_path, alpha, colormap)
        
        # Agregar texto si se solicita
        if add_text:
            status_text = "ANOMALIA" if result['is_anomaly'] else "NORMAL"
            color = (0, 0, 255) if result['is_anomaly'] else (0, 255, 0)
            score_text = f"Score: {result['anomaly_score']:.4f}"
            
            # Agregar texto
            cv2.putText(
                overlay, status_text, (10, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3
            )
            cv2.putText(
                overlay, score_text, (10, 80),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2
            )
        
        # Generar nombre automático
        if output_path is None:
            filename = Path(image_path).stem
            output_path = f"{filename}_overlay.png"
        
        # Guardar
        cv2.imwrite(output_path, overlay)
        logger.info(f"💾 Overlay guardado: {output_path}")
        
        result['overlay_path'] = output_path
        
        return result
    
    def visualize_results(
        self,
        image_path: str,
        save_path: Optional[str] = None,
        show: bool = True
    ):
        """
        Visualiza resultados como en la documentación de Anomalib:
        [Image] [Image + Anomaly Map] [Image + Pred Mask]
        
        Args:
            image_path: Ruta a la imagen
            save_path: Ruta para guardar (None = solo mostrar)
            show: Mostrar ventana
        """
        
        # Detectar
        result = self.detect(image_path)
        
        # Leer imagen original
        image = cv2.imread(image_path)
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Crear figura con 3 columnas
        fig, axes = plt.subplots(1, 3, figsize=(18, 6))
        
        # 1. Imagen original
        axes[0].imshow(image_rgb)
        axes[0].set_title("Image", fontsize=14, fontweight='bold')
        axes[0].axis('off')
        
        # 2. Image + Anomaly Map
        _, overlay = self.detect_with_overlay(image_path, alpha=0.6)
        overlay_rgb = cv2.cvtColor(overlay, cv2.COLOR_BGR2RGB)
        axes[1].imshow(overlay_rgb)
        axes[1].set_title("Image + Anomaly Map", fontsize=14, fontweight='bold')
        axes[1].axis('off')
        
        # 3. Image + Pred Mask (SOLO CONTORNO)
        _, contoured = self.detect_with_contour(
            image_path,
            contour_color=(255, 0, 0),  # Rojo en RGB
            contour_thickness=2,
            threshold_percentile=95,
            draw_cross=True
        )
        axes[2].imshow(contoured)
        axes[2].set_title("Image + Pred Mask", fontsize=14, fontweight='bold')
        axes[2].axis('off')
        
        # Título general
        status = "🔴 ANOMALY" if result['is_anomaly'] else "🟢 NORMAL"
        score = result['anomaly_score']
        fig.suptitle(f"{status} | Score: {score:.4f}", fontsize=16, fontweight='bold')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            logger.info(f"💾 Visualización guardada: {save_path}")
        
        if show:
            plt.show()
        else:
            plt.close()
    
    def get_heatmap_colored(
        self, 
        heatmap: np.ndarray, 
        colormap: int = cv2.COLORMAP_JET
    ) -> np.ndarray:
        """
        Convierte heatmap a imagen coloreada.
        
        Args:
            heatmap: Array numpy del heatmap (0-255)
            colormap: Mapa de color de OpenCV
            
        Returns:
            Imagen coloreada BGR
        """
        return cv2.applyColorMap(heatmap, colormap)
    
    def process_folder(
        self,
        input_folder: str,
        output_folder: str,
        save_original: bool = True,
        save_heatmap: bool = True,
        save_overlay: bool = True,
        save_contour: bool = True,
        save_visualization: bool = True,
        save_summary: bool = True,
        extensions: List[str] = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff']
    ) -> Dict:
        """
        🆕 Procesa todas las imágenes de una carpeta y guarda los resultados.
        
        Args:
            input_folder: Carpeta con imágenes a procesar
            output_folder: Carpeta donde guardar resultados
            save_original: Copiar imagen original
            save_heatmap: Guardar heatmap coloreado
            save_overlay: Guardar imagen con overlay
            save_contour: Guardar imagen con contornos
            save_visualization: Guardar visualización completa (3 columnas)
            save_summary: Guardar resumen JSON con todos los resultados
            extensions: Extensiones de imagen válidas
            
        Returns:
            Diccionario con estadísticas del procesamiento
        """
        input_path = Path(input_folder)
        output_path = Path(output_folder)
        
        if not input_path.exists():
            raise FileNotFoundError(f"Carpeta de entrada no existe: {input_folder}")
        
        # Crear estructura de carpetas
        output_path.mkdir(parents=True, exist_ok=True)
        
        if save_original:
            (output_path / "originals").mkdir(exist_ok=True)
        if save_heatmap:
            (output_path / "heatmaps").mkdir(exist_ok=True)
        if save_overlay:
            (output_path / "overlays").mkdir(exist_ok=True)
        if save_contour:
            (output_path / "contours").mkdir(exist_ok=True)
        if save_visualization:
            (output_path / "visualizations").mkdir(exist_ok=True)
        
        # Buscar todas las imágenes
        image_files = []
        for ext in extensions:
            image_files.extend(input_path.glob(f"*{ext}"))
            image_files.extend(input_path.glob(f"*{ext.upper()}"))
        
        if not image_files:
            logger.warning(f"⚠️  No se encontraron imágenes en {input_folder}")
            return {'total': 0, 'processed': 0, 'anomalies': 0, 'normal': 0}
        
        logger.info(f"📁 Procesando {len(image_files)} imágenes de {input_folder}")
        logger.info(f"💾 Guardando resultados en {output_folder}")
        
        # Procesar cada imagen
        results_summary = []
        anomaly_count = 0
        normal_count = 0
        
        for img_path in tqdm(image_files, desc="Procesando imágenes"):
            try:
                filename = img_path.stem
                
                # Detectar anomalías
                result = self.detect(str(img_path))
                
                # Contar anomalías
                if result['is_anomaly']:
                    anomaly_count += 1
                else:
                    normal_count += 1
                
                # Copiar imagen original
                if save_original:
                    import shutil
                    shutil.copy(
                        str(img_path),
                        str(output_path / "originals" / img_path.name)
                    )
                
                # Guardar heatmap coloreado
                if save_heatmap:
                    heatmap_colored = cv2.applyColorMap(result['heatmap'], cv2.COLORMAP_JET)
                    cv2.imwrite(
                        str(output_path / "heatmaps" / f"{filename}_heatmap.png"),
                        heatmap_colored
                    )
                
                # Guardar overlay
                if save_overlay:
                    _, overlay = self.detect_with_overlay(str(img_path))
                    cv2.imwrite(
                        str(output_path / "overlays" / f"{filename}_overlay.png"),
                        overlay
                    )
                
                # Guardar contornos
                if save_contour:
                    _, contoured = self.detect_with_contour(str(img_path))
                    contoured_bgr = cv2.cvtColor(contoured, cv2.COLOR_RGB2BGR)
                    cv2.imwrite(
                        str(output_path / "contours" / f"{filename}_contour.png"),
                        contoured_bgr
                    )
                
                # Guardar visualización completa
                if save_visualization:
                    self.visualize_results(
                        str(img_path),
                        save_path=str(output_path / "visualizations" / f"{filename}_viz.png"),
                        show=False
                    )
                
                # Agregar a resumen
                results_summary.append({
                    'filename': img_path.name,
                    'is_anomaly': result['is_anomaly'],
                    'anomaly_score': result['anomaly_score'],
                    'pred_label': result['pred_label']
                })
                
            except Exception as e:
                logger.error(f"❌ Error procesando {img_path.name}: {e}")
                continue
        
        # Guardar resumen JSON
        if save_summary:
            summary = {
                'total_images': len(image_files),
                'processed': len(results_summary),
                'anomalies': anomaly_count,
                'normal': normal_count,
                'results': results_summary
            }
            
            with open(output_path / "summary.json", 'w') as f:
                json.dump(summary, f, indent=2)
            
            logger.info(f"💾 Resumen guardado en {output_path / 'summary.json'}")
        
        # Estadísticas finales
        stats = {
            'total': len(image_files),
            'processed': len(results_summary),
            'anomalies': anomaly_count,
            'normal': normal_count,
            'output_folder': str(output_path)
        }
        
        logger.info(f"\n{'='*60}")
        logger.info(f"✅ Procesamiento completado")
        logger.info(f"   Total imágenes: {stats['total']}")
        logger.info(f"   Procesadas: {stats['processed']}")
        logger.info(f"   🔴 Anomalías: {stats['anomalies']}")
        logger.info(f"   🟢 Normales: {stats['normal']}")
        logger.info(f"{'='*60}\n")
        
        return stats


# ============================================================================
# FUNCIONES DE CONVENIENCIA
# ============================================================================

def quick_detect(image_path: str, model_path: str = "model.ckpt") -> Dict:
    """
    Detección rápida sin instanciar clase.
    
    Args:
        image_path: Ruta a la imagen
        model_path: Ruta al modelo
        
    Returns:
        Diccionario con resultados
    """
    detector = AnomalyDetectorPatchCore(checkpoint_path=model_path)
    return detector.detect(image_path)


def quick_visualize(image_path: str, model_path: str = "model.ckpt"):
    """
    Visualización rápida estilo Anomalib.
    
    Args:
        image_path: Ruta a la imagen
        model_path: Ruta al modelo
    """
    detector = AnomalyDetectorPatchCore(checkpoint_path=model_path)
    detector.visualize_results(image_path)


def process_folder_quick(input_folder: str, output_folder: str, model_path: str = "model.ckpt"):
    """
    🆕 Procesa una carpeta completa de forma rápida.
    
    Args:
        input_folder: Carpeta con imágenes
        output_folder: Carpeta de salida
        model_path: Ruta al modelo
    """
    detector = AnomalyDetectorPatchCore(checkpoint_path=model_path)
    return detector.process_folder(input_folder, output_folder)


# ============================================================================
# EJEMPLO DE USO
# ============================================================================

if __name__ == "__main__":
    """
    Ejemplos de uso del detector corregido
    """
    
    # Inicializar detector
    detector = AnomalyDetectorPatchCore()
    
    # ============================================================================
    # 🆕 PROCESAMIENTO DE CARPETA COMPLETA
    # ============================================================================
    print("\n" + "="*60)
    print("🚀 PROCESAMIENTO DE CARPETA COMPLETA")
    print("="*60)
    
    # Configurar rutas
    input_folder = "/home/marco/Escritorio/DataSetCompleto/FullDataset"
    output_folder = "/home/marco/Escritorio/NewProto/resultados"
    
    # Procesar toda la carpeta
    stats = detector.process_folder(
        input_folder=input_folder,
        output_folder=output_folder,
        save_original=True,
        save_heatmap=True,
        save_overlay=True,
        save_contour=True,
        save_visualization=True,
        save_summary=True
    )
    
    print(f"\n✅ Procesamiento completado:")
    print(f"   📊 Total: {stats['total']} imágenes")
    print(f"   ✔️  Procesadas: {stats['processed']}")
    print(f"   🔴 Anomalías: {stats['anomalies']}")
    print(f"   🟢 Normales: {stats['normal']}")
    print(f"   📁 Resultados en: {stats['output_folder']}")
    
    # ============================================================================
    # EJEMPLOS INDIVIDUALES (OPCIONALES)
    # ============================================================================
    
    # Ejemplo 1: Detección simple
    # print("\n" + "="*60)
    # print("EJEMPLO 1: Detección Simple")
    # print("="*60)
    # result = detector.detect("/home/marco/Escritorio/NewProto/anomaly1.png")
    # print(f"¿Es anomalía?: {result['is_anomaly']}")
    # print(f"Score: {result['anomaly_score']:.4f}")
    # print(f"Label: {result['pred_label']}")
    # print(f"Tiene pred_mask: {result['pred_mask'] is not None}")
    
    # # Ejemplo 2: Visualización estilo Anomalib
    # print("\n" + "="*60)
    # print("EJEMPLO 2: Visualización Completa")
    # print("="*60)
    # detector.visualize_results("/home/marco/Escritorio/NewProto/anomaly1.png")
    
    # # Ejemplo 3: Guardar resultados
    # print("\n" + "="*60)
    # print("EJEMPLO 3: Guardar Visualización")
    # print("="*60)
    # detector.visualize_results(
    #     "/home/marco/Escritorio/NewProto/anomaly1.png",
    #     save_path="resultado_completo.png",
    #     show=False
    # )