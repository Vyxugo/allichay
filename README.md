# Allichay <img src="logo/allichay.png" align="right" width="100" alt="Logo de Allichay" />

**ALLICHAY** es una aplicación interactiva que ordena datos de campo y de laboratorio.
Recibe un Excel o CSV desordenado y entrega una copia lista para analizar:
una fila por dato y una columna por variable.

El nombre **ALLICHAY** viene del quechua: *arreglar, poner en orden*.

## Características

* Pasa a filas las repeticiones, fechas, dosis o tratamientos escritos en columnas.
* Rellena celdas combinadas y quita promedios y totales.
* Une las tablas de una hoja que hablan de las mismas muestras.
* Marca los valores dudosos; no inventa datos.
* Muestra de qué celda original salió cada dato.
* Sugiere el diseño experimental: DCA, DBCA, cuadrado latino, factorial, aumentado, látice y otros.
* Aprende de tus correcciones.
* Funciona en tu computadora, en español e inglés, sin cambiar el archivo original.

## Uso

En la web, sin instalar nada: <https://vyxugo.github.io/allichay/>. El archivo no sale de tu computadora.

También se puede instalar. Necesita Python 3.14. Descarga el proyecto desde [GitHub](https://github.com/Vyxugo/allichay) (**Code → Download ZIP**) y, en su carpeta, escribe:

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

En Windows, después de instalar, basta con doble clic en `iniciar.bat`.

Cómo funciona por dentro: [DESARROLLO.md](DESARROLLO.md).

## Proyectos relacionados

* [Tocapu](https://tocapu.inkaverse.com/)
* [inkaverse](https://inkaverse.com/)

## Autores

**Victor-Hugo Baldera-Chapoñan** y **Flavio Lozano-Isla**
