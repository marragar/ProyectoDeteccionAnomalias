# schemas/ResultModel.py
from pydantic import BaseModel
import numpy as np
from typing import Optional

# TODO: Añadir rawProbability y thresold
class ResultModel(BaseModel):
    name: str
    isAnomaly: bool
    confidence: float
    heatmap: Optional[bytes] = None

