"""Reconoce la forma de la hoja y la acomoda antes de separar sus columnas.

Solo mueve celdas, nunca cambia un valor. `origen` recuerda de qué celda original vino cada una.
"""
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean, pstdev

from . import motor
from .cruces import cabecera_doble, dos_encabezados, sin_huecos, unidades_debajo, unir_unidad, variables_en_filas
from .ia import Clasificador, slug

MODELO = Path(__file__).with_name("forma.json")
MIRA = 120  # filas y columnas que se miran para decidir si la tabla está acostada


@dataclass
class Forma:
    g: list
    origen: dict | None = None  # {(fila, columna) acomodada: (fila, columna) original}; None = sin cambios
    avisos: list = field(default_factory=list)
    una: bool = False  # es una sola tabla con el encabezado arriba
    girada: bool | None = None  # None: no es una tabla que se pueda girar
    quitadas: set = field(default_factory=set)  # celdas originales de los totales de un grupo

    def sitio(self, x):
        return x if self.origen is None else self.origen.get(x)

    def traducir(self, avisos):
        """Los avisos nombran celdas de la hoja acomodada: los pasa a celdas del archivo original."""
        if self.origen is None:
            return avisos
        out = []
        for a in avisos:
            x = motor.sitio(a["celda"])
            y = x and self.sitio(x)
            out.append({**a, "celda": motor.celda(*y)} if y else a)
        return out

    def recorridos(self, seguidos):
        """Pasa a celdas del original lo que devuelve recorrido.seguir."""
        if self.origen is None:
            return seguidos
        s = self.sitio
        return [({k: s(x) for k, x in ce.items() if s(x)}, {k: [s(x) for x in v if s(x)] for k, v in ca.items()},
                 {k: [s(x) for x in v if s(x)] for k, v in do.items()}) for ce, ca, do in seguidos]


def _tipo(v):
    return None if v is None else "n" if motor.numero(v) is not None else "f" if motor.momento(v) else "t"


def _repite(fila):
    """«olor | suave | suave | fuerte | suave»: un encabezado no repite tanto sus nombres."""
    v = [slug(x) for x in fila[1:] if x is not None]
    return len(v) >= 4 and len(set(v)) <= 0.5 * len(v) and slug(fila[0]) not in v and not any(motor._serie(x) for x in v)


def _sencilla(g):
    """Una sola tabla con su encabezado arriba. Las hojas con varios bloques las separa el motor."""
    if len(g) < 3 or len(g[0]) < 2:
        return False
    llenas = [sum(v is not None for v in f) for f in g]
    if llenas[0] < 2 or llenas[0] < 0.6 * len(g[0]):
        return False
    usadas = [c for c in range(len(g[0])) if any(f[c] is not None for f in g)]
    if usadas != list(range(usadas[0], usadas[-1] + 1)):
        return False  # tablas una al lado de la otra
    vacias = [i for i in range(len(g) - 1) if not llenas[i] and llenas[i + 1] > 1]
    numericas = vacias and any(sum(motor.numero(f[c]) is not None for f in g) > 0.5 * sum(f[c] is not None for f in g) for c in usadas)
    for a, b in ((g[i], g[i + 1]) for i in vacias):
        if numericas \
                and not any(motor.numero(v) is not None for v in b) and not _repite(b):
            return False  # tras una fila vacía empieza otro encabezado
    ref = {slug(v) for v in g[0] if v is not None and motor.numero(v) is None}
    for f in g[1:]:
        t = [slug(v) for v in f if type(v) is str and motor.numero(v) is None] if ref else ()
        if len(t) > 1 and sum(x in ref for x in t) >= max(2, 0.6 * len(t)):
            return False
    return True


# ---------- Fichas: «campo | valor» repetido hacia abajo ----------

