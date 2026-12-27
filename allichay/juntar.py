"""Une los trozos de una misma tabla que la hoja trae separados.

- Tablas lado a lado que repiten su primera columna: pasan a ser una sola, más ancha.
- Tablas con las mismas columnas y distinto título: se apilan, y el título pasa a ser una columna.
- Filas de promedios o totales sin nombre: se reconocen por sus valores.
"""
import re
from collections import Counter
from dataclasses import replace
from statistics import mean, stdev

import pandas as pd

from . import motor
from .ia import slug

MES = "|".join(sorted(motor.MESES, key=len, reverse=True))
PARTE = re.compile(rf"(?P<fecha>\b\d{{1,2}}(?: de)? (?:{MES})\b(?: (?:de(?:l)? )?\d{{4}})?|\b\d{{1,4}}[/-]\d{{1,2}}[/-]\d{{1,4}}\b)"
                   rf"|(?P<mes>\b(?:{MES})\b)|(?P<codigo>\b[a-z]{{1,3}}\d+\b)|(?P<numero>\b\d+\b)", re.I)
CODIGO = {"t": "tratamiento", "trat": "tratamiento", "b": "bloque", "r": "repeticion", "rep": "repeticion", "v": "variedad"}


# ---------- Filas de promedios o totales sin nombre ----------

def _cerca(a, b):
    return abs(a - b) <= max(0.006, abs(b) * 0.012)


def _resume(v, xs):
    """¿v es la suma, la media, la media sin ceros o la desviación de xs?"""
    if len(xs) < 2:
        return False
    llenos = [x for x in xs if x]
    return any(_cerca(v, r) for r in (sum(xs), mean(xs), mean(llenos) if llenos else 0, stdev(xs)))


class _Lleva:
    """Los números de una columna desde el último resumen, con su suma, media y desviación al día."""

    def __init__(self):
        self.xs, self.suma, self.media, self.m2, self.llenos = [], 0.0, 0.0, 0.0, 0

    def suma_uno(self, x):
        self.xs.append(x)
        d = x - self.media
        self.suma += x
        self.media += d / len(self.xs)
        self.m2 += d * (x - self.media)
        self.llenos += x != 0

    def resume(self, v):
        """Lo mismo que _resume; la cuenta exacta, que es lenta, solo si puede salir que sí."""
        n = len(self.xs)
        if n < 2:
            return False
        for r in (self.suma, self.suma / n, self.suma / self.llenos if self.llenos else 0, (max(self.m2, 0) / (n - 1)) ** 0.5):
            if abs(v - r) <= max(0.01, abs(r) * 0.02):
                return _resume(v, self.xs)
        return False


def resumenes(g, datos, cols):
    """(filas de resumen, filas sueltas que vienen después). Se deciden por su contenido, no por su nombre."""
    if len(datos) < 3:
        return set(), set()
    num = {c for c in cols if (v := [g[f][c] for f in datos if g[f][c] is not None]) and sum(motor.numero(x) is not None for x in v) > 0.6 * len(v)}
    ids = [c for c in cols if c not in num and sum(g[f][c] is not None for f in datos) >= 0.5 * len(datos)]
    malas, grupo, ultimo, lleva = set(), 0, None, {c: _Lleva() for c in num}
    for f in datos:
        v = {c: n for c in num if (n := motor.numero(g[f][c])) is not None}
        if v and grupo >= 2 and not any(g[f][c] is not None for c in ids):
            mirar = [c for c in v if lleva[c].xs]  # una columna nueva puede ser el promedio de los promedios
            bien = [c for c in mirar if lleva[c].resume(v[c])]
            distintos = sum(v[c] != 0 for c in bien)
            if mirar and len(bien) >= 0.8 * len(mirar) and (ids or distintos >= 3):
                malas.add(f)
                grupo, ultimo, lleva = 0, f, {c: _Lleva() for c in num}
                continue
        grupo += 1
        for c, n in v.items():
            lleva[c].suma_uno(n)
    cola = {f for f in datos if ultimo is not None and f > ultimo} if not ids else set()
    return malas, cola if len(cola) <= 1 else set()


TOTAL_DE = re.compile(r"(?:(?:sub[ -]?)?total|suma|prom(?:edio)?|media|mean|average)\b[.:]?\s*(?:(?:general|de|del|of|for)\s+)?(?P<a>\S.*)|(?P<b>\S.*?)\s*[-:]?\s*(?:sub[ -]?)?(?:total|promedio|mean|average)", re.I)


def totales_de_grupo(g, datos, cols):
    """«Total Norte» debajo de las filas de «Norte»: el resumen de un grupo que ya está en la tabla."""
    # Primero los textos distintos de cada columna: en una hoja de 80 000 filas son pocos
    veces = {c: Counter(g[f][c] for f in datos if isinstance(g[f][c], str)) for c in cols}
    dicen = {c: {x: slug(m["a"] or m["b"]) for x in v if "tal" in (y := x.lower()) or "prom" in y or "me" in y or "av" in y or "sum" in y
                 if (m := TOTAL_DE.fullmatch(x.strip()))} for c, v in veces.items()}
    if not any(dicen.values()):
        return set()
    llenas = {c: sum(g[f][c] is not None for f in datos) for c in cols}
    textos = [c for c in cols if sum(n for x, n in veces[c].items() if motor.numero(x) is None) > 0.5 * llenas[c]]
    nombres = {slug(x) for c in textos for x in veces[c]}
    malas = {f for c in textos if (suyos := {x for x, de in dicen[c].items() if de in nombres}) for f in datos if g[f][c] in suyos}
    return malas if len(malas) <= 0.5 * len(datos) else set()


