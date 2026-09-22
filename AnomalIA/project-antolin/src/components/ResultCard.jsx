import React from 'react';

// Iconos sencillos con SVG inline (alternativa a librerías de iconos)
const icons = {
  check: (props) => (
    <svg {...props} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
    </svg>
  ),
  x: (props) => (
    <svg {...props} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
    </svg>
  ),
  warning: (props) => (
    <svg {...props} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 3c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"></path>
    </svg>
  ),
};

const ResultCard = ({ title, message, statusColor, iconType, onRestart }) => {
  const Icon = icons[iconType] || icons.warning; // Icono por defecto
  
  // Clases Tailwind dinámicas para el color de estado
  const iconBgClass = statusColor === 'green' ? 'bg-green-100 text-green-600' : 
                      statusColor === 'red' ? 'bg-red-100 text-red-600' : 
                      'bg-yellow-100 text-yellow-600';

  const buttonBgClass = statusColor === 'green' ? 'bg-green-600 hover:bg-green-700' : 
                        statusColor === 'red' ? 'bg-red-600 hover:bg-red-700' : 
                        'bg-yellow-600 hover:bg-yellow-700';

  return (
    <div className="max-w-md w-full bg-white p-8 shadow-2xl rounded-xl text-center transition-all duration-300 transform hover:scale-[1.02]">
      
      {/* Círculo de Icono */}
      <div className={`mx-auto flex items-center justify-center h-20 w-20 rounded-full ${iconBgClass} mb-6`}>
        <Icon className="h-10 w-10" />
      </div>

      {/* Título y Mensaje */}
      <h2 className={`text-3xl font-extrabold ${statusColor === 'green' ? 'text-green-800' : statusColor === 'red' ? 'text-red-800' : 'text-yellow-800'} mb-3`}>
        {title}
      </h2>
      <p className="text-gray-600 mb-8">{message}</p>

      {/* Botón de Reinicio */}
      <button 
        onClick={onRestart}
        className={`w-full py-3 px-4 border border-transparent rounded-lg text-white text-lg font-semibold shadow-md transition duration-300 ${buttonBgClass} focus:outline-none focus:ring-4 focus:ring-offset-2 ${statusColor === 'green' ? 'focus:ring-green-500' : statusColor === 'red' ? 'focus:ring-red-500' : 'focus:ring-yellow-500'}`}
      >
        Realizar Nuevo Análisis
      </button>

    </div>
  );
};

export default ResultCard;