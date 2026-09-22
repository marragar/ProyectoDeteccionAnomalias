import cv2
import numpy as np
import matplotlib.pyplot as plt
from scipy.spatial.distance import cdist
from scipy.optimize import linear_sum_assignment
from logger import logger
# --- PARÁMETROS DE AJUSTE DEL ALGORITMO (DEBEN SER IGUALES AL ENTRENAMIENTO) ---
N_SAMPLES = 200   # Número de puntos a muestrear del contorno
N_BINS_R = 6      # Número de "cajas" para la distancia (logarítmica)
N_BINS_THETA = 20 # Número de "cajas" para el ángulo

class ShapeContextAligner:
    def __init__(self, mask_path="services/mascara_464x496.png", output_size=(464, 496)):
        self.mask_ref = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
        if self.mask_ref is None: 
            raise FileNotFoundError(f"No se pudo cargar la máscara: {mask_path}")
        self.output_size = output_size
        _, self.mask_bin = cv2.threshold(self.mask_ref, 127, 255, cv2.THRESH_BINARY)
        
        # --- Pre-calcular todo lo necesario para la máscara de referencia ---
        logger.info("Pre-calculando descriptores para la máscara de referencia...")
        self.ref_clean_points = self._get_sampled_clean_points(self.mask_bin)
        self.ref_descriptors = self._calculate_shape_context(self.ref_clean_points)
        logger.info("✅ Máscara de referencia lista.")

    def _get_sampled_clean_points(self, binary_image):
        """Encuentra contornos limpios, los une y muestrea N puntos."""
        h, w = binary_image.shape
        margin = 2
        contours, _ = cv2.findContours(binary_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours: 
            return np.array([])
        
        all_clean_points = []
        for contour in contours:
            points = contour.reshape(-1, 2)
            if len(points) < 20: 
                continue

            on_border = (points[:, 0] <= margin) | (points[:, 0] >= w - margin) | \
                        (points[:, 1] <= margin) | (points[:, 1] >= h - margin)
            
            if not np.any(on_border):
                all_clean_points.append(points)
                continue

            break_indices = np.where(np.diff(on_border))[0] + 1
            segments = np.split(points, break_indices)
            
            if not on_border[0]: 
                all_clean_points.append(segments[0])
            for i, idx in enumerate(break_indices):
                if on_border[idx - 1]: 
                    all_clean_points.append(segments[i + 1])
        
        if not all_clean_points: 
            return np.array([])
        
        full_clean_contour = np.vstack(all_clean_points)
        if len(full_clean_contour) <= N_SAMPLES: 
            return full_clean_contour
        
        indices = np.linspace(0, len(full_clean_contour) - 1, N_SAMPLES, dtype=int)
        return full_clean_contour[indices]

    def _calculate_shape_context(self, points):
        """Calcula el descriptor de Shape Context para un conjunto de puntos."""
        if len(points) < 2: 
            return np.array([])
        
        dist_matrix = cdist(points, points)
        dist_matrix[dist_matrix == 0] = 1e-9
        
        mean_dist = np.mean(dist_matrix[dist_matrix > 1e-9])
        log_dist_norm = np.log(dist_matrix / mean_dist)
        
        delta_xy = points[:, np.newaxis, :] - points[np.newaxis, :, :]
        angle_matrix = np.arctan2(delta_xy[:, :, 1], delta_xy[:, :, 0])
        
        log_dist_min = np.percentile(log_dist_norm, 5)
        log_dist_max = np.percentile(log_dist_norm, 95)
        log_dist_range = [log_dist_min, log_dist_max]

        descriptors = []
        for i in range(len(points)):
            hist, _, _ = np.histogram2d(
                log_dist_norm[i, :], angle_matrix[i, :],
                bins=(N_BINS_R, N_BINS_THETA),
                range=[log_dist_range, [-np.pi, np.pi]]
            )
            descriptor = hist.flatten()
            descriptor /= (descriptor.sum() + 1e-9)
            descriptors.append(descriptor)
            
        return np.array(descriptors)

    def _get_alignment_metrics(self, transform_matrix):
        """
        Descompone la matriz de transformación en métricas legibles:
        traslación, rotación y escala.
        """
        # Traslación
        tx = transform_matrix[0, 2]
        ty = transform_matrix[1, 2]
        translation_dist = np.sqrt(tx**2 + ty**2)
        
        # Rotación y Escala
        a = transform_matrix[0, 0]
        b = transform_matrix[0, 1]
        scale = np.sqrt(a**2 + b**2)
        rotation_angle = np.arctan2(b, a) * (180 / np.pi)
        
        return {
            "translation_dist_pixels": translation_dist,
            "rotation_angle_degrees": rotation_angle,
            "scale_factor": scale
        }

    def align_and_capture(self, image_path, show_steps=False, crop_margin=30):
        """
        Alinea una imagen con la máscara de referencia y devuelve:
        - img_captured: imagen alineada (tamaño output_size)
        - img_cropped: imagen alineada y recortada quitando crop_margin píxeles de cada borde
        - alignment_metrics: métricas de la transformación
        """
        img = cv2.imread(image_path)
        if img is None: 
            raise FileNotFoundError(f"No se pudo cargar la imagen: {image_path}")

        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, bin_piece = cv2.threshold(img_gray, 240, 255, cv2.THRESH_BINARY_INV)
        piece_clean_points = self._get_sampled_clean_points(bin_piece)
        if len(piece_clean_points) < 10: 
            raise ValueError("No se encontraron suficientes puntos limpios en la pieza.")
        
        piece_descriptors = self._calculate_shape_context(piece_clean_points)
        if piece_descriptors.size == 0 or self.ref_descriptors.size == 0:
            raise RuntimeError("Descriptores vacíos; no se puede alinear.")
        
        cost_matrix = cdist(self.ref_descriptors, piece_descriptors, metric='cosine')
        ref_indices, piece_indices = linear_sum_assignment(cost_matrix)
        
        ref_matched_points = self.ref_clean_points[ref_indices]
        piece_matched_points = piece_clean_points[piece_indices]
        
        transform_matrix, inliers = cv2.estimateAffinePartial2D(
            piece_matched_points, ref_matched_points, method=cv2.RANSAC, ransacReprojThreshold=5.0
        )
        if transform_matrix is None:
            raise RuntimeError("No se pudo estimar la transformación. La forma podría ser muy diferente.")
        
        # --- CALCULAR Y MOSTRAR LAS MÉTRICAS DE ALINEAMIENTO ---
        alignment_metrics = self._get_alignment_metrics(transform_matrix)
        logger.info("\n--- MÉTRICAS DE ALINEAMIENTO ---")
        logger.info(f"  > Desplazamiento: {alignment_metrics['translation_dist_pixels']:.2f} píxeles")
        logger.info(f"  > Rotación: {alignment_metrics['rotation_angle_degrees']:.2f} grados")
        logger.info(f"  > Factor de Escala: {alignment_metrics['scale_factor']:.3f} (ideal = 1.0)")
        logger.info("---------------------------------\n")
        
        # Imagen alineada completa (con posibles bandas negras)
        img_captured = cv2.warpAffine(img, transform_matrix, self.output_size)

        # --- RECORTE FIJO: quitamos crop_margin píxeles de cada borde ---
        h, w = img_captured.shape[:2]
        m = crop_margin
        if 2*m >= w or 2*m >= h:
            raise ValueError(f"crop_margin demasiado grande para el tamaño de la imagen ({w}x{h}).")
        x0, y0 = m, m
        x1, y1 = w - m, h - m
        img_cropped = img_captured[y0:y1, x0:x1]

        if show_steps:
            vis_matches = self._draw_matches(self.mask_bin, bin_piece, ref_matched_points, piece_matched_points, inliers)
            
            fig, axs = plt.subplots(1, 3, figsize=(18, 6))
            axs[0].imshow(vis_matches)
            axs[0].set_title(f"Puntos Emparejados ({np.sum(inliers)} inliers)")
            axs[0].axis('off')
            
            axs[1].imshow(cv2.cvtColor(img_captured, cv2.COLOR_BGR2RGB))
            axs[1].set_title("Captura Alineada (sin recorte)")
            axs[1].axis('off')

            axs[2].imshow(cv2.cvtColor(img_cropped, cv2.COLOR_BGR2RGB))
            axs[2].set_title(f"Captura Recortada (margen {m}px)")
            axs[2].axis('off')
            
            plt.tight_layout()
            plt.show()

        return img_captured, img_cropped, alignment_metrics

    def _draw_matches(self, img1, img2, pts1, pts2, inliers):
        h1, w1 = img1.shape[:2]
        h2, w2 = img2.shape[:2]
        vis = np.zeros((max(h1, h2), w1 + w2), dtype=np.uint8)
        vis[:h1, :w1] = img1
        vis[:h2, w1:w1+w2] = img2
        vis = cv2.cvtColor(vis, cv2.COLOR_GRAY2BGR)

        for i in range(len(pts1)):
            p1 = tuple(map(int, pts1[i]))
            p2 = tuple(map(int, pts2[i] + np.array([w1, 0])))
            color = (0, 255, 0) if inliers[i] else (0, 0, 255)
            cv2.line(vis, p1, p2, color, 1)

        return vis