# ---------- Tablas lado a lado ----------

def _valores(b, c):
    return [d.get(c.pos) for _, d in b.filas]


def _es_serie(b):
    return any(c.serie and c.rol == "repeticion" for c in b.columnas)


def lado_a_lado(bloques, avisos):
    out = []
    for b in bloques:
        a = next((x for x in out if [f for f, _ in x.filas] == [f for f, _ in b.filas]), None)
        if a is None or _es_serie(a) or _es_serie(b) or len(b.columnas) < 2 or len(a.columnas) < 2:
            out.append(b)
            continue
        va, vb = _valores(a, a.columnas[0]), _valores(b, b.columnas[0])
        if va != vb or len({x for x in va if x is not None}) < 2 or slug(a.columnas[0].nombre) != slug(b.columnas[0].nombre):
            out.append(b)
            continue
        if not a.unida:
            a.unida = True
            propio = a.titulos[-1] if a.titulos else None
            a.columnas = [a.columnas[0]] + [_apellido(c, propio) for c in a.columnas[1:]]
            a.titulos = a.titulos[:-1]
            a.donde = a.titulos[-1][1:] if a.titulos else None
        propio = b.titulos[-1] if b.titulos else None
        a.columnas += [_apellido(c, propio) for c in b.columnas[1:]]
        a.filas = [(f, {**x, **y}) for (f, x), (_, y) in zip(a.filas, b.filas)]
        a.avisos += b.avisos
        a.titulo = " ".join(t for t, *_ in a.titulos)
        avisos.append(motor.aviso(motor.celda(b.filas[0][0], b.columnas[0].pos), "corregido",
                                  f"Tablas lado a lado unidas por «{a.columnas[0].nombre}»"))
    return out


def _apellido(c, titulo):
    return replace(c, nombre=f"{titulo[0]} {c.nombre}") if titulo else c


# ---------- Tablas iguales con distinto título ----------

def _generica(n):
    return n.startswith("columna_")


def _con_datos(b):
    return [c for c in b.columnas if b.sin_medir or any(d.get(c.pos) is not None for _, d in b.filas)]


def _dudosa(b, c):
    """Una columna de puros ceros también «coincide con la suma» de otras de puros ceros: eso no prueba que sea un total."""
    return c.rol == "resumen" and c.motivo.startswith("Coincide") and not any(motor.numero(v) for v in _valores(b, c))


def _nombre(c, b):
    """El nombre sin las palabras que ya están en el título: «horas/secado» en la tabla SECADO es «horas»."""
    fuera = {p for p in slug(b.titulo).split("_") if len(p) > 3}
    quedan = [p for p in slug(c.nombre).split("_") if p not in fuera]
    return "_".join(quedan) or slug(c.nombre)


def _parecidas(a, b):
    x, y = _con_datos(a), _con_datos(b)
    if len(x) != len(y) or len(x) < 2:
        return False
    iguales = dudosas = mismos = 0
    for p, q in zip(x, y):
        serie = p.serie if p.rol == "repeticion" else None, q.serie if q.rol == "repeticion" else None
        if serie[0] != serie[1]:
            return False
        if (p.rol == "resumen") != (q.rol == "resumen") and not _dudosa(a, p) and not _dudosa(b, q):
            # Un total de puros ceros no se puede reconocer: vale lo que se vio en la otra tabla
            otra = _valores(b, q) if p.rol == "resumen" else _valores(a, p)
            if p.pos != q.pos or any(motor.numero(v) for v in otra):
                return False
        m, n = _nombre(p, a), _nombre(q, b)
        if _generica(slug(p.nombre)) or _generica(slug(q.nombre)):
            if p.pos != q.pos:
                return False
            dudosas += 1
        elif m == n:
            iguales += 1
        else:
            return False
        mismos += p.numerica == q.numerica
    return mismos >= 0.7 * len(x) and (iguales >= 2 or dudosas > 2)


def _partes(titulo):
    """«EVALUACION 11 DE ABRIL T1» -> («evaluacion», [("fecha", "11 DE ABRIL"), ("tratamiento", "T1")])."""
    partes, resto, fin = [], "", 0
    for m in PARTE.finditer(titulo):
        antes = slug(titulo[fin:m.start()]).split("_")[-1]
        tipo = m.lastgroup
        if tipo == "codigo":
            k = re.sub(r"\d", "", m[0]).lower()
            tipo = CODIGO.get(k, k)
        elif tipo == "numero":
            tipo = "anio" if re.fullmatch(r"(19|20)\d\d", m[0]) else antes if antes not in ("columna", "") else "numero"
        partes.append((tipo, m[0]))
        resto += titulo[fin:m.start()] + " "
        fin = m.end()
    resto = slug(resto + titulo[fin:])
    return "" if resto == "columna" else resto, partes


