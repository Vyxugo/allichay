"""Qué archivo de datos/ sirve para aprender y cuál es de examen (no se mira hasta el final). Lo dice datos/indice.xlsx."""
import csv
import re
import sys
from collections import Counter, namedtuple
from functools import lru_cache
from pathlib import Path

from openpyxl import load_workbook

DATOS = Path(__file__).parents[1] / "datos"
Caso = namedtuple("Caso", "nombre tipo pasos desordenado ordenado")


@lru_cache(1)
def indice():
    """{archivo: su fila del índice}. Un archivo copiado a mano no hace falta que esté."""
    libro = load_workbook(DATOS / "indice.xlsx", read_only=True)
    cab, *filas = libro["indice"].iter_rows(values_only=True)
    libro.close()
    return {f[0]: dict(zip(cab, f)) for f in filas if f[0]}


def uso(p):
    return indice().get(p.name, {}).get("uso", "aprender")


def leer_csv(p):
    csv.field_size_limit(10**9)
    with open(p, encoding="utf-8-sig", errors="replace", newline="") as f:
        g = [[re.sub(r"\s+", " ", v).strip() or None for v in fila] for fila in csv.reader(f)]
    n = max(map(len, g), default=0)
    return [f + [None] * (n - len(f)) for f in g]


def reparto():
    """Las tablas públicas, mitad y mitad por tipo. Las que tienen el mismo encabezado están siempre en el mismo grupo."""
    grupos = {"aprender": [], "examen": []}
    for n, f in indice().items():
        if n.startswith("publica_") and f["estado"] == "desordenado":
            grupos[f["uso"]].append(Caso(f["caso"], f["tipo"], f["pasos"], DATOS / n, DATOS / n.replace("_desordenado", "_ordenado")))
    return grupos["aprender"], grupos["examen"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    dev, ex = reparto()
    print("desarrollo", len(dev), dict(Counter(d.tipo for d in dev)))
    print("examen    ", len(ex), dict(Counter(d.tipo for d in ex)))
    en_carpeta = {p.name for p in DATOS.iterdir() if p.is_file() and not p.name.startswith("~$")} - {"indice.xlsx", "columnas.xlsx"}
    print("en el índice y no en la carpeta:", sorted(set(indice()) - en_carpeta), "\nen la carpeta y no en el índice:", sorted(en_carpeta - set(indice())))
