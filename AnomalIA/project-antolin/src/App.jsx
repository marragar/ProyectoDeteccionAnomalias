import { BrowserRouter, Routes, Route } from 'react-router-dom';
import React, {useState} from "react";
import Menu from "./views/menu.jsx";
import Principal from "./views/manual.jsx";
import Automatic from "./views/automatic.jsx";
import AnalysisErrorView from './views/analysis_error.jsx';
import BienView from './views/bien.jsx';
import ErrorView from './views/error.jsx';
import BienViewAutomatic from './views/bien_automatic.jsx';
import ErrorViewAutomatic from './views/error_automatic.jsx';

export default function App() {


  return (
    <BrowserRouter>
        <Routes>
            <Route path="/" element={<Menu />} /> 
            <Route path="/manual" element={<Principal />} />
            <Route path="/automatic" element={<Automatic />} />
            {/* 1. Ruta /error (Anomalía detectada) */}
            <Route path="/error" element={<ErrorView />} />
            <Route path="/error_automatic" element={<ErrorViewAutomatic />} />
            
            {/* 2. Ruta /bien (No hay anomalía) */}
            <Route path="/bien" element={<BienView />} />
            <Route path="/bien_automatic" element={<BienViewAutomatic />} />
            {/* 3. Ruta de Error Crítico (ya la corregimos antes) */}
            <Route path="/analysis_error" element={<AnalysisErrorView />} />
        </Routes>
    </BrowserRouter>
  );
}