def _factores(titulos):
    """Qué cambia entre los títulos: [(nombre, [valor de cada tabla])] y lo que tienen en común."""
    # «corral: A», «corral: B»: el título ya dice cómo se llama la columna
    pares = [re.fullmatch(r"\s*([^:=]{2,30}?)\s*[:=]\s*(\S.*?)\s*", t) for t in titulos]
    if all(pares) and len({slug(m[1]) for m in pares}) == 1 and len({m[2] for m in pares}) > 1:
        return [(slug(pares[0][1]), [int(m[2]) if m[2].isdigit() else m[2] for m in pares])], ""
    trozos = [_partes(t) for t in titulos]
    tipos = {tuple(k for k, _ in p) for _, p in trozos}
    if len({r for r, _ in trozos}) == 1 and len(tipos) == 1 and next(iter(tipos)):
        out = []
        for i, k in enumerate(next(iter(tipos))):
            v = [p[i][1] for _, p in trozos]
            if len(set(v)) > 1:
                out.append((k, [int(x) if x.isdigit() else x for x in v]))
        if out:
            return out, trozos[0][0]
    return None, ""


def _apilar(grupo, avisos, serie, fila_nueva):
    """Una sola tabla con todas las filas. Las que venían de otras columnas reciben un número de fila propio."""
    if all(b.titulo and motor.momento(b.titulo) for b in grupo):  # fechas: en el orden en que se leen, por filas y no por columnas
        grupo = sorted(grupo, key=lambda b: b.donde or (b.filas[0][0], b.columnas[0].pos))
    factores, comun = _factores([b.titulo for b in grupo]) if all(b.titulo for b in grupo) else (None, "")
    if factores is None and all(b.titulos for b in grupo) and any(len(b.titulos) > 1 for b in grupo):
        factores, comun = _factores([b.titulos[-1][0] for b in grupo])  # el primero lleva encima el título de la hoja
    if factores is None:
        if serie:
            return None  # «Altura» y «Hojas» son dos variables, no dos grupos
        nombres, ultimo = [], None
        for b in grupo:
            ultimo = b.titulo or ultimo
            nombres.append(ultimo)
        if not any(nombres):
            nombres = list(range(1, len(grupo) + 1))
        k = "mes" if all(n is None or motor.momento(n) == "mes" for n in nombres) else "grupo" if isinstance(nombres[0], (str, type(None))) else "tabla"
        factores = [(k, nombres)]
    if serie and len({tuple(v[i] for _, v in factores) for i in range(len(grupo))}) < len(grupo):
        return None
    base = grupo[0]
    cols = _con_datos(base)
    usados = {slug(c.nombre) for b in grupo for c in b.columnas}
    # Vale el nombre que usa la mayoría; uno que aparece en una sola tabla puede ser un grupo mal puesto
    limpias = []
    for i, c in enumerate(cols):
        nombres = [x.nombre for b in grupo if not _generica(slug((x := _con_datos(b)[i]).nombre))]
        if len(nombres) < 0.5 * len(grupo):
            for b in grupo:
                x = _con_datos(b)[i]
                if not _generica(slug(x.nombre)):
                    avisos.append(motor.aviso(motor.celda(b.cab[-1] if b.cab else b.filas[0][0], x.pos), "revisar",
                                              f"«{x.nombre}» solo aparece como encabezado en una de las tablas: revisa si es un grupo"))
            nombres = []
        mejor = max(nombres, key=nombres.count) if nombres else f"columna_{motor.letra(c.pos)}"
        if not any(slug(mejor) == slug(x.nombre) for x in cols if x is not c) and nombres:
            comunes = {_nombre(_con_datos(b)[i], b) for b in grupo}
            mejor = mejor if len({slug(n) for n in nombres}) == 1 or len(comunes) > 1 else comunes.pop()
        suyas = [(b, _con_datos(b)[i]) for b in grupo]
        resumen = next((x for b, x in suyas if x.rol == "resumen" and not _dudosa(b, x)), None)
        otra = next((x for b, x in suyas if x.rol != "resumen" and not b.sin_medir), None)
        if not resumen and otra and c.rol == "resumen":
            c = replace(c, rol=otra.rol, confianza=otra.confianza, motivo=otra.motivo)
        if resumen:
            c = replace(c, rol="resumen", motivo=resumen.motivo)
        limpias.append(replace(c, nombre=mejor, numerica=sum(_con_datos(b)[i].numerica for b in grupo) >= 0.5 * len(grupo)))
    virtuales = []
    for j, (k, _) in enumerate(factores):
        while slug(k) in usados:
            k += "_hoja"
        usados.add(slug(k))
        virtuales.append(motor.Columna(j - len(factores) - 1, k, None, False, "identificador", 0.9, "Sale del título de cada tabla"))
    filas, origen, vistas = [], {}, set()
    for n, b in enumerate(grupo):
        suyas = _con_datos(b)
        for f, d in b.filas:
            nueva = f
            if f in vistas or [c.pos for c in suyas] != [c.pos for c in cols]:
                nueva = fila_nueva[0]
                fila_nueva[0] += 1
            vistas.add(nueva)
            valores = {c.pos: d.get(s.pos) for c, s in zip(cols, suyas)}
            for c, s in zip(cols, suyas):
                if (nueva, c.pos) != b.real(f, s.pos):
                    origen[nueva, c.pos] = b.real(f, s.pos)
            for v, (_, vals) in zip(virtuales, factores):
                valores[v.pos] = vals[n]
                origen[nueva, v.pos] = b.donde
            filas.append((nueva, valores))
    nombres = ", ".join(f"«{v.nombre}»" for v in virtuales)
    avisos.append(motor.aviso(motor.celda(*(base.donde or (base.filas[0][0], cols[0].pos))), "corregido",
                              f"{len(grupo)} tablas iguales unidas; sus títulos pasaron a: {nombres}"))
    return replace(base, titulo=comun, titulos=[], columnas=virtuales + limpias, filas=filas, origen=origen, donde=None,
                   avisos=[a for b in grupo for a in b.avisos])