def _en_dos(g, c):
    """«Parcela: 4» en una sola celda -> «Parcela» | «4». Devuelve la hoja en dos columnas, o None."""
    partes = [None if f[c] is None else re.fullmatch(r"\s*([^:\d][^:]{0,40}?)\s*:\s*(.*)", str(f[c]), re.S) for f in g]
    if any(p is None and f[c] is not None for p, f in zip(partes, g)):
        return None
    return [[p[1], p[2].strip() or None] if p else [None, None] for p in partes]


def _fichas(g):
    cols = [c for c in range(len(g[0])) if any(f[c] is not None for f in g)]
    if len(cols) == 1 and (dos := _en_dos(g, cols[0])) and (r := _fichas(dos)):
        return r[0], {k: (f, cols[0]) for k, (f, _) in r[1].items()}, r[2]
    if len(cols) != 2:
        return None
    a, b = cols
    for ini in (0, 1):  # con encabezado propio o sin él
        filas = [f for f in range(ini, len(g)) if g[f][a] is not None]
        if len(filas) < 4 or any(motor.numero(g[f][a]) is not None for f in filas):
            continue
        primera, grupos, escrito = g[filas[0]][a], [], {}
        for f in filas:
            campo = escrito.setdefault(slug(g[f][a]), g[f][a])  # «SABOR» y «sabor» son el mismo campo
            if campo == primera:
                grupos.append({})
            if campo in grupos[-1]:
                break
            grupos[-1][campo] = f
        else:
            campos = list(escrito.values())
            completas = sum(len(x) == len(campos) for x in grupos)
            tipos = {k: {_tipo(g[x[k]][b]) for x in grupos if k in x} - {None} for k in campos}
            mezcla = len({t for v in tipos.values() for t in v}) > 1 and all(len(v) <= 1 for v in tipos.values())
            if len(grupos) >= 2 and 2 <= len(campos) <= 40 and completas >= 0.6 * len(grupos) and (ini == 0 or mezcla):
                nueva = [campos] + [[g[x[k]][b] if k in x else None for k in campos] for x in grupos]
                mapa = {(0, j): (grupos[0].get(k, next(x[k] for x in grupos if k in x)), a) for j, k in enumerate(campos)}
                mapa |= {(i + 1, j): (x[k], b) for i, x in enumerate(grupos) for j, k in enumerate(campos) if k in x}
                return nueva, mapa, f"Fichas repetidas hacia abajo: cada ficha pasó a una fila ({len(grupos)} fichas)"
    return None


# ---------- Croquis y cuadros de ensayos: el tratamiento va dentro del cuadro o en dos encabezados ----------

NOMBRE_COLUMNAS = {"c": "columna", "col": "columna", "column": "columna", "h": "hilera", "p": "parcela", "plot": "parcela", "r": "repeticion", "rep": "repeticion",
                   "b": "bloque", "bl": "bloque", "block": "bloque", "f": "fila", "row": "fila"}
CON_VALOR = re.compile(r"(?P<t>[^\d(:].*?)\s*(?:\(\s*(?P<a>[-+]?\d+(?:[.,]\d+)?)\s*\)|[:=/|]\s*(?P<b>[-+]?\d+(?:[.,]\d+)?)|\s(?P<c>[-+]?\d+(?:[.,]\d+)?))")


def _numeradas_seguidas(cabecera):
    """«Col 1, Col 2, Col 3» -> ("columna", [1, 2, 3]); None si no son una serie."""
    prefijo, n = set(), []
    for v in cabecera:
        x = slug(v) if v is not None else ""
        m = re.fullmatch(r"([a-z_]*?)_?(\d{1,3})(?:_0)?", x)
        if not m and x in motor.ROMANOS:
            m = ("", "", motor.ROMANOS[x])
        if not m:
            return None
        prefijo.add(m[1])
        n.append(int(m[2]))
    if len(n) < 3 or len(prefijo) > 1 or n != list(range(n[0], n[0] + len(n))) or n[0] > 1:
        return None
    p = prefijo.pop()
    return NOMBRE_COLUMNAS.get(p, p or "columna"), n


