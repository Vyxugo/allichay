"""Fabrica hojas desordenadas de ensayos inventados, con su versión ordenada: la respuesta correcta se sabe sin etiquetar a mano.

Cada costumbre de COSTUMBRES es la manera de desordenar de una persona distinta. `hoja(semilla)` siempre da lo mismo.
Los ensayos mezclan medidas (altura, pH) y cualidades (color, textura, sano o enfermo).
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

TEMAS = {
    "cultivo": (("tratamiento", "variedad", "dosis", "riego", "abono"),
                {"variedad": ["INIA 601", "Canchán", "Yungay", "Marginal 28", "Chullpi", "Criolla"], "tratamiento": ["Testigo", "Compost", "Guano", "Urea", "Biol"],
                 "dosis": [0, 50, 100, 150], "riego": ["goteo", "surco", "aspersión"], "abono": ["ninguno", "orgánico", "mineral"]},
                {"altura_cm": (20, 190, 1), "rendimiento_kg_ha": (900, 9000, 0), "numero_hojas": (4, 30, 0), "peso_fruto_g": (15, 400, 1), "materia_seca_pct": (10, 40, 1)},
                {"color_hoja": ["verde", "verde claro", "amarillo"], "vigor": ["bajo", "medio", "alto"], "estado": ["sano", "enfermo"]}),
    "suelo": (("finca", "profundidad", "uso", "manejo"),
              {"finca": ["El Alto", "Santa Rosa", "La Loma", "San Juan"], "profundidad": ["0-20", "20-40", "40-60"], "uso": ["bosque", "pastura", "maíz"], "manejo": ["labranza", "sin labranza"]},
              {"ph": (4, 8.5, 2), "materia_organica_pct": (.5, 9, 2), "fosforo_ppm": (2, 60, 1), "densidad_g_cm3": (.8, 1.6, 2)},
              {"textura": ["arcilloso", "franco", "arenoso"], "color_suelo": ["pardo", "rojizo", "negro"]}),
    "animales": (("raza", "dieta", "sexo", "corral"),
                 {"raza": ["Criolla", "Corriedale", "Brown Swiss", "Huacaya"], "dieta": ["pasto", "ensilado", "concentrado"], "sexo": ["macho", "hembra"], "corral": ["A", "B", "C"]},
                 {"peso_vivo_kg": (18, 520, 1), "ganancia_g_dia": (40, 1200, 0), "leche_l": (2, 28, 1), "consumo_kg": (1, 14, 2)},
                 {"condicion": ["flaca", "normal", "gorda"], "parasitos": ["ausente", "presente"]}),
    "laboratorio": (("medio", "temperatura", "hongo", "extracto"),
                    {"medio": ["PDA", "MS", "agar agua"], "temperatura": [15, 20, 25, 30], "hongo": ["Fusarium", "Trichoderma", "Botrytis"], "extracto": ["ajo", "ruda", "agua"]},
                    {"diametro_colonia_mm": (2, 85, 1), "germinacion_pct": (0, 100, 0), "absorbancia": (.05, 1.8, 3), "acidez": (.1, 3, 2)},
                    {"olor": ["suave", "fuerte"], "contaminacion": ["sí", "no"], "color_colonia": ["blanco", "verde", "gris"]}),
    "sensorial": (("producto", "sesion", "coccion"),
                  {"producto": ["papa nativa", "yuca", "camote", "chocolate"], "sesion": ["mañana", "tarde"], "coccion": ["hervido", "frito", "horno"]},
                  {"sabor": (1, 9, 0), "aroma": (1, 9, 0), "firmeza_n": (3, 60, 1), "brix": (4, 24, 1)},
                  {"textura": ["harinosa", "firme", "blanda"], "agrado": ["me gusta", "indiferente", "no me gusta"]}),
}


def ensayo(azar):
    """(factores, variables, filas) de una tabla ordenada: una fila por observación."""
    facs, niveles, medidas, cualidades = TEMAS[azar.choice(sorted(TEMAS))]
    f = azar.sample(facs, azar.choice((1, 2, 2)))
    rep = azar.choice(("bloque", "repeticion", "planta", "muestra"))
    # Un tercio de las hojas trae solo números, otro solo categorías y otro las dos cosas
    n, c = azar.choice(((azar.randint(1, 3), 0), (0, 2), (azar.randint(1, 3), azar.randint(1, 2))))
    v = azar.sample(sorted(medidas), n) + azar.sample(sorted(cualidades), c)
    usar = {x: azar.sample(niveles[x], azar.randint(2, len(niveles[x]))) for x in f}
    combos = [[]]
    for x in f:
        combos = [c + [n] for c in combos for n in usar[x]]
    filas = []
    for c in combos:
        base = {m: azar.uniform(*medidas[m][:2]) for m in v if m in medidas}
        for r in range(1, azar.repeat + 1):
            filas.append([*c, r, *[_medida(azar, base[m], *medidas[m]) if m in medidas else azar.choice(cualidades[m]) for m in v]])
    return f + [rep], v, filas


def _medida(azar, base, a, b, d):
    x = round(float(min(b, max(a, azar.gauss(base, (b - a) * .06)))), d)
    return int(x) if d == 0 else x


def _largo(fs, vs, filas):
    return [[*fs, *vs], *[list(f) for f in filas]]


def _ancho(fs, vs, filas, v, nombre):
    """Una fila por grupo y una columna por repetición, para una variable."""
    k, i = len(fs), len(fs) + vs.index(v)
    grupos, reps = {}, sorted({f[k - 1] for f in filas})
    for f in filas:
        grupos.setdefault(tuple(f[:k - 1]), {})[f[k - 1]] = f[i]
    return [[*fs[:-1], *[nombre(r) for r in reps]], *[[*g, *[x.get(r) for r in reps]] for g, x in grupos.items()]]


def _bloques(partes, hueco=1):
    n = max(len(f) for p in partes for f in p)
    g = []
    for i, p in enumerate(partes):
        g += [[None] * n for _ in range(hueco if i else 0)] + [[*f, *[None] * (n - len(f))] for f in p]
    return g


def _lado(partes):
    alto = max(map(len, partes))
    return [sum(([*(p[i] if i < len(p) else [None] * len(p[0])), *([None] if j < len(partes) - 1 else [])] for j, p in enumerate(partes)), []) for i in range(alto)]


def _media(v):
    n = [x for x in v if isinstance(x, (int, float))]
    return round(sum(n) / len(n), 2) if n and len(n) == len(v) else None


# ---------- Primero, la forma de la hoja: cada función es una persona ----------

def larga(a, fs, vs, filas):
    return _largo(fs, vs, filas)


def una_sola_vez(a, fs, vs, filas):
    """Escribe el grupo solo en su primera fila."""
    g, antes = _largo(fs, vs, filas), None
    for f in g[1:]:
        clave = f[:len(fs) - 1]
        for j in range(len(fs) - 1):
            if antes and clave[:j + 1] == antes[:j + 1]:
                f[j] = None
        antes = clave
    return g


def repeticiones_al_lado(a, fs, vs, filas):
    """R1, R2, R3 como columnas; una tabla por variable, una debajo de otra y con su título."""
    n = a.choice((lambda r: f"R{r}", lambda r: f"Rep {r}", lambda r: f"rep_{r}", lambda r: f"{fs[-1]} {r}"))
    return _bloques([[[v.replace("_", " ").capitalize()], *_ancho(fs, vs, filas, v, n)] for v in vs])


def tablas_al_lado(a, fs, vs, filas):
    """Las mismas tablas, pero una al lado de otra."""
    return _lado([[[v.replace("_", " "), *[None] * (len(w[0]) - 1)], *w] for v in vs for w in [_ancho(fs, vs, filas, v, lambda r: f"R{r}")]])


def variable_y_repeticion(a, fs, vs, filas):
    """altura_1, altura_2, color_1, color_2: todo en una misma fila."""
    ws, k = [_ancho(fs, vs, filas, v, lambda r, v=v: f"{v}_{r}") for v in vs], len(fs) - 1
    return [sum([w[i][k:] for w in ws], ws[0][i][:k]) for i in range(len(ws[0]))]


def acostada(a, fs, vs, filas):
    """Cada variable en una fila."""
    g = _largo(fs, vs, filas[:24])
    return [list(x) for x in zip(*g)]


def subtitulos(a, fs, vs, filas):
    """El grupo va como título en medio de las filas."""
    if len(fs) < 2:
        return una_sola_vez(a, fs, vs, filas)
    g, antes = [[*fs[1:], *vs]], None
    for f in filas:
        if f[0] != antes:
            antes = f[0]
            g.append([str(antes) if not isinstance(antes, int) else f"{fs[0]} {antes}", *[None] * (len(f) - 2)])
        g.append(f[1:])
    return g


def una_tabla_por_grupo(a, fs, vs, filas):
    """Una tabla por grupo, con el encabezado repetido."""
    if len(fs) < 2:
        return larga(a, fs, vs, filas)
    return _bloques([[[f"{fs[0]}: {n}"], [*fs[1:], *vs], *[f[1:] for f in filas if f[0] == n]] for n in dict.fromkeys(f[0] for f in filas)])


def fichas(a, fs, vs, filas):
    """Campo y valor, una ficha debajo de otra."""
    return [[c, x] for f in filas[:30] for c, x in zip([*fs, *vs], f)]


def cabecera_doble(a, fs, vs, filas):
    """La variable arriba y las repeticiones debajo."""
    k, ws = len(fs) - 1, [_ancho(fs, vs, filas, v, lambda r: f"R{r}") for v in vs]
    arriba = [None] * k + sum([[v, *[None] * (len(w[0]) - k - 1)] for v, w in zip(vs, ws)], [])
    return [arriba, *[sum([w[i][k:] for w in ws], ws[0][i][:k]) for i in range(len(ws[0]))]]


FORMAS = (larga, una_sola_vez, repeticiones_al_lado, tablas_al_lado, variable_y_repeticion, acostada, subtitulos, una_tabla_por_grupo, fichas, cabecera_doble)


# ---------- Después, las costumbres al escribir ----------

def titulo_arriba(a, g):
    n = len(g[0])
    return [[a.choice(("REGISTRO DE CAMPO 2026", "Datos del ensayo (borrador)", "Cuaderno de laboratorio")), *[None] * (n - 1)], *([[None] * n] * a.randint(0, 2)), *g] if n > 1 else g


def nota_al_pie(a, g):
    n = len(g[0])
    return [*g, [None] * n, [a.choice(("Nota: datos por revisar", "Fuente: elaboración propia", "* llovió ese día")), *[None] * (n - 1)]]


def mayusculas(a, g):
    return [[v.upper() if isinstance(v, str) and a.random() < .3 else v for v in f] for f in g]


def espacios(a, g):
    return [[f" {v} " if isinstance(v, str) and a.random() < .3 else v for v in f] for f in g]


def coma_decimal(a, g):
    return [[str(v).replace(".", ",") if isinstance(v, float) else v for v in f] for f in g]


def unidad_en_celda(a, g):
    return [[f"{v} {u}" if isinstance(v, float) else v for v in f] for u in [a.choice(("cm", "g", "%"))] for f in g]


def vacios_escritos(a, g):
    """«-», «n/a» o «s/d» donde falta el dato. `hoja` los pone antes, para que también falten en la versión ordenada."""
    return g


def columna_vacia(a, g):
    return [[None, *f] for f in g]


def fila_vacia(a, g):
    k = a.randint(2, max(2, len(g) - 1))
    return [*g[:k], [None] * len(g[0]), *g[k:]]


def columna_promedio(a, g):
    """Un promedio al final de cada fila que tiene varias repeticiones."""
    c = [i for i, v in enumerate(g[0]) if isinstance(v, str) and v[:1] in "Rr" and v[-1:].isdigit()]
    return [[*f, _media([f[i] for i in c]) if k else "Promedio"] for k, f in enumerate(g)] if len(c) > 1 else g


def fila_total(a, g):
    cols = [[f[i] for f in g[1:]] for i in range(len(g[0]))]
    m = [_media(c) if all(isinstance(x, float) for x in c) else None for c in cols]
    return [*g, ["Promedio", *m[1:]]] if any(x is not None for x in m[1:]) and all(f[0] is None or isinstance(f[0], str) for f in g) else g


def encabezado_abreviado(a, g):
    corto = {"tratamiento": "trat.", "repeticion": "rep", "variedad": "var.", "temperatura": "temp", "muestra": "mta", "profundidad": "prof."}
    return [[corto.get(v, v) if isinstance(v, str) else v for v in f] for f in g]


def encabezado_con_frase(a, g):
    return [[v.replace("_", " ").capitalize() if isinstance(v, str) and "_" in v else v for v in f] for f in g]


ESCRITURA = (titulo_arriba, nota_al_pie, mayusculas, espacios, coma_decimal, unidad_en_celda, vacios_escritos, columna_vacia, fila_vacia,
             columna_promedio, fila_total, encabezado_abreviado, encabezado_con_frase)
COSTUMBRES = FORMAS + ESCRITURA


def hoja(semilla, forma=None, escritura=None):
    """(hoja desordenada, hoja ordenada, factores, costumbres). La misma semilla da siempre la misma hoja."""
    a = random.Random(semilla)
    a.repeat = a.randint(3, 5)
    fs, vs, filas = ensayo(a)
    forma = forma or a.choice(FORMAS)
    escritura = escritura if escritura is not None else sorted(a.sample(ESCRITURA, a.choice((0, 1, 2, 3))), key=ESCRITURA.index)
    if forma is acostada:
        filas = filas[:24]
    elif forma is fichas:
        filas = filas[:30]
    marca = a.choice(("-", "n/a", "s/d"))
    faltan = {(i, j) for i, f in enumerate(filas) for j, v in enumerate(f) if vacios_escritos in escritura and isinstance(v, float) and a.random() < .06}
    g = forma(a, fs, vs, [[marca if (i, j) in faltan else v for j, v in enumerate(f)] for i, f in enumerate(filas)])
    filas = [[None if (i, j) in faltan else v for j, v in enumerate(f)] for i, f in enumerate(filas)]
    for e in escritura:
        g = e(a, g)
    return g, _largo(fs, vs, filas), fs, [forma.__name__, *[e.__name__ for e in escritura]]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(len(COSTUMBRES), "costumbres")
    for f in FORMAS:
        g, _, _, c = hoja(7, f)
        print("\n##", *c)
        for x in g[:7]:
            print("  ", " | ".join("" if v is None else str(v) for v in x[:12]))
