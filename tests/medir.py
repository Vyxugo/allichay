"""Mide la IA (dejando fuera un archivo cada vez) y el resultado completo por archivo."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).parents[1]
sys.path.insert(0, str(RAIZ))
sys.stdout.reconfigure(encoding="utf-8")
from allichay import motor
from allichay.forma import acomodar
from allichay.ia import Clasificador, ejemplos, rasgos

NADA = RAIZ / "no_existe.jsonl"
filas = [f for f in ejemplos() if f[0] != "vocabulario"]
fuentes = sorted({f[0] for f in filas})
web = [f for f in fuentes if f.startswith("web")]


def papeles(fuera):
    """Aciertos en los archivos de `fuera` con un modelo que no los vio. El perfil de los valores ya está en columnas.xlsx."""
    vec, modelo, _ = Clasificador(NADA, excluir=fuera)._listo
    suyas = [f for f in filas if f[0] in fuera]
    dice = modelo.predict(vec.transform([rasgos(*f[1:4], f[5], f[6]) for f in suyas]))
    return [("web" if f[0] in web else f[0] if f[0] == "bases simuladas" else "investigación y café", f[4], bool(d == f[4])) for f, d in zip(suyas, dice)]


# Columnas numéricas de la versión ordenada que aparecen iguales en el resultado
PARES = {"cerveza": ("original", "fb"), "roya_cafe": ("original", "fb"), "cacao": ("ORIGINAL", "FB"),
         "contaminantes": ("original", "fb"), "galletas": ("Original ", "fb"), "germinacion": ("original", "fb"),
         "injertos": ("original", "dt"), "pasto": ("original", "fb"), "siembra": ("original", "fb"),
         "tec_reproductiva": ("original", "fb"), "camelidos": ("original-2", "fb")}


def firma(s):
    v = [motor.numero(x) for x in s if not pd.isna(x)]
    return sorted(round(x, 1) for x in v if x is not None)


def igual(a, b):
    return len(a) == len(b) and sum(abs(x - y) <= 0.11 for x, y in zip(a, b)) >= 0.99 * len(a)


def contiene(g, columna):
    """¿Los valores de la referencia están escritos en la hoja original? Si se midieron aparte, nadie puede sacarlos de ella."""
    hay = Counter(round(x, 1) for f in g for v in f if (x := motor.numero(v)) is not None)
    v = Counter(firma(columna))
    return sum((v & hay).values()) >= 0.9 * sum(v.values())


def completo(fu):
    o, r = PARES[fu]
    p = RAIZ / "datos" / f"investigacion_{fu}.xlsx"
    hojas = motor.leer(p.name, p.read_bytes())
    f = acomodar(hojas[o][0])
    ts, _ = motor.ordenar(motor.analizar(f.g, Clasificador(NADA, excluir=(fu,)), f.una)[0])
    # La referencia se lee tal cual: la primera fila es el encabezado
    g = [x for x in hojas[r][0] if any(v is not None for v in x)]
    ref = pd.DataFrame(g[1:], columns=[motor.letra(i) if v is None else str(v) for i, v in enumerate(g[0])]).dropna(axis=1, how="all")
    ref = ref.loc[:, ~ref.columns.duplicated()]
    sal = [firma(t[c]) for t in ts for c in t.columns]
    cols = [c for c in ref.columns if len(firma(ref[c])) > 0.5 * len(ref)]
    ok = [c for c in cols if any(igual(firma(ref[c]), s) for s in sal)]
    posibles = [c for c in cols if c in ok or contiene(hojas[o][0], ref[c])]
    print(f"  {fu:17} {len(ok)}/{len(cols)}  en la hoja: {len(ok)}/{len(posibles)}  tablas={[t.shape for t in ts][:6]} esperado={ref.shape}", flush=True)
    return len(ok), len(posibles), len(cols)


if __name__ == "__main__":
    # Los archivos de la web se dejan fuera en ocho grupos: uno por uno serían 75 entrenamientos
    grupos = [(f,) for f in fuentes if f not in web] + [tuple(web[i::8]) for i in range(8) if web[i::8]]
    with ProcessPoolExecutor(6) as ex:
        notas = [x for r in ex.map(papeles, grupos) for x in r]
        print(f"IA con archivos no vistos ({len(filas)} encabezados, {len(fuentes)} archivos):")
        for k in (0, 1):
            tot, bien = Counter(x[k] for x in notas), Counter(x[k] for x in notas if x[2])
            for g in sorted(tot):
                print(f"  {g:22} {bien[g]}/{tot[g]} = {bien[g] / tot[g]:.1%}")
        print("\nResultado completo (columnas numéricas recuperadas):", flush=True)
        ok, posibles, todas = map(sum, zip(*ex.map(completo, PARES)))
    print(f"  TOTAL {ok}/{todas} ({ok / todas:.0%}); de las que están en la hoja, {ok}/{posibles} ({ok / posibles:.0%})")