def apilar(bloques, avisos, alto):
    out, hechos, fila_nueva = [], set(), [alto]
    cabezas = {slug(c.nombre) for b in bloques for c in b.columnas if not _generica(slug(c.nombre))}
    for b in bloques:
        if b.titulo and not _es_serie(b) and any(n == slug(b.titulo) or re.fullmatch(re.escape(slug(b.titulo)) + r"_\d+", n) for n in cabezas):
            b.titulo, b.titulos, b.donde = "", [], None  # era el nombre de una columna, no un título
    for i, b in enumerate(bloques):
        if i in hechos:
            continue
        iguales = [j for j in range(i, len(bloques)) if j == i or j not in hechos and _parecidas(b, bloques[j])]
        nuevo = _apilar([bloques[j] for j in iguales], avisos, _es_serie(b), fila_nueva) if len(iguales) > 1 else None
        hechos |= set(iguales) if nuevo else {i}
        out.append(nuevo or b)
    return out


# ---------- Detalles de cada tabla ya unida ----------

def rellenar(b):
    """«Aerial» escrito una vez y vacío debajo, también en tablas sin repeticiones."""
    if _es_serie(b):
        return
    cols = [c for c in b.columnas if c.pos >= 0]
    primera = next((i for i, c in enumerate(cols) if c.numerica), 0)
    total = 0
    for c in cols[:min(primera, 3)]:
        v = _valores(b, c)
        lleno = sum(x is not None for x in v) / max(1, len(v))
        otros = max((sum(x is not None for x in _valores(b, k)) / len(v) for k in cols if k is not c), default=0)
        juntos = [(x, y) for x, y in zip(v, v[1:]) if x is not None and y is not None]
        if len(v) < 4 or v[0] is None or not lleno < 0.7 or otros < 0.9 or sum(x == y for x, y in juntos) > 0.1 * max(1, len(juntos)):
            continue
        ultimo, origen = None, dict(b.origen)
        for f, d in b.filas:
            if d.get(c.pos) is not None:
                ultimo = (f, d[c.pos])
            else:
                d[c.pos], total = ultimo[1], total + 1
                origen[f, c.pos] = b.real(ultimo[0], c.pos)
        b.origen = origen
    if total:
        b.avisos.append(motor.aviso(motor.celda(*b.real(b.filas[0][0], cols[0].pos)), "corregido", f"{total} celdas vacías rellenadas hacia abajo"))


def numerar(b):
    """Repeticiones sin nada que diga qué es cada fila: se guarda el orden de la hoja para no perderlo."""
    if not _es_serie(b) or len(b.filas) < 2 or any(c.pos >= 0 and c.rol != "resumen" and not (c.serie and c.rol == "repeticion") for c in _con_datos(b)):
        return
    veces, factores = {}, [c.pos for c in b.columnas if c.pos < 0]
    for _, d in b.filas:
        k = tuple(d[p] for p in factores)
        veces[k] = veces.get(k, 0) + 1
        d[-1] = veces[k]
    b.columnas = [c for c in b.columnas if c.pos < 0] + [motor.Columna(-1, "observacion", None, True, "identificador", 0.5, "Orden de la fila en la hoja")] \
        + [c for c in b.columnas if c.pos >= 0]
    b.avisos.append(motor.aviso(motor.celda(*b.real(b.filas[0][0], next(c.pos for c in b.columnas if c.pos >= 0))), "revisar",
                                "La hoja no dice qué es cada fila: se numeraron en «observacion»"))


