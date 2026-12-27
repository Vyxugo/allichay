"""Mide la app con hojas de los diseños experimentales más usados (ver disenos.py).

Uso: python tests/medir_disenos.py [examen] [cuantas] [detalle]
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
from disenos import ensayo_de
from medir_autotables import cuenta, filas, nota

ia = None


def medir(semilla):
    global ia
    ia = ia or Clasificador("sin_correcciones")
    g, bien, d, f = ensayo_de(semilla)
    try:
        x = acomodar([[motor._limpiar(v) for v in r] for r in g])
        return semilla, d, f, nota(filas(bien[1:]), cuenta(motor.ordenar(motor.analizar(x.g, ia, x.una)[0])[0])), ""
    except Exception as e:
        return semilla, d, f, 0, repr(e)[:90]


if __name__ == "__main__":
    n, base = next((int(x) for x in sys.argv if x.isdigit()), 510), 1_000_008 if "examen" in sys.argv else 0
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(medir, range(base, base + n), chunksize=20))
    print(f"{'EXAMEN' if base else 'DESARROLLO'}: {sum(x[3] >= .95 for x in res)}/{n} hojas logradas; errores {sum(bool(x[4]) for x in res)}")
    for k in (1, 2):
        por = defaultdict(list)
        for x in res:
            por[x[k]].append(x[3] >= .95)
        print("  " + "; ".join(f"{c} {sum(v)}/{len(v)}" for c, v in sorted(por.items(), key=lambda x: sum(x[1]) / len(x[1]))))
    if "detalle" in sys.argv:
        vistos = defaultdict(int)
        for x in res:
            if x[3] < .95 and vistos[x[1:3]] < 2:
                vistos[x[1:3]] += 1
                print("  -", *x[:3], round(x[3], 2), x[4])
