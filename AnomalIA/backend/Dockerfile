FROM python:slim-bullseye

# Directorio de trabajo dentro del contenedor
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    libatlas-base-dev \
    gfortran \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

# Copiamos primero las dependencias
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# Copiamos TODO el contenido de backend (incluido app.py y api/)
COPY . /app/

ARG BACKEND_PORT=8000
ENV BACKEND_PORT=${BACKEND_PORT}

EXPOSE ${BACKEND_PORT}

# Ejecutamos uvicorn apuntando a app.py
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${BACKEND_PORT}"]