def _alargar(g, filas, fijas, cabecera, celdas, nombres):
    """Una fila por cuadro. celdas(f, k) -> [(valor, celda de donde sale)]. Sin los cuadros vacíos."""
    nueva = [[*[g[cabecera][c] for c in fijas], *nombres]]
    mapa = {(0, j): (cabecera, c) for j, c in enumerate(fijas)}
    for f, k, arriba in filas:
        dentro = celdas(f, k)
        if any(v is not None for v, _ in dentro):
            i = len(nueva)
            nueva.append([*[g[f][c] for c in fijas], *[v for v, _ in arriba], *[v for v, _ in dentro]])
            for j, x in enumerate([*[(f, c) for c in fijas], *[x for _, x in arriba], *[x for _, x in dentro]]):
                if x:
                    mapa[i, j] = x
    return nueva, mapa


def _celdas_dobles(g):
    """«Guano 103.2» o «E01 (51.6)» en cada cuadro: el tratamiento y su valor, dos datos en una celda."""
    if len(g[0]) > 200:
        return None
    ini = next((c for c in range(len(g[0])) if all(v is not None for v in g[0][c:]) and _numeradas_seguidas(g[0][c:])), None)
    if not ini or len(g) < 3:
        return None
    partes = {(f, c): CON_VALOR.fullmatch(str(g[f][c])) for f in range(1, len(g)) for c in range(ini, len(g[0])) if g[f][c] is not None}
    if len(partes) < 6 or sum(m is not None for m in partes.values()) < 0.9 * len(partes) or any(motor.numero(g[f][c]) is not None for f, c in partes):
        return None
    leidas = {k: (m["t"].strip(), next(x for x in (m["a"], m["b"], m["c"]) if x)) for k, m in partes.items() if m}
    marcado = all(m["c"] is None for m in partes.values() if m)
    # «Lote 3» o «INIA 601» no son un tratamiento con su valor: ahí el número se repite y el nombre no
    if len({v for _, v in leidas.values()}) < 0.6 * len(leidas) or not marcado and len({slug(t) for t, _ in leidas.values()}) > 0.6 * len(leidas):
        return None
    nombre, n = _numeradas_seguidas(g[0][ini:])
    filas = [(f, c, [(n[c - ini], (0, c))]) for f in range(1, len(g)) for c in range(ini, len(g[0]))]
    ya = {slug(v) for v in g[0][:ini] if v is not None}
    codigo = "entrada" if all(re.fullmatch(r"[A-Za-z]{1,2}[-_]?\d+", t) for t, _ in leidas.values()) else "tratamiento"
    nueva, mapa = _alargar(g, filas, range(ini), 0, lambda f, c: [(x, (f, c)) for x in leidas.get((f, c), (g[f][c], None))],
                           [nombre if nombre not in ya else f"{nombre}_2", codigo, "valor"])
    return nueva, mapa, "Cada cuadro tenía el tratamiento y su valor: se separaron en dos columnas"


def _zonas(g):
    """Rectángulos separados por filas o columnas vacías: [(filas, columnas)]."""
    def grupos(n, llena):
        out = []
        for i in range(n):
            if llena(i):
                if out and out[-1][-1] == i - 1:
                    out[-1].append(i)
                else:
                    out.append([i])
        return out
    return [(fs, cs) for fs in grupos(len(g), lambda f: any(v is not None for v in g[f]))
            for cs in grupos(len(g[0]), lambda c: any(g[f][c] is not None for f in fs))]