def copias(b):
    """R1, R2, R3 y R4 con el mismo número en todas las filas: es un solo dato escrito varias veces, no cuatro medidas.

    Si además cada tratamiento tiene justo tantas filas como columnas R, la repetición es la fila: se numera por su orden."""
    serie = [c for c in b.columnas if c.serie and c.rol == "repeticion"]
    if len(serie) < 2 or len({c.serie[0] for c in serie}) != 1 or serie[0].serie[0] not in ("r", "rep", "repeticion") or len(b.filas) < 8:
        return
    valores = [[d.get(c.pos) for c in serie] for _, d in b.filas]
    if any(len(set(v)) > 1 for v in valores) or len({v[0] for v in valores}) < 5:
        return
    ids = [c for c in b.columnas if c.rol != "resumen" and c not in serie and c.pos < serie[0].pos]
    prueba = replace(b, columnas=ids, filas=[(f, dict(d)) for f, d in b.filas], avisos=[], origen=dict(b.origen))
    rellenar(prueba)

    def propio(c):
        v = _valores(prueba, c)
        return sum(x != y for x, y in zip(v, v[1:])) > 0.9 * (len(v) - 1)
    grupo, veces, orden = [c.pos for c in ids if not propio(c)], {}, []
    for _, d in prueba.filas:
        k = tuple(d.get(p) for p in grupo)
        veces[k] = veces.get(k, 0) + 1
        orden.append(veces[k])
    lugar = motor.celda(*b.real(b.filas[0][0], serie[0].pos))
    if len(grupo) == len(ids) or not grupo or set(veces.values()) != {len(serie)}:
        b.avisos.append(motor.aviso(lugar, "revisar", "Las repeticiones tienen siempre el mismo valor: revisa si es un solo dato copiado"))
        return
    b.copias = {b.real(f, c.pos) for f, d in b.filas for c in serie[1:] if d.get(c.pos) is not None}
    for (_, d), n in zip(b.filas, orden):
        d[-1] = n
        for c in serie[1:]:
            d.pop(c.pos, None)
    medida = replace(serie[0], nombre=b.titulo or "medida", serie=None, rol="variable", corto="", fija="")
    b.columnas = ids + [motor.Columna(-1, "repeticion", None, False, "identificador", 0.9, "Orden de la fila en su grupo"), medida] \
        + [c for c in b.columnas if c not in ids and c not in serie]
    b.avisos.append(motor.aviso(lugar, "revisar",
                                f"{len(serie)} repeticiones con el mismo valor en todas las filas: se dejó un dato por fila y se numeró la repetición por su orden"))


def juntar(bloques, avisos, alto, hoja=""):
    bloques = apilar(lado_a_lado(bloques, avisos), avisos, alto)
    sin_titulo = [b for b in bloques if _es_serie(b) and not b.titulo]
    if hoja and len(sin_titulo) == 1:
        b = sin_titulo[0]
        b.titulo = hoja
        b.avisos.append(motor.aviso("hoja", "revisar", f"No encontré el nombre de la variable: usé «{slug(hoja)}»"))
    for b in bloques:
        copias(b)
        rellenar(b)
        numerar(b)
    return bloques


# ---------- Tablas ya ordenadas que hablan de las mismas muestras ----------

def _clave(v):
    """«f24», «24 h» y 24 son el mismo momento."""
    n = re.findall(r"\d+(?:\.\d+)?", str(v))
    return float(n[0]) if len(n) == 1 else slug(v)


def _palabras(nombre):
    return [p for p in slug(nombre).split("_") if p not in ("del", "de", "la", "el")]


def _mismos_nombres(a, b):
    """[(nombre corto, palabras que sobran en a, en b)] si cada columna de una es la de la otra con más palabras."""
    out = []
    for x, y in zip(a, b):
        p, q = _palabras(x), _palabras(y)
        if not set(p) <= set(q) and not set(q) <= set(p):
            return None
        out.append((min((x, y), key=len), [w for w in p if w not in q], [w for w in q if w not in p]))
    return out


def _uno_debajo_de_otro(tablas, avisos):
    """«Fermentación pH, Fermentación humedad» y «pH, humedad»: misma tabla en dos grupos.

    El nombre del grupo que falta solo se deduce si otra tabla de la hoja tiene justo dos grupos y uno es el conocido."""
    for i, a in enumerate(tablas):
        for j, b in enumerate(tablas[i + 1:], i + 1):
            if len(a.columns) != len(b.columns) or "repeticion" not in a or list(a.columns).index("repeticion") != (
                    list(b.columns).index("repeticion") if "repeticion" in b else -1):
                continue
            k = list(a.columns).index("repeticion") + 1
            m = _mismos_nombres(a.columns, b.columns)
            if not m or len(m) - k < 2:
                continue
            sobra = [[w for x in m[k:] for w in x[lado]] for lado in (1, 2)]
            if bool(sobra[0]) == bool(sobra[1]):
                continue
            con = 0 if sobra[0] else 1
            palabra = max(sobra[con], key=sobra[con].count)
            if sobra[con].count(palabra) < 0.5 * (len(m) - k):
                continue
            for t in tablas:
                grupos = list(t["grupo"].dropna().unique()) if "grupo" in t and t is not a and t is not b else []
                if len(grupos) == 2 and sum(slug(x) == palabra for x in grupos) == 1:
                    propio = next(x for x in grupos if slug(x) == palabra)
                    otro = next(x for x in grupos if x != propio)
                    grupos = [propio, otro] if con == 0 else [otro, propio]
                    nombres = [n for n, *_ in m]

                    def unir(x, y):
                        partes = [t.set_axis(nombres, axis=1) for t in (x, y)]
                        for parte, g in zip(partes, grupos):
                            parte.insert(0, "grupo", g)
                        return pd.concat(partes, ignore_index=True)
                    avisos.append(motor.aviso("hoja", "revisar", f"Dos tablas iguales unidas; una no decía su grupo y usé «{otro}»"))
                    return i, j, unir
    return None


