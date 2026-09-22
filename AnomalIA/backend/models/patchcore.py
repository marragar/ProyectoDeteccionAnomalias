from pathlib import Path
from anomalib.engine import Engine
from anomalib.models import Patchcore as PatchcoreModel
from anomalib.data import PredictDataset
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
import io
import matplotlib.cm as cm

class Patchcore:
    def __init__(
        self,
        image_path,
        ckpt_path=None,
        image_size=(464, 500),
        device="auto",
        output_dir="./salidas_patchcore_engine",
    ):
        self.image_path = Path(image_path)
        if not self.image_path.exists():
            raise FileNotFoundError(f"Ruta de imagen no existe: {self.image_path}")

        self.ckpt_path = ckpt_path
        self.image_size = tuple(image_size)
        self.device = device
        # self.output_dir = Path(output_dir)
        # self.output_dir.mkdir(parents=True, exist_ok=True)

        self._heatmap = None
        self._pred_mask = None
        self._resized_image = None

        self._run_predict()

    def _run_predict(self):

        dataset = PredictDataset(path=self.image_path, image_size=self.image_size)
        model = PatchcoreModel()
        engine = Engine(accelerator=self.device)

        results = engine.predict(model=model, dataset=dataset, ckpt_path=self.ckpt_path)

        if not results:
            raise RuntimeError("No se obtuvieron resultados de la predicción.")

        pred = results[0]

        heatmap = np.array(pred.anomaly_map).squeeze()
        pred_mask = np.array(pred.pred_mask).squeeze()

        # Guardar en la instancia
        self._heatmap = heatmap
        self._pred_mask = pred_mask

        # Cargar imagen original y redimensionar al tamaño del heatmap (w, h)
        h, w = heatmap.shape
        img = Image.open(self.image_path).convert("RGB").resize((w, h))
        self._resized_image = img


    def getHeatmap(self) -> np.ndarray:
        if self._heatmap is None:
            raise RuntimeError("Heatmap no disponible.")
        return self._heatmap

    def getPredMask(self) -> np.ndarray:
        if self._pred_mask is None:
            raise RuntimeError("Predmask no disponible.")
        return self._pred_mask

    def getImage(self) -> np.ndarray:
        if self._resized_image is None:
            raise RuntimeError("Image no disponible.")
        return self._resized_image
    
    def get_predmask_overlay_bytes(self) -> bytes:
        """
        Devuelve PNG bytes de la imagen original con la pred_mask:
        - relleno rojo semitransparente donde mask>0.5
        - contorno rojo (borde) sobre la máscara
        """
        if self._pred_mask is None or self._resized_image is None:
            raise RuntimeError("Datos no disponibles para generar predmask.")

        mask = (self._pred_mask > 0.5).astype(np.uint8) * 255
        mask_img = Image.fromarray(mask).convert("L")

        base = self._resized_image.convert("RGBA")

        # Contorno usando FIND_EDGES sobre la máscara, colorear en rojo
        edges = mask_img.filter(ImageFilter.FIND_EDGES).point(lambda p: 255 if p > 10 else 0)
        edges_rgba = Image.new("RGBA", mask_img.size, (255, 0, 0, 0))
        edges_rgba.putalpha(edges)
        final = Image.alpha_composite(base, edges_rgba)

        buf = io.BytesIO()
        final.save(buf, format="PNG")
        return buf.getvalue()
    
    def get_heatmap_overlay_bytes(self) -> bytes:
        """
        Devuelve PNG bytes de la imagen original con heatmap (colormap 'jet') encima
        y alpha dinámico (fríos más transparentes, calientes más opacos).
        """
        hm = self._heatmap.astype(np.float32)

        #--------------------------------------------------------------
        # 1. Calcular umbral dinámico
        #--------------------------------------------------------------
        threshold = np.percentile(hm, 95)

        #--------------------------------------------------------------
        # 2. Normalización dinámica
        #--------------------------------------------------------------
        hm_norm = np.zeros_like(hm, dtype=np.float32)

        low = hm < threshold
        if np.any(low):
            low_vals = hm[low]
            low_min = low_vals.min()
            low_max = low_vals.max()
            hm_norm[low] = 0.3 * (low_vals - low_min) / (low_max - low_min + 1e-8)

        high = hm >= threshold
        if np.any(high):
            high_vals = hm[high]
            high_min = threshold
            high_max = high_vals.max()
            hm_norm[high] = 0.3 + 0.7 * (high_vals - high_min) / (high_max - high_min + 1e-8)

        #--------------------------------------------------------------
        # 3. Aplicar colormap
        #--------------------------------------------------------------
        cmap = cm.get_cmap("jet")
        colored = (cmap(hm_norm)[:, :, :3] * 255).astype(np.uint8)

        #--------------------------------------------------------------
        # 4. Calcular alpha dinámico en función del valor del heatmap
        #    - frío (0)  → alpha = 0  (totalmente transparente)
        #    - caliente (1) → alpha = 255 (totalmente opaco)
        #--------------------------------------------------------------
        alpha_min = 60
        alpha_max = 160
        gamma = 0.8

        hm_gamma = hm_norm ** gamma

        alpha = (alpha_min + hm_gamma * (alpha_max - alpha_min)).astype(np.uint8)



        # Opcional: controla cuánto se quiere que afecte (ej: escala entre 30-255)
        # alpha = (30 + hm_norm * (255 - 30)).astype(np.uint8)

        # Crear imagen RGBA combinando color + alpha dinámico
        rgba = np.dstack([colored, alpha])
        colored_img = Image.fromarray(rgba, mode="RGBA")

        # Imagen base
        base = self._resized_image.convert("RGBA")

        #--------------------------------------------------------------
        # 5. Composición con alpha del heatmap
        #--------------------------------------------------------------
        final = Image.alpha_composite(base, colored_img)

        buf = io.BytesIO()

        final.save(buf, format="PNG")
        return buf.getvalue()