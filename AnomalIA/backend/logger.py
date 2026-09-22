import logging
from logging.handlers import TimedRotatingFileHandler
import os

LOG_DIR = "logs"

# Crear carpeta si no existe
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

logger = logging.getLogger("anomaly_logger")
logger.setLevel(logging.DEBUG)


handler = TimedRotatingFileHandler(
    filename=f"{LOG_DIR}/anomaly.log",
    when="H",                
    interval=1,              
    backupCount=48,          
    encoding="utf-8",
    utc=False                
)

handler.suffix = "%Y-%m-%d_%H"   

formatter = logging.Formatter(
    "%(asctime)s - %(levelname)s - %(message)s"
)
handler.setFormatter(formatter)

if not logger.handlers:
    logger.addHandler(handler)
