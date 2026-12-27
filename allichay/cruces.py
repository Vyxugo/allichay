"""Hojas donde dos cosas se cruzan: dos filas de encabezado, o una columna «Variable» con los nombres de las medidas.

Como en `forma.py`, solo se mueven celdas: cada función devuelve (hoja nueva, {celda nueva: celda original}, aviso) o None.
"""
import re

from . import motor
from .ia import Clasificador, slug

VARIABLE = {"variable", "variables", "parametro", "parametros", "caracteristica", "caracteristicas", "indicador", "medida", "medicion", "determinacion", "analisis",
            "parameter", "parameters", "trait", "traits", "measurement", "characteristic", "indicator"}
SEGURAS = {"variable", "variables", "parametro", "parametros", "parameter", "parameters", "trait", "traits"}  # el título ya dice que son medidas
UNIDAD_SOLA = re.compile(r"%|°\s?C|ppm|ppb|dS/m|mS/cm|meq/100 ?g|cmol.{0,8}kg.{0,3}|m?M|n[°º.]?|unid(?:ad(?:es)?)?\.?|(?:k|m|µ|u)?g|[kcm]?m[²³23]?|ha|t|tn|[mhµu]?l|d[ií]as?|h|min|kcal|°?brix|s/\.?|(?:k|m|µ|u)?g ?/ ?(?:kg|g|l|ml|ha|planta|m2|m²|100 ?g)|(?:t|tn|l|ml) ?/ ?ha|(?:kg|t) ha-1|m?l ?/ ?l", re.I)
UNIDADES = {"unidad", "unidades", "unid", "um", "unit", "units"}
VALOR = {"valor", "valores", "value", "values", "resultado", "resultados", "result", "dato", "lectura", "reading"}


def ocasion(v):
    """«1er corte» -> ("corte", 1); «30 dds» -> ("dds", 30); «marzo» -> ("mes", "marzo"); «R2» -> ("repeticion", 2). None si no es una ocasión."""
    if v is None:
        return None
    s = str(v).strip()
    if m := motor.ORDINAL.fullmatch(s):
        n = motor.n_ordinal(m)
        return (slug(m["de"]), n) if n else None
    if m := motor.PLAZO.fullmatch(s):
        return motor.UNIDAD_TIEMPO[slug(m["a"] or m["b"])], int(m["n"] or m["m"])
    if t := motor.momento(v):
        return t, int(float(s)) if t == "anio" else v
    if (x := motor._serie(s)) and (x[0] in motor.REPETICION or len(x[0]) > 3):
        return motor.NOMBRE_SERIE.get(x[0], x[0]), x[1]
    return None


def _ocasiones(valores):
    """El nombre común y el valor de cada una, si todas son ocasiones distintas de la misma clase."""
    x = [ocasion(v) for v in valores]
    if len(x) < 2 or None in x or len({n for n, _ in x}) > 1 or len({str(v) for _, v in x}) < len(x):
        return None
    return x[0][0], [v for _, v in x]


def _medidas(nombres):
    ia = Clasificador("sin_correcciones")
    return sum(motor.numero(x) is None and ia.es_medida(x) for x in nombres) >= 0.5 * len(nombres)


def _partes(nombres):
    from .juntar import PARTES_DE_PLANTA
    return all(slug(x) in PARTES_DE_PLANTA for x in nombres)


