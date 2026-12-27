# Allichay por dentro

Cómo funciona, con qué aprende y cuánto acierta. Para saber qué hace la app, ver [README.md](README.md).

## Cómo funciona

1. `allichay/forma.py` reconoce la forma de la hoja: tablas acostadas, fichas, subtítulos entre filas y grupos escritos una sola vez.
   Para las tablas acostadas usa un modelo entrenado, `forma.json`.
   `allichay/cruces.py` resuelve los encabezados de dos filas, la fila de unidades y la columna «Variable» con los nombres de las medidas.
2. `allichay/motor.py` separa las tablas, pasa repeticiones, meses y años a filas, quita promedios y une las variables.
3. `allichay/juntar.py` une los pedazos de una misma tabla: tablas iguales una debajo de otra o una al lado de otra.
   Los títulos («Abril», «T1») pasan a columnas. También quita las filas de promedio que no tienen nombre.
   Si dos tablas hablan de las mismas muestras y solo una numera las repeticiones, las une por el orden de las filas y pide revisarlo.
   «Total Norte» debajo de las filas de «Norte» se quita. «1er corte, 2do corte» o «Primera cosecha, Segunda cosecha» pasan a filas.
   Si R1, R2, R3 y R4 traen siempre el mismo número, deja un dato por fila y pide revisarlo.
4. `allichay/ia.py` decide el papel de cada columna. Se entrena con lo que corriges y con `datos/columnas.xlsx` (nombres de columnas y cómo son sus valores, sin los datos):
   archivos reales y un vocabulario general del campo. De cada nombre fabrica seis versiones desordenadas: abreviadas, pegadas o con erratas.
5. `allichay/diseno.py` usa lo que cuentas de tu ensayo, si quieres contarlo, y sugiere qué diseño experimental parece.
6. `allichay/recorrido.py` averigua de qué celda original salió cada dato, y `allichay/tablero.js` lo dibuja.

El modelo entrenado se guarda en `allichay/modelo.joblib` para abrir rápido. Si cambian los ejemplos o lo corregido, se entrena otra vez solo (unos 11 segundos).

La muestra de la portada se guarda con `python -m allichay.vista`. El logo se hace con `logo/logo.R` y `logo/persona.svg`.

El icono de Git de la barra abre el repositorio: `REPOSITORIO`, en `allichay/vista.py`.

## Página web