def _croquis(g):
    """Dos o más planos iguales: uno con los tratamientos y otro con los valores."""
    if len(g) > 200 or len(g[0]) > 200:
        return None
    zonas = _zonas(g)
    if not 2 <= len(zonas) <= 8:
        return None
    planos = []
    for fs, cs in zonas:
        titulo = None
        if sum(g[fs[0]][c] is not None for c in cs) == 1:
            titulo, fs = (fs[0], next(c for c in cs if g[fs[0]][c] is not None)), fs[1:]
        if len(fs) < 4 or len(cs) < 4 or not (serie := _numeradas_seguidas([g[fs[0]][c] for c in cs[1:]])):
            return None
        planos.append((titulo, fs, cs, serie))
    lados = {(tuple(slug(g[fs[0]][c]) for c in cs), tuple(slug(g[f][cs[0]] or "") for f in fs[1:])) for _, fs, cs, _ in planos}
    if len(lados) != 1:
        return None
    clases = []
    for _, fs, cs, _ in planos:
        v = [g[f][c] for f in fs[1:] for c in cs[1:] if g[f][c] is not None]
        clases.append(sum(motor.numero(x) is not None for x in v) > 0.5 * len(v))
    if len(set(clases)) < 2 or slug(planos[0][3][0]) in ("repeticion", "bloque"):
        return None  # con repeticiones o bloques arriba son tablas de varias medidas: las une el motor
    _, fs, cs, (nombre, n) = planos[0]
    titulos = [str(g[t[0]][t[1]]) if t else "valor" if num else "tratamiento" for (t, *_), num in zip(planos, clases)]
    titulos = [x if titulos.index(x) == i else f"{x} {i + 1}" for i, x in enumerate(titulos)]
    filas = [(i, j, [(n[j - 1], (fs[0], cs[j]))]) for i in range(1, len(fs)) for j in range(1, len(cs))]
    nueva, mapa = [[g[fs[0]][cs[0]] or "fila", nombre, *titulos]], {(0, 0): (fs[0], cs[0])}
    mapa |= {(0, 2 + k): t for k, (t, *_) in enumerate(planos) if t}
    for i, j, ((num, de),) in filas:
        r = len(nueva)
        celdas = [(f[i], c[j]) for _, f, c, _ in planos]
        nueva.append([g[fs[i]][cs[0]], num, *[g[a][b] for a, b in celdas]])
        mapa |= {(r, 0): (fs[i], cs[0]), (r, 1): de} | {(r, 2 + k): x for k, x in enumerate(celdas)}
    return nueva, mapa, "Los planos del campo se juntaron: cada cuadro pasó a una fila con su tratamiento y su valor"


def _dos_factores(g):
    """«goteo | | secano |» encima de «Yungay | Unica | Yungay | Unica»: dos factores en el encabezado."""
    if len(g) < 4 or not 5 <= len(g[0]) <= 200 or g[0][0] is not None:
        return None
    ini = next((c for c, v in enumerate(g[0]) if v is not None), None)
    if not ini or any(v is None for v in g[1]):
        return None
    grupos = []
    for c in range(ini, len(g[0])):
        if g[0][c] is not None and not (grupos and slug(g[0][c]) == slug(g[0][grupos[-1][0]])):
            grupos.append([])
        grupos[-1].append(c)
    abajo = [tuple(slug(g[1][c]) for c in x) for x in grupos]
    if len(grupos) < 2 or len(abajo[0]) < 2 or len(set(abajo[0])) < len(abajo[0]) or any(x != abajo[0] for x in abajo):
        return None
    if any((s := motor._serie(str(g[1][c]))) and s[0] in motor.REPETICION and motor.numero(g[1][c]) is None for c in grupos[0]):
        return None  # «altura» encima de «R1 R2 R3»: eso lo entiende el motor
    v = [g[f][c] for f in range(2, len(g)) for c in range(ini, len(g[0])) if g[f][c] is not None]
    if not v or sum(motor.numero(x) is not None for x in v) < 0.9 * len(v) or any(g[f][0] is None for f in range(2, len(g))):
        return None
    ia = Clasificador("sin_correcciones")
    medidas = sum(ia.es_medida(g[0][x[0]]) for x in grupos)
    if medidas > 0.5 * len(grupos):
        return None  # arriba hay medidas («altura», «peso»), no niveles de un factor
    filas = [(f, c, [(g[0][x[0]], (0, x[0])), (g[1][c], (1, c))]) for f in range(2, len(g)) for x in grupos for c in x]
    nueva, mapa = _alargar(g, filas, range(ini), 1, lambda f, c: [(g[f][c], (f, c))], ["factor_a", "factor_b", "valor"])
    return nueva, mapa, "El encabezado tenía dos factores, uno encima del otro: cada uno pasó a una columna"


