"""Porcentaje de celdas correctas en pares de archivos: datos/NOMBRE_desordenado.xlsx y NOMBRE_ordenado.xlsx.

Para probar con más archivos basta con copiar otro par en esa carpeta. Se ordena cada hoja sin ayuda; las columnas con varios
valores por celda se separan, como haría la persona. Una columna que la hoja original no trae cuenta como error.
"""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).parents[1]
sys.path[:0] = [str(RAIZ), str(Path(__file__).parent)]
sys.stdout.reconfigure(encoding="utf-8")
from allichay import motor
from allichay.forma import acomodar
from allichay.ia import Clasificador
from allichay.juntar import con_varios, separar
from medir_autotables import norma
from reparto import DATOS, uso


def ordenar(g, ia, hoja):
    f = acomodar(g)
    tablas = motor.ordenar(motor.analizar(f.g, ia, f.una, hoja)[0])[0]
    return [separar(t, con_varios(t))[0] for t in tablas]


def comparar(esperada, t):
    """Celdas correctas: cada columna esperada se busca en la que más se le parece, fila por fila según las columnas en común."""
    cab, filas = esperada[0], esperada[1:]
    a = {c: [norma(f[i]) for f in filas] for i, c in enumerate(cab)}
    b = {c: [norma(v) for v in t[c].astype(object)] for c in t.columns}
    pares = {}
    for c, v in a.items():
        libres = [x for x in b if x not in pares.values()]
        nota = {x: sum((Counter(v) & Counter(b[x])).values()) for x in libres}
        mejor = max(nota, key=nota.get, default=None)
        if mejor is not None and nota[mejor] >= 0.5 * len(v):
            pares[c] = mejor
    # Primero las filas idénticas; las demás se emparejan con la que más celdas comparte
    fa = [tuple(a[c][i] for c in pares) for i in range(len(filas))]
    fb = Counter(tuple(b[x][i] for x in pares.values()) for i in range(len(t)))
    bien, faltan = 0, []
    for x in fa:
        if fb[x] > 0:
            fb[x] -= 1
            bien += len(pares)
        else:
            faltan.append(x)
    resto = list(fb.elements())
    for x in faltan:
        if not resto:
            break
        k = max(range(len(resto)), key=lambda i: sum(p == q for p, q in zip(x, resto[i])))
        bien += sum(p == q for p, q in zip(x, resto.pop(k)))
    return bien, [c for c in cab if c not in pares]


def medir(p):
    ia = Clasificador("sin_correcciones")
    suyo = p.with_name(p.name.replace("_desordenado", "_ordenado"))
    try:
        tablas = [(h, t) for h, (g, _) in motor.leer(p.name, p.read_bytes()).items() for t in ordenar(g, ia, h)]
        error = ""
    except Exception as e:
        tablas, error = [], repr(e)[:200]
    lineas, total, buenas = [], 0, 0
    for hoja, (g, _) in motor.leer(suyo.name, suyo.read_bytes()).items():
        n = (len(g) - 1) * len(g[0])
        (bien, sin), h, t = max(((comparar(g, t), h, t) for h, t in tablas), key=lambda x: x[0][0], default=((0, []), "", None))
        total, buenas = total + n, buenas + bien
        lineas.append(f"  {hoja:14} {bien}/{n} ({bien / max(1, n):.1%})  de «{h}» {t.shape if t is not None else ''}, esperado {(len(g) - 1, len(g[0]))}"
                      + (f"  faltan columnas: {', '.join(map(str, sin))}" if sin else ""))
    return p.stem.replace("_desordenado", ""), buenas, total, lineas, error, uso(p) == "examen"


if __name__ == "__main__":
    pares = [p for p in sorted(DATOS.glob("*_desordenado.xlsx")) if p.with_name(p.name.replace("_desordenado", "_ordenado")).exists()]
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(medir, pares))
    for examen in (False, True):
        suyos = [r for r in res if r[5] == examen]
        if not suyos:
            continue
        print("EXAMEN (solo la nota)" if examen else "DESARROLLO")
        for nombre, bien, total, lineas, error, _ in suyos:
            print(f" {nombre:26} {bien}/{total} ({bien / total:.1%}) {error}")
            if not examen:
                print("\n".join(lineas))
        a, b = sum(r[1] for r in suyos), sum(r[2] for r in suyos)
        print(f" TOTAL {a}/{b} celdas correctas ({a / b:.1%})\n")