def _mismas_muestras(tablas, avisos):
    """Una tabla repite los factores sin numerar las repeticiones y la otra sí las numera: se unen en el mismo orden."""
    for i, a in enumerate(tablas):
        for j, b in enumerate(tablas):
            if i == j or "repeticion" in a or "repeticion" not in b:
                continue
            ids_a = [c for c in a.columns if not pd.api.types.is_numeric_dtype(a[c])]
            ids_b = list(b.columns)[:list(b.columns).index("repeticion")]
            pares, usadas = [], set()
            for x in ids_a:
                va = {_clave(v) for v in a[x].dropna()}
                for y in ids_b:
                    vb = {_clave(v) for v in b[y].dropna()}
                    if y not in usadas and len(va) > 1 and len(va & vb) >= 0.8 * max(len(va), len(vb)):
                        # entre «tiempo» (T0, T1) y las horas (0, 24) valen las que coinciden casi del todo
                        pares.append((x, y))
                        usadas.add(y)
                        break
            if len(pares) < 2 or len(pares) != len(ids_a):
                continue
            ka = pd.DataFrame({str(n): a[x].map(_clave) for n, (x, _) in enumerate(pares)})
            kb = pd.DataFrame({str(n): b[y].map(_clave) for n, (_, y) in enumerate(pares)})
            claves = list(ka.columns)
            veces = ka.groupby(claves).size()
            if veces.nunique() != 1 or veces.iloc[0] < 2:
                continue
            ka["_r"] = ka.groupby(claves).cumcount() + 1
            kb["_r"] = b["repeticion"].map(motor.numero)
            comunes = set(map(tuple, ka.to_numpy().tolist())) & set(map(tuple, kb.to_numpy().tolist()))
            if kb.duplicated().any() or kb["_r"].isna().any() or len(comunes) < 0.8 * len(ka):
                continue
            nuevas = [c for c in a.columns if c not in ids_a]
            if set(nuevas) & set(b.columns):
                continue
            m = kb.assign(_b=range(len(kb))).merge(ka.assign(_a=range(len(ka))), on=claves + ["_r"], how="outer")
            orden = {k: n for n, k in enumerate(dict.fromkeys(ka["0"]))}
            m = m.assign(_g=m["0"].map(orden)).sort_values(["_g", *claves[1:], "_r"], kind="stable")
            de_a, de_b = (m[x].astype("Int64") for x in ("_a", "_b"))
            solas = de_b.isna().to_numpy()

            def unir(x, y, pares=pares, nuevas=nuevas):
                nombres = {q: p for p, q in pares if p not in y.columns and q.startswith("columna_")}
                izquierda = y.astype(object).reindex(de_b.fillna(-1)).reset_index(drop=True)
                derecha = x.astype(object).reindex(de_a.fillna(-1)).reset_index(drop=True)
                for n, (p, q) in enumerate(pares):  # filas que solo están en la primera tabla
                    # Las horas quedan como número; de lo demás se conserva lo escrito
                    propio = [k if isinstance(k, float) else v for k, v in zip(m[str(n)], derecha[p])]
                    izquierda[q] = [v if sola else w for sola, v, w in zip(solas, propio, izquierda[q])]
                izquierda["repeticion"] = [r if sola else w for sola, r, w in zip(solas, m["_r"], izquierda["repeticion"])]
                return pd.concat([izquierda.rename(columns=nombres), derecha[nuevas]], axis=1).convert_dtypes()
            avisos.append(motor.aviso("hoja", "revisar", "Dos tablas unidas en una: una no numeraba sus repeticiones y se tomó el orden de sus filas"))
            if solas.any() or de_a.isna().any():
                avisos.append(motor.aviso("hoja", "revisar", "Una de las tablas unidas tenía menos repeticiones o fechas: esas celdas quedaron vacías"))
            return i, j, unir
    return None


def emparejar(tablas, avisos, sombras=None):
    """Une las tablas que hablan de lo mismo. sombras: copias con otros valores a las que se les hace exactamente lo mismo."""
    for paso in (_uno_debajo_de_otro, _mismas_muestras):
        while len(tablas) > 1 and (hallado := paso(tablas, avisos)):
            i, j, unir = hallado

            def aplicar(ts):
                return [unir(ts[i], ts[j]) if n == min(i, j) else t for n, t in enumerate(ts) if n != max(i, j)]
            tablas, sombras = aplicar(tablas), sombras and aplicar(sombras)
    return tablas if sombras is None else sombras


# ---------- Varios valores en una misma celda (solo si la persona lo pide) ----------

SEPARADORES = ("\n", ";", "|", ",", "/")
FECHA = re.compile(r"[^\W\d]+\.? \d{1,2}, \d{4}|\d{1,4}[/-]\d{1,2}[/-]\d{1,4}( [\d:]+)?")  # «March 5, 2010», «2/23/2008»


def _piezas(v, sep):
    if sep == ",/":
        return [x for p in _piezas(v, "/") for x in _piezas(p, ",")]
    if not isinstance(v, str) or sep not in v or motor.numero(v) is not None or FECHA.fullmatch(v.strip()):
        return [v]
    # La coma de «92,542» es de miles, no separa
    return [x for p in (re.split(r",(?!\d{3}(?!\d))", v) if sep == "," else v.split(sep)) if (x := re.sub(r"^(and|y|e|&) ", "", p.strip()).strip())] or [v]