# ---------- Tabla acostada: cada variable está en una fila ----------

def rasgos(g, tamano=None):
    """Números que describen la tabla para decidir si está acostada. `tamano`: filas y columnas reales, si `g` es solo el comienzo."""
    alto, ancho = tamano or (len(g), len(g[0]))
    filas, cols = range(1, min(len(g), MIRA)), range(1, min(len(g[0]), 60))
    tipos = {(f, c): _tipo(g[f][c]) for f in filas for c in cols}

    def parejo(lineas):
        x = [max(Counter(t).values()) / len(t) for t in lineas if len(t) > 1]
        return mean(x) if x else 1.0

    def escala(lineas):
        x = [[math.log10(abs(n) + 1e-3) for n in v] for v in lineas]
        x = [pstdev(v) for v in x if len(v) > 1]
        return mean(x) if x else 0.0

    por_fila = parejo([[t for c in cols if (t := tipos[f, c])] for f in filas])
    por_col = parejo([[t for f in filas if (t := tipos[f, c])] for c in cols])
    num = {k: motor.numero(g[k[0]][k[1]]) for k, t in tipos.items() if t == "n"}
    e_fila = escala([[num[f, c] for c in cols if (f, c) in num] for f in filas])
    e_col = escala([[num[f, c] for f in filas if (f, c) in num] for c in cols])
    nombres = [g[f][0] for f in filas if g[f][0] is not None]
    cab = [v for v in g[0][1:MIRA] if v is not None]
    return {
        "tipos_por_fila": por_fila - por_col,
        "escala_por_columna": max(-2.0, min(2.0, e_col - e_fila)),
        "ancha": max(-3.0, min(3.0, math.log(ancho / alto))),
        "nombres_unicos": len({slug(x) for x in nombres}) / max(1, len(nombres)),
        "nombres_texto": sum(_tipo(x) == "t" for x in nombres) / max(1, len(nombres)),
        "cabecera_numeros": sum(_tipo(x) == "n" for x in cab) / max(1, len(cab)),
        "cabecera_tiempo": sum(bool(motor.momento(x)) for x in cab) / max(1, len(cab)),
        "mezcla_columnas": 1 - por_col,
    }


def prob_acostada(g, modelo=None):
    m = modelo or json.loads(MODELO.read_text("utf-8"))
    x = rasgos(g)
    z = m["base"] + sum(p * (x[k] - m["media"][k]) / m["desvio"][k] for k, p in m["pesos"].items())
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def _numeradas(cabecera):
    """«peso_1, peso_2, altura_1, altura_2»: dos medidas con los mismos números son columnas de una tabla derecha."""
    familias = {}
    for v in cabecera:
        n = slug(v) if v is not None else ""
        if m := re.search(r"(?<![^_a-z])\d{1,2}(?!\d)", n):
            if re.search(r"[a-z]{2}", k := n[:m.start()] + "#" + n[m.end():]):
                familias.setdefault(k, set()).add(int(m[0]))
    grandes = [x for x in familias.values() if len(x) > 1]
    return len(grandes) > 1 and all(x == grandes[0] for x in grandes) and sum(map(len, grandes)) >= 0.6 * len(cabecera)


