"""Mide la app con tablas públicas de Auto-Tables: compara los datos ordenados con el resultado esperado.

Uso: python tests/medir_autotables.py [examen] [detalle] [separar] [proponer]
proponer: además se pulsa «Pasarlas a filas» cuando la app lo propone, en cualquier tabla, acierte o no.
separar: además se pulsa «Separar en filas» en la columna adecuada, como haría la persona, en las tablas «explode», que son las que lo necesitan.
Una tabla cuenta como lograda si aparecen al menos 95 % de las filas esperadas y no sobra más de 5 %.
"""
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, wait
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
sys.stdout.reconfigure(encoding="utf-8")
import pandas as pd

from allichay import motor
from allichay.forma import acomodar
from allichay.ia import Clasificador
from allichay.juntar import a_filas, con_varios, para_filas, separar
from reparto import leer_csv, reparto

VACIOS = {"", "nan", "none", "na", "n/a", "-", "–", "—", "null", "<na>"}
ia = None


def norma(v):
    if v is None or pd.isna(v):
        return ""
    s = re.sub(r"\s+", " ", str(v)).strip().lower()
    if s in VACIOS:
        return ""
    m = motor.UNIDAD.fullmatch(s) or re.fullmatch(r"[a-z]+[ _]?(\d+)", s)  # la app escribe «52 %» como 52 y «Task 1» como 1
    if m:
        s = m[1]
    n = motor.numero(s.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s) else s)
    return f"{n:.6g}" if n is not None else s


def sin_resumen(t):
    """La app quita promedios y totales a propósito: tampoco se le piden en el resultado esperado."""
    quedan = [i for i, n in enumerate(t[0]) if not motor.RESUMEN.match(str(n))]
    return [[f[i] for i in quedan] for f in t[1:] if not any(motor.RESUMEN.match(str(v)) for v in f)]


def filas(cuadro):
    """Cada fila como conjunto de valores: no importa el orden ni el nombre de las columnas."""
    return Counter(tuple(sorted(Counter(x for x in map(norma, f) if x).items())) for f in cuadro)


def cuenta(tablas):
    return sum((filas(t.astype(object).to_numpy().tolist()) for t in tablas), Counter())


def nota(esperado, obtenido):
    comunes = sum((esperado & obtenido).values())
    return min(comunes / max(1, sum(esperado.values())), comunes / max(1, sum(obtenido.values())))


def medir(d):
    global ia
    ia = ia or Clasificador("sin_correcciones")
    t0 = time.time()
    esperado = filas(sin_resumen(leer_csv(d.ordenado)))
    try:
        (g, _), = motor.leer("data.csv", d.desordenado.read_bytes()).values()
        f = acomodar(g)
        bloques, _ = motor.analizar(f.g, ia, f.una)
        tablas, _ = motor.ordenar(bloques) if bloques else ([], [])
        if "proponer" in sys.argv:
            tablas = [a_filas(t, p)[0] if (p := para_filas(t, ia)) else t for t in tablas]
        obtenido = cuenta(tablas)
        if "separar" in sys.argv and d.tipo == "explode" and nota(esperado, obtenido) < 0.95:
            opciones = [[x if k != i else separar(t, [c])[0] for k, x in enumerate(tablas)] for i, t in enumerate(tablas) for c in con_varios(t.head(5000))[:4]]
            obtenido = max([obtenido, *map(cuenta, opciones)], key=lambda x: nota(esperado, x))
        error = ""
    except Exception as e:
        obtenido, error = Counter(), repr(e)[:90]
    comunes = sum((esperado & obtenido).values())
    r, p = comunes / max(1, sum(esperado.values())), comunes / max(1, sum(obtenido.values()))
    return d.tipo, d.nombre, r >= .95 and p >= .95, r, p, error, time.time() - t0


if __name__ == "__main__":
    dev, examen = reparto()
    grupo = examen if "examen" in sys.argv else dev
    limite = 60  # segundos para todo; lo que no termine cuenta como no logrado y se nombra
    ex = ProcessPoolExecutor(8)
    tareas = {ex.submit(medir, d): d for d in sorted(grupo, key=lambda d: -d.desordenado.stat().st_size)}
    listas, faltan = wait(tareas, timeout=limite)
    ex.kill_workers()
    res = [t.result() for t in listas] + [(d.tipo, d.nombre, False, 0, 0, "no terminó", limite) for d in (tareas[t] for t in faltan)]
    tipos = defaultdict(list)
    for x in res:
        tipos[x[0]].append(x)
    print(f"{'EXAMEN' if grupo is examen else 'DESARROLLO'}: {sum(x[2] for x in res)}/{len(res)} tablas logradas ({100 * sum(x[2] for x in res) / len(res):.0f} %)")
    for t, v in sorted(tipos.items()):
        print(f"  {t:13} {sum(x[2] for x in v):3}/{len(v):<3} errores {sum(bool(x[5]) for x in v)}")
    print("  más lentas:", sorted(((round(x[6], 1), x[1]) for x in res), reverse=True)[:6])
    if "detalle" in sys.argv:
        for x in sorted(res):
            if not x[2]:
                print(f"  - {x[1]:22} encontradas {x[3]:.2f}  correctas {x[4]:.2f}  {x[5]}")
