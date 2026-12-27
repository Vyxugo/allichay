"""Celdas correctas en las hojas reales de investigación: de las que escribió la persona al ordenar, cuántas da igual la app.

Uso: python tests/medir_reales.py [nombre]
Las columnas de FUERA no se cuentan: la persona las añadió y no están en la hoja original."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
HOJAS = {"cerveza": ("original", "fb"), "roya_cafe": ("original", "fb"), "cacao": ("ORIGINAL", "FB"), "contaminantes": ("original", "fb"),
         "galletas": ("Original ", "fb"), "germinacion": ("original", "fb"), "injertos": ("original", "dt"), "pasto": ("original", "fb"),
         "siembra": ("original", "fb"), "tec_reproductiva": ("original", "fb")}
FUERA = {"contaminantes": ["n_m"],  # numeró las muestras
         "germinacion": ["nseeds", "D0"], "pasto": ["nseeds", "D0"],  # semillas por placa y un día cero
         "siembra": ["sample"]}  # numeró las muestras
# Lo mismo escrito de otra forma: se compara el dato, no la redacción
IGUAL = {"germinacion": lambda t: t.assign(wing=t["wing"] + " wing"),
         "tec_reproductiva": lambda t: t.assign(testiculo=t["testiculo"].str.replace(r"a$", "o", regex=True)),
         "pasto": lambda t: t.assign(month=t["month"].map({"2017-12-01": "December", "2018-05-01": "May"}))}


def injertos(ref, t, acierto):
    """La persona guardó el promedio de las plantas de cada repetición; la app, todas las plantas. Se promedia igual (sin los ceros)."""
    import pandas as pd
    from allichay.motor import numero
    t = t.assign(v=pd.to_numeric(t["evaluacion"]))
    fechas = {f: f"E{i + 1}" for i, f in enumerate(t["fecha"].unique())}
    medias = {(a, fechas[f], int(r)): g[g > 0].mean() if (g > 0).any() else 0 for (a, f, r), g in t.groupby(["tratamiento", "fecha", "repeticion"])["v"]}
    suyas = ref[ref["trat"].isin(set(t["tratamiento"]))]
    bien = sum(abs(medias.get((x["trat"], x["eval"], int(numero(x["rep"]))), -1) - (numero(x["cri"]) or 0)) < 0.02 for _, x in suyas.iterrows())
    return bien, len(suyas), ["promedios"]


def uno(fu):
    import warnings
    warnings.filterwarnings("ignore")
    from allichay import acierto, motor
    from allichay.forma import acomodar
    from allichay.ia import Clasificador
    o, r = HOJAS[fu]
    p = RAIZ / "datos" / f"investigacion_{fu}.xlsx"
    h = motor.leer(p.name, p.read_bytes())
    f = acomodar(h[o][0])
    tablas = motor.ordenar(motor.analizar(f.g, Clasificador("sin_correcciones", excluir=(fu,)), f.una)[0])[0]
    ref = acierto.tabla(h[r][0]).drop(columns=FUERA.get(fu, []))
    ref = ref[ref.notna().any(axis=1)].reset_index(drop=True)
    ref = IGUAL.get(fu, lambda t: t)(ref)
    if fu == "injertos":
        return fu, *injertos(ref, tablas[0], acierto)
    c = max((acierto.comparar(ref, t) for t in tablas), key=lambda c: c["bien"])
    return fu, c["bien"], int(ref.notna().sum().sum()), [f"{x} {b}/{int(ref[x].notna().sum())}" for x, _, b, _ in c["columnas"] if b < ref[x].notna().sum()]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    elegidas = [f for f in HOJAS if len(sys.argv) < 2 or f in sys.argv[1:]]
    with ProcessPoolExecutor(5) as ex:
        notas = list(ex.map(uno, elegidas))
    for fu, b, n, mal in notas:
        print(f"  {fu:17} {b}/{n} ({b / n:.1%})  {', '.join(mal[:6])}")
    b, n = sum(x[1] for x in notas), sum(x[2] for x in notas)
    print(f"  TOTAL {b}/{n} celdas ({b / n:.1%}); promedio por hoja {sum(x[1] / x[2] for x in notas) / len(notas):.1%}")
