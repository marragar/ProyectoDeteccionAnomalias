import React, { useState, useEffect, useCallback, useRef } from 'react';
import AntolinLogo from "../assets/logoantolinnew.png";
import { useNavigate } from 'react-router-dom';

const POLLING_INTERVAL_MS = 1000; // Consultar el servidor cada 3 segundos

export default function Automatic() {
  const navigate = useNavigate();
  const [watchdogActive, setWatchdogActive] = useState(false); 
  const [loading, setLoading] = useState(false);
  
  // Referencia para guardar el ID del intervalo de polling
  const intervalRef = useRef(null);
  // Ref para rastrear el ID del último resultado procesado, usando el campo 'id' de /watch/results
  const lastSeenIdRef = useRef(0); 

  // Lectura de variables de entorno y definición de endpoints
  const BASE_URL = import.meta.env.VITE_BACKEND_URL;
  const PORT_URL = import.meta.env.VITE_URL_PORT;
  const ENDPOINT_START = import.meta.env.VITE_WATCH_START;
  const ENDPOINT_STOP = import.meta.env.VITE_WATCH_STOP;
  const ENDPOINT_STATUS = import.meta.env.VITE_WATCH_STATUS;
  // Usamos el endpoint que devuelve la lista de resultados
  const ENDPOINT_RESULTS = import.meta.env.VITE_WATCH_POLL; 

  // --- Watchdog Stop (Callback para limpieza) ---
  const stopWatchdog = useCallback(async (shouldClearInterval = true) => {
    // 1. Detener Polling en Frontend
    if (shouldClearInterval && intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
        console.log("Polling detenido en frontend.");
    }
    
    // 2. Detener Watchdog en Backend
    if (!watchdogActive) return;

    const STOP_URL = `${BASE_URL}:${PORT_URL}${ENDPOINT_STOP}`;

    try {
        await fetch(STOP_URL, { method: 'POST' });
        setWatchdogActive(false);
        console.log("Watchdog detenido exitosamente.");
    } catch (err) {
        // Error 400 es común si ya estaba inactivo, lo ignoramos.
        console.warn("Error al detener el Watchdog:", err);
    }
  }, [BASE_URL, watchdogActive, ENDPOINT_STOP]);


  // --- Polling (Monitoreo de resultados) ---
  const startPolling = useCallback(() => {
    // 1. Si ya hay un intervalo, lo limpiamos para empezar uno nuevo
    if (intervalRef.current) {
        clearInterval(intervalRef.current);
    }
    
    // Usaremos el parámetro 'since_id' que soporta el backend
    const POLL_URL = `${BASE_URL}:${PORT_URL}${ENDPOINT_RESULTS}`;

    const intervalId = setInterval(async () => {
        try {
            const res = await fetch(`${POLL_URL}?since_id=${lastSeenIdRef.current}`);
            
            if (res.status === 204) { return; } // No Content (Aunque el backend devuelve un [] vacío)

            if (!res.ok) {
                const errorJson = await res.text();
                throw new Error(errorJson.detail || `Error al obtener resultado: ${res.status}`);
            }

            const results = await res.json();
            
            if (results && results.length > 0) {
                // Encontramos nuevos resultados. Procesamos el último.
                const latestResult = results[results.length - 1]; 
                console.log("Resultado de análisis recibido. Procesando...");

                // 1. Detener todo antes de navegar
                stopWatchdog(true, false); // Detenemos backend y polling
                
                // 2. Actualizar el ID visto por última vez
                lastSeenIdRef.current = latestResult.id;

                // 3. Preparar estado para navegación (usando el formato de manual.jsx)
                const navigationState = { 
                    image: latestResult?.heatmap ? `data:image/png;base64,${latestResult.heatmap}` : null,
                    confidence: latestResult?.confidence,
                    filename: latestResult.filename,
                };
                
                // 4. Navegar
                if (latestResult.isAnomaly === false) {
                    navigate('/bien_automatic', { state: navigationState });
                } else if (latestResult.isAnomaly === true) {
                    navigate('/error_automatic', { state: navigationState });
                } else {
                    navigate('/analysis_error', { state: { message: 'Respuesta inválida de la API (isAnomaly faltante)' } });
                }
            }
        } catch (err) {
            console.error("Fallo de Polling:", err);
            stopWatchdog(true, false);
            navigate('/analysis_error', { state: { message: `Fallo crítico en el monitoreo: ${err.message}` } });
        }
    }, POLLING_INTERVAL_MS);

    intervalRef.current = intervalId;
    console.log(`Polling iniciado cada ${POLLING_INTERVAL_MS / 1000} segundos.`);
  }, [BASE_URL, navigate, stopWatchdog, ENDPOINT_RESULTS]);


  // --- Watchdog Start (Ciclo de vida) ---
  useEffect(() => {
    setLoading(true);

    const startWatchdog = async () => {
        const START_URL = `${BASE_URL}:${PORT_URL}${ENDPOINT_START}`;
        const STATUS_URL = `${BASE_URL}:${PORT_URL}${ENDPOINT_STATUS}`;
        
        try {
            const statusRes = await fetch(STATUS_URL);
            const statusJson = await statusRes.json();

            if (statusJson.watching) {
                console.log("Watchdog ya activo.");
                setWatchdogActive(true);
                setLoading(false);
                startPolling();
                return;
            }

            // 2. Intentar iniciar
            const res = await fetch(START_URL, { method: "POST" });

            // Si el servidor devuelve error
            if (!res.ok) {
                const errorJson = await res.json();  // <--- AHORA SÍ

                if (res.status === 400 && errorJson.detail === "Ya hay una observación activa sobre la carpeta.") {
                    console.warn("Watchdog activado por otra petición.");
                    setWatchdogActive(true);
                    setLoading(false);
                    startPolling();
                    return;
                }

                throw new Error(errorJson.detail || `Error del servidor: ${res.status}`);
            }

            // 3. Éxito: Watchdog iniciado. Iniciar Polling.
            setWatchdogActive(true);
            setLoading(false); 
            console.log("Watchdog iniciado correctamente.");
            startPolling();
            
        } catch (err) {
            console.error("Fallo al iniciar Watchdog:", err);
            setLoading(false);
            navigate('/analysis_error', { state: { message: err.message || 'Fallo al iniciar el monitoreo de carpeta.' } });
        }
    };
    
    startWatchdog();

    // 4. Función de limpieza: Detener el Watchdog y el polling al desmontar
    return () => {
        stopWatchdog(true, true); // Detenemos ambos (backend y polling)
    };
  }, [navigate, BASE_URL, ENDPOINT_START, ENDPOINT_STATUS, stopWatchdog, startPolling]); 

  // Botón para volver al menú y detener la espera
  const handleReturnToMenu = () => {
    stopWatchdog(true, true); // Detener todo antes de navegar
    navigate('/');
  };
  
  const statusMessage = loading 
        ? `Starting folder monitoring...` 
        : `Monitoring folder: "${import.meta.env.VITE_WATCHED_FOLDER_NAME || 'watched_images'}"`;
        
  return (
    <div className="min-h-screen w-full bg-white">
      <div className="mx-auto grid min-h-screen max-w-6xl grid-cols-1 md:grid-cols-[360px,1fr]">

        <h1 className="mt-6 text-6xl md:text-6xl font-extrabold mb-2">
          <span className="text-[#001963]">Anomal</span>
          <span className="text-[#00c58f]">IA</span>
        </h1>

        <main className="relative px-6 pb-16 pt-10 md:px-12">
          <section className="mx-auto mt-10 max-w-2xl">
            <div className="rounded-3xl bg-white px-12 py-16 text-center shadow-[0_24px_80px_-28px_rgba(0,0,0,0.35)]">
              {/*AÑADIR SPINNER (INDICADOR DE CARGA) */}
              <div className="animate-spin rounded-full h-16 w-16 border-b-4 border-t-4 border-[#00c58f] mx-auto mb-6"></div>
              <div className="text-3xl md:text-4xl font-semibold text-[#001963]">
                Loading<span className="animate-pulse">...</span>
              </div>
              <p className="mt-2 text-sm md:text-base text-zinc-500">
                {statusMessage}
              </p>

              <button
                onClick={handleReturnToMenu}
                className="mt-8 rounded-full bg-[#00c58f] px-10 py-3 text-base md:text-lg text-white shadow hover:brightness-110"
              >
                Return to menu
              </button>
            </div>
            <div className="mt-10 flex">
              <img
                src={AntolinLogo}
                alt="Antolin logo"
                className="h-15 w-auto "
              />
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
