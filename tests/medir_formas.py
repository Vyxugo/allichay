"""Mide la app con hojas fabricadas por desordenar.py: qué parte sale bien con cada costumbre.

Uso: python tests/medir_formas.py [examen] [cuantas]
Las semillas de examen (desde 1 000 000) son otras hojas: no se usan para mejorar. Una hoja cuenta como lograda si aparecen
al menos 95 % de las filas esperadas y no sobra más de 5 %, igual que en medir_autotables.py.
"""
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
sys.stdout.reconfigure(encoding="utf-8")
from allichay import motor
from allichay.forma import acomodar
from allichay.ia import Clasificador
from desordenar import FORMAS, hoja
from medir_autotables import cuenta, filas, nota

ia = None


def medir(x):
    global ia
    ia = ia or Clasificador("sin_correcciones")
    semilla, forma = x
    g, bien, fs, costumbres = hoja(semilla, FORMAS[forma])
    g = [[motor._limpiar(v) for v in f] for f in g]  # como lo entrega motor.leer
    try:
        f = acomodar(g)
        tablas = motor.ordenar(motor.analizar(f.g, ia, f.una)[0])[0]
        n = nota(filas(bien[1:]), cuenta(tablas))
        error = ""
    except Exception as e:
        n, error = 0, repr(e)[:90]
    return semilla, costumbres, n, error, not any(isinstance(v, float) for f in bien for v in f)


if __name__ == "__main__":
    cuantas = next((int(x) for x in sys.argv if x.isdigit()), 1000)
    base = 1_000_000 if "examen" in sys.argv else 0
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(medir, [(base + i, i % len(FORMAS)) for i in range(cuantas)], chunksize=20))
    por = defaultdict(list)
    for s, cs, n, error, _ in res:
        for c in cs:
            por[c].append(n >= .95)
        if len(cs) == 1:
            por[f"{cs[0]} (sin nada más)"].append(n >= .95)
    print(f"{'EXAMEN' if base else 'DESARROLLO'}: {sum(x[2] >= .95 for x in res)}/{len(res)} hojas logradas; errores {sum(bool(x[3]) for x in res)}")
    for c, v in sorted(por.items(), key=lambda x: sum(x[1]) / len(x[1])):
        print(f"  {c:42} {sum(v):4}/{len(v):<4} {sum(v) / len(v):.0%}")
    for x in [x for x in res if x[3]][:5]:
        print("  error", x[0], x[1], x[3])
    if "detalle" in sys.argv:
        for x in sorted((x for x in res if x[2] < .95), key=lambda x: len(x[1]))[:25]:
            print("  -", x[0], x[1], round(x[2], 2))
