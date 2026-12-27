"""De qué celda original salió cada celda de la tabla ordenada."""
from dataclasses import replace

import pandas as pd

from . import motor
from .ia import slug
from .juntar import emparejar

BASE = 1_000_000


def _marcar(bloques):
    """Copia de los bloques con un número único en lugar de cada dato medido."""
    sitios, copias = [], []
    for i, b in enumerate(bloques):
        serie = [c for c in b.columnas if c.serie and c.rol == "repeticion"]
        medidas = {c.pos for c in (serie or [c for c in b.columnas if c.numerica and c.rol != "resumen"])}
        filas = []
        for f, d in b.filas:
            nuevo = dict(d)
            for p in medidas:
                if d.get(p) is not None:
                    nuevo[p] = float(BASE + len(sitios))
                    sitios.append((i, f, p))
            filas.append((f, nuevo))
        copias.append(replace(b, filas=filas, avisos=[]))
    return copias, sitios


def seguir(g, bloques, tablas, limite=None):
    """Por cada tabla: ({(fila, columna): celda original}, {columna: [encabezados]}, {(fila, columna): [celdas repetidas en otros bloques]})."""
    copias, sitios = _marcar(bloques)
    marcadas, _ = motor.ordenar(copias, unir=False)
    if len(marcadas) > len(tablas):  # se unieron tablas mirando sus valores: a las marcadas se les hace lo mismo
        marcadas = emparejar(motor.ordenar(bloques, unir=False)[0], [], marcadas)
    if [t.shape for t in marcadas] != [t.shape for t in tablas]:
        return [({}, {}, {}) for _ in tablas]
    titulo = {}
    for f, fila in enumerate(g):
        for c, v in enumerate(fila):
            if v is not None:
                titulo.setdefault(slug(v), (f, c))
    lugares = [{f: n for n, (f, _) in enumerate(b.filas)} for b in bloques]  # al unir tablas, los números de fila no van en orden
    fuera = []
    for real, m in zip(tablas, marcadas):
        celdas, cabezas, dobles = {}, {}, {}
        valores = m.head(limite or len(m)).to_numpy(dtype=object)

        def cabeza(j, sitio):
            if sitio and sitio not in cabezas.setdefault(j, []):
                cabezas[j].append(sitio)

        for r, fila in enumerate(valores):
            origenes = {}  # un dato por bloque: dice de qué fila salen los factores
            for j, v in enumerate(fila):
                if isinstance(v, (int, float)) and not pd.isna(v) and BASE <= v < BASE + len(sitios):
                    i, f, p = sitios[int(v) - BASE]
                    x0 = bloques[i].real(f, p)
                    n, x = motor.numero(g[x0[0]][x0[1]]), real.iat[r, j]
                    if pd.isna(x) or n is None or n == motor.numero(x):
                        celdas[r, j] = x0
                        origenes.setdefault(i, (f, p))
                        b = bloques[i]
                        c = next(c for c in b.columnas if c.pos == p)
                        en_serie = c.serie and c.rol == "repeticion" and b.titulo
                        cabeza(j, (b.donde or titulo.get(slug(b.titulo))) if en_serie else (b.cab[-1], p) if b.cab else None)
            medidas = {j for x, j in celdas if x == r}
            for i, (f, p) in origenes.items():
                b = bloques[i]
                for j, col in enumerate(real.columns):
                    if j in medidas or pd.isna(real.iat[r, j]):
                        continue
                    k = next((c for c in b.columnas if slug(c.nombre) == col and c.rol != "resumen" and not (c.serie and c.rol == "repeticion")), None)
                    sitio = None
                    if k and k.pos < 0:
                        sitio = b.origen.get((f, k.pos))
                    elif k:
                        sitio = next((b.real(x, k.pos) for x, d in reversed(b.filas[:lugares[i][f] + 1]) if d.get(k.pos) is not None), None)
                        for x in b.cab:  # un encabezado combinado aparece en varias filas
                            if x == b.cab[-1] or slug(g[x][k.pos] or "") == col:
                                cabeza(j, (x, k.pos))
                    else:
                        c = next(c for c in b.columnas if c.pos == p)
                        if c.serie and b.cab and str(c.serie[1]) == str(real.iat[r, j]):
                            sitio = (b.cab[-1], p)
                    if sitio and (r, j) not in celdas:
                        celdas[r, j] = sitio
                    elif sitio and sitio != celdas[r, j]:
                        dobles.setdefault((r, j), []).append(sitio)
        fuera.append((celdas, cabezas, dobles))
    return fuera