def _separador(columna):
    textos = [v for v in columna.dropna() if isinstance(v, str)]
    cuantas = {s: sum(len(_piezas(v, s)) > 1 for v in textos) for s in SEPARADORES}
    # «broca, roya / minador»: la barra suelta separa lo mismo que la coma, si a los dos lados hay las mismas palabras
    if cuantas["/"] and cuantas[","] and cuantas["/"] >= 0.5 * cuantas[","]:
        mixtas = [v for v in textos if "," in v and " / " in v]
        trozos = [{x.strip() for p in v.split(" / ")[:-1] for x in p.split(",")} for v in mixtas], [{x.strip() for x in v.split(" / ")[-1].split(",")} for v in mixtas]
        antes, despues = (set().union(*t) for t in trozos)
        if len(mixtas) >= 0.5 * cuantas[","] and len(antes & despues) >= 0.6 * min(len(antes), len(despues)):
            return ",/", max(cuantas.values())
    # El primero que aparezca bastante: en «Lima, Perú; Cusco, Perú» separa el punto y coma
    mejor = max(cuantas.values(), default=0)
    return next((s for s in SEPARADORES if cuantas[s] and cuantas[s] >= 0.5 * mejor), None), mejor


def con_varios(t):
    """Columnas de texto donde alguna celda tiene varios valores, de la más clara a la menos."""
    out = []
    for c in t.columns:
        if not pd.api.types.is_numeric_dtype(t[c]):
            sep, n = _separador(t[c])
            if sep and n >= max(1, 0.05 * t[c].notna().sum()):
                out.append((-n, str(c)))
    return [c for _, c in sorted(out)]


def unir_hojas(hojas):
    """hojas: {nombre: [tablas]}. Las tablas con las mismas columnas en hojas distintas se unen y se anota de qué hoja viene cada fila."""
    grupos = {}
    for hoja, tablas in hojas.items():
        for t in tablas:
            grupos.setdefault(tuple(map(str, t.columns)), []).append((hoja, t))
    out = []
    for partes in grupos.values():
        if len({h for h, _ in partes}) == 1:
            out += [(h, t) for h, t in partes]
            continue
        nombre = "hoja"
        while nombre in partes[0][1].columns:
            nombre += "_2"
        junta = []
        for h, t in partes:
            t = t.astype(object)
            t.insert(0, nombre, h)
            junta.append(t)
        out.append((" + ".join(dict.fromkeys(h for h, _ in partes)), pd.concat(junta, ignore_index=True).convert_dtypes()))
    return out


def contradicciones(hojas):
    """hojas: {nombre: [tablas]}. La misma parcela con dos variedades según la hoja: se avisa, no se decide cuál vale.

    Devuelve [(columna, valor en común, hoja a, valor a, hoja b, valor b)]."""
    vistos, out = {}, []
    for hoja, tablas in hojas.items():
        for t in tablas:
            textos = [c for c in t.columns if not pd.api.types.is_numeric_dtype(t[c])]
            for k in textos:
                v = t[k].dropna().astype(str)
                if v.nunique() < 5 or not v.str.fullmatch(r"[A-Za-z]{1,4}[-_ ]?\d+").all():
                    continue
                for c in textos:
                    if c == k or t.groupby(k)[c].nunique().max() != 1:
                        continue
                    for x, y in t[[k, c]].dropna().drop_duplicates().itertuples(index=False):
                        antes = vistos.setdefault((k, str(x), c), (hoja, y))
                        if antes[0] != hoja and slug(antes[1]) != slug(y):
                            out.append((c, str(x), *antes, hoja, y))
    return out


def separar(t, columnas):
    """Una fila por valor. Devuelve la tabla y, por cada fila nueva, de qué fila salió."""
    x = t.astype(object).assign(_de=range(len(t)))
    columnas = [c for c in columnas if c in t.columns]
    for c in columnas:
        sep, _ = _separador(t[c])
        x[c] = [_piezas(v, sep) if sep else [v] for v in x[c]]
    iguales = len(columnas) > 1 and all(len({len(v) for v in f}) == 1 for f in x[columnas].to_numpy())
    for grupo in ([columnas] if iguales else [[c] for c in columnas]):
        x = x.explode(grupo, ignore_index=True)
    return x.drop(columns="_de").convert_dtypes(), list(x["_de"])


# ---------- Columnas que son grupos de una misma medida ----------

def _misma_medida(t, cols):
    """¿Las columnas podrían ser una sola medida? Números de tamaño parecido, o textos con las mismas categorías."""
    if all(pd.api.types.is_numeric_dtype(t[c]) for c in cols):
        medios = [float(t[c].abs().median()) for c in cols if t[c].notna().any()]
        medios = [m for m in medios if m > 0]
        # Una columna toda de enteros entre otras con decimales es otra cosa: «cantidad» junto a «precio»
        con_decimales = [float((v % 1 != 0).mean()) for c in cols if len(v := t[c].dropna().astype(float)) >= 8]
        mezcla = any(x == 0 for x in con_decimales) and any(x > 0.5 for x in con_decimales)
        return not mezcla and len(medios) > 0.5 * len(cols) and max(medios) <= 10 * min(medios)
    usados = [{slug(x) for x in t[c].dropna()} for c in cols]
    return all(len(u & set().union(*(v for v in usados if v is not u))) >= 0.5 * len(u) for u in usados)


