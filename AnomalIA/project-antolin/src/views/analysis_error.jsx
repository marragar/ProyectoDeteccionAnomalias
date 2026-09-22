import { useNavigate, useLocation } from 'react-router-dom';
import React from 'react';

// Icono de advertencia para "STATUS: ERROR"
const ExclamationCircleIcon = (props) => (
  <svg {...props} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path>
  </svg>
);

// Vista para el estado de error de análisis (el sistema no pudo procesar la imagen)
const AnalysisErrorView = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const errorMessage = location.state?.message;

  //Función para redirigir al menú o a la pantalla manual
  const handleRestart = () => {
      navigate('/'); 
  };
  return (
    <div className="flex flex-col items-center justify-center min-h-screen w-full relative bg-white">
      {/* Botón de reinicio absoluto, en la esquina inferior derecha */}
      <button 
        onClick={handleRestart}
        className="absolute bottom-8 right-8 py-2 px-4 bg-gray-200 text-gray-700 rounded-lg shadow hover:bg-gray-300 transition duration-150 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-400"
      >
        Restart
      </button>

      {/* STATUS: ERROR en la esquina superior izquierda (El procesamiento FALLÓ) */}
      <div className="absolute top-8 left-8 flex items-center text-orange-500 font-semibold text-lg">
        <ExclamationCircleIcon className="h-6 w-6 mr-2" />
        <span>STATUS: ERROR</span>
      </div>

      {/* Mensaje principal centrado */}
      <h1 className="text-6xl md:text-8xl font-extrabold text-orange-600 leading-tight tracking-wide">
        ANALYSIS <br /> ERROR
      </h1>
      
      {/* Mensaje adicional (opcional) */}
      <p className="mt-6 text-xl text-gray-600 text-center">
        The image could not be processed. Please try with a different file.
      </p>
      <p className="mt-2 text-red-500 text-center">
          Causa: {errorMessage}
      </p>
    </div>
  );
};

export default AnalysisErrorView;