def _clima(g):
    """«Mes | Ene | Feb» o «Tratamiento | T1 | T2» encima de «Temperatura», «Lluvia»: cada fila es otra variable, no otro grupo."""
    fechas, nombres = [v for v in g[0][1:] if v is not None], [f[0] for f in g[1:] if any(v is not None for v in f)]
    if len(fechas) < 3 or len(nombres) < 2 or None in nombres or len({slug(x) for x in nombres}) < len(nombres) \
            or sum(bool(motor.momento(x) or re.fullmatch(r"(t|trat|v|g)[ _.-]?\d{1,2}", str(x).strip(), re.I)) for x in fechas) < 0.8 * len(fechas):
        return False
    ia = Clasificador("sin_correcciones")
    return sum(_tipo(x) == "t" and ia.es_medida(x) for x in nombres) >= 0.6 * len(nombres)


def _grupos_por_fecha(g):
    """«Finca | Ene-24 | Feb-24» con las fincas en filas y números parecidos: está derecha, aunque el modelo dude."""
    fechas = [v for v in g[0][1:] if v is not None]
    if len(fechas) < 3 or sum(bool(motor.momento(x)) for x in fechas) < 0.8 * len(fechas):
        return False
    medios = [sorted(abs(n) for v in f[1:] if (n := motor.numero(v)) is not None) for f in g[1:]]
    medios = [m for v in medios if v and (m := v[len(v) // 2])]
    ia = Clasificador("sin_correcciones")
    return len(medios) == len(g) - 1 and max(medios) <= 5 * min(medios) and not any(len(slug(f[0] or "")) > 2 and ia.es_medida(f[0]) for f in g[1:])


def _acostada(g, girar=None):
    if girar is None and g and (dos_encabezados(g) or _grupos_por_fecha(g)):
        return None
    if girar is not False and g and (sin := unir_unidad(g)) and (r := _acostada(sin[0], girar)):
        return r[0], {k: (f, sin[1][c]) for k, (f, c) in r[1].items()}, r[2]
    if not (girar if girar is not None else len(g[0]) >= 3 and not _numeradas(g[0]) and (prob_acostada(g) >= 0.5 or _clima(g))):
        return None
    # Una fila vacía de la hoja sería una columna vacía al girar
    filas = [f for f in range(len(g)) if any(v is not None for v in g[f])]
    cols = [c for c in range(len(g[0])) if any(g[f][c] is not None for f in filas)]
    return [[g[f][c] for f in filas] for c in cols], {(i, j): (f, c) for i, c in enumerate(cols) for j, f in enumerate(filas)}, \
        "Las variables estaban en filas: se giró la tabla para tener una variable por columna"


# ---------- «Total Norte» entre los datos ----------

def _totales(g):
    from .juntar import totales_de_grupo
    datos, cols = [f for f in range(1, len(g)) if any(v is not None for v in g[f])], list(range(len(g[0])))
    malas = totales_de_grupo(g, datos, cols) | set(motor._pie(g, [0], datos, cols))
    if not malas:
        return None
    quedan = [f for f in range(len(g)) if f not in malas]
    return [g[f] for f in quedan], {(i, c): (f, c) for i, f in enumerate(quedan) for c in range(len(g[0]))}, \
        f"Filas de total o promedio quitadas: {len(malas)}"


# ---------- Subtítulos entre filas ----------

def _subtitulos(g):
    llenas = [[c for c, v in enumerate(f) if v is not None] for f in g]
    if len(g[0]) < 2 or len(g) < 4:
        return None
    primera = next(iter(llenas[0]), 0)
    solos = [f for f in range(1, len(g)) if len(llenas[f]) == 1 and llenas[f][0] <= primera
             and _tipo(g[f][llenas[f][0]]) == "t" and not motor.RESUMEN.match(str(g[f][llenas[f][0]]))]
    while solos and not any(llenas[f] for f in range(solos[-1] + 1, len(g))):
        solos.pop()  # una nota al pie no es un subtítulo
    datos = [f for f in range(1, len(g)) if llenas[f] and f not in set(solos)]
    if not solos or not datos or len(solos) > len(datos) or mean(len(llenas[f]) for f in datos) < 1.5:
        return None
    propia = sum(g[f][primera] is not None for f in datos) < 0.05 * len(datos)  # la columna solo tenía los subtítulos
    if not propia and solos[0] > next(f for f in range(1, len(g)) if llenas[f]):
        return None  # el primer grupo no tiene nombre: puede ser una fila sin datos
    nombre = str(g[0][primera]) if propia and g[0][primera] is not None else "grupo"
    if nombre in map(str, g[0][primera + 1 if propia else 0:]):
        nombre += " 1"
    cols = [c for c in range(len(g[0])) if not (propia and c == primera)]
    nueva, mapa, actual = [[nombre] + [g[0][c] for c in cols]], {(0, j + 1): (0, c) for j, c in enumerate(cols)}, None
    if propia:
        mapa[0, 0] = (0, primera)
    marcados = set(solos)
    for f in range(1, len(g)):
        if f in marcados:
            actual = (f, llenas[f][0])
        elif llenas[f]:
            i = len(nueva)
            nueva.append([g[actual[0]][actual[1]] if actual else None] + [g[f][c] for c in cols])
            mapa |= {(i, j + 1): (f, c) for j, c in enumerate(cols)}
            if actual:
                mapa[i, 0] = actual
    return nueva, mapa, f"{len(solos)} subtítulos entre las filas pasaron a la columna «{nombre}»"


# ---------- Grupos escritos una sola vez ----------

def _rellenar(g):
    """«Caturra» en la primera fila y vacío debajo: se repite hacia abajo."""
    datos = [f for f in range(1, len(g)) if any(v is not None for v in g[f])]
    if len(datos) < 3:
        return None
    lleno = [sum(g[f][c] is not None for f in datos) / len(datos) for c in range(len(g[0]))]
    nueva, mapa, total, nombres = [list(f) for f in g], {}, 0, []
    for c in range(min(3, len(g[0]) - 1)):
        v = [g[f][c] for f in datos]
        if lleno[c] == 1:
            continue
        juntos = [(a, b) for a, b in zip(v, v[1:]) if a is not None and b is not None]
        iguales = sum(a == b for a, b in juntos) / max(1, len(juntos))
        medida = any((n := motor.numero(x)) is not None and n != int(n) for x in v)
        if v[0] is None or medida or iguales > 0.1 or max(lleno[c + 1:]) < 0.8 or lleno[c] >= max(lleno[c + 1:]):
            break
        ultimo = None
        for f in datos:
            if c and any(g[f][k] is not None for k in range(c)) and lleno[c - 1] < 1:
                ultimo = None  # empieza otro grupo: no se arrastra el valor del anterior
            if g[f][c] is not None:
                ultimo = f
            elif ultimo is not None:
                nueva[f][c], mapa[f, c], total = g[ultimo][c], (ultimo, c), total + 1
        nombres.append(str(g[0][c]))
    if not total:
        return None
    mapa = {(f, c): (f, c) for f in range(len(g)) for c in range(len(g[0]))} | mapa
    return nueva, mapa, f"{total} celdas vacías rellenadas hacia abajo en: {', '.join(nombres)}"


# ---------- Títulos, notas y márgenes alrededor de la tabla ----------

def _recortar(g):
    """La tabla sin el título de arriba, la nota de abajo ni las columnas vacías del borde: (tabla, fila, columna, textos quitados)."""
    cols = [c for c in range(len(g[0])) if any(f[c] is not None for f in g)]
    if not cols:
        return None
    a, b = 0, len(g)
    llenas = [sum(v is not None for v in f) for f in g]
    suelta = lambda f: llenas[f] == 0 or llenas[f] == 1 and next(motor.numero(v) is None for v in g[f] if v is not None)
    while a < b and suelta(a):
        a += 1
    while b > a and suelta(b - 1):
        b -= 1
    if b - a < 3 or (a, b, cols[0], cols[-1]) == (0, len(g), 0, len(g[0]) - 1) or a > 6 or len(g) - b > 4:
        return None
    fuera = [(f, c, v) for f in (*range(a), *range(b, len(g))) for c, v in enumerate(g[f]) if v is not None]
    return [f[cols[0]:cols[-1] + 1] for f in g[a:b]], a, cols[0], fuera


def acomodar(g, girar=None):
    """girar: True o False si la persona ya lo decidió; None para que lo decida el modelo.

    Devuelve la hoja con una fila por ficha, sin subtítulos ni grupos vacíos, y con las variables en columnas."""
    if g and girar is None and (corte := _recortar(g)):
        tabla, a, b, fuera = corte
        dentro = _acomodar(tabla)
        # Solo si así se reconoce la forma de la tabla; en lo demás el motor ya entiende los títulos
        # Con un encabezado de dos filas («Concentración | Concentración» encima de «Ni | Cd») también lo hace mejor el motor
        nombres = [slug(v) for v in tabla[0] if v is not None]
        # Si quedan huecos entre las filas suele haber varias tablas: las separa el motor, salvo que la tabla esté acostada
        huecos = any(all(v is None for v in f) for f in tabla)
        if dentro.origen is not None and (dentro.girada or not huecos) and (dentro.girada is not False or len(set(nombres)) == len(nombres)):
            dentro.origen = {k: (f + a, c + b) for k, (f, c) in dentro.origen.items()}
            dentro.quitadas = {(f + a, c + b) for f, c in dentro.quitadas}
            if dentro.g[0][-1] == "valor" and fuera and fuera[0][0] < a and sum(x[0] < a for x in fuera) == 1:
                dentro.g[0][-1], dentro.origen[0, len(dentro.g[0]) - 1] = fuera[0][2], fuera[0][:2]  # el título es el nombre de la medida
                fuera = fuera[1:]
            dentro.avisos += [motor.aviso(motor.celda(f, c), "revisar", f"Texto fuera de las tablas, no incluido: «{v}»") for f, c, v in fuera]
            return dentro
    return _acomodar(g, girar)


def _acomodar(g, girar=None):
    forma = Forma(g)
    while g and not any(v is not None for v in g[-1]):
        g = g[:-1]
    larga = False
    sencilla = None  # se calcula una vez y solo se repite si la hoja cambió
    primeros = (sin_huecos, _croquis, _dos_factores, _celdas_dobles, _fichas, unidades_debajo, cabecera_doble, variables_en_filas)
    for paso in (*primeros, _acostada, _totales, _subtitulos, _rellenar):
        if larga and paso not in primeros:
            break  # ya quedó una fila por cuadro
        if paso not in primeros and sencilla is None:
            sencilla = _sencilla(g)
        if paso not in primeros and not sencilla or not g:
            break
        r = paso(g, girar) if paso is _acostada else paso(g)
        if paso is _acostada:
            forma.girada = bool(r)
        if r:
            if paso is _totales:
                siguen = set(r[1].values())
                forma.quitadas = {y for f, x in enumerate(g) for c, v in enumerate(x) if v is not None and (f, c) not in siguen and (y := forma.sitio((f, c)))}
            g, mapa, texto = r
            sencilla, larga = None, larga or paso in (_croquis, _dos_factores, _celdas_dobles)
            if forma.origen is not None:
                mapa = {k: forma.origen[x] for k, x in mapa.items() if x in forma.origen}
            forma.g, forma.origen = g, mapa
            forma.avisos.append(motor.aviso("hoja", "corregido", texto))
    forma.una = bool(g) and (_sencilla(g) if sencilla is None else sencilla)
    return forma