# «peso_fresco» y «peso_seco» son medidas distintas; «peso_hoja» y «peso_tallo» son la misma en dos partes
OTRA_MEDIDA = set("fresco fresca seco seca total inicial final promedio medio media maximo minimo maxima minima max min fresh dry initial mean "
                  "comercial neto bruto cm mm m g kg mg ml l ha t mil porcentaje".split())


PARTES_DE_PLANTA = set("hoja hojas tallo tallos raiz raices flor flores fruto frutos grano granos semilla semillas tuberculo tuberculos rama ramas espiga mazorca "
                       "leaf leaves stem stems root roots flower fruit fruits grain seed seeds tuber shoot".split())


NO_ES_GRUPO = re.compile(r"repeticion|replica|bloque|parcela|planta|tratamiento|block|plot|rep|anio|ano|year|mes|month|semana|week|dia|day|fecha|date|id|n|index|ocasion|edad|age|sexo|sex|genero|gender|education|educacion|region|experience|experiencia|farmer_status")
CUENTA = re.compile(r"(how_many|number|numero|nro|num|n|cantidad|count|total)_")


def _misma_con_apellido(cols, ia):
    """«peso_hoja, peso_tallo, peso_raiz»: la parte seguida más larga con el mismo comienzo, si ese comienzo es una medida."""
    mejor, actual = [], []
    for c in map(str, cols):
        cabeza, _, resto = c.partition("_")
        sirve = resto and not set(resto.split("_")) & OTRA_MEDIDA and not re.fullmatch(r"[\d_]+", resto) and (resto in PARTES_DE_PLANTA or not ia.es_medida(resto)) and ia.es_medida(cabeza)
        actual = [*actual, c] if sirve and actual and actual[0].partition("_")[0] == cabeza else [c] if sirve else []
        mejor = max(mejor, actual, key=len)
    return mejor


def para_filas(t, ia):
    """Columnas seguidas con nombre de grupo («rojo, verde, azul») y no de medida («peso, altura»). Es una propuesta: decide la persona."""
    t = t.head(2000)
    tandas = []
    for c in t.columns:
        clase = pd.api.types.is_numeric_dtype(t[c])
        if t[c].notna().sum() and not motor.RESUMEN.match(str(c)):
            if tandas and tandas[-1][0] == clase:
                tandas[-1][1].append(c)
            else:
                tandas.append((clase, [c]))
    mejores = []
    for clase, cols in tandas:
        while cols and NO_ES_GRUPO.fullmatch(str(cols[0])):
            cols = cols[1:]  # «bloque» o «año» van al lado de los grupos, no son uno de ellos
        while cols and NO_ES_GRUPO.fullmatch(str(cols[-1])):
            cols = cols[:-1]
        if len(suyas := _misma_con_apellido(cols, ia)) >= 3 and _misma_medida(t, suyas):
            mejores.append(suyas)
            continue
        while len(cols) > 3 and ia.predecir(str(cols[0]), False, clase, t[cols[0]].dropna().tolist())[0] == "identificador" and not _misma_medida(t, cols):
            cols = cols[1:]
        if len(cols) < 3 or not _misma_medida(t, cols):
            continue
        # «peso» se reconoce como medida; «rojo» o «Canchán», no
        medidas = sum(ia.es_medida(c) or bool(CUENTA.match(str(c))) for c in cols[:60])
        if sum(n > 1 for n in Counter(str(c)[:-1] for c in cols if re.search(r"[a-z]{3}$", str(c))).values()) > 1:
            continue  # «precioa, preciob, pesoa, pesob»: son dos medidas, no una
        if medidas <= 0.34 * len(cols[:60]):
            mejores.append(cols)
    return [str(c) for c in max(mejores, key=len, default=[])]


def a_filas(t, columnas, grupo="grupo", valor="valor"):
    """Una fila por cada columna elegida. Devuelve la tabla y una función: (fila, columna) nueva -> (fila, columna) de antes, o None."""
    columnas = [c for c in t.columns if str(c) in set(map(str, columnas))]
    fijas = [c for c in t.columns if c not in columnas]
    if len(columnas) < 2:
        return t, lambda f, c: (f, c)
    usados = set(map(str, fijas))
    grupo, valor = slug(grupo) or "grupo", slug(valor) or "valor"
    while grupo in usados:
        grupo += "_2"
    while valor in usados | {grupo}:
        valor += "_2"
    sitio, k = list(t.columns), len(columnas)

    def atras(f, c):
        if c == len(fijas):
            return None  # el nombre del grupo sale del encabezado
        return f // k, sitio.index(fijas[c] if c < len(fijas) else columnas[f % k])
    x = t.astype(object)
    datos = [[*f, str(c), v] for f, vs in zip(x[fijas].to_numpy().tolist(), x[columnas].to_numpy().tolist()) for c, v in zip(columnas, vs)]
    return pd.DataFrame(datos, columns=[*fijas, grupo, valor]).convert_dtypes(), atras