def _texto(v):
    if v is None or pd.isna(v):
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)[:60]


def escena(g, tabla, celdas, cabezas, dobles, quitadas=(), filas=14, columnas=8):
    """Lo que la pantalla necesita para mover las primeras celdas desde su origen hasta su destino.

    quitadas: celdas que el motor registró como promedio o total. Son las únicas que se tachan."""
    inicio = min([f for f, _ in celdas.values()] + [f for v in cabezas.values() for f, _ in v], default=0)
    usadas = sorted({c for f, c in [*celdas.values(), *(x for v in cabezas.values() for x in v)] if inicio <= f < inicio + filas})
    cols = [c for c in range(max((len(x) for x in g), default=0)) if any(g[f][c] is not None for f in range(inicio, min(len(g), inicio + filas)))]
    if len(cols) > columnas:
        cols = sorted((usadas + [c for c in cols if c not in usadas])[:columnas])
    pc = {c: i for i, c in enumerate(cols)}

    def visible(x):
        return x and inicio <= x[0] < inicio + filas and x[1] in pc

    def lugar(x):
        return [x[0] - inicio, pc[x[1]]]

    destino = sorted({r for (r, _), x in celdas.items() if visible(x)})[:filas] or list(range(min(filas, len(tabla))))
    pr = {r: i for i, r in enumerate(destino)}
    vuelos, vistas = [], set()
    for r in destino:
        for j in range(min(len(tabla.columns), columnas)):
            x, final = celdas.get((r, j)), _texto(tabla.iat[r, j])
            if visible(x):
                vistas.add(x)
                vuelos.append({"de": lugar(x), "a": [pr[r], j], "antes": _texto(g[x[0]][x[1]]), "despues": final or "falta", "duda": not final})
            else:
                vuelos.append({"de": None, "a": [pr[r], j], "antes": "", "despues": final or "falta", "duda": not final})
            for x in dobles.get((r, j), []):
                if visible(x):
                    vistas.add(x)
                    vuelos.append({"de": lugar(x), "a": [pr[r], j], "antes": _texto(g[x[0]][x[1]]), "despues": final, "duda": False, "doble": True})
    for j in range(min(len(tabla.columns), columnas)):
        v = [x for x in cabezas.get(j, []) if visible(x)]
        if not v:
            vuelos.append({"de": None, "a": [-1, j], "antes": "", "despues": str(tabla.columns[j]), "duda": False})
        for x in v:
            if x:
                vistas.add(x)
                vuelos.append({"de": lugar(x), "a": [-1, j], "antes": _texto(g[x[0]][x[1]]), "despues": str(tabla.columns[j]), "duda": False})
    # Lo que sí pasa a la tabla pero a una fila que no cabe en la vista: baja y sale, no se tacha.
    otras = [*celdas.items(), *((k, x) for k, v in dobles.items() for x in v)]
    for (r, j), x in otras:
        if j < columnas and visible(x) and x not in vistas:
            vistas.add(x)
            vuelos.append({"de": lugar(x), "a": [len(destino), j], "antes": _texto(g[x[0]][x[1]]), "despues": _texto(tabla.iat[r, j]), "duda": False, "sigue": True})
    ultima = min(len(g), inicio + filas)
    sobran = [{"de": lugar((f, c)), "antes": _texto(g[f][c]), "quitada": (f, c) in quitadas} for f in range(inicio, ultima) for c in cols
              if g[f][c] is not None and (f, c) not in vistas]
    return {"antes": {"filas": ultima - inicio, "columnas": len(cols), "primera": inicio + 1, "letras": [motor.letra(c) for c in cols]},
            "despues": {"filas": len(destino), "columnas": [str(c) for c in tabla.columns[:columnas]], "total": len(tabla), "ancho": len(tabla.columns)},
            "vuelos": vuelos, "sobran": sobran}
