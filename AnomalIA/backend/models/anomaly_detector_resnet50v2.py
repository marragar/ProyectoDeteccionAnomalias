import tensorflow as tf
from tensorflow.keras.applications import ResNet50V2
from tensorflow.keras.models import Sequential, Model
from tensorflow.keras.layers import GlobalAveragePooling2D, Dropout, Dense
from logger import logger

import json
import numpy as np
from PIL import Image
import os
import cv2

from schemas.result import Result  # Asegúrate de tener result_class.py en tu proyecto

WEIGHTS_PATH = os.getenv('RESNET50V2_PATH_PESOS', 'nets/resnet50v2_anomaly_weights.weights.h5')
METADATA_PATH = os.getenv('RESNET50V2_METADA', 'nets/resnet50v2_metadata.json')

class AnomalyDetectorResNet50V2:
    def __init__(self, weights_path=WEIGHTS_PATH, metadata_path=METADATA_PATH):
        logger.info("🏗️ Cargando ResNet50V2...")
        self.model = self._create_model()
        self.model.load_weights(weights_path)
        with open(metadata_path, 'r') as f:
            self.metadata = json.load(f)
        self.threshold = self.metadata['config']['threshold']
        self.img_size = (self.metadata['config']['img_height'], self.metadata['config']['img_width'])

    def _create_model(self):
        base = ResNet50V2(weights='imagenet', include_top=False, input_shape=(224,224,3))
        base.trainable = False
        return Sequential([
            base,
            GlobalAveragePooling2D(),
            Dropout(0.3),
            Dense(256, activation='relu'),
            Dropout(0.2),
            Dense(128, activation='relu'),
            Dense(1, activation='sigmoid')
        ])

    def predict(self, image_path):
        img = Image.open(image_path).convert('RGB')
        img = img.resize(self.img_size)
        arr = np.array(img).astype('float32') / 255.0
        arr = np.expand_dims(arr, axis=0)
        prob = self.model.predict(arr, verbose=0)[0][0]
        is_anomaly = prob > self.threshold
        confidence = float(prob) if is_anomaly else 1.0 - float(prob)
        name = image_path.split('/')[-1]  # O usa os.path.basename(image_path)
        return Result(name=name, isAnomaly=is_anomaly, confidence=confidence)

    def get_info(self):
        return self.metadata
    
    def preprocess_image(self, image_path):
        img = Image.open(image_path).convert('RGB')
        img = img.resize(self.img_size)
        arr = np.array(img).astype('float32') / 255.0
        return arr
    