# Allichay

App para que una persona suba sus datos desordenados y descargue una copia ordenada.

Autores: Victor-Hugo Baldera-Chapoñan y Flavio Lozano-Isla.

## Dónde está cada cosa

- `app.py`: interfaz. `allichay/vista.py`: estilo. `allichay/idioma.py`: textos en inglés.
- `allichay/forma.py` y `allichay/cruces.py`: forma de la hoja.
- `allichay/motor.py` y `allichay/juntar.py`: separan, ordenan y unen las tablas.
- `allichay/ia.py`: papel de cada columna. `allichay/diseno.py`: diseño del ensayo.
- `allichay/recorrido.py`: de qué celda salió cada dato. `allichay/acierto.py`: comparación con una tabla ordenada a mano.
- `README.md`: corto y con el logo al inicio, como el de Tocapu; dice qué hace la app y no lleva historial de cambios ni mediciones. `DESARROLLO.md`: cómo funciona, datos y resultados.

## Datos

- Todos van en una sola carpeta, `datos/`, sin subcarpetas ni archivos sueltos fuera y con nombres homogéneos (`web_`, `investigacion_`, `simulada_`…).
- `datos/indice.xlsx` dice el origen y el uso de cada uno; los de «examen» no se usan para mejorar la app.
- El modelo aprende de `datos/columnas.xlsx`: es lo único de `datos/` que se publica. Los demás son privados y Git los ignora.
- Son cuantitativos y cualitativos: toda regla nueva debe servir para números y para categorías.

## Requisitos

- Gratis: sin API de pago.
- Funciona en la computadora del usuario; los datos no salen de ella.
- Nunca se modifica el archivo original: siempre se entrega una copia.
- La interfaz está en español, con opción en inglés: todo texto nuevo va también en `allichay/idioma.py`.
- Diseño: parecido a Tocapu en botones, paneles, casillas e iconos, pero sin copiarlo (sin su franja tejida ni sus textos). Colores del agro, sin azul.
  La app es para todo el campo agronómico, no para un cultivo: nada de textos, ejemplos ni fotos solo de café. Aire futurista y letra fina (Candara).
  La barra va de esquina a esquina, fija arriba, y es lo único de color fuerte, además de la foto de portada. Cada página tiene su icono. Logo junto al nombre; los demás logos, abajo.
- Los iconos son los de Streamlit (`:material/…:`); no se descarga nada. Las fotos van guardadas en `static/fotos/`, solo CC0 y sin nombre de autor.
- Páginas: Inicio, Subir, Resultado.
- Contar el diseño del ensayo es opcional: sin llenarlo, la app ordena igual.
- El diseño experimental (DCA, DBCA, látice…) se sugiere, nunca se afirma; si no cuadra, la app no dice nada.
- La app aprende de lo que la persona corrige. Solo guarda nombres de columnas, nunca datos, y se puede borrar.

## Uso previsto

1. Subir un archivo Excel o CSV.
2. Ver los problemas detectados: celdas combinadas, títulos repetidos, totales, vacíos.
3. Ver la tabla ordenada que propone la app.
4. Aprobar o corregir la propuesta.
5. Descargar la copia ordenada.

## Qué significa "ordenada"

- Una fila por observación y una columna por variable.
- Encabezado único, en la primera fila.
- Sin promedios ni totales mezclados con los datos.
- Las celdas combinadas o vacías de los factores se rellenan hacia abajo.
- Las columnas de repeticiones (`R1, R2, R3` o `P1, P2, P3`) pasan a filas.
- Los bloques de distintas variables se unen por sus factores.
- Varios valores en una celda («rojo, verde») se separan en filas solo si la persona lo pide.
- Un valor dudoso se marca para revisión; no se inventa.

## Ejemplo

Antes:

| Variedad | R | P1 | P2 | Promedio |
|---|---|---|---|---|
| Canchán | 1 | 18 | 0 | 9 |
| | 2 | 15 | 73 | 44 |

Después:

| variedad | r | planta | severidad |
|---|---|---|---|
| Canchán | 1 | 1 | 18 |
| Canchán | 1 | 2 | 0 |
| Canchán | 2 | 1 | 15 |
| Canchán | 2 | 2 | 73 |

## Tecnología

- Python 3.14, pandas, openpyxl, scikit-learn y Streamlit (ya instalados).
- Reglas para la estructura de las tablas.
- Modelo local opcional con Ollama para los casos ambiguos (no instalado; preguntar antes de instalarlo).

## Cómo comprobarlo

- `python -m pytest`: siempre, antes de dar algo por terminado.
- `python tests/medir_reales.py`: celdas correctas en las hojas reales de investigación (necesita los datos privados).
- `python tests/hojas_campo.py`: hojas típicas del campo.
- Las demás mediciones están en `DESARROLLO.md`. Informar siempre del porcentaje de celdas correctas, y decir si las hojas ya se usaron para mejorar.
