import React from "react";
import { useNavigate } from 'react-router-dom';
import AntolinLogo from "../assets/logoantolinnew.png";

export default function Menu() {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen w-full bg-white">
      <div className="mx-auto grid min-h-screen max-w-6xl grid-cols-1 md:grid-cols-[360px,1fr]">

          
        {/* TÍTULO PRINCIPAL*/}
        <h1 className="mt-6 text-6xl md:text-6xl font-extrabold mb-2">
          <span className="text-[#001963]">Anomal</span>
          <span className="text-[#00c58f]">IA</span>
        </h1>

        <main className="relative px-6 pb-16 pt-10 md:px-12">
          <h2 className="text-2xl md:text-3xl font-semibold text-[#001963] text-center">
            Analyze the images
          </h2>

          <section className="mx-auto mt-10 max-w-2xl">
            <div className="rounded-3xl bg-white px-12 py-14 shadow-[0_24px_80px_-28px_rgba(0,0,0,0.35)]">
              <div className="text-center text-base md:text-lg text-zinc-600">
                Choose how you want to continue:
              </div>

              <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <button
                  onClick={() => navigate('/automatic')}
                  className="rounded-2xl bg-[#e0fff6] px-8 py-5 text-lg font-semibold text-[#005070] shadow hover:brightness-105"
                >
                  Automatic
                </button>
                <button
                  onClick={() => navigate('/manual')}
                  className="rounded-2xl bg-[#00c58f] px-8 py-5 text-lg font-semibold text-white shadow hover:brightness-110"
                >
                  Manual
                </button>
              </div>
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