def _otra_escala(g, datos, grupos):
    """¿Los nombres repetidos miden cosas distintas («Miel», «Cera»)? Si fueran grupos de una misma medida, sus números se parecerían."""
    medios = []
    for i in range(len(grupos[0])):
        v = sorted(abs(n) for f in datos for x in grupos if (n := motor.numero(g[f][x[i]])) is not None)
        if not v:
            return True  # una es de números y otra de categorías
        medios.append(v[len(v) // 2])
    return max(medios) > 4 * min(medios)


def _armar(cabeza, filas):
    """Cada celda llega como (valor, celda original o None)."""
    todo = [cabeza, *filas]
    return [[v for v, _ in f] for f in todo], {(i, j): x for i, f in enumerate(todo) for j, (_, x) in enumerate(f) if x}


def cabecera_doble(g):
    """«1er corte | | 2do corte |» encima de «Altura | Peso | Altura | Peso», o al revés: una columna para la ocasión y una por medida."""
    if len(g) < 4 or not 5 <= len(g[0]) <= 400:
        return None
    ini = next((c for c in range(len(g[0])) if g[0][c] is not None and g[1][c] is not None), None)
    if not ini or any((g[0][c] is None) == (g[1][c] is None) for c in range(ini)) or any(v is None for v in g[1][ini:]):
        return None
    datos = [f for f in range(2, len(g)) if any(v is not None for v in g[f])]
    if datos != list(range(2, 2 + len(datos))) or any(sum(v is not None for v in g[f]) < 2 for f in datos):
        return None  # hay varias tablas, o subtítulos entre las filas
    grupos = []
    for c in range(ini, len(g[0])):
        if g[0][c] is not None and not (grupos and slug(g[0][c]) == slug(g[0][grupos[-1][0]])):
            grupos.append([])
        grupos[-1].append(c)
    abajo = [[slug(g[1][c]) for c in x] for x in grupos]
    if len(grupos) < 2 or len(abajo[0]) < 2 or len(set(abajo[0])) < len(abajo[0]) or any(x != abajo[0] for x in abajo):
        return None
    arriba, nombres = [g[0][x[0]] for x in grupos], [g[1][c] for c in grupos[0]]
    if (o := _ocasiones(arriba)) and not _ocasiones(nombres) and (_medidas(nombres) or _otra_escala(g, datos, grupos)):
        cuadros = [(v, (0, x[0]), x) for v, x in zip(o[1], grupos)]
        titulos = [(1, c) for c in grupos[0]]
    elif (o := _ocasiones(nombres)) and o[0] not in motor.NOMBRE_SERIE.values() and _medidas(arriba):
        cuadros = [(v, (1, grupos[0][i]), [x[i] for x in grupos]) for i, v in enumerate(o[1])]
        titulos = [(0, x[0]) for x in grupos]
    elif not _ocasiones(nombres) and not _ocasiones(arriba) and (una := _medidas(arriba)) != (not _partes(nombres) and (_medidas(nombres) or not una and _otra_escala(g, datos, grupos))):
        # Ninguna es una ocasión: «Puno | Cusco» encima de «Rendimiento | Altura», o «Peso fresco | Peso seco» encima de «Hoja | Raíz»
        o = ("grupo", None)
        if una:
            cuadros, titulos = [(n, (1, grupos[0][i]), [x[i] for x in grupos]) for i, n in enumerate(nombres)], [(0, x[0]) for x in grupos]
        else:
            cuadros, titulos = [(v, (0, x[0]), x) for v, x in zip(arriba, grupos)], [(1, c) for c in grupos[0]]
    else:
        return None  # «altura» encima de «R1 R2 R3» lo entiende el motor
    ids = [(0 if g[0][c] is not None else 1, c) for c in range(ini)]
    nombre = o[0]
    while nombre in {slug(g[f][c]) for f, c in ids + titulos}:
        nombre += "_2"
    filas = [[*((g[f][c], (f, c)) for c in range(ini)), (v, de), *((g[f][c], (f, c)) for c in cols)] for v, de, cols in cuadros for f in datos]
    if all(g[f][c] is not None for f in datos for c in range(ini)):  # sin huecos que rellenar se puede seguir el orden de las filas
        filas = [filas[k * len(datos) + i] for i in range(len(datos)) for k in range(len(cuadros))]
    filas = [x for x in filas if any(v is not None for v, _ in x[ini + 1:])]
    nueva, mapa = _armar([*((g[f][c], (f, c)) for f, c in ids), (nombre, None), *((g[f][c], (f, c)) for f, c in titulos)], filas)
    return nueva, mapa, f"El encabezado tenía dos filas: «{nombre}» pasó a una columna y cada medida a la suya"


def sin_huecos(g):
    """Una columna vacía entre cada columna: es adorno, no varias tablas."""
    usadas = [c for c in range(len(g[0])) if any(f[c] is not None for f in g)]
    if len(usadas) < 3 or any(b - a != 2 for a, b in zip(usadas, usadas[1:])) or len({slug(g[0][c]) for c in usadas if g[0][c] is not None}) < len(usadas):
        return None
    llenas = [sum(f[c] is not None for c in usadas) for f in g if any(v is not None for v in f)]
    if sum(llenas) < 0.7 * len(llenas) * len(usadas):
        return None
    return [[f[c] for c in usadas] for f in g], {(i, j): (i, c) for i in range(len(g)) for j, c in enumerate(usadas)}, "Columnas vacías entre las columnas de la tabla quitadas"


def dos_encabezados(g):
    """«| R1 | R2 | R1 | R2» debajo de «Tratamiento | Altura | | Hojas |»: girar esta hoja la rompería."""
    if len(g) < 4 or g[1][0] is not None or g[0][0] is None:
        return False
    abajo = [slug(v) for v in g[1][1:] if v is not None]
    return len(abajo) >= 4 and len(set(abajo)) <= 0.5 * len(abajo) and any(v is None for v in g[0][1:]) and not any(motor.numero(v) is not None for v in g[1][1:])


def unidades_debajo(g):
    """«Altura | Peso» con «cm | g» en la fila de abajo: la unidad pasa al nombre, «Altura (cm)»."""
    if len(g) < 4:
        return None
    partido = isinstance(g[0][0], str) and g[0][0].rstrip().endswith("-") and isinstance(g[1][0], str) and g[1][0][:1].islower()  # «Trata-» y debajo «miento»
    if g[1][0] is not None and slug(g[1][0]) not in UNIDADES and not partido:
        return None
    suyas = {c: str(v).strip().strip("()[] ") for c, v in enumerate(g[1]) if v is not None and c}
    if not suyas or any(g[0][c] is None or not UNIDAD_SOLA.fullmatch(u) for c, u in suyas.items()):
        return None
    mapa = {(0 if not f else f - 1, c): (f, c) for f in range(len(g)) if f != 1 for c in range(len(g[0]))}
    cabeza = [f"{v} ({suyas[c]})" if c in suyas else v for c, v in enumerate(g[0])]
    if partido:
        cabeza[0] = g[0][0].rstrip()[:-1] + g[1][0]
    return [cabeza, *g[2:]], mapa, "La fila de unidades pasó a los nombres de las columnas"


def variables_en_filas(g):
    """«Parcela | Variable | Valor» con «Altura», «Peso» en la columna Variable: cada medida pasa a su columna."""
    if len(g) < 4 or len(g[0]) < 3 or None in g[0]:
        return None
    cab = [slug(v) for v in g[0]]
    cv = next((c for c, n in enumerate(cab) if n in VARIABLE), None)
    if cv is None or len(set(cab)) < len(cab):
        return None
    cu = next((c for c, n in enumerate(cab) if n in UNIDADES), None)
    otras = [c for c in range(len(cab)) if c not in (cv, cu)]
    valores = [c for c in otras if cab[c] in VALOR]
    o = None
    if len(valores) != 1:
        valores = [c for c in otras if ocasion(g[0][c])]
        o = _ocasiones([g[0][c] for c in valores])
        if not o:
            return None
    ids = [c for c in otras if c not in valores]
    if not ids and not o:
        return None
    datos = [f for f in range(1, len(g)) if any(v is not None for v in g[f])]
    ultimo, celdas, claves, nombres, unidad = {}, {}, {}, {}, {}
    for f in datos:
        for i, c in enumerate(ids):
            if g[f][c] is not None:
                ultimo[c] = f
                for k in ids[i + 1:]:
                    ultimo.pop(k, None)
        if g[f][cv] is None or motor.numero(g[f][cv]) is not None or any(c not in ultimo for c in ids):
            return None
        v = slug(g[f][cv])
        nombres.setdefault(v, (f, cv))
        if cu is not None and g[f][cu] is not None and unidad.setdefault(v, g[f][cu]) != g[f][cu]:
            return None  # la misma medida con dos unidades: no se mezclan
        for i, c in enumerate(valores):
            clave = (*(str(g[ultimo[k]][k]) for k in ids), i)
            claves.setdefault(clave, {k: (ultimo[k], k) for k in ids})
            if celdas.setdefault((clave, v), (f, c)) != (f, c):
                return None  # dos valores para el mismo sitio: no se sabe cuál es
    if not 2 <= len(nombres) <= 60 or cab[cv] not in SEGURAS and not _medidas([g[f][c] for f, c in nombres.values()]) or len(celdas) < 0.5 * len(claves) * len(nombres):
        return None
    extra = []
    if o:
        extra = [o[0] if o[0] not in cab else o[0] + "_2"]
    cabeza = [*((g[0][c], (0, c)) for c in ids), *((x, None) for x in extra), *((f"{g[f][c]} ({unidad[v]})" if v in unidad else g[f][c], (f, c)) for v, (f, c) in nombres.items())]
    filas = []
    for clave, suyos in claves.items():
        fila = [*((g[f][c], (f, c)) for f, c in suyos.values())]
        if o:
            fila.append((o[1][clave[-1]], (0, valores[clave[-1]])))
        medidas = [(g[x[0]][x[1]], x) if (x := celdas.get((clave, v))) else (None, None) for v in nombres]
        if any(v is not None for v, _ in medidas):
            filas.append(fila + medidas)
    nueva, mapa = _armar(cabeza, filas)
    return nueva, mapa, f"La columna «{g[0][cv]}» tenía {len(nombres)} medidas: cada una pasó a su columna"


def unir_unidad(g):
    """«Variable | Unidad | Ene | Feb»: la unidad pasa al nombre, «Lluvia (mm)». Devuelve la hoja sin esa columna y de qué columna sale cada una."""
    if len(g[0]) < 4 or slug(g[0][1]) not in UNIDADES:
        return None
    quedan = [c for c in range(len(g[0])) if c != 1]
    return [[f"{f[0]} ({f[1]})" if i and c == 0 and f[0] is not None and f[1] is not None else f[c] for c in quedan] for i, f in enumerate(g)], quedan