`index.html` abre la misma app dentro del navegador con [stlite](https://github.com/whitphx/stlite), sin servidor: los datos no salen de la computadora. GitHub Pages la publica desde la rama `main`, carpeta raíz.

- Un archivo nuevo que la app necesite va también en la lista `ARCHIVOS` de `index.html`; una prueba lo comprueba.
- Los colores de `.streamlit/config.toml` se repiten en `index.html`.
- Lo aprendido se guarda en el navegador de cada persona.
- `.nojekyll` es necesario: sin él, GitHub Pages no publica `allichay/__init__.py`.
- Para probarla: `python -m http.server 8600` y abrir <http://localhost:8600>.

## Cómo aprende

Al descargar, la app recuerda lo que corregiste: qué es cada columna, qué nombre le pusiste, si giraste la tabla y qué columnas separaste en filas. Lo guarda en
`aprendido.jsonl`, en tu computadora. Solo hay nombres de columnas, nunca datos. Se puede desactivar en cada archivo y borrar todo en «Subir».

- **Mismo formato o misma columna otra vez**: aplica lo que dijiste.
- **Archivos distintos**: ayuda poco. Simulando 14 archivos reales que llegan de uno en uno (40 órdenes), el acierto en columnas nunca
  vistas de los últimos archivos pasó de 82,2 % a 83,2 %. Recordar también lo que ya acertaba no mejoró nada, por eso no se guarda.

## Los datos para aprender

Todo está en una sola carpeta, `datos/`, sin subcarpetas. El nombre dice de dónde viene cada archivo:

| Empieza por | Qué es | Archivos |
|---|---|---|
| `web_` | hojas reales de Zenodo y CIP, con licencia CC0 o CC BY: medidas, categorías y encuestas | 99 |
| `investigacion_` | hojas de investigadores, con su versión ordenada dentro | 14 |
| `simulada_` | bases inventadas, `_desordenado` y `_ordenado` | 20 |
| `propia_` | cuaderno de campo de café | 3 |
| `publica_` | tablas de Auto-Tables (licencia MIT), en CSV porque algunas no caben en Excel | 488 |
| `prueba_` | dos hojas para las pruebas automáticas | 4 |

- `indice.xlsx` dice el origen, la licencia, la página y el uso de cada archivo: «aprender», «examen» (no se usa para mejorar) o «solo prueba».
- `columnas.xlsx` es lo que lee la app (las columnas de un mismo archivo van seguidas, en su orden): 2921 columnas con su papel y cómo son sus valores (si se repiten, si son enteros…), nunca los datos.

Para enseñarle más:

- **Columnas**: escribir una fila en `columnas.xlsx` y volver a abrir la app. Las cifras de los valores se pueden dejar vacías.
- **Tablas**: copiar el Excel en `datos/` y ejecutar `python tests/entrenar_forma.py`. Si sus tablas están acostadas, poner «acostada» en el nombre.

Además, `tests/desordenar.py` fabrica todas las hojas que hagan falta: cinco temas (cultivo, suelo, animales, laboratorio y sensorial), con números,
categorías o ambos, y 23 costumbres de desorden mezcladas al azar. De cada una se conoce la respuesta correcta.

La encuesta de agricultores tiene nombres y DNI: no entrena, solo se usan los nombres de sus columnas. Otros cuatro archivos `web_` traen datos de
personas y están señalados en el índice.

## Resultados

Hojas fabricadas, con varias formas de desorden a la vez. Una hoja cuenta como lograda si coincide al menos el 95 %:

| Grupo | Logradas | Versión anterior |
|---|---|---|
| Desarrollo (se usó para mejorar) | 596 de 600 (99 %) | 346 de 600 (58 %) |
| Examen (no se miró) | 593 de 600 (99 %) | 341 de 600 (57 %) |

El examen usa hojas nuevas, pero fabricadas con las mismas 23 costumbres: con un desorden distinto el acierto será menor, como se ve en las tablas públicas.

Hojas fabricadas de 17 diseños experimentales, escritas de diez maneras: 510 de 510 en desarrollo (al empezar, 428) y 509 de 510 en examen.
En desarrollo, reconoce el diseño en 506 de 510. También son inventadas: con hojas reales será menos.

Hojas típicas del campo escritas a mano (`tests/hojas_campo.py`), con varios desórdenes juntos: encabezados de dos filas, dosis o tratamientos en columnas,
una columna «Variable», pH por profundidad, totales por grupo… Se escribieron en cinco tandas. Al probar cada tanda por primera vez salieron bien 9 de 21, 16 de 24, 24 de 30,
19 de 30 (más difícil) y **24 de 30 (80 %)**. Después se arreglaron los fallos y hoy salen las 135, pero lo que se puede esperar en una hoja nueva es lo primero, cerca del 80 %.
Las escribió la misma IA que escribió las reglas: con hojas reales puede ser distinto.

Tablas públicas de [Auto-Tables](https://github.com/LiPengCS/Auto-Tables), repartidas en dos mitades. Una tabla cuenta como lograda
si aparece al menos el 95 % de las filas esperadas y no sobra más del 5 %. No se piden los promedios y totales, porque la app los quita.

| Grupo | Logradas | Versión anterior |
|---|---|---|
| Desarrollo (se usó para mejorar) | 65 de 123 (53 %) | 64 de 123 (52 %) |
| Desarrollo, aceptando lo que la app propone pasar a filas | 68 de 123 (55 %) | no se medía |
| Desarrollo, separando celdas con el botón | 79 de 123 (64 %) | no existía |
| Examen (no se miró) | 47 de 121 (39 %) | 49 de 121 (40 %) |

La última ronda, pensada para hojas del campo, bajó este examen de 49 a 46; una de las tres no terminó a tiempo. En la medición siguiente fueron 47. No se sabe la causa de las otras porque no se miran.
Se ha medido doce veces, sin mirar sus tablas; no se ha repetido con los botones de separar y pasar a filas. Por tipo: subtítulos 11/13, grupos sin rellenar 7/9, acostadas 8/12,
varias medidas 7/17, series 6/27, fichas 4/4, varios pasos 3/15, varias cosas por celda 0/24.

Hojas reales de investigación, celda por celda (`tests/medir_reales.py`, 10 hojas): de las celdas que la persona escribió al ordenar, la app da iguales **21 405 de 21 567 (99.2 %)**;
promedio por hoja, 98.7 %. No se cuentan las columnas que la persona añadió y no estaban en la hoja, y en injertos se comparan promedios. Camélidos queda fuera: su versión ordenada
trae otras medidas. Son hojas usadas para mejorar la app, así que en una hoja nueva se espera menos.

Los mismos archivos, columna por columna (11, usados también para mejorar): 102 de 152 columnas numéricas recuperadas igual que
en la versión ordenada a mano (67 %; antes, 81). Las otras no siempre se pueden recuperar: 42 de las 152 tienen datos que no están en la hoja original.
De las 110 que sí están, recupera 102 (93 %). Salen completos o casi completos café, técnicas reproductivas, galletas, siembra, pasto, cerveza y
germinación; contaminantes recupera 3 de 4. Cacao queda en una sola tabla de 60 filas; cuenta 3 de 9 porque la
ordenada a mano dejó fuera la repetición 4 (45 filas). En esas 45 filas
coinciden 312 de 315 datos, y en los otros 3 la app conserva lo que dice la hoja original. Injertos (0 de 3) y camélidos (1 de 36) casi no
tienen en la hoja los datos de la versión ordenada.

Cuaderno de campo de café (`propia_cafe_desordenado.xlsx`, usado también para mejorar): 2564 de 2692 celdas correctas (95,2 %).
Altura 100 %; Cosecha 83 %, porque la hoja no trae la columna «parcela»; Plagas 95 %, porque la hoja dice «caturra» en 12 parcelas
que en Altura son Typica. La app avisa de esa contradicción al ordenar todas las hojas, pero no decide cuál vale.

Diez bases simuladas (`datos/simulada_…`, 720 filas cada una; seis se usan para entrenar y cuatro no): 48 240 de 51 840 celdas iguales (93,1 %).
Los 3600 fallos están todos en la columna del grupo (variedad, clon, cultivo…): la hoja la escribe cada 4 filas y la versión ordenada la cambia
cada 3, con un cuarto nombre que la hoja no trae. La app sigue lo que dice la hoja. En las demás columnas coinciden todas las celdas.
Las diez tienen la misma forma, así que cuentan como un solo formato nuevo.

Papel de cada columna. El modelo mira el nombre, cómo son los valores y, ahora, en qué lugar de la tabla está. También aprendió 1331 nombres más del campo:

| Columnas de archivos que no vio | Antes | Ahora |
|---|---|---|
| 24 archivos de la web, de examen (181 columnas) | 90,1 % | 94,5 % |
| 75 archivos de la web, dejándolos fuera por grupos (727) | 87,8 % | 90,9 % |
| 15 archivos de investigación y café (297) | 86,2 % | 89,9 % |

Lo más flojo son los promedios sin un nombre claro: 12 de 26 (muchos los descubre después la app, comparando los números). Los papeles de los archivos de la web los etiquetó una IA leyendo cada columna;
conviene que una persona los revise en `columnas.xlsx`.

Las fotos de `static/fotos/` son CC0: se pueden usar sin nombrar al autor.

## Medir

En la app, en «Resultado» → «Medir el acierto»: se sube la misma hoja ordenada a mano y dice qué porcentaje de celdas coincide, por columna, y cuáles son distintas.
Para desarrollar:

- `python -m pytest`: pruebas (antes, `python -m pip install pytest`).
- `python tests/medir.py`: archivos reales, comparados con la versión ordenada a mano.
- `python tests/medir_pares.py`: porcentaje de celdas correctas. Para sumar otro caso, copiar en `datos/` los archivos
  `NOMBRE_desordenado.xlsx` y `NOMBRE_ordenado.xlsx`.
- `python tests/medir_formas.py [examen] [cuantas] [detalle]`: hojas fabricadas con muchas formas de desorden.
- `python tests/medir_disenos.py [examen] [cuantas] [detalle]`: hojas de los diseños experimentales, fabricadas por `tests/disenos.py`.
- `python tests/medir_reales.py [nombre]`: celdas correctas en las hojas reales de investigación.
- `python tests/hojas_campo.py [nombre]`: hojas típicas del campo.
- `python tests/medir_autotables.py [examen] [detalle] [separar] [proponer]`: tablas públicas.
- `python tests/entrenar_forma.py`: vuelve a entrenar `forma.json` con las tablas de `datos/`, sin las de examen. Cada tabla se usa también girada.

`datos/` tiene datos reales: Git lo ignora, salvo `columnas.xlsx`.

## Artículos consultados

- [Auto-Tables](https://arxiv.org/abs/2307.14565) (2023): una columna o una fila debe tener valores parecidos entre sí. De ahí salen las pruebas para girar la tabla o pasar columnas a filas.
- [Strudel](https://hpi.de/oldsite/fileadmin/user_upload/fachgebiete/naumann/publications/PDFs/2021_jiang_structure.pdf) (2021): los totales se reconocen por la palabra y por la cuenta. Muchos no llevan la palabra «total»; por eso la app también hace la cuenta.
- [Auto-Prep](https://arxiv.org/abs/2504.11627) (2025): unos encabezados que son años o fechas suelen ser datos, no nombres de variables.

## Criterios

- Wickham (2014), *Tidy Data*, <https://doi.org/10.18637/jss.v059.i10>: una variable por columna, una observación por fila.
- Broman y Woo (2018), *Data Organization in Spreadsheets*, <https://doi.org/10.1080/00031305.2017.1375989>:
  un solo rectángulo, un encabezado, una cosa por celda, fechas AAAA-MM-DD, coherencia y diccionario de datos.
