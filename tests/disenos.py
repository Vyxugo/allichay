"""Fabrica hojas de ensayos con los diseños experimentales más usados, escritas como en el campo, y su versión ordenada.

`ensayo_de(semilla)` devuelve (hoja, tabla ordenada, diseño, forma de escribirla). La misma semilla da siempre lo mismo.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from desordenar import _bloques, _lado, _media

VARIEDADES = ["Canchán", "Yungay", "Unica", "Huayro", "Peruanita", "Amarilis", "Perricholi", "Andina", "Mariva", "Serranita", "Tomasa", "Capiro"]
ABONOS = ["Testigo", "Compost", "Guano", "Urea", "Biol", "Humus", "Gallinaza", "Bokashi"]
ROMANOS = ["I", "II", "III", "IV", "V", "VI"]
MEDIDAS = {"rendimiento_kg": (8, 60, 1), "altura_cm": (20, 180, 1), "peso_g": (40, 900, 1), "severidad": ("baja", "media", "alta"), "color": ("verde", "amarillo", "morado")}


def _medidas(a, n):
    return a.sample(sorted(MEDIDAS), n)


def _valor(a, m):
    x = MEDIDAS[m]
    return a.choice(x) if isinstance(x[0], str) else round(a.uniform(*x[:2]), x[2])


def _numerica(a):
    return a.choice(["rendimiento_kg", "altura_cm", "peso_g"])


def _mezcla(a, x):
    return a.sample(x, len(x))


# ---------- Diseños: (factores, filas sin las medidas) ----------

def dca(a):
    t = a.sample(ABONOS, a.randint(3, 6))
    n = a.randint(3, 5)
    return ["tratamiento", "repeticion"], [[x, r] for x in t for r in range(1, n + 1)]


def dca_desbalanceado(a):
    t = a.sample(ABONOS, a.randint(3, 5))
    n = [a.randint(3, 6) for _ in t]
    n[0], n[1] = 3, 5
    return ["tratamiento", "repeticion"], [[x, r] for x, k in zip(t, n) for r in range(1, k + 1)]


def dbca(a):
    t = a.sample(VARIEDADES, a.randint(3, 7))
    return ["bloque", "variedad"], [[b, x] for b in range(1, a.randint(3, 5) + 1) for x in _mezcla(a, t)]


def cuadrado_latino(a):
    k = a.randint(4, 6)
    t, f, c = a.sample(ABONOS, k), _mezcla(a, range(k)), _mezcla(a, range(k))
    return ["fila", "columna", "tratamiento"], [[i + 1, j + 1, t[(f[i] + c[j]) % k]] for i in range(k) for j in range(k)]


def grecolatino(a):
    t, u = a.sample(VARIEDADES, 5), a.sample(ABONOS, 5)
    return ["fila", "columna", "variedad", "abono"], [[i + 1, j + 1, t[(i + j) % 5], u[(i + 2 * j) % 5]] for i in range(5) for j in range(5)]


def factorial(a):
    t, u, b = a.sample(VARIEDADES, a.randint(2, 4)), a.choice(([0, 50, 100], [0, 80, 160, 240])), a.randint(3, 4)
    return ["bloque", "variedad", "dosis"], [[r, x, y] for r in range(1, b + 1) for x in t for y in u]


def parcelas_divididas(a):
    t, u, b = a.sample(["goteo", "surco", "aspersión", "secano"], a.randint(2, 3)), a.sample(VARIEDADES, a.randint(3, 5)), a.randint(3, 4)
    return ["bloque", "riego", "variedad"], [[r, x, y] for r in range(1, b + 1) for x in _mezcla(a, t) for y in _mezcla(a, u)]


def parcelas_subdivididas(a):
    t, u, v = a.sample(["goteo", "surco", "secano"], 2), a.sample(VARIEDADES, 3), [0, 60, 120]
    return ["bloque", "riego", "variedad", "dosis"], [[r, x, y, z] for r in range(1, 4) for x in _mezcla(a, t) for y in _mezcla(a, u) for z in _mezcla(a, v)]


def franjas(a):
    t, u = a.sample(["arado", "rastra", "labranza cero"], 3), a.sample(ABONOS, a.randint(3, 4))
    return ["bloque", "labranza", "abono"], [[r, x, y] for r in range(1, 4) for x in _mezcla(a, t) for y in u]


def aumentado(a):
    """Pocos testigos en todos los bloques y muchas entradas nuevas, cada una en un solo bloque."""
    testigos, b, n = a.sample(VARIEDADES, a.randint(2, 3)), a.randint(3, 5), a.randint(4, 7)
    return ["bloque", "genotipo"], [[r, x] for r in range(1, b + 1) for x in _mezcla(a, [*testigos, *[f"G{(r - 1) * n + i:03}" for i in range(1, n + 1)]])]


def latice(a):
    """k² entradas en bloques de k; en cada repetición los bloques cambian."""
    k, e = a.choice((3, 4)), "entrada"
    cuadro = [[i * k + j + 1 for j in range(k)] for i in range(k)]
    reps = [cuadro, [list(x) for x in zip(*cuadro)]] + ([[[cuadro[i][(i + s) % k] for i in range(k)] for s in range(k)]] if a.random() < .5 else [])
    return ["repeticion", "bloque", e], [[r, b, f"E{x:02}"] for r, bs in enumerate(reps, 1) for b, xs in enumerate(bs, 1) for x in _mezcla(a, xs)]


def alfa_latice(a):
    k, s = a.choice((3, 4)), a.choice((5, 6))
    return ["repeticion", "bloque", "entrada"], [[r + 1, b + 1, f"E{((b + r * j) % s) + s * j + 1:02}"] for r in range(3) for b in range(s) for j in range(k)]


def bloques_incompletos(a):
    """Balanceado: 7 tratamientos en 7 bloques de 3, cada pareja se encuentra una vez."""
    t = a.sample(VARIEDADES, 7)
    return ["bloque", "variedad"], [[b + 1, t[(b + d) % 7]] for b in range(7) for d in (0, 1, 3)]


def medidas_repetidas(a):
    t, d = a.sample(ABONOS, a.randint(3, 4)), a.choice(([15, 30, 45], [7, 14, 21, 28]))
    return ["bloque", "tratamiento", "dia"], [[b, x, y] for b in range(1, 4) for x in t for y in d]


def varias_localidades(a):
    t = a.sample(VARIEDADES, a.randint(3, 5))
    return ["localidad", "bloque", "variedad"], [[s, b, x] for s in a.sample(["Cusco", "Junín", "Puno", "Cajamarca"], a.randint(2, 3)) for b in range(1, 4) for x in t]


def anidado(a):
    return ["finca", "lote", "muestra"], [[f, f"{f[0]}{x}", m] for f in a.sample(["Alto", "Bajo", "Centro", "Dorado"], 3) for x in range(1, 4) for m in range(1, 4)]


def cruzado(a):
    """Cada animal recibe todas las dietas, una por periodo."""
    d = a.sample(["pasto", "ensilado", "heno", "concentrado"], a.randint(3, 4))
    k = len(d)
    return ["animal", "periodo", "dieta"], [[f"Vaca {i + 1:02}", p + 1, d[(i + p) % k]] for i in range(k * 2) for p in range(k)]


DISENOS = (dca, dca_desbalanceado, dbca, cuadrado_latino, grecolatino, factorial, parcelas_divididas, parcelas_subdivididas, franjas, aumentado, latice,
           alfa_latice, bloques_incompletos, medidas_repetidas, varias_localidades, anidado, cruzado)


# ---------- Maneras de escribirlos. Cada una devuelve (hoja, factores, variables, filas) o None si no va con ese diseño ----------

def libro_de_campo(a, d, fs, filas):
    """Una fila por parcela, en el orden del campo."""
    vs = _medidas(a, a.randint(1, 3))
    x = [[*f, *[_valor(a, v) for v in vs]] for f in filas]
    if a.random() < .5:
        x = [[101 + i, *f] for i, f in enumerate(x)]
        fs = ["parcela", *fs]
    return [[*fs, *vs], *x], fs, vs, x


def una_vez(a, d, fs, filas):
    """Lo mismo, con el bloque y la parcela grande escritos una sola vez."""
    vs = _medidas(a, a.randint(1, 3))
    x = [[*f, *[_valor(a, v) for v in vs]] for f in filas]
    g, antes = [], []
    for f in x:
        g.append([None if j < len(fs) - 1 and f[:j + 1] == antes[:j + 1] else v for j, v in enumerate(f)])
        antes = f
    return [[*fs, *vs], *g], fs, vs, x


def cuadro_de_doble_entrada(a, d, fs, filas):
    """Tratamientos en filas y bloques en columnas, con su total y su promedio, como en los libros de estadística."""
    if d in (cuadrado_latino, grecolatino, aumentado, latice, alfa_latice, anidado, cruzado, varias_localidades, medidas_repetidas, bloques_incompletos):
        return None
    k = next(i for i, x in enumerate(fs) if x in ("bloque", "repeticion"))
    v, otros = _numerica(a), [i for i in range(len(fs)) if i != k]
    reales = {tuple(f) for f in filas}
    if d is dca_desbalanceado:  # en el cuadro quedan casillas vacías: son repeticiones que faltan
        filas = [[t, r] for t in dict.fromkeys(f[0] for f in filas) for r in range(1, max(f[1] for f in filas) + 1)]
    x = sorted([[*[f[i] for i in otros], f[k], _valor(a, v) if tuple(f) in reales else None] for f in filas], key=lambda f: (list(map(str, f[:-2])), f[-2]))
    grupos, reps = {}, sorted({f[-2] for f in x})
    for f in x:
        grupos.setdefault(tuple(f[:-2]), {})[f[-2]] = f[-1]
    nombre = a.choice((lambda r: ROMANOS[r - 1], lambda r: f"Bloque {r}" if fs[k] == "bloque" else f"Rep {r}", lambda r: f"{'B' if fs[k] == 'bloque' else 'R'}{r}"))
    resumen = a.random() < .5
    g = [[*[fs[i] for i in otros], *[nombre(r) for r in reps], *(["Total", "Promedio"] if resumen else [])]]
    for c, y in grupos.items():
        n = [y.get(r) for r in reps]
        hay = [z for z in n if z is not None]
        g.append([*c, *n, *([round(sum(hay), 1), _media(hay)] if resumen else [])])
    if a.random() < .6:
        g = [[f"{v.replace('_', ' ').capitalize()}", *[None] * (len(g[0]) - 1)], *g]
    return g, [*[fs[i] for i in otros], fs[k]], [v], x


def dos_factores_arriba(a, d, fs, filas):
    """Un factor en el encabezado de arriba y el otro debajo; cada fila es un bloque."""
    if d not in (factorial, parcelas_divididas, franjas):
        return None
    v = _numerica(a)
    x = [[*f, _valor(a, v)] for f in filas]
    A, B, R = (list(dict.fromkeys(f[i] for f in x)) for i in (1, 2, 0))
    y = {tuple(f[:3]): f[3] for f in x}
    return [[None, *sum([[p, *[None] * (len(B) - 1)] for p in A], [])], [fs[0], *[q for _ in A for q in B]], *[[r, *[y[r, p, q] for p in A for q in B]] for r in R]], fs, [v], x


def croquis(a, d, fs, filas):
    """El plano del campo: en cada cuadro, el tratamiento y su valor."""
    if d is not cuadrado_latino:
        return None
    v, k = _numerica(a), max(f[0] for f in filas)
    x = [[*f, _valor(a, v)] for f in filas]
    y = {(f[0], f[1]): f for f in x}
    cab = ["fila", *[f"Col {j}" for j in range(1, k + 1)]]
    junto = a.choice(("{} {}", "{}: {}", "{} ({})", "{}\n{}"))
    return [cab, *[[i, *[junto.format(y[i, j][2], y[i, j][3]) for j in range(1, k + 1)]] for i in range(1, k + 1)]], fs, [v], x


def croquis_doble(a, d, fs, filas):
    """Dos planos: uno con los tratamientos y otro con los valores."""
    if d is not cuadrado_latino:
        return None
    v, k = _numerica(a), max(f[0] for f in filas)
    x = [[*f, _valor(a, v)] for f in filas]
    y = {(f[0], f[1]): f for f in x}
    p = [[[t], ["fila", *[f"C{j}" for j in range(1, k + 1)]], *[[i, *[y[i, j][c] for j in range(1, k + 1)]] for i in range(1, k + 1)]] for t, c in ((fs[2], 2), (v, 3))]
    return (_bloques(p) if a.random() < .5 else _lado([[f + [None] * (k + 1 - len(f)) for f in q] for q in p])), fs, [v], x


def bloques_al_lado(a, d, fs, filas):
    """Cada bloque es una lista propia, una al lado de otra: en el aumentado cada una tiene otras entradas."""
    if d not in (aumentado, bloques_incompletos, dbca):
        return None
    v = _numerica(a)
    x = [[*f, _valor(a, v)] for f in filas]
    p = [[[f"Bloque {b}", None], [fs[1], v], *[f[1:] for f in x if f[0] == b]] for b in dict.fromkeys(f[0] for f in x)]
    return _lado(p), fs, [v], x


def bloque_en_fila(a, d, fs, filas):
    """Cada fila es un bloque y en cada celda van la entrada y su valor."""
    if d not in (latice, alfa_latice, bloques_incompletos):
        return None
    v, k = _numerica(a), len(fs) - 1
    x = [[*f, _valor(a, v)] for f in filas]
    grupos = {}
    for f in x:
        grupos.setdefault(tuple(f[:k]), []).append(f"{f[k]} ({f[k + 1]})")
    n = max(map(len, grupos.values()))
    # La parcela dentro del bloque también es un dato
    x = [[*f[:k], i, *f[k:]] for g in ([f for f in x if tuple(f[:k]) == c] for c in grupos) for i, f in enumerate(g, 1)]
    return [[*fs[:k], *[f"Parcela {i}" for i in range(1, n + 1)]], *[[*c, *y] for c, y in grupos.items()]], [*fs[:k], "parcela", fs[k]], [v], x


def titulo_por_repeticion(a, d, fs, filas):
    """«Repetición I» como título y debajo su tabla."""
    if d not in (latice, alfa_latice, varias_localidades, dbca, parcelas_divididas):
        return None
    vs = _medidas(a, a.randint(1, 2))
    x = [[*f, *[_valor(a, v) for v in vs]] for f in filas]
    n = "Repetición" if fs[0] == "repeticion" else fs[0].capitalize()
    p = [[[f"{n} {c}" if isinstance(c, int) else f"{n}: {c}"], [*fs[1:], *vs], *[f[1:] for f in x if f[0] == c]] for c in dict.fromkeys(f[0] for f in x)]
    return _bloques(p), fs, vs, x


def dias_al_lado(a, d, fs, filas):
    """Una columna por fecha de evaluación."""
    if d is not medidas_repetidas:
        return None
    v = _numerica(a)
    x = [[*f, _valor(a, v)] for f in filas]
    dias, y = sorted({f[2] for f in x}), {tuple(f[:3]): f[3] for f in x}
    n = a.choice(("{} dds", "día {}", "{} días"))
    return [[*fs[:2], *[n.format(q) for q in dias]], *[[b, t, *[y[b, t, q] for q in dias]] for b, t in dict.fromkeys((f[0], f[1]) for f in x)]], fs, [v], x


FORMAS = (libro_de_campo, una_vez, cuadro_de_doble_entrada, dos_factores_arriba, croquis, croquis_doble, bloques_al_lado, bloque_en_fila, titulo_por_repeticion, dias_al_lado)


def ensayo_de(semilla):
    a = random.Random(semilla)
    d = DISENOS[semilla % len(DISENOS)]
    fs, filas = d(a)
    propias = [r for f in FORMAS if (r := (f, f(random.Random(semilla + 7), d, fs, filas)))[1]]
    f, (g, fs, vs, x) = propias[(semilla // len(DISENOS)) % len(propias)]
    n = max(map(len, g))
    return [[*r, *[None] * (n - len(r))] for r in g], [[*fs, *vs], *x], d.__name__, f.__name__


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for s in range(len(DISENOS)):
        g, _, d, f = ensayo_de(s + len(DISENOS) * 2)
        print(f"\n## {d} / {f}")
        for x in g[:6]:
            print("  ", " | ".join("" if v is None else str(v) for v in x[:12]))
