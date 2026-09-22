import React, { useCallback, useMemo, useRef, useState } from "react";
import { useNavigate } from 'react-router-dom';
import AntolinLogo from "../assets/logoantolinnew.png";

export default function PixelSenseHome({
  initialPrecision = null,
  onFilesChange,
}) {
  const [files, setFiles] = useState([]);
  const [isDragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  const hasFiles = files.length > 0;

  const [image, setImage] = useState();
  const [isAnomaly, setisAnomaly] = useState();
  const [confidence, setConfidence] = useState();
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const onDrop = useCallback(
    (e) => {
      e.preventDefault();
      e.stopPropagation();
      setDragging(false);
      const f = Array.from(e.dataTransfer.files || []);
      if (f.length) {
        setFiles(f);
        onFilesChange?.(f);
      }
    },
    [onFilesChange]
  );

  const onPick = useCallback(
    (e) => {
      const f = Array.from(e.target.files || []);
      if (f.length) {
        setFiles(f);
        onFilesChange?.(f);
      }
    },
    [onFilesChange]
  );

  const BASE_URL = import.meta.env.VITE_BACKEND_URL;
  const PORT_URL = import.meta.env.VITE_URL_PORT;
  const ENDPOINT_UPLOAD = import.meta.env.VITE_ENDPOINT_UPLOAD_IMAGE;
  const UPLOAD_URL = `${BASE_URL}:${PORT_URL}${ENDPOINT_UPLOAD}`;
  
  const uploadFileToPredict = useCallback(async (file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    setLoading(true);
    try {
      const res = await fetch(UPLOAD_URL, {
        method: "POST",
        body: fd,
      });

      if (!res.ok) {
        console.error("Predict request failed", res.status);
        navigate('/analysis_error', { state: { message: `Error del servidor: ${res.status}` } });
        return null;
      }

      const json = await res.json();

      const heatmapImage = json?.heatmap ? `data:image/png;base64,${json.heatmap}` : null;
      const confidenceValue = json?.confidence;

      // Opcional: Si necesitas el estado para otras cosas, puedes mantener esto:
      if (heatmapImage) {
        setImage(heatmapImage);
        setConfidence(confidenceValue);
        setisAnomaly(json.isAnomaly); 
      } else {
        setImage(null);
      }

      const navigationState = { 
        image: heatmapImage, 
        confidence: confidenceValue 
      };

      if (json?.isAnomaly === false) {
          // Si recibe FALSO (NO es anomalía)
        navigate('/bien', { state: navigationState });
      } else if (json?.isAnomaly === true) {
          // Si recibe VERDADERO (SÍ es anomalía)
        navigate('/error', { state: navigationState });
      } else {
          // Respuesta inesperada o campo faltante
        navigate('/analysis_error', { state: { message: 'Respuesta inválida de la API' } });
      }

      return json;

    } catch (err) {
      console.error("Upload error:", err);
      navigate('/analysis_error', { state: { message: 'Fallo de conexión o CORS' } });
      return null;
    } finally {
      setLoading(false);
    }
  }, [navigate, UPLOAD_URL]);

  const handleStartAnalysis = useCallback(async () => {
    // Asumiendo que solo procesas el primer archivo:
    const fileToUpload = files[0];
    await uploadFileToPredict(fileToUpload);
    // Si tienes múltiples archivos, necesitarías un bucle aquí: 
    // for (const file of files) { await uploadFileToPredict(file); }
  }, [files, uploadFileToPredict]);

  return (
    <div className="min-h-screen w-full bg-white">
      <div className="mx-auto grid min-h-screen max-w-6xl grid-cols-1 md:grid-cols-[360px,1fr]">

        <h1 className="mt-6 text-6xl md:text-6xl font-extrabold mb-2">
          <span className="text-[#001963]">Anomal</span>
          <span className="text-[#00c58f]">IA</span>
        </h1>

        {/* Contenido derecho bajado hacia abajo */}
        <main className="relative px-6 pb-16 pt-20 md:pt-10 md:px-12">
          {/* Caja de subida */}
          <div className="mx-auto mt-10 w-full max-w-2xl">
            <div
              onDragEnter={() => setDragging(true)}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              className="rounded-3xl bg-white px-12 py-14 shadow-[0_24px_80px_-28px_rgba(0,0,0,0.35)]"
            >
              {!hasFiles ? (
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  className={[
                    "flex w-full cursor-pointer flex-col items-center justify-center gap-4 rounded-2xl border-2 border-dashed",
                    isDragging
                      ? "border-[#00c58f] bg-[#e0fff6]"
                      : "border-zinc-200 bg-zinc-50",
                    "py-12 transition",
                  ].join(" ")}
                >
                  <FolderIcon className="h-14 w-14" />
                  <span className="text-lg md:text-xl font-semibold text-zinc-700">
                    Upload your files
                  </span>
                  <span className="text-sm md:text-base text-zinc-500">
                    Drag your files here.
                  </span>
                </button>
              ) : (
                <div className="flex flex-col items-center justify-center gap-4">
                  <div className="text-center">
                    <p className="text-lg font-semibold text-zinc-900">
                      Your files have been uploaded
                    </p>
                    <div className="mx-auto mt-3 flex h-14 w-14 items-center justify-center rounded-full bg-[#d8fff4]">
                      <CheckIcon className="h-8 w-8" />
                    </div>
                    <p className="mt-2 font-medium text-[#00a37a]">
                      Files added!
                    </p>
                  </div>
                  <button
                    onClick={handleStartAnalysis} 
                    disabled={loading}
                    className="rounded-full bg-[#00c58f] px-10 py-3 text-base md:text-lg text-white shadow hover:brightness-110"
                  >
                    START
                  </button>
                </div>
              )}
              <input
                ref={inputRef}
                type="file"
                multiple
                className="hidden"
                onChange={onPick}
              />
            </div>
          </div>

          <button
            onClick={() => navigate('/')}
            className="mt-8 rounded-full bg-[#00c58f] px-10 py-3 text-base md:text-lg text-white shadow hover:brightness-110"
          >
            Return to menu
          </button>

          <div className="mt-10 flex">
            <img
              src={AntolinLogo}
              alt="Antolin logo"
              className="h-15 w-auto "
            />
          </div>
        </main>
      </div>
    </div>
  );
}

function FolderIcon({ className = "" }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden
    >
      <path
        d="M3 7a2 2 0 0 1 2-2h4.2a2 2 0 0 1 1.6.8l.8 1.1A2 2 0 0 0 13.4 8H19a 2 2 0 0 1 2 2v6.5A2.5 2.5 0 0 1 18.5 19h-13A2.5 2.5 0 0 1 3 16.5V7z"
        fill="#f7b82f"
      />
      <path
        d="M4 9h16v7.5A2.5 2.5 0 0 1 17.5 19h-11A2.5 2.5 0 0 1 4 16.5V9z"
        fill="#ffd46b"
      />
    </svg>
  );
}

function CheckIcon({ className = "" }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden
    >
      <circle
        cx="12"
        cy="12"
        r="10"
        stroke="#00c58f"
        strokeWidth="2"
        fill="white"
      />
      <path
        d="M7.5 12.5l3 3 6-7"
        stroke="#00c58f"
        strokeWidth="2.25"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
