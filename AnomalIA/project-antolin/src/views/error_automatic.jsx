import React, { useEffect, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';

const CheckCircleIcon = (props) => (
  <svg {...props} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
  </svg>
);

// Vista para el estado de fallo (mal estado/pieza defectuosa)
const ErrorViewAutomatic = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { image, confidence, filename } = location.state || {}; 

  // 1. Crear una referencia para almacenar el ID del temporizador
  const timerRef = useRef(null); 

  useEffect(() => {
    // 2. Establecer el temporizador y guardar su ID en la referencia
    timerRef.current = setTimeout(() => {
      navigate('/automatic'); 
    }, 1000);

    // 3. Función de limpieza
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, [navigate]); 

  // Función para volver a la página automática (si el operario pulsa el botón)
  const handleRestart = () => {
    // 4. Limpiar el temporizador guardado antes de navegar manualmente
    if (timerRef.current) {
      clearTimeout(timerRef.current);
    }
    navigate('/automatic'); 
  };

  const confidenceDisplay = confidence !== undefined ? (confidence * 100).toFixed(2) : 'N/A';
  const filenameDisplay = filename || 'Imagen analizada';

  return (
    <div className="flex flex-col items-center justify-center min-h-screen w-full relative bg-white">
      {/* Botón de reinicio absoluto */}
      <button 
        onClick={handleRestart}
        className="absolute bottom-8 right-8 py-2 px-4 bg-gray-200 text-gray-700 rounded-lg shadow hover:bg-gray-300 transition duration-150 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-400"
      >
        Restart
      </button>

      <div className="absolute top-8 left-8 flex items-center text-green-600 font-semibold text-lg">
        <CheckCircleIcon className="h-6 w-6 mr-2" />
        <span>STATUS: OK</span> 
      </div>

      <div className="flex flex-col items-center">
        <h1 className="text-6xl md:text-8xl font-extrabold text-red-700 leading-tight tracking-wide mb-8">
          FAULTY PIECE
        </h1>

        <div className="text-xl text-gray-600 mb-4">
            Analysis of: <span className="font-semibold">{filenameDisplay}</span>
        </div>

        {image && (
          <img 
            src={image} 
            alt="Anomaly Heatmap" 
            className="max-w-xl max-h-[400px] object-contain rounded-lg shadow-xl border border-red-200" 
          />
        )}

        {/* Mostrar Confianza */}
        {confidenceDisplay !== undefined && (
            <p className="mt-8 text-2xl font-semibold text-red-800 p-3 bg-red-100 rounded-lg shadow-md">
                Anomaly confidence: {confidenceDisplay}%
            </p>
        )}
      </div>
    </div>
  );
};

export default ErrorViewAutomatic;