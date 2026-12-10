# AnomalIA: detección de anomalías en piezas industriales

**Proyecto ganador del reto Antolin-FACYL 2025 en la Universidad de León.**

Sistema de inspección visual que decide si una pieza es **normal** o **anómala** y señala la zona sospechosa con un **mapa de calor**.

**[Probar la demo](https://marragar.github.io/ProyectoDeteccionAnomalias/)**: la red neuronal se ejecuta en tu navegador.

| Pieza anómala | Mapa de calor |
|---|---|
| <img src="docs/piezas/anomaly38.png" width="300" alt="Pieza con un defecto"> | <img src="docs/piezas/anomaly38-mapa.webp" width="300" alt="Mapa de calor con el defecto en rojo"> |

## Resultado

El proyecto ganó el [reto de Antolin y el clúster FACYL](https://www.unileon.es/noticias/estudiantes-de-ingenieria-informatica-de-la-ule-se-dan-respuesta-a-un-reto-real-de-la) para estudiantes de la Universidad de León (diciembre de 2025). El día de la prueba, cada proyecto tuvo que clasificar **10 imágenes nuevas**, y **el nuestro fue el único que acertó las 10**.

Para entrenar solo había **400 imágenes originales**; el conjunto se amplió con técnicas de aumento de datos.

## Cómo funciona

1. **Cuatro clasificadores** (DenseNet201, ResNet50V2, ResNet101V2 y ResNet152V2) deciden si la pieza es anómala. Basta con que uno vea un defecto.
2. **La pieza se alinea** con una máscara de referencia mediante Shape Context y RANSAC.
3. **PatchCore**, entrenado solo con piezas normales, genera el mapa de calor.

La demo usa una versión reducida: DenseNet201 comprimida de 81 a 20 MB y mapas de PatchCore calculados de antemano para las piezas de ejemplo.

**[Documentación técnica completa](AnomalIA/README.md)**: modelos, métricas, alineación y puesta en marcha.

## Autoría

Proyecto en grupo de Dirección de Proyectos (Universidad de León), en colaboración con Antolin. Mi parte fueron los modelos: entrenamiento, alineación de las piezas y combinación de las predicciones. La API, la aplicación web y el despliegue los desarrolló el resto del grupo.

## Estructura

- `AnomalIA/`: sistema completo (API, modelos, frontend y Docker). Los pesos usan Git LFS y ocupan unos 855 MB.
- `docs/`: demo web estática.

## Licencia

Todos los derechos reservados: se puede consultar, pero no reutilizar. Ver [LICENSE](LICENSE).
