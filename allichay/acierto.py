"""¿Cuánto acertó la app? Compara su tabla con la que una persona ordenó a mano."""
from collections import defaultdict

import pandas as pd

from .ia import slug
from .motor import numero

LIMITE = 1500  # filas que se emparejan una por una


def _norma(v):
    if v is None or v is pd.NaT or isinstance(v, float) and pd.isna(v) or v is pd.NA:
        return ""
    n = numero(v)
    return f"{round(n, 4) + 0:.4f}" if n is not None else " ".join(str(v).split()).casefold()


def tabla(g):
    """La hoja de la persona: el encabezado está en la primera fila con datos."""
    g = [f for f in g if any(v is not None for v in f)]
    if len(g) < 2:
        return None
    cs = [c for c, v in enumerate(g[0]) if v is not None]
    nombres = []
    for c in cs:
        n = str(g[0][c])
        nombres.append(n if n not in nombres else f"{n} ({c + 1})")
    return pd.DataFrame([[f[c] for c in cs] for f in g[1:]], columns=nombres, dtype=object) if cs else None


def _columnas(a, b):
    """{columna de la persona: columna de la app}: por sus valores; si empatan, por el nombre."""
    notas = []
    cuenta = {x: pd.Series(v).value_counts() for x, v in b.items()}
    for i, (c, v) in enumerate(a.items()):
        suya = pd.Series(v).value_counts()
        llenas = sum(x != "" for x in v)
        for j, x in enumerate(b):
            comun = suya.index.intersection(cuenta[x].index).drop("", errors="ignore")
            valores = suya[comun].combine(cuenta[x][comun], min).sum() / max(1, llenas) if len(comun) else 0
            nombre = slug(c) == slug(x)
            if valores >= 0.5 or nombre:
                notas.append((-(valores + 0.5 * nombre), i, j, c, x))
    pares = {}
    for *_, c, x in sorted(notas, key=lambda n: n[:3]):
        if c not in pares and x not in pares.values():
            pares[c] = x
    return pares


def comparar(suya, app):
    """{bien, total, columnas: [(la tuya, la de la app o None, bien, total)], faltan, sobran, distintas: [(fila, columna, tú, app)]}

    Se cuentan las celdas con algún dato. No importa el orden de las filas ni de las columnas, ni cómo se llamen."""
    a = {c: [_norma(v) for v in suya[c]] for c in suya.columns}
    b = {str(c): [_norma(v) for v in app[c].astype(object)] for c in app.columns}
    pares = _columnas(a, b)
    fa = list(zip(*(a[c] for c in pares))) if pares else [()] * len(suya)
    fb = list(zip(*(b[x] for x in pares.values()))) if pares else []
    libres = defaultdict(list)
    for j in reversed(range(len(fb))):
        libres[fb[j]].append(j)
    con, quedan = {}, []
    for i, f in enumerate(fa):
        if pares and libres[f]:
            con[i] = libres[f].pop()
        else:
            quedan.append(i)
    resto = sorted(j for v in libres.values() for j in v)
    # Las que no son idénticas: la que más datos comparte; al menos la mitad de ellos
    for i in quedan[:LIMITE]:
        mejor = max(resto[:LIMITE], key=lambda j: (sum(p == q != "" for p, q in zip(fa[i], fb[j])), -abs(i - j)), default=None)
        if mejor is not None and sum(p == q != "" for p, q in zip(fa[i], fb[mejor])) >= 0.5 * max(1, sum(p != "" for p in fa[i])):
            con[i] = mejor
            resto.remove(mejor)
    originales = {x: app[c].tolist() for c, x in zip(app.columns, b)}
    columnas, distintas = [], []
    for c in a:
        x, bien, total = pares.get(c), 0, 0
        for i, v in enumerate(a[c]):
            w = b[x][con[i]] if x is not None and i in con else ""
            if v or w:
                total += 1
                bien += v == w
                if v != w and i in con and x is not None:
                    distintas.append((i + 2, c, suya[c].iloc[i], originales[x][con[i]]))
        columnas.append((c, x, bien, total))
    return {"bien": sum(x[2] for x in columnas), "total": sum(x[3] for x in columnas), "columnas": columnas,
            "faltan": len(fa) - len(con), "sobran": len(app) - len(con), "distintas": sorted(distintas, key=lambda x: x[0])}


def mejor(hojas, tablas):
    """La hoja de la persona y la tabla de la app que más se parecen: (hoja, número de tabla, comparación) o None."""
    out = None
    for h, (g, _) in hojas.items():
        suya = tabla(g)
        for i, t in enumerate(tablas) if suya is not None else ():
            r = comparar(suya, t)
            if r["bien"] and (out is None or r["bien"] ** 2 / r["total"] > out[2]["bien"] ** 2 / out[2]["total"]):
                out = (h, i, r)
    return out
