import React, { useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';

// Icono de check para "STATUS: OK"
const CheckCircleIcon = (props) => (
  <svg {...props} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
  </svg>
);

// Vista para el estado de éxito (buen estado)
const BienViewAutomatic = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { image, confidence, filename } = location.state || {};

  useEffect(() => {
    const timer = setTimeout(() => {
      navigate('/automatic');
    }, 1000);

    // 2. Función de limpieza (importante para evitar fugas de memoria)
    return () => clearTimeout(timer);
  }, [navigate]);

  // Función para reiniciar
  const handleRestart = () => {
    clearTimeout(timer);
    navigate('/automatic');
  };

  const confidenceDisplay = confidence !== undefined ? (confidence * 100).toFixed(2) : 'N/A';
  const filenameDisplay = filename || 'Imagen analizada';

  return (
    <div className="flex flex-col items-center justify-center min-h-screen w-full relative bg-white">
      {/* Botón de reinicio absoluto, en la esquina inferior derecha */}
      <button 
        onClick={handleRestart}
        className="absolute bottom-8 right-8 py-2 px-4 bg-gray-200 text-gray-700 rounded-lg shadow hover:bg-gray-300 transition duration-150 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-400"
      >
        Restart
      </button>

      {/* STATUS: OK en la esquina superior izquierda */}
      <div className="absolute top-8 left-8 flex items-center text-green-600 font-semibold text-lg">
        <CheckCircleIcon className="h-6 w-6 mr-2" />
        <span>STATUS: OK</span> 
      </div>

      {/* Contenido principal: Título y Imagen */}
      <div className="flex flex-col items-center">
        <h1 className="text-6xl md:text-8xl font-extrabold text-green-700 leading-tight tracking-wide mb-8">
          PIECE IN GOOD <br /> CONDITION
        </h1>

        <div className="text-xl text-gray-600 mb-4">
            Analysis of: <span className="font-semibold">{filenameDisplay}</span>
        </div>

        {/* Mostrar Confianza */}
        {confidenceDisplay !== 'N/A' && (
          <p className="mt-8 text-2xl font-semibold text-green-800 p-3 bg-green-100 rounded-lg shadow-md">
              Model confidence: {confidenceDisplay}%
          </p>
        )}
      </div>
    </div>
  );
};

export default BienViewAutomatic;