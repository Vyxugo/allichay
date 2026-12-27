"""Convierte hojas desordenadas en tablas: una fila por observación."""
import csv
import io
import re
import zipfile
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import lru_cache

from statistics import mean, pstdev, stdev

import pandas as pd
from openpyxl import load_workbook

from .ia import lugares, slug

UNIDAD_TIEMPO = {"dia": "dia", "dias": "dia", "day": "dia", "days": "dia", "semana": "semana", "semanas": "semana", "sem": "semana", "week": "semana", "weeks": "semana",
                 "mes": "mes", "meses": "mes", "month": "mes", "months": "mes", "ano": "anio", "anos": "anio", "year": "anio", "years": "anio", "hora": "hora", "horas": "hora", "hr": "hora", "hrs": "hora", "min": "minuto", "h": "hora",
                 **{x: x for x in ("dds", "ddt", "dda", "ddi", "dde", "das", "dat", "dai", "hpi", "dpi")}}
PLAZO = re.compile(rf"(?P<a>{'|'.join(sorted(map(str, [*(set(UNIDAD_TIEMPO) - {'h'}), 'día', 'días', 'año', 'años']), key=len, reverse=True))})[ _.-]?(?P<n>\d{{1,3}})|(?P<m>\d{{1,3}})[ _.-]?(?P<b>h|{'|'.join(sorted(map(str, [*(set(UNIDAD_TIEMPO) - {'h'}), 'día', 'días', 'año', 'años']), key=len, reverse=True))})", re.I)

CON_PLAZO = re.compile(rf"(?P<de>.*[^\W\d_].*?)[ _]+(?:a los |a las |al |at )?\(?(?P<plazo>{re.sub(r'[?]P<[a-z]>', '?:', PLAZO.pattern)})\)?", re.I)


POR_TIEMPO = re.compile(r"(^|[ _/(])(kg|g|mg|l|ml|cm|mm|m|por|per|/)[ _/]*$", re.I)  # «ganancia g/día 1» no es el día 1


def es_escala(valores):
    """«alta, media, baja» sí; «Alto, Bajo, Centro» (fincas) o «Alto, Bajo, Total» no."""
    v = {slug(x) for x in set(valores) if x is not None}
    return bool(v & GRADOS) and v <= GRADOS | {"media", "medio", "medium", "mediana", "mediano", "moderada", "moderado", "regular", "nula", "nulo", "ninguna", "ninguno"}


NOTA = re.compile(r"\s*(\*|(notas?|fuente|source|note|obs|observaci[oó]n(es)?|leyenda)\b\s*[:.])", re.I)
ROMANOS = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}
# Solo el nombre completo: «Total Biomass» o «acidez total» son variables
RESUMEN = re.compile(r"^(grand? |gran )?(prom(edio)?s?|media|mean|average|(sub)?total(es)?|suma|sum)( general)?[.:]?$", re.I)
REPETICION = {"", "r", "rep", "repeticion", "p", "planta", "b", "bloque", "replica", "muestra"}
PREGUNTAS = {"p", "b"}  # con texto suelen ser preguntas de una encuesta, no plantas ni bloques
# «Prom/pH», «DE/pH», «CV»: solo cuentan como resumen si van pegadas a las repeticiones
RESUMEN_CORTO = re.compile(r"^(prom?|media|med|de|desv?|d\.e\.|ds|sd|cv|ee|se)\b *[/. ]", re.I)
# Al pie de una tabla, junto a «Promedio» o «Total»
ESTADISTICO = re.compile(r"^(c\.?v|d\.?e|s\.?d|e\.?e|s\.?e|ds|desv(iaci[oó]n)?\.?( est(\.|[aá]ndar)?| t[ií]p(\.|ica)?)?|error( est[aá]ndar)?|std|m[ií]n(imo)?|m[aá]x(imo)?|varianza|mediana|n)[.:]?( ?\(?%\)?)?$", re.I)
GRADOS = {"alta", "alto", "baja", "bajo", "muy_alta", "muy_alto", "muy_baja", "muy_bajo", "leve", "severa", "severo", "fuerte", "debil", "high", "low", "grande", "pequena", "pequeno"}
PERDIDOS = {"perdida", "perdido", "perdidas", "perdidos", "missing", "lost"}  # solo en columnas de números
HOJA_GENERICA = re.compile(r"(hoja|sheet|datos?|data|original|tabla|libro)?[_ ]?\d*", re.I)
GENERICO = re.compile(r"^(repetici[oó]n(es)?|replicas?|r[eé]plicas?|bloques?|plantas?|tratamientos?)$", re.I)
NOMBRE_SERIE = {"r": "repeticion", "rep": "repeticion", "repeticion": "repeticion",
                "p": "planta", "b": "bloque", "": "repeticion"}
SIGLA = {"t": "tratamiento", "trat": "tratamiento", "r": "repeticion", "rep": "repeticion", "b": "bloque", "v": "variedad"}
MESES = {m: i for n in ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
                        "january february march april may june july august september october november december",
                        "ene feb mar abr may jun jul ago sep oct nov dic", "jan feb mar apr may jun jul aug sept oct nov dec")
         for i, m in enumerate(n.split(), 1)}
CON_MES = re.compile(rf"(?P<de>.*[^\W\d_].*?)[ _-]+(?:de )?(?P<mes>{'|'.join(sorted(MESES, key=len, reverse=True))})", re.I)
CON_REP = re.compile(r"(?P<de>.*[^\W\d_]{3}.*?)[ _-]+(?:R|Rep)[ ._-]?(?P<n>\d{1,2})")
DIAS = set("lunes martes miercoles jueves viernes sabado domingo monday tuesday wednesday thursday friday saturday sunday "
           "mon tue wed thu fri sat sun lun mie jue vie sab dom".split())

ORDINALES = {p: n for n, x in enumerate(("primer primera primero first", "segundo segunda second", "tercer tercera tercero third", "cuarto cuarta fourth", "quinto quinta fifth",
                                        "sexto sexta sixth", "septimo septima seventh", "octavo octava eighth", "noveno novena ninth", "decimo decima tenth"), 1) for p in x.split()}
ORDINAL = re.compile(rf"(?:(?P<n>\d{{1,2}})(?:er|r[oa]|d[oa]|t[oa]|m[oa]|v[oa]|n[oa]|[oa]|[ºª°]|st|nd|rd|th)\.?|(?P<r>(?-i:[IVX]{{1,4}}))|(?P<p>{'|'.join(ORDINALES)}|séptim[oa]|décim[oa]))\s+(?P<de>[^\W\d]{{3,}}(?:\s+[^\W\d]+){{0,2}})", re.I)
# «Juez 1, Juez 2» o «Evaluación 1, Evaluación 2»: la misma medida, otra persona u otro momento
VECES = set("juez jueza catador panelista evaluador observador operador judge panelist rater evaluator observer corte cosecha evaluacion eval tanque estanque jaula camara corral invernadero sensor tank pond cage lectura muestreo visita conteo "
            "medicion toma campana localidad sitio punto trampa maceta arbol hoja fruto rama harvest cut sampling reading visit site location pot tree leaf fruit assessment evaluation".split())
ENCUESTADOS = set("persona encuestado encuestada productor productora agricultor agricultora participante respondiente respondent farmer participant encuesta".split())
CODIGO = re.compile(r"\d{2,4}[-_ ]?[A-H]|[A-Za-z]{2,}[-_]?[\w-]*\d[\w-]*")
DOSIS = re.compile(r"(?P<n>\d+(?:[.,]\d+)?)\s*(?P<u>(?:kg|g|t|tn|l|ml)[ /.]*ha(?:-1)?|(?:g|ml|cc|mg)/(?:l|kg|planta)|ppm|mm?ol/l|mM|%|°\s?C)", re.I)
RANGO = re.compile(r"(.*[^\W\d].*?)[ _]*\(?(\d{1,3}\s*[-–]\s*\d{1,3})\s*(?:cm)?\)?", re.I)
MOMENTO = re.compile(r"\b(antes|despu[eé]s|before|after|inicial|final|pre|post)\b", re.I)
LADO = re.compile(r"\b(derech[oa]|izquierd[oa]|right|left)\b", re.I)
FALTANTES = {"na", "n/a", "n.a.", "nd", "n.d.", "s/d", "-", "--", "–", "—", ".", "null", "none", "nan", "#n/a", "sin dato", "sin datos"}
FORMULA_VACIA = re.compile(rb"<f(?: [^>]*)?(?:/>|>[^<]*</f>)\s*(?:<v\s*/>|<v>\s*</v>)?\s*</c>")
UNIDAD = re.compile(r"([-+]?\d+(?:[.,]\d+)?) ?(%|cm|mm|m|km|kg|g|mg|ml|l|ha|°c|h|d[ií]as?)", re.I)


@dataclass
class Columna:
    pos: int
    nombre: str
    serie: tuple | None = None  # (prefijo, número)
    numerica: bool = False
    rol: str = "variable"
    confianza: float = 1.0
    motivo: str = "IA"
    fija: str = ""  # por qué la regla decidió que es una serie
    junto: bool = False  # la serie comparte ocasiones con otras variables
    variable: str = ""  # nombre de lo medido, si venía junto al año
    corto: str = ""  # nombre de la última fila del encabezado
    ocasion: str = ""  # cómo se llama la columna que recibe la serie


@dataclass
class Bloque:
    titulo: str
    columnas: list
    filas: list  # (número de fila, {pos: valor})
    avisos: list = field(default_factory=list)
    cab: list = field(default_factory=list)  # filas de encabezado
    rep: str = ""  # nombre de la columna que recibe la serie, si se decidió al analizar
    sin_medir: bool = False  # filas de la tabla de arriba donde no se midió nada: «no se colectó»
    titulos: list = field(default_factory=list)  # (texto, fila, columna) de cada título, del más general al más propio
    donde: tuple | None = None  # celda del título
    origen: dict = field(default_factory=dict)  # (fila, columna) del bloque -> celda real, si se unieron varias tablas
    unida: bool = False
    copias: set = field(default_factory=set)  # celdas reales que repetían el mismo dato en R1, R2, R3…

    def real(self, f, c):
        return self.origen.get((f, c), (f, c))


@lru_cache(20_000)
def letra(c):
    """0 -> A, 26 -> AA. Sin límite de columnas."""
    s = ""
    c += 1
    while c:
        c, r = divmod(c - 1, 26)
        s = chr(65 + r) + s
    return s


def celda(f, c):
    return f"{letra(c)}{f + 1}"


def sitio(nombre):
    """«B3» -> (2, 1)."""
    m = re.fullmatch(r"([A-Z]+)(\d+)", nombre)
    if not m:
        return None
    c = 0
    for x in m[1]:
        c = c * 26 + ord(x) - 64
    return int(m[2]) - 1, c - 1


def aviso(donde, tipo, detalle):
    return {"celda": donde, "tipo": tipo, "detalle": detalle}


def numero(v):
    if v is None:
        return None
    if type(v) is str:
        return _numero(v)
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    return _numero(str(v))


@lru_cache(200_000)
def _numero(s):
    s = s.strip()
    return float(s.replace(",", ".")) if re.fullmatch(r"[-+]?\d+([.,]\d+)?", s) else None


def momento(v):
    """¿El encabezado es un año, un mes, un día o una fecha? Devuelve cuál."""
    if hasattr(v, "month"):
        return "fecha"
    s = slug(v)
    if re.fullmatch(r"(19|20)\d\d(_0)?", s):
        return "anio"
    if re.fullmatch(r"\d{1,4}_\d{1,2}_\d{1,4}", s):
        return "fecha"
    if re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", str(v).strip()):
        return "hora"
    if re.fullmatch(r"q_?[1-4]", s):
        return "trimestre"
    partes = s.split("_")
    if s in DIAS:
        return "dia"
    if any(p in MESES for p in partes) and all(p in MESES or re.fullmatch(r"\d+(st|nd|rd|th)?", p) for p in partes):
        return "mes" if len(partes) < 3 else "fecha"
    return None


# ---------- Lectura ----------

def _limpiar(v):
    if isinstance(v, str):
        v = re.sub(r"\s+", " ", v).strip()
        return v or None
    return v


def _fecha_a_decimal(c):
    """Deshace 3.3 -> «3 de marzo»: solo si el formato visible es día.mes."""
    if not hasattr(c.value, "month") or c.number_format not in ("d.m", "dd.mm"):
        return None
    d, m = c.value.day, c.value.month
    return float(f"{d}.{m:02d}" if c.number_format == "dd.mm" else f"{d}.{m}")


def _formulas_vacias(contenido):
    """¿Hay alguna fórmula sin resultado guardado?"""
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        return any(FORMULA_VACIA.search(z.read(n)) for n in z.namelist() if n.startswith("xl/worksheets/") and n.endswith(".xml"))


def leer(nombre, contenido):
    """Devuelve {hoja: (cuadrícula, avisos)}. Nunca escribe en el original."""
    if nombre.lower().endswith((".xlsx", ".xlsm")):
        libro = load_workbook(io.BytesIO(contenido), data_only=True)
        # Leer el libro otra vez con sus fórmulas tarda lo mismo que la primera: solo si alguna no tiene resultado
        formulas = load_workbook(io.BytesIO(contenido)) if _formulas_vacias(contenido) else None
        hojas = {}
        for h in libro.worksheets:
            g = [[_limpiar(v) for v in fila] for fila in h.iter_rows(values_only=True)]
            avisos, fechas = [], []
            for fila in h.iter_rows():
                for c in fila:
                    n = _fecha_a_decimal(c)
                    if n is not None:
                        g[c.row - 1][c.column - 1] = n
                        fechas.append(c.coordinate)
            if fechas:
                avisos.append(aviso(f"{fechas[0]}…{fechas[-1]}", "revisar",
                                    f"{len(fechas)} decimales estaban guardados como fecha (3.3 → 3 de marzo) y se recuperaron"))
            for fila in formulas[h.title].iter_rows() if formulas else ():
                for c in fila:
                    if c.data_type == "f" and g[c.row - 1][c.column - 1] is None:
                        avisos.append(aviso(c.coordinate, "revisar", "Fórmula sin resultado guardado"))
            for m in h.merged_cells.ranges:
                if m.max_row > m.min_row:
                    v = g[m.min_row - 1][m.min_col - 1]
                    for f in range(m.min_row - 1, m.max_row):
                        g[f][m.min_col - 1] = v
                    avisos.append(aviso(str(m), "corregido", "Celdas combinadas rellenadas"))
            hojas[h.title] = (g, avisos)
        return hojas
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = contenido.decode("latin-1")
    primeras = texto.splitlines()[:20]
    sep = max(";\t,", key=lambda s: sum(x.count(s) for x in primeras))
    g = [[_limpiar(v) for v in fila] for fila in csv.reader(io.StringIO(texto), delimiter=sep)]
    ancho = max((len(f) for f in g), default=0)
    return {"datos": ([f + [None] * (ancho - len(f)) for f in g], [])}


# ---------- Detección de bloques ----------

def _grupos(indices):
    out = []
    for i in indices:
        if out and i == out[-1][-1] + 1:
            out[-1].append(i)
        else:
            out.append([i])
    return out


def _es_margen(g, filas, a, b):
    """Una columna suelta con nombres de grupo («Panicum», «Cenchrus»), separada de sus datos por una columna vacía."""
    if len(a) != 1 or len(b) < 3 or b[0] - a[0] != 2:
        return False
    nombres = [f for f in filas if g[f][a[0]] is not None]
    if len(nombres) < 2 or any(numero(g[f][a[0]]) is not None for f in nombres):
        return False
    con = {f for f in filas if sum(numero(g[f][c]) is not None for c in b) >= 2}
    return len(con) > len(nombres) and sum(f in con or f + 1 in con for f in nombres) >= 0.6 * len(nombres)


def _bajar_nombre(g, tit, cab, datos, cols):
    """El nombre del primer grupo está solo en la fila de encima: pertenece a los datos, como los nombres de los demás grupos."""
    a = cols[0]
    if len(datos) < 3 or g[datos[0]][a] is not None:
        return tit, cab, {}
    otros = [g[f][a] for f in datos if g[f][a] is not None]
    arriba = cab[-1] if cab else tit[-1][1] if tit else None
    if not otros or any(numero(x) is not None for x in otros) or len(otros) > 0.5 * len(datos) or arriba is None or not 0 < datos[0] - arriba <= 1:
        return tit, cab, {}
    if g[arriba][a] is None or numero(g[arriba][a]) is not None or len(_texto(g, arriba, cols)) != 1:
        return tit, cab, {}
    g[datos[0]][a] = g[arriba][a]
    return (tit, cab[:-1], {(datos[0], a): (arriba, a)}) if cab else (tit[:-1], cab, {(datos[0], a): (arriba, a)})


def _regiones(g, filas, cols):
    """Corta por columnas y filas totalmente vacías."""
    cs = _grupos([c for c in cols if any(g[f][c] is not None for f in filas)])
    for i in range(len(cs) - 1, 0, -1):
        if _es_margen(g, filas, cs[i - 1], cs[i]):
            cs[i - 1:i + 1] = [cs[i - 1] + cs[i]]
    if len(cs) > 1:
        return [r for c in cs for r in _regiones(g, filas, c)]
    if not cs:
        return []
    fs = _grupos([f for f in filas if any(g[f][c] is not None for c in cs[0])])
    for i in range(len(fs) - 1, 0, -1):
        if fs[i][0] - fs[i - 1][-1] <= 3 and _sigue(g, fs[i - 1], fs[i], cs[0]):
            fs[i - 1:i + 1] = [fs[i - 1] + fs[i]]
    if len(fs) > 1:
        return [r for f in fs for r in _regiones(g, f, cs[0])]
    return [(fs[0], cs[0])]


def _sigue(g, antes, despues, cols):
    """Tras una fila vacía, ¿sigue la misma tabla? En una hoja solo de categorías no hay números que lo digan."""
    def repeticiones(f):
        return sum(1 for x in _texto(g, f, cols) if (s := _serie(x)) and s[0] in REPETICION)
    fila = despues[0]
    v = [slug(x) for x in _texto(g, fila, cols)]
    if len(v) < 2 or len(v) < 0.6 * len(cols) or repeticiones(fila) > 1:
        return False
    if any(repeticiones(f) > 1 for f in antes[:3]) and not any(repeticiones(f) > 1 for f in despues[:3]):
        return True  # abajo no hay otro encabezado «R1 R2 R3»: son datos de la misma tabla
    if not _es_texto(g, fila, cols):
        return False  # con números ya lo decide _trozos
    cuenta = Counter(slug(x) for f in antes for x in _texto(g, f, cols))
    if any(sum(g[f][c] is not None and slug(g[f][c]) == slug(g[fila][c]) and cuenta[slug(g[f][c])] == 1 for c in cols if g[fila][c] is not None) >= 0.6 * len(v) for f in antes[:3]):
        return False  # repite el encabezado: empieza otra tabla
    datos = {slug(x) for f in antes[1:] for x in _texto(g, f, cols)}
    return len(antes) > 1 and sum(x in datos for x in v) >= 0.5 * len(v)


def _texto(g, f, cols):
    return [str(g[f][c]) for c in cols if g[f][c] is not None]


def _es_texto(g, f, cols):
    return all(numero(g[f][c]) is None for c in cols)


def _etiquetas(g, f, cols, con_nombre=True):
    """Encabezado con años o números seguidos: «Variedad | 2021 | 2022» o «Muestra | 1 | 2 | 3»."""
    v = [g[f][c] for c in cols]
    if con_nombre and (v[0] is None or numero(v[0]) is not None):
        return False
    n = [x for x in map(numero, v) if x is not None]
    if len(n) < 2 or len(set(n)) < len(n) or any(x != int(x) for x in n):
        return False
    if all(1900 <= x <= 2100 for x in n):
        return True
    return len(n) >= 3 and len(n) >= 0.7 * (len(v) - 1) and min(n) in (0, 1) and (max(n) - min(n) == len(n) - 1 or n == sorted(n) and len(n) > 5)


def _niveles(g, arriba, abajo, cols):
    """«0 | 80 | 160» encima de «R1 R2 R3 R1 R2 R3 R1 R2 R3»: la fila de números también es encabezado.

    Devuelve las columnas de cada tanda, o []."""
    if not _es_texto(g, abajo, cols):
        return []
    tandas = []
    for c in cols:
        s = _serie(g[abajo][c]) if g[abajo][c] is not None else None
        if not s or s[0] not in REPETICION:
            if tandas:
                return []
            continue
        if not tandas or s[1] in tandas[-1]:
            tandas.append({})
        tandas[-1][s[1]] = c
    if len(tandas) < 2 or any(list(t) != list(tandas[0]) for t in tandas) or len(tandas[0]) < 2:
        return []
    tandas = [list(t.values()) for t in tandas]
    con_numero = [c for c in cols if numero(g[arriba][c]) is not None]
    return tandas if con_numero == [t[0] for t in tandas] else []


def _plegar(g, cab, datos, cols):
    """Cada fila solo llena la tanda de su dosis, y la dosis ya está en otra columna: basta una tanda R1 R2 R3.

    Cambia g y devuelve (encabezado, columnas, {celda nueva: celda real}), o None."""
    if len(cab) < 2 or not (tandas := _niveles(g, cab[-2], cab[-1], cols)):
        return None
    ids, mueve = [c for c in cols if c < tandas[0][0]], {}
    for f in datos:
        llenas = [t for t in tandas if any(g[f][c] is not None for c in t)]
        if len(llenas) > 1:
            return None
        if llenas:
            if not any(numero(g[f][c]) == numero(g[cab[-2]][llenas[0][0]]) for c in ids):
                return None  # la dosis solo está en el encabezado: plegar la perdería
            mueve[f] = llenas[0]
    if len({t[0] for t in mueve.values()}) < 2:
        return None
    movidas = {}
    for f, t in mueve.items():
        if t is not tandas[0]:
            for a, b in zip(tandas[0], t):
                g[f][a], g[f][b] = g[f][b], None
                movidas[f, a] = (f, b)
    return cab[-1:], ids + tandas[0], movidas


def _pie(g, cab, datos, cols):
    """Filas del final con «Promedio», «Total», «CV»… y los números sueltos que las siguen."""
    def es(patron, f):
        return isinstance(g[f][cols[0]], str) and bool(patron.match(g[f][cols[0]]))
    desde = next((i for i, f in enumerate(datos) if es(RESUMEN, f) or es(ESTADISTICO, f)), None)
    if desde is None or not cab and desde or cab and desde < 3:
        return []
    cola = datos[desde:]
    con_nombre = [f for f in cola if es(RESUMEN, f) or es(ESTADISTICO, f)]
    sueltas = [f for f in cola if f not in con_nombre]
    if len(cola) > 8 or not any(es(RESUMEN, f) for f in cola) or len(con_nombre) < 2 \
            or any(not _es_numero_solo(g, f, cols) for f in sueltas):
        return []
    return cola


def _es_numero_solo(g, f, cols):
    """Un número sin nombre, o con «??» en lugar del nombre."""
    con_letras = [v for v in _texto(g, f, cols) if re.search(r"\w", v)]
    return len(con_letras) == 1 and numero(con_letras[0]) is not None


def _titulo_de_tiempo(g, f, cols):
    """«September» solo en su fila: de qué clase es («mes», «fecha»…), o None."""
    t = _texto(g, f, cols)
    return momento(t[0]) if len(t) == 1 and len(cols) > 2 and g[f][cols[0]] is not None and numero(t[0]) is None else None


def _siguiente(g, filas, j, cols, ref, clases=frozenset()):
    """Posición donde empieza otro encabezado dentro de una zona de datos. clases: de qué son los títulos ya vistos."""
    medidas = {c for c in cols if sum(numero(g[f][c]) is not None for f in filas[j:]) > 0.5 * sum(g[f][c] is not None for f in filas[j:])}
    for k in range(j, len(filas)):
        t = _texto(g, filas[k], cols)
        if clases and _titulo_de_tiempo(g, filas[k], cols) in clases:
            return k  # «June» encabezaba la tabla de arriba: «September» empieza otra
        # Repite un encabezado conocido, o solo tiene palabras encima de columnas de números
        encima = all(g[filas[k]][c] is None or c in medidas and re.search(r"[^\W\d_]{4}", str(g[filas[k]][c])) for c in cols)
        if len(t) > 1 and _es_texto(g, filas[k], cols) and (encima or sum(slug(x) in ref for x in t) >= max(2, 0.6 * len(t))):
            if k > j and _niveles(g, filas[k - 1], filas[k], cols):
                k -= 1
            return k - 1 if k > j and len(_texto(g, filas[k - 1], cols)) == 1 and _es_texto(g, filas[k - 1], cols) else k
    return len(filas)


def _segmentos(g, filas, cols, vistos=frozenset(), clases=frozenset()):
    """Separa una región en (títulos, encabezados, datos). vistos: encabezados ya encontrados en la hoja."""
    def sirve(k):
        """¿Puede ser encabezado? Un número suelto sin nada debajo es una nota, no un dato."""
        raros = [c for c in cols if numero(g[filas[k]][c]) is not None]
        if not raros:
            return True
        textos = [c for c in cols if g[filas[k]][c] is not None and c not in raros]
        return len(textos) >= 2 and all(all(g[f][c] is None for f in filas[k + 1:]) for c in raros) \
            and any(numero(g[f][c]) is not None for f in filas[k + 1:] for c in textos)

    def es_dato(k):
        """Una fila solo de texto que se repite en la siguiente es un dato, no un encabezado."""
        t = [c for c in cols if g[filas[k]][c] is not None]
        if len(t) < 3 or k + 1 >= len(filas):
            return False
        def igual(m):
            return sum(g[filas[m]][c] == g[filas[k]][c] for c in t) >= max(2, 0.5 * len(t))
        # Un encabezado combinado también se repite, pero solo una vez y con texto debajo
        return igual(k + 1) and (not _es_texto(g, filas[k + 1], cols) or k + 2 < len(filas) and igual(k + 2))

    def cabecera(ini):
        i, tit = ini, []
        while i < len(filas) and len(_texto(g, filas[i], cols)) == 1 and len(cols) > 1 \
                and _es_texto(g, filas[i], cols):
            c = next(c for c in cols if g[filas[i]][c] is not None)
            tit.append((str(g[filas[i]][c]), filas[i], c))
            i += 1
        if i + 2 < len(filas) and _niveles(g, filas[i], filas[i + 1], cols):
            return tit, filas[i:i + 2], i + 2
        # En una hoja solo de categorías: «color» encima de «R1 R2 R3» también es encabezado
        if i + 2 < len(filas) and g[filas[i]][cols[0]] is None and _es_texto(g, filas[i], cols) and _es_texto(g, filas[i + 1], cols) \
                and sum(1 for x in _texto(g, filas[i + 1], cols) if (s := _serie(x)) and s[0] in REPETICION) > max(1, len(_texto(g, filas[i], cols))):
            return tit, filas[i:i + 2], i + 2
        j = i
        while j < len(filas) and sirve(j) and not es_dato(j):
            j += 1
        if j == i and i < len(filas) and es_dato(i):
            return tit, [], i
        if j == i and i < len(filas) and _etiquetas(g, filas[i], cols) and not (i + 1 < len(filas) and _etiquetas(g, filas[i + 1], cols)):
            j = i + 1
        elif j > i and j < len(filas) and g[filas[j]][cols[0]] is None and _etiquetas(g, filas[j], cols[1:], False):
            j += 1
        solo_texto = con_numeros < i < len(filas) and all(g[filas[i]][c] is not None for c in cols)
        if j == len(filas) or j - i > 3 or j - i > 1 and solo_texto:
            j = min(i + 1, len(filas))
        return tit, filas[i:j], j

    con_numeros = next((k for k in range(len(filas) - 1, -1, -1) if not _es_texto(g, filas[k], cols)), -1)  # última fila con algún número
    out, i = [], 0
    while i < len(filas):
        tit, cab, j = cabecera(i)
        ref = {slug(t) for t in _texto(g, cab[-1], cols)} | {slug(t) for t in _texto(g, cab[0], cols)} if cab else set()
        ref |= vistos
        clases = clases | {m for _, f, _ in tit if (m := _titulo_de_tiempo(g, f, cols))}
        k = _siguiente(g, filas, j, cols, ref, clases)
        k = max(k, i + 1)
        out.append((tit, cab, filas[j:k]))
        i = k
    return out


def _miles(g, datos, cols, avisos):
    """«4,887,871» o «737,438» junto a 714015: la coma separa miles. Se decide con todas las columnas de números a la vez."""
    comas = {}
    for f in datos:
        for c in cols:
            v = g[f][c]
            if type(v) is str and "," in v and re.fullmatch(r"\d{1,3}(,\d{3})+", v):
                comas.setdefault(c, []).append((f, v))
    if not comas:
        return
    otras = any(type(v := g[f][c]) is str and "," in v and re.fullmatch(r"\d+,\d+", v) and not re.fullmatch(r"\d{1,3},\d{3}", v) for c in comas for f in datos)
    seguras = any(v.count(",") > 1 for x in comas.values() for _, v in x)
    for col, suyas in comas.items():
        enteros = [n for f in datos if (n := numero(g[f][col])) is not None and "," not in str(g[f][col])]
        grandes = len(enteros) >= 3 and sum(n >= 1000 and n == int(n) for n in enteros) > 0.5 * len(enteros)
        if not otras and (seguras or grandes):
            for f, v in suyas:
                g[f][col] = v.replace(",", "")
            avisos.append(aviso(celda(suyas[0][0], col), "corregido", f"Comas de miles quitadas en {len(suyas)} números"))


def _serie(etq):
    s = slug(etq)
    if s in ROMANOS:
        return ("", ROMANOS[s])
    if (m := re.fullmatch(r"([a-z_]{3,})_([ivx]+)", s)) and m[2] in ROMANOS:
        return m[1], ROMANOS[m[2]]  # «Bloque II»
    m = re.fullmatch(r"([a-z_]*?)_?(\d+)", s) or re.fullmatch(r"(r|rep)(\d+)[a-z]", s)
    return (m[1], int(m[2])) if m and m[1] else None


def _columnas(g, cab, datos, cols, avisos):
    _miles(g, datos, cols, avisos)
    ult, origen = {}, {}
    for c in cols:
        f = next((f for f in reversed(cab) if g[f][c] is not None), None)
        ult[c], origen[c] = (None if f is None else g[f][c]), f
    for c in cols:
        if isinstance(ult[c], float) and ult[c].is_integer():
            ult[c] = int(ult[c])
    # «II III» escrito en una celda y la siguiente vacía
    for i, c in enumerate(cols):
        partes = str(ult[c]).split() if ult[c] is not None else []
        sig = cols[i + 1:i + len(partes)]
        if len(partes) > 1 and all(_serie(p) for p in partes) and len(sig) == len(partes) - 1 \
                and all(ult[s] is None for s in sig):
            for destino, p in zip([c, *sig], partes):
                ult[destino] = p
            avisos.append(aviso(celda(cab[-1], c), "corregido", f"Encabezado «{' '.join(partes)}» repartido en columnas"))
    # Un título sobre varias columnas sin nombre: «Días después de la siembra» encima de 14 números
    sin_nombre, dueno = {}, None
    con_numeros = {c for c in cols if (v := [g[f][c] for f in datos if g[f][c] is not None]) and sum(numero(x) is not None for x in v) > 0.6 * len(v)}
    for c in cols:
        prestado = dueno is not None and origen[c] != cab[-1] and origen[dueno] == cab[-1]  # el de una fila más arriba no manda
        if ult[c] is not None and not (prestado and c in con_numeros):
            dueno = c if c in con_numeros and not _serie(str(ult[c])) and numero(ult[c]) is None else None
        elif dueno is not None and c in con_numeros:
            sin_nombre.setdefault(dueno, [dueno]).append(c)
        else:
            dueno = None
    sin_nombre = {c: (str(ult[d]), i) for d, v in sin_nombre.items() if len(v) > 2 for i, c in enumerate(v, 1)}
    # Dos niveles de encabezado: «Altura» encima de «media | error», «Peso» encima de «media | error»
    repetidos = {k for k, n in Counter(slug(v) for v in ult.values() if v is not None).items() if n > 1}
    encima, actual = {}, None
    for c in cols:
        actual = next((str(g[f][c]) for f in reversed(cab[:-1]) if g[f][c] is not None), actual) if len(cab) > 1 else None
        encima[c] = actual
    out = []
    for c in cols:
        etqs = [str(g[f][c]) for f in cab if origen[c] is not None and f < origen[c] and g[f][c] is not None]
        nombre = str(ult[c]) if ult[c] is not None else (etqs[-1] if etqs else f"columna_{letra(c)}")
        if etqs and ult[c] is not None and not _serie(nombre) and etqs[-1] != nombre:
            nombre = f"{etqs[-1]} {nombre}"
        elif not etqs and ult[c] is not None and encima[c] and slug(nombre) in repetidos and not _serie(nombre):
            nombre = f"{encima[c]} {nombre}"
        if c in sin_nombre:
            nombre = f"{sin_nombre[c][0]} {sin_nombre[c][1]}"
        vals = [g[f][c] for f in datos if g[f][c] is not None]
        medidas = [UNIDAD.fullmatch(str(v)) for v in vals if numero(v) is None]
        unidades = {m[2].lower() for m in medidas if m}
        con_unidad = sum(m is not None for m in medidas)
        # «98,4 cm» en una columna de números sin unidad: se lee el número
        if len(unidades) == 1 and (con_unidad > 0.5 * len(vals) or con_unidad + sum(numero(v) is not None for v in vals) > 0.9 * len(vals)):
            # «12 cm»: una sola cosa por celda; la unidad pasa al nombre
            u = unidades.pop()
            for f in datos:
                m = UNIDAD.fullmatch(str(g[f][c]))
                if m:
                    g[f][c] = m[1]
            vals = [g[f][c] for f in datos if g[f][c] is not None]
            if not _serie(nombre) and con_unidad > 0.5 * len(vals) and not re.search(rf"(^|[\s(_]){re.escape(u)}\)?$", nombre, re.I):
                nombre += " porcentaje" if u == "%" else f" {u}"
            avisos.append(aviso(celda(datos[0], c), "corregido", f"Unidad «{u}» separada de los números"))
        textos = [v for v in vals if numero(v) is None]
        # Un número mal escrito («1 9») se marca; una palabra de verdad no se borra: la columna queda como texto
        rotos = all(re.fullmatch(r"[\d\s.,'´`+*-]*\d[\d\s.,'´`+*-]*[a-zA-Z]?", str(v)) for v in textos)
        num = bool(vals) and len(vals) - len(textos) > (0.5 if rotos else 0.9) * len(vals)
        if num and len({str(v) for v in textos if CODIGO.fullmatch(str(v).strip())}) > 1 and len(set(map(str, vals))) > 0.8 * len(vals) \
                and all(n is None or n.is_integer() for n in map(numero, vals)):
            num = False  # «101, 102, 103A, 104B» son códigos de parcela, no números mal escritos
        if len(vals) > 3 and not num and c != cols[0]:
            listas = [re.split(r"\s*[,;|]\s*", v) for v in map(str, vals) if re.search(r"[,;|]", v)]
            piezas = Counter(p for x in listas for p in x if p)
            if len(listas) > 0.5 * len(vals) and len(piezas) < 0.6 * sum(piezas.values()) and mean(map(len, listas)) > 1.8:
                avisos.append(aviso(celda(datos[0], c), "revisar", f"La columna «{nombre}» tiene varios valores en una misma celda; puedes separarlos en filas"))
        out.append(Columna(c, nombre, _serie(nombre), num, corto=str(ult[c]) if ult[c] is not None else ""))
    pref = {}
    for c in out:
        if c.serie:
            pref.setdefault(c.serie[0], set()).add(c.serie[1])
    encuesta = any(slug(c.nombre) in ENCUESTADOS for c in out)
    for c in out:
        if c.serie and (len(pref[c.serie[0]]) < 2 or encuesta and c.serie[0] == "p"):  # «P1, P2» de una persona son preguntas, no plantas
            c.serie = None
    _categorias(g, datos, out)
    _tandas(g, cab, out)
    _tiempo(g, datos, out)
    _ordinales(g, datos, out)
    _cuadricula(out)
    # Entre muchas columnas de números sin nombre, una puede ser la suma o el promedio de las anteriores
    tandas = []
    for c in out:
        if c.numerica and (ult[c.pos] is None or c.pos in sin_nombre):
            if sin_nombre.get(c.pos, ("", 0))[1] == 1 or not tandas:
                tandas.append([])
            tandas[-1].append(c)
        elif tandas:
            tandas.append([])
    for tanda in tandas:
        total = next((k for k in range(3, len(tanda)) if _es_resumen_numerico(g, datos, tanda[k], tanda[:k])), None)
        if total:
            tanda[total].rol = "resumen"
    return out


def _categorias(g, datos, cols):
    """«R1 R2 R3» con «sano, enfermo» en vez de números: son repeticiones si comparten las mismas categorías."""
    for p in {c.serie[0] for c in cols if c.serie}:
        suyas = [c for c in cols if c.serie and c.serie[0] == p and not c.numerica]
        valores = [[slug(g[f][c.pos]) for f in datos if g[f][c.pos] is not None] for c in suyas]
        todos = Counter(v for x in valores for v in x)
        comparten = sum(len(set(x) & {v for y in valores if y is not x for v in y}) >= 0.5 * len(set(x)) for x in valores)
        claras = p in ("r", "rep", "repeticion", "replica") and sum(todos.values()) >= 1.5 * len(todos)
        si = p in REPETICION - PREGUNTAS and len(suyas) > 1 and (claras or sum(todos.values()) >= 2 * len(todos) and comparten == len(suyas))
        for c in suyas:
            if si:
                c.fija = "Repeticiones con las mismas categorías"
            else:
                c.serie = None


def _misma_clase(g, datos, cols):
    """¿Todas son números, o todas usan las mismas categorías?"""
    if any(c.numerica for c in cols):
        return all(c.numerica or all(g[f][c.pos] is None for f in datos) for c in cols)
    valores = [{slug(g[f][c.pos]) for f in datos if g[f][c.pos] is not None} for c in cols]
    return all(len(x & set().union(*(y for y in valores if y is not x))) >= 0.5 * len(x) for x in valores)


def n_ordinal(m):
    return int(m["n"]) if m["n"] else ROMANOS.get(m["r"].lower()) if m["r"] else ORDINALES[slug(m["p"])]


def _ordinales(g, datos, cols):
    """«1er corte, 2do corte» o «Primera cosecha, Segunda cosecha»: la misma medida en ocasiones seguidas."""
    familias = {}
    for c in cols:
        if not c.fija and (m := ORDINAL.fullmatch(c.nombre.strip())):
            n = n_ordinal(m)
            if n is None:
                continue
            familias.setdefault(slug(m["de"]), {}).setdefault(n, c)
    if not familias:
        for c in cols:
            if not c.fija and (x := _serie(c.nombre)) and x[0] in VECES:
                familias.setdefault(x[0], {}).setdefault(x[1], c)
    familias = {k: v for k, v in familias.items() if len(v) > 1}
    if not familias:
        return
    palabras = {k.split("_")[0] for k in familias}
    if len(familias) == 1:
        (k, v), = familias.items()
        if _misma_clase(g, datos, list(v.values())):
            for n, c in v.items():
                c.serie, c.fija = (k, n), "Son ocasiones seguidas"
    elif len(palabras) == 1 and len({tuple(sorted(v)) for v in familias.values()}) == 1:
        ocasion = palabras.pop()  # «1er corte altura, 1er corte peso, 2do corte altura…»
        for k, v in familias.items():
            for n, c in v.items():
                c.serie, c.fija, c.junto, c.ocasion = (k.removeprefix(ocasion).strip("_") or "valor", n), "Varias medidas en las mismas ocasiones", True, ocasion


def _medida_repetida(cols, ia):
    """«altura_1, altura_2, altura_3»: la misma medida varias veces, si el nombre sin número es el de una medida."""
    if any(c.serie and c.rol != "resumen" and (c.fija or c.serie[0] in REPETICION) for c in cols):
        return
    familias = {}
    for c in cols:
        if c.numerica and slug(c.corto) == slug(c.nombre) and (m := re.fullmatch(r"(.*[a-z].*?)_(\d{1,2})", slug(c.nombre))):
            familias.setdefault(m[1], {})[int(m[2])] = c
    familias = {k: v for k, v in familias.items() if len(v) > 1}
    if len(familias) == 1:
        (k, v), = familias.items()
        rol, seguro = ia.predecir(k, False, True)
        if len(v) > 2 and sorted(v) == list(range(1, len(v) + 1)) and rol == "variable" and seguro >= 0.6:
            for i, c in v.items():
                c.serie, c.fija, c.junto, c.ocasion = (k, i), "La misma medida, repetida", True, "repeticion"


def _tandas(g, cab, cols):
    """«R1 R2 R3 R4» varias veces en la misma fila: cada tanda mide otra variable, con su nombre encima."""
    serie = [c for c in cols if c.serie and c.serie[0] in REPETICION]
    if len({c.serie[0] for c in serie}) != 1:
        return
    tandas = []
    for c in serie:
        if not tandas or c.serie[1] in {x.serie[1] for x in tandas[-1]}:
            tandas.append([])
        tandas[-1].append(c)
    numeros = [{x.serie[1] for x in t} for t in tandas]
    if len(tandas) < 2 or any(len(n & numeros[0]) < max(2, 0.6 * len(numeros[0])) for n in numeros):
        return
    rep, nombres, desde = NOMBRE_SERIE.get(serie[0].serie[0], serie[0].serie[0] or "repeticion"), [], cols[0].pos
    for i, t in enumerate(tandas, 1):
        hasta = tandas[i][0].pos if i < len(tandas) else cols[-1].pos + 1
        zona = [c for c in cols if desde <= c.pos < hasta]
        # El título está encima de la tanda o un poco antes
        sitios = [(f, c) for f in reversed(cab[:-1]) for c in sorted(zona, key=lambda c: (c.pos > t[0].pos, -c.pos if c.pos <= t[0].pos else c.pos)) if g[f][c.pos] is not None]
        nombre = str(g[sitios[0][0]][sitios[0][1].pos]) if sitios else f"medida {i}"
        if sitios and sitios[0][1] not in t and sitios[0][1].corto:
            sitios[0][1].nombre = sitios[0][1].corto
        nombres.append(nombre if nombre not in nombres else f"{nombre} {i}")
        desde = t[-1].pos + 1
        for c in t:
            c.serie, c.fija, c.junto, c.ocasion = (nombres[-1], c.serie[1]), "Varias medidas en las mismas ocasiones", True, rep


def _tiempo(g, datos, cols):
    """Años, meses, días o fechas usados como columnas: son valores de una variable, no variables."""
    libres = [(c, momento(c.nombre)) for c in cols if not (c.serie and c.serie[0] in REPETICION)]
    numeros = [c for c in cols if re.fullmatch(r"\d{1,3}", c.nombre)]
    if len(numeros) >= 3:
        for c in numeros:
            c.serie, c.fija = ("", int(c.nombre)), "Son números seguidos"
    # «0 kg/ha, 50 kg/ha, 100 kg/ha»: la dosis es un factor
    dosis = {}
    for c, _ in libres:
        if c.numerica and (m := DOSIS.fullmatch(c.nombre.strip())):
            dosis.setdefault(m["u"].lower(), {})[numero(m["n"])] = c
    for u, suyas in dosis.items():
        if len(suyas) >= 3 and not any(ESTADISTICO.match(c.nombre) for c in cols):  # «min, 25%, 50%, 75%, max» son cuartiles
            nombre = "temperatura_c" if u.endswith("c") else f"{'dosis' if '/ha' in u or 'planta' in u else 'concentracion'}_{slug(u) or 'porcentaje'}"
            for n, c in suyas.items():
                c.serie, c.fija = (nombre, int(n) if n == int(n) else n), "Son dosis"
    # «N0, N60, N120»: dosis de un nutriente, no una numeración
    nutrientes = {}
    for c, _ in libres:
        if c.numerica and (m := re.fullmatch(r"([NPK])[ _-]?(\d{1,3})", c.nombre.strip())):
            nutrientes.setdefault(m[1], {})[int(m[2])] = c
    if len(nutrientes) == 1:
        (letra_n, suyas), = nutrientes.items()
        if len(suyas) >= 3 and max(suyas) >= 20:
            for n, c in suyas.items():
                c.serie, c.fija = ({"N": "nitrogeno", "P": "fosforo", "K": "potasio"}[letra_n], n), "Son dosis"
    # «18-30, 31-45, 46-60» sin nada más
    solos = [c for c, _ in libres if c.numerica and re.fullmatch(r"\d{1,3} ?[-–] ?\d{1,3}", c.nombre.strip())]
    for c in solos if len(solos) >= 3 else ():
        c.serie, c.fija = ("rango", re.sub(r"\s", "", c.nombre)), "Son rangos"
    # «Bloque | T1 | T2 | T3»: un tratamiento por columna
    letras = [(c, m) for c, _ in libres if c.numerica and (m := re.fullmatch(r"(t|trat|tratamiento|trt|treatment|v|var|variedad|g|gen|genotipo)[ _.-]?\d{1,2}", c.nombre.strip(), re.I))]
    resto = [c for c in cols if c not in [x for x, _ in letras] and not RESUMEN.match(c.nombre)]
    if len(letras) >= 3 and len({m[1].lower() for _, m in letras}) == 1 and 1 <= len(resto) <= 3 and any(re.match(r"(bloque|block|rep|repetici[oó]n|r[eé]plica)\b", c.nombre, re.I) for c in resto) \
            and all(c.pos < letras[0][0].pos for c in resto):
        nombre = {"t": "tratamiento", "v": "variedad", "g": "genotipo"}[letras[0][1][1][0].lower()]
        for c, _ in letras:
            c.serie, c.fija = (nombre, c.nombre.strip()), "Son tratamientos"
    # «15 dds, 30 dds, 45 dds» o «día 7, día 14, día 21»: cuándo se midió
    plazos = {}
    for c, _ in libres:
        if (m := PLAZO.fullmatch(c.nombre.strip())):
            plazos.setdefault(UNIDAD_TIEMPO[slug(m["a"] or m["b"])], []).append((c, int(m["n"] or m["m"])))
    for u, suyas in plazos.items():
        if len(suyas) >= 3 and len({n for _, n in suyas}) == len(suyas) and _misma_clase(g, datos, [c for c, _ in suyas]):
            for c, n in suyas:
                c.serie, c.fija = (u, n), "Son días o semanas de medición"
    # «Severidad 7 dds, Severidad 14 dds» o «Peso semana 1, Peso semana 2»
    con_plazo = {}
    for c, _ in libres:
        if not c.fija and (m := CON_PLAZO.fullmatch(c.nombre.strip())) and not POR_TIEMPO.search(m["de"]):
            x = PLAZO.fullmatch(m["plazo"])
            con_plazo.setdefault((slug(m["de"]), UNIDAD_TIEMPO[slug(x["a"] or x["b"])]), {})[int(x["n"] or x["m"])] = c
        elif not c.fija and (m := CON_MES.fullmatch(c.nombre.strip())):  # «Peso enero, Peso febrero»
            con_plazo.setdefault((slug(m["de"]), "mes"), {})[m["mes"]] = c
        elif not c.fija and (m := CON_REP.fullmatch(c.nombre.strip())):  # «Germinación R1, Germinación R2»
            con_plazo.setdefault((slug(m["de"]), "repeticion"), {})[int(m["n"])] = c
    con_plazo = {k: v for k, v in con_plazo.items() if len(v) > 1 and _misma_clase(g, datos, list(v.values()))}
    if len(con_plazo) == 1:
        ((de, u), suyas), = con_plazo.items()
        otras = [c for c, _ in libres if c not in suyas.values() and re.search(r"\d$", c.nombre)]
        for n, c in suyas.items() if not otras else ():
            c.serie, c.fija, c.variable = (u, n), "Son días o semanas de medición", de
    elif con_plazo and len({u for _, u in con_plazo}) == 1 and len({tuple(sorted(v)) for v in con_plazo.values()}) == 1:
        for (de, u), suyas in con_plazo.items():
            for n, c in suyas.items():
                c.serie, c.fija, c.junto, c.ocasion = (de, n), "Varias medidas en las mismas ocasiones", True, u
    # «Calibre 40-50, Calibre 50-60, Calibre 60-70»: el rango es un factor
    rangos = {}
    for c, _ in libres:
        if c.numerica and not c.fija and (m := RANGO.fullmatch(c.nombre.strip())):
            rangos.setdefault(slug(m[1]), {})[re.sub(r"\s", "", m[2])] = c
    if len(rangos) == 1 and len(suyas := next(iter(rangos.values()))) >= 3:
        for r, c in suyas.items():
            c.serie, c.fija = (next(iter(rangos)), r), "Son rangos"
    familia = {}
    for c, t in libres:
        m = None if t or c.fija else re.search(r"\b(19|20)\d\d\b", c.nombre)
        if m:
            familia.setdefault(slug(c.nombre[:m.start()] + " " + c.nombre[m.end():]), {})[int(m[0])] = c
    if len(familia) == 1 and len(suyas := next(iter(familia.values()))) >= 2:
        for a, c in suyas.items():
            c.serie, c.fija = ("anio", a), "Son años"
            c.variable = next(iter(familia))
    cuenta = Counter(t for _, t in libres)
    for t in ("anio", "mes", "fecha", "dia", "trimestre", "hora"):
        if cuenta[t] >= (2 if t in ("anio", "fecha") else 3):
            for c, x in libres:
                if x == t:
                    c.serie = (t, int(float(c.nombre)) if t == "anio" else c.nombre)
                    c.fija = "Son " + {"anio": "años", "mes": "meses", "fecha": "fechas", "dia": "días", "trimestre": "trimestres", "hora": "horas"}[t]


def _cuadricula(cols):
    """«peso_2021, peso_2022, altura_2021, altura_2022»: varias variables medidas en las mismas ocasiones."""
    if any(c.junto for c in cols):
        return
    libres = [c for c in cols if not c.fija]
    candidatas = []
    for modo in ("ultimo", "primero", "momento", "rango", "letra", "final", "parte", "lado"):
        familias = {}
        for c in libres:
            n = c.nombre
            if modo in ("ultimo", "primero"):
                m = list(re.finditer(r"\d+", n))
                if m:
                    m = m[-1 if modo == "ultimo" else 0]
                    familias.setdefault(slug(n[:m.start()] + " " + n[m.end():]), {})[int(m[0])] = c
            elif modo == "momento":
                if m := MOMENTO.search(n):  # «pH antes, pH después, MO antes, MO después»
                    familias.setdefault(slug(n[:m.start()] + " " + n[m.end():]), {})[slug(m[0])] = c
            elif modo == "rango":
                if m := RANGO.fullmatch(c.corto.strip()) or RANGO.fullmatch(n):  # «pH 0-20, pH 20-40, MO 0-20, MO 20-40»
                    familias.setdefault(slug(m[1]), {})[re.sub(r"\s", "", m[2])] = c
            elif modo == "letra" and (m := re.fullmatch(r"(.*\S)[ _.-]([A-Za-z])\b(.*)", n)):
                familias.setdefault(slug(m[1] + " " + m[3]), {})[m[2]] = c
            elif modo == "final" and (m := re.fullmatch(r"([^()]*\d[^()]*?) ?\((.+)\)()", n) or re.fullmatch(r"(.*?\d|.*[ _][A-Z])()[ _](\S+)", n)):
                familias.setdefault(slug(m[2] or m[3]) or m[2] or m[3], {})[m[1].strip()] = c  # «Ponente 1 Nombre», «Ponente 1 País»
            elif modo == "lado" and (m := LADO.search(n)):
                familias.setdefault(slug(n[:m.start()] + " " + n[m.end():]), {})[slug(m[0])] = c
            elif modo == "parte" and len(p := re.split(r"[_:|]| - ", n)) == 2 and all(p):
                familias.setdefault(slug(p[0]), {})[p[1].strip()] = c
        familias = {k: v for k, v in familias.items() if len(v) >= (3 if modo == "parte" else 2)}
        comunes = Counter(e for v in familias.values() for e in v)
        base = {e for e, n in comunes.items() if n >= 0.7 * len(familias)}
        familias = {k: v for k, v in familias.items() if len(base & set(v)) >= 0.7 * max(len(v), len(base))}
        n = sum(map(len, familias.values()))
        if len(familias) >= 2 and "columna" not in familias and n >= 0.5 * sum(not RESUMEN.match(c.nombre.split()[0]) for c in cols) and any(k not in REPETICION for k in familias):
            candidatas.append((n, familias))
    if candidatas:
        # «Peso S1, Peso S2, Consumo S1, Consumo S2»: la letra es de la ocasión, no de la medida
        candidatas = [(n, {k[:-2]: v for k, v in x.items()} if len({k[-2:] for k in x}) == 1 and re.search(r"_[a-z]$", next(iter(x))) and all(len(k) > 4 for k in x) else x) for n, x in candidatas]
        mayor = max(n for n, _ in candidatas)
        for k, v in next(x for n, x in candidatas if n >= 0.9 * mayor).items():
            for e, c in v.items():
                c.serie, c.fija, c.junto = (k, e), "Varias medidas en las mismas ocasiones", True
                if isinstance(e, str) and MOMENTO.fullmatch(e):
                    c.ocasion = "momento"
                if isinstance(e, str) and re.fullmatch(r"\d+[-–]\d+", e):
                    c.ocasion = "profundidad" if any(re.match(r"0+[-–]", str(x)) for x in v) else "rango"


def _es_resumen_numerico(g, datos, col, serie):
    """¿La columna es la media o la suma de la serie, aunque no lo diga?"""
    if len(serie) < 2 or not col.numerica:
        return False
    media = suma = desvio = n = 0
    for f in datos:
        xs = [numero(g[f][c.pos]) for c in serie]
        v = numero(g[f][col.pos])
        if v is None or None in xs:
            continue
        n += 1
        m = sum(xs) / len(xs)
        media += abs(v - m) <= max(0.051, abs(m) * 0.01)
        suma += abs(v - sum(xs)) <= 0.051
        desvio += len(xs) > 2 and any(abs(v - d) <= max(0.0051, d * 0.01) for d in (stdev(xs), pstdev(xs), stdev(xs) / len(xs) ** 0.5))
    ceros = not any(numero(g[f][col.pos]) for f in datos)
    return n >= 3 and not ceros and max(media, suma, desvio) >= 0.7 * n


def _partir(g, cab, datos, cols):
    """Tablas pegadas una al lado de la otra: se repiten el primer encabezado y sus valores."""
    if not cab or len(cols) < 4 or g[cab[-1]][cols[0]] is None:
        return [cols]
    def igual(c):
        v = [(g[f][cols[0]], g[f][c]) for f in datos]
        return len({a for a, _ in v if a is not None}) > 1 and sum(a == b for a, b in v) >= 0.9 * len(v)
    clave = slug(g[cab[-1]][cols[0]])
    cortes = [c for c in cols[2:] if g[cab[-1]][c] is not None and slug(g[cab[-1]][c]) == clave and igual(c)]
    limites = [cols[0], *cortes, cols[-1] + 1]
    return [[c for c in cols if a <= c < b] for a, b in zip(limites, limites[1:])]


def _misma_tabla(g, datos, cols, previo, trozos):
    """Filas sin encabezado y solo con palabras («Ground | With wing | no se colectó»): ¿las usan también las tablas de arriba?"""
    if not previo or not previo[1] or not previo[2] or len(cols) < 3:
        return False
    fila = [c for c in cols if g[datos[0]][c] is not None]
    usa = [c for c in fila if slug(g[datos[0]][c]) in {slug(g[f][c]) for t in trozos if t[3] == previo[3] for f in t[2] if g[f][c] is not None}]
    return len(usa) >= max(2, 0.6 * len(fila))


def _trozos(g, una, avisos):
    """Todas las tablas de la hoja: [(títulos, encabezado, datos, columnas)] y los textos sueltos."""
    cols = [c for c in range(len(g[0])) if any(f[c] is not None for f in g)]
    if una:
        enteras = [f for f in range(len(g)) if any(v is not None for v in g[f])]
        while len(cols) > 2 and len(enteras) > 3 and len(x := _texto(g, enteras[-1], cols)) == 1 and numero(x[0]) is None \
                and (enteras[-1] - enteras[-2] > 1 or NOTA.match(x[0])):
            c = next(c for c in cols if g[enteras[-1]][c] is not None)
            avisos.append(aviso(celda(enteras.pop(), c), "revisar", f"Texto fuera de las tablas, no incluido: «{x[0]}»"))
        return [([], enteras[:1], enteras[1:], cols)], [], {}
    trozos, sueltos, lejos, vistos, movidas, clases, sin_medir = [], [], [], set(), {}, set(), []
    for filas, cols in _regiones(g, list(range(len(g))), list(range(len(g[0])))):
        if sum(len(_texto(g, f, cols)) for f in filas) <= 2 and _es_texto(g, filas[0], cols):
            sueltos += [(f, c, str(g[f][c])) for f in filas for c in cols if g[f][c] is not None]
            continue
        previo = next((t for t in reversed(trozos) if set(cols) <= set(t[3])), None)
        # Unas pocas columnas lejos de la tabla son otra cosa, no su continuación
        ajena = previo and len(cols) < 0.5 * len(previo[3]) and filas[0] - previo[2][-1] > 3 if previo and previo[2] else False
        # Si justo encima hay un encabezado sin datos, estas filas son suyas y no de la tabla anterior
        propio = any(0 < filas[0] - f <= 3 and previo and previo[2] and f > previo[2][-1] and len(set(cc) & set(cols)) >= 0.6 * len(cols) for f, cc, _ in lejos)
        if previo and not ajena and not propio and not _es_texto(g, filas[0], cols):
            k = _siguiente(g, filas, 0, cols, vistos, clases)
            if previo[2] in sin_medir and k:
                trozos.append(([], previo[1], filas[:k], previo[3]))
            else:
                previo[2].extend(filas[:k])
            filas = filas[k:]
            if not filas:
                continue
        for tit, cab, datos in _segmentos(g, filas, cols, vistos, clases):
            clases |= {m for _, f, _ in tit if (m := _titulo_de_tiempo(g, f, cols))}
            vistos |= {slug(x) for f in cab for x in _texto(g, f, cols)}
            if not datos and len(cab) == 1 and len(_texto(g, cab[0], cols)) > 2:
                lejos.append((cab[0], cols, tit))
            anterior = next((t for t in reversed(trozos) if set(cols) <= set(t[3])), None)
            conocida = not cab and datos and all(_es_texto(g, f, cols) for f in datos) and _misma_tabla(g, datos, cols, anterior, trozos)
            if not cab and datos and (conocida or not all(_es_texto(g, f, cols) for f in datos)):
                suyo = next((x for x in reversed(lejos) if 0 < datos[0] - x[0] <= 3 and len(set(x[1]) & set(cols)) >= 0.6 * len(cols)), None)
                if suyo:
                    cab, tit = [suyo[0]], tit or suyo[2]
                    avisos[:] = [a for a in avisos if a["celda"] != celda(suyo[0], suyo[1][0])]
                elif conocida:
                    cab, cols = anterior[1], anterior[3]
            if not datos or not cab and all(_es_texto(g, f, cols) for f in datos):
                avisos.append(aviso(celda(filas[0], cols[0]), "revisar", "Zona sin datos reconocibles: no se incluyó"))
                continue
            tit, cab, bajada = _bajar_nombre(g, tit, cab, datos, cols)
            movidas |= bajada
            partes = _partir(g, cab, datos, cols)
            for suyas in partes:
                arriba = [(str(g[f][c]), f, c) for f in cab[:-1] for c in suyas if g[f][c] is not None]
                solo = len(partes) > 1 and len(arriba) == 1
                trozos.append((tit + arriba if solo else tit, cab[-1:] if solo else cab, list(datos), suyas))
                if conocida:
                    sin_medir.append(trozos[-1][2])
    limpios = []
    for tit, cab, datos, cols in trozos:
        while len(datos) > 1 and len(x := _texto(g, datos[-1], cols)) == 1 and NOTA.match(x[0]) and len(cols) > 1:
            c = next(c for c in cols if g[datos[-1]][c] is not None)
            avisos.append(aviso(celda(datos.pop(), c), "revisar", f"Texto fuera de las tablas, no incluido: «{x[0]}»"))
        fuera = _pie(g, cab, datos, cols)
        for f in fuera:
            avisos.append({**aviso(celda(f, cols[0]), "corregido", "Fila de promedio o total quitada: está al pie de la tabla"), "ancho": cols[-1] - cols[0] + 1})
        datos = [f for f in datos if f not in fuera]
        if not datos:
            continue
        if plegada := _plegar(g, cab, datos, cols):
            cab, cols, nuevas = plegada
            movidas |= nuevas
            avisos.append(aviso(celda(cab[0], cols[0]), "corregido", "Las repeticiones de cada grupo estaban en columnas distintas: se pusieron en las mismas"))
        limpios.append((tit, cab, datos, cols))
    trozos = limpios
    return trozos, sueltos, movidas


def _sin_resumenes(g, trozos, avisos):
    """Quita las filas de promedios sin nombre. Si varias tablas comparten filas, deciden juntas."""
    from .juntar import resumenes, totales_de_grupo
    limpios = []
    for tit, cab, datos, cols in trozos:
        de_grupo = totales_de_grupo(g, datos, cols)
        for f in sorted(de_grupo):
            avisos.append(aviso(celda(f, cols[0]), "corregido", "Fila de promedio o total quitada: resume un grupo de la tabla"))
        limpios.append((tit, cab, [f for f in datos if f not in de_grupo], cols))
    trozos = limpios
    votos = [resumenes(g, datos, cols) for _, _, datos, cols in trozos]
    out = []
    for i, (tit, cab, datos, cols) in enumerate(trozos):
        vecinas = [j for j, t in enumerate(trozos) if t[2][:3] == datos[:3]]
        malas = {f for f in datos if sum(f in votos[j][0] for j in vecinas) >= 0.5 * len(vecinas)}
        # Lo que queda debajo del último promedio, si las demás filas no tienen nombre
        cola = {f for f in datos if malas and f > max(malas)} if any(votos[j][1] for j in vecinas) or malas and len(vecinas) > 1 else set()
        cola = cola if len(cola) <= 1 else set()
        for f in sorted(malas):
            avisos.append(aviso(celda(f, cols[0]), "corregido", "Fila de promedio o total quitada: coincide con las filas de arriba"))
        for f in sorted(cola):
            avisos.append(aviso(celda(f, cols[0]), "revisar", "Fila debajo del promedio, sin nombre: no se incluyó"))
        quedan = [f for f in datos if f not in malas | cola]
        out.append((tit, cab, quedan or datos, cols))
    return out


def analizar(g, ia, una=False, hoja=""):
    """una=True: la hoja es una sola tabla con el encabezado en la primera fila, no hace falta buscar bloques.

    hoja: su nombre sirve para llamar a la variable si ningún título lo dice."""
    from .juntar import juntar
    if not g:
        return [], []
    g = [list(f) for f in g]
    bloques, avisos = [], []
    trozos, sueltos, movidas = _trozos(g, una, avisos)
    if not una:
        trozos = _sin_resumenes(g, trozos, avisos)
    for tit, cab, datos, cols in trozos:
        if not datos:
            avisos.append(aviso(celda(cab[0], cols[0]), "revisar", "Zona sin datos reconocibles: no se incluyó"))
            continue
        av, codigos = [], 0
        de_numeros = {c for c in cols if sum(numero(g[f][c]) is not None for f in datos) > 0.5 * sum(g[f][c] is not None for f in datos)}
        for f in datos:
            for c in cols:
                if g[f][c] is not None and ((v := str(g[f][c]).lower()) in FALTANTES or c in de_numeros and v in PERDIDOS):
                    g[f][c], codigos = None, codigos + 1
        if codigos:
            av.append(aviso(celda(datos[0], cols[0]), "corregido", f"{codigos} códigos de dato faltante pasados a vacío"))
        notas = [] if una or not cab else [c for c in cols if numero(g[cab[-1]][c]) is not None and all(g[f][c] is None for f in datos)]
        if notas and len(cols) - len(notas) > 1:
            cols = [c for c in cols if c not in notas]
            av.append(aviso(celda(cab[-1], notas[0]), "revisar", f"{len(notas)} columnas sin datos: no se incluyeron"))
        # «ojo: revisar cinta» al lado de una tabla, sin encabezado: es una nota, no una columna
        for c in list(cols) if cab and not una and len(datos) >= 10 else ():
            suyas = [f for f in datos if g[f][c] is not None]
            if 0 < len(suyas) <= max(1, 0.05 * len(datos)) and all(g[f][c] is None for f in cab) and all(numero(g[f][c]) is None for f in suyas):
                cols = [x for x in cols if x != c]
                av += [aviso(celda(f, c), "revisar", f"Texto fuera de las tablas, no incluido: «{g[f][c]}»") for f in suyas]
        cs = _columnas(g, cab, datos, cols, av)
        _medida_repetida(cs, ia)
        serie = [c for c in cs if c.serie]
        sitio = lugares([c.numerica for c in cs])
        for i, c in enumerate(cs):
            propia = serie
            if any(x.junto and x.ocasion for x in serie):  # cada tanda de repeticiones tiene sus propios promedios
                previa = next((x for x in reversed(cs[:i]) if x.serie), None)
                propia = [x for x in serie if previa and x.serie[0] == previa.serie[0]]
            recordada = ia.corregida(c.nombre, bool(c.serie))
            pegada = i and serie and (cs[i - 1].serie or cs[i - 1].rol == "resumen")
            if recordada:
                c.rol, c.confianza, c.motivo = *ia.predecir(c.nombre, bool(c.serie), c.numerica), "Aprendido de ti"
            elif c.rol == "resumen":
                c.motivo = "Coincide con la media o suma de la fila"
            elif RESUMEN.match(c.nombre) or RESUMEN.match(c.corto) or serie and RESUMEN.match(c.nombre.split()[-1]) or pegada and not c.serie and RESUMEN_CORTO.match(c.corto):
                c.rol, c.motivo = "resumen", "Nombre de resumen"
            elif not c.serie and _es_resumen_numerico(g, datos, c, propia):
                c.rol, c.motivo = "resumen", "Coincide con la media o suma de la fila"
            elif c.fija:
                c.rol, c.confianza, c.motivo = "repeticion", 0.9, c.fija
            else:
                c.rol, c.confianza = ia.predecir(c.nombre, bool(c.serie), c.numerica, [g[f][c.pos] for f in datos], sitio[i])
                if c.rol == "repeticion" and (not c.serie or c.serie[0] not in REPETICION and not c.fija):
                    c.rol, c.confianza, c.motivo = "variable", 0.5, "Parece una serie; decide si pasa a filas"
                if c.rol == "resumen":
                    # Un nombre no basta para quitar datos: decide la persona
                    c.rol, c.confianza, c.motivo = "variable", 0.5, "¿Es un resumen? Se conservó"
        # «I II III IV V VI»: si casi todas son repeticiones, la que tiene un solo dato también
        for p in {c.serie[0] for c in serie if c.serie[0] in REPETICION}:
            suyas = [c for c in serie if c.serie[0] == p]
            if sum(c.rol == "repeticion" for c in suyas) >= 0.6 * len(suyas) and len(suyas) > 2:
                for c in suyas:
                    if c.rol != "repeticion" and c.confianza < 0.95:
                        c.rol, c.confianza, c.motivo = "repeticion", 0.8, "Sigue la misma serie que las demás"
        titulo = " ".join(t for t, *_ in tit) or next((c.variable for c in cs if c.variable), "")
        donde = tit[-1][1:] if tit else None
        if not titulo and len(cab) > 1 and serie:
            arriba = g[cab[-2]][serie[0].pos]
            if arriba and not GENERICO.match(str(arriba)):
                titulo, donde = str(arriba), (cab[-2], serie[0].pos)
        filas_b = [(f, {c.pos: g[f][c.pos] for c in cs}) for f in datos]
        juntas = list(dict.fromkeys(c.serie[0] for c in cs if c.junto and c.rol == "repeticion"))
        if juntas:
            # Un bloque por variable: al ordenar se unen por sus factores
            momentos = [c.serie[1] for c in cs if c.junto]
            anios = any(isinstance(x, int) for x in momentos) and all(x in range(1900, 2101) for x in momentos if isinstance(x, int))
            rep = next((c.ocasion for c in cs if c.ocasion), "") or ("anio" if anios else "lado" if all(LADO.fullmatch(str(x)) for x in momentos) else "ocasion")
            for i, k in enumerate(juntas):
                suyas = [c for c in cs if not (c.junto and c.rol == "repeticion") or c.serie[0] == k]
                bloques.append(Bloque(k, suyas, filas_b, av if not i else [], cab, rep, origen=dict(movidas)))
            continue
        bloques.append(Bloque(titulo, cs, filas_b, av, cab, titulos=list(tit), donde=donde, origen=dict(movidas)))
        igual = next((b for b in bloques[:-1] if cab and cab == b.cab and [c.pos for c in b.columnas] == [c.pos for c in cs]), None) if not una else None
        medidas = [c.pos for c in igual.columnas if c.numerica] if igual else []
        if medidas and all(numero(g[f][c]) is None for f in datos for c in medidas):
            bloques[-1].sin_medir, bloques[-1].columnas = True, [replace(c) for c in igual.columnas]
    # Un texto suelto da nombre al bloque sin título más cercano de sus columnas
    for f, c, texto in sueltos:
        def lejania(b):
            propio = b.cab and b.filas[0][0] - b.cab[-1] <= 4  # el encabezado puede ser el de una tabla de más arriba
            return min(abs((b.cab if propio else [b.filas[0][0]])[0] - f), abs(b.filas[-1][0] - f))
        cand = [b for b in bloques if not b.titulo and b.columnas[0].pos <= c <= b.columnas[-1].pos and lejania(b) <= 4]
        if cand:
            b = min(cand, key=lejania)
            b.titulo, b.titulos, b.donde = texto, [(texto, f, c)], (f, c)
        else:
            avisos.append(aviso(celda(f, c), "revisar", f"Texto fuera de las tablas, no incluido: «{texto}»"))
    if len(bloques) and not una:
        bloques = juntar(bloques, avisos, len(g), "" if HOJA_GENERICA.fullmatch(hoja.strip()) or len(hoja.strip()) < 4 else hoja.strip())
        for c in (c for b in bloques for c in b.columnas):  # al unir tablas algunos nombres cambian
            if c.pos >= 0 and ia.corregida(c.nombre, bool(c.serie)):
                c.rol, c.confianza, c.motivo = *ia.predecir(c.nombre, bool(c.serie), c.numerica), "Aprendido de ti"
    return bloques, avisos


def marcas(g, bloques, avisos):
    """Qué pasó con cada celda original: {(fila, columna): (tipo, texto a mostrar)}."""
    m, titulos = {}, {slug(b.titulo) for b in bloques if b.titulo}
    for f, fila in enumerate(g):
        for c, v in enumerate(fila):
            if v is not None and numero(v) is None and slug(v) in titulos:
                m[f, c] = ("titulo", v)
    for b in bloques:
        m |= {x: ("quitada", g[x[0]][x[1]]) for x in b.copias}
        serie = [c for c in b.columnas if c.serie and c.rol == "repeticion"]
        for c in b.columnas:
            if c.pos < 0:
                continue  # sale de un título: no tiene celda propia
            if c.rol == "resumen":
                for x in [*((f, c.pos) for f in b.cab), *(b.real(f, c.pos) for f, _ in b.filas)]:
                    if g[x[0]][x[1]] is not None and x not in m:
                        m[x] = ("quitada", g[x[0]][x[1]])
            elif serie and c.pos < serie[0].pos:
                ultimo = None
                for f, d in b.filas:
                    if d.get(c.pos) is None and ultimo is not None:
                        m[b.real(f, c.pos)] = ("rellena", ultimo)
                    ultimo = d.get(c.pos) if d.get(c.pos) is not None else ultimo
    for a in avisos:
        if not sitio(a["celda"]):
            continue
        f, c = sitio(a["celda"])
        if a["detalle"].startswith("Fila de "):
            ancho = a.get("ancho") or next((len(b.columnas) for b in bloques if a["detalle"].startswith("Fila de promedio") and b.columnas and c == b.columnas[0].pos), None)
            for k, v in enumerate(g[f]):
                if ancho and not c <= k < c + ancho:
                    continue
                if v is not None:
                    m[f, k] = ("quitada", v)
                else:
                    m.pop((f, k), None)
        elif a["tipo"] == "revisar" and f < len(g) and c < len(g[f]) and g[f][c] is not None:
            m[f, c] = ("dudosa", g[f][c])
    return m


def quitadas(g, bloques, avisos):
    """Celdas originales que se quitaron por ser promedios o totales."""
    return {k for k, (tipo, _) in marcas(g, bloques, avisos).items() if tipo == "quitada"}


# ---------- Construcción ----------

def _valor(v, donde, avisos):
    """`donde()` da la celda: solo se calcula si hay algo que avisar."""
    if v is None:
        return None
    n = numero(v)
    if n is None:
        avisos.append(aviso(donde(), "revisar", f"Valor dudoso «{v}»: se dejó vacío"))
    elif isinstance(v, str) and "," in v and re.fullmatch(r"[-+]?\d+,\d{3}", v.strip()):
        avisos.append(aviso(donde(), "revisar", f"«{v}» se leyó como decimal ({n}); podría ser un millar"))
    return n


def _unicos(nombres):
    vistos, out = {}, []
    for n in nombres:
        vistos[n] = vistos.get(n, 0) + 1
        out.append(n if vistos[n] == 1 else f"{n}_{vistos[n]}")
    return out


def _tabla(b, n):
    av = list(b.avisos)
    primera = next((c.pos for c in b.columnas if c.pos >= 0), b.columnas[0].pos)

    def sitio_de(f, c):
        x = b.real(f, c)
        return celda(*x) if x and x[1] >= 0 else "hoja"

    serie = [c for c in b.columnas if c.serie and c.rol == "repeticion"]
    fijas = [c for c in b.columnas if c.rol != "resumen" and c not in serie]
    for c in b.columnas:
        if c.rol == "resumen":
            av.append(aviso(sitio_de(b.filas[0][0], c.pos), "corregido", f"Columna «{c.nombre}» quitada: {c.motivo}"))
    ids = [c for c in fijas if not serie or c.pos < serie[0].pos]
    completas = [c for c in ids if sum(d.get(c.pos) is not None for _, d in b.filas) >= 0.7 * len(b.filas)]
    # «Promedio» puede ser también un valor normal («ruido: low, average, loud»): una fila de total es rara en su columna
    # y va en los primeros factores o deja vacíos los demás
    con_total = {}
    for i, c in enumerate(ids):
        if es_escala(d.get(c.pos) for _, d in b.filas):
            continue  # «alta, media, baja» es una escala: «media» no es un promedio
        suyas = {f for f, d in b.filas if isinstance(d.get(c.pos), str) and RESUMEN.match(d[c.pos])}
        if suyas and len(suyas) <= 0.4 * len(b.filas):
            con_total[c.pos] = suyas if i < 3 else {f for f, d in b.filas if f in suyas and any(d.get(k.pos) is None for k in ids)}
    totales = set().union(*con_total.values()) if con_total else set()
    def cambia_siempre(c):
        """Un código propio de cada fila (P01, P02…) no empieza un grupo nuevo."""
        v = [d.get(c.pos) for f, d in b.filas if f not in totales]
        return len(v) > 3 and None not in v and sum(x != y for x, y in zip(v, v[1:])) > 0.9 * (len(v) - 1)
    propios = {c.pos for c in ids if cambia_siempre(c)}
    # Solo se arrastra lo que se escribió una vez por grupo; un hueco suelto en una columna llena es un dato que falta
    por_grupo = {c.pos for c in ids if sum(d.get(c.pos) is not None for _, d in b.filas) < 0.5 * len(b.filas)}
    filas, ultimo, rellenos = [], {}, 0
    for f, d in b.filas:
        if f in totales or (serie and completas and all(d.get(c.pos) is None for c in completas)):
            av.append(aviso(sitio_de(f, primera), "corregido", "Fila de total o sin identificar quitada"))
            continue
        base = {}
        for c in fijas:
            v = d.get(c.pos)
            if serie and c in ids:
                if v is None and c.pos in ultimo:
                    v, rellenos = ultimo[c.pos], rellenos + 1
                elif v is not None and v != ultimo.get(c.pos):
                    # un factor nuevo reinicia los que están a su derecha
                    for o in ids:
                        if o.pos > c.pos and not (c.pos in propios and o.pos in por_grupo):
                            ultimo.pop(o.pos, None)
                ultimo[c.pos] = v
            if c.numerica:
                v = _valor(v, lambda: sitio_de(f, c.pos), av)
            base[c.pos] = v
        filas.append((f, d, base))
    if rellenos:
        av.append(aviso(sitio_de(b.filas[0][0], primera), "corregido", f"{rellenos} celdas vacías rellenadas hacia abajo"))
    nombres = _unicos([slug(c.nombre) for c in fijas])
    if not serie:
        t = pd.DataFrame([[x[c.pos] for c in fijas] for _, _, x in filas], columns=nombres)
        return t, None, None, av
    var = slug(b.titulo) if b.titulo else f"variable_{n}"
    if not b.titulo:
        av.append(aviso(sitio_de(b.filas[0][0], serie[0].pos), "revisar", f"No encontré el nombre de la variable: usé «{var}»"))
    prefijos = {c.serie[0] for c in serie}
    rep = b.rep or (NOMBRE_SERIE.get(serie[0].serie[0], serie[0].serie[0]) if len(prefijos) == 1 else "serie")
    leer_valor = _valor if sum(c.numerica for c in serie) >= 0.5 * len(serie) else lambda v, *_: v
    while var in nombres:
        var += "_2"
    while rep in nombres or rep == var:
        rep += "_2"
    datos = []
    for f, d, x in filas:
        for c in serie:
            etq = c.serie[1] if len(prefijos) == 1 else c.nombre
            datos.append([x[k.pos] for k in fijas] + [etq, leer_valor(d.get(c.pos), lambda: sitio_de(f, c.pos), av)])
    return pd.DataFrame(datos, columns=nombres + [rep, var]), nombres + [rep], var, av


def _separar_codigos(t, avisos):
    """P1T2t3 -> tres factores. La columna original se conserva."""
    for col in list(t.columns):
        v = t[col].dropna().astype(str)
        if v.empty or not v.str.fullmatch(r"([A-Za-z]+\d+){2,}").all():
            continue
        partes = v.map(lambda s: re.findall(r"[A-Za-z]+\d+", s))
        firma = partes.map(lambda p: tuple(re.sub(r"\d", "", x) for x in p))
        if firma.nunique() != 1 or v.nunique() < 3:
            continue
        pos = t.columns.get_loc(col)
        nombres = [SIGLA.get(x.lower()) for x in firma.iloc[0]]  # «T1R2»: tratamiento y repetición
        if None in nombres or len(set(nombres)) < len(nombres) or set(nombres) & set(t.columns):
            nombres = [f"{col}_factor_{i + 1}" for i in range(len(nombres))]
        for i, nombre in enumerate(nombres):
            t.insert(pos + 1 + i, nombre, partes.map(lambda p, i=i: p[i]))
        avisos.append(aviso(col, "corregido", f"Código separado en {len(firma.iloc[0])} factores; revisa sus nombres"))
    return t


def _limpiar_tabla(t, avisos):
    """Categorías coherentes, fechas AAAA-MM-DD y nada vacío de más."""
    t = t.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    t = t.astype({c: object for c in t.columns if pd.api.types.is_datetime64_any_dtype(t[c])})
    for col in t.columns:
        v = t[col].dropna()
        if v.empty or not (v.map(type) == str).any() and not v.map(lambda x: hasattr(x, "strftime")).any():
            continue
        t[col] = t[col].map(lambda x: x.strftime("%Y-%m-%d") if hasattr(x, "strftime") and hasattr(x, "year") and not pd.isna(x) else x)
        if cambio := _formas([t[col]]):
            t[col] = _escribir_igual(t[col], cambio)
            avisos.append(_aviso_escritura(col, cambio))
    return t


def comprobar(t):
    """[(criterio, cumple, detalle)] para saber si la tabla está lista para analizar."""
    sin_nombre = [c for c in t.columns if re.match(r"(columna|variable)(_|$)", str(c))]
    mezcla = [c for c in t.columns if t[c].dropna().map(lambda x: numero(x) is not None).nunique() > 1
              and not all(numero(x) is not None or CODIGO.fullmatch(str(x).strip()) for x in t[c].dropna())]  # «101, 103A» son códigos
    vacias = int(t.isna().sum().sum())
    repetidas = int(t.duplicated().sum())
    return [
        ("Hay filas y columnas", len(t) > 0 and len(t.columns) > 1, f"{len(t)} filas × {len(t.columns)} columnas"),
        ("Cada columna tiene nombre propio", not sin_nombre and t.columns.is_unique, ", ".join(sin_nombre[:5])),
        ("Ninguna columna mezcla números y texto", not mezcla, ", ".join(map(str, mezcla[:5]))),
        ("Hay celdas vacías" if vacias else "Sin celdas vacías", not vacias, str(vacias) if vacias else ""),
        ("Hay filas repetidas" if repetidas else "Sin filas repetidas", not repetidas, str(repetidas) if repetidas else ""),
    ]


def diccionario(t):
    filas = []
    for c in t.columns:
        num = pd.api.types.is_numeric_dtype(t[c])
        v = t[c].dropna()
        ej = f"{v.min()} a {v.max()}" if num and len(v) else ", ".join(map(str, v.unique()[:4]))
        filas.append([c, "número" if num else "texto", v.nunique(), int(t[c].isna().sum()), ej])
    return pd.DataFrame(filas, columns=["columna", "tipo", "valores_distintos", "vacias", "contenido"])


def _formas(columnas):
    """{«TESTIGO»: «Testigo»}: de cada palabra escrita de varias maneras, la más usada; si empatan, la que no va toda en mayúsculas.

    Los códigos cortos (T1/t1) no se tocan."""
    formas = {}
    for v in columnas:
        for x, n in v.value_counts().items():
            if isinstance(x, str) and len(x) > 3:
                suyas = formas.setdefault(x.casefold(), Counter())
                suyas[x] += n
    return {x: mejor for f in formas.values() if len(f) > 1 for mejor in [min(f, key=lambda x: (-f[x], x.isupper()))] for x in f if x != mejor}


def _escribir_igual(v, cambio):
    return v.map(lambda x: cambio.get(x, x) if isinstance(x, str) else x) if cambio else v


def _aviso_escritura(col, cambio):
    return aviso(col, "corregido", "Escritura unificada: " + ", ".join(f"«{a}» → «{b}»" for a, b in list(cambio.items())[:5]))


def ordenar(bloques, unir=True):
    """Devuelve ([tablas], avisos). Une los bloques que comparten factores."""
    grupos, avisos = [], []
    hechas = [_tabla(b, n) for n, b in enumerate(bloques, 1)]
    # «Testigo» y «TESTIGO» son el mismo grupo: hay que saberlo antes de contar repeticiones y de unir los bloques
    for k in dict.fromkeys(k for _, claves, _, _ in hechas for k in claves or ()):
        suyas = [t for t, claves, _, _ in hechas if k in (claves or ())]
        if cambio := _formas([t[k] for t in suyas]):
            for t in suyas:
                t[k] = _escribir_igual(t[k], cambio)
            avisos.append(_aviso_escritura(k, cambio))
    for n, (t, claves, var, av) in enumerate(hechas, 1):
        avisos += av
        if claves is None:
            grupos.append([t, None])
            continue
        # Claves repetidas: se numeran para no multiplicar filas al unir
        t["_n"] = t.groupby(claves, dropna=False).cumcount()
        if t["_n"].any():
            avisos.append(aviso(var, "revisar", "Hay observaciones con los mismos factores"))
        destino = next((x for x in grupos if x[1] == claves), None)
        if destino is None:
            grupos.append([t, claves])
            continue
        while var in destino[0].columns:
            nuevo = f"{var}_{n}"
            avisos.append(aviso(var, "revisar", f"Variable repetida: se guardó como «{nuevo}»"))
            t = t.rename(columns={var: nuevo})
            var = nuevo
        a, c = destino[0], len(t)
        if len(a) == c and a[claves + ["_n"]].equals(t[claves + ["_n"]]):  # lo más común: las mismas filas en el mismo orden
            destino[0] = pd.concat([a, t.drop(columns=claves + ["_n"])], axis=1)
            continue
        # «outer» reordena por claves: se restaura el orden de aparición
        m = a.assign(_a=range(len(a))).merge(t.assign(_b=range(c)), on=claves + ["_n"], how="outer")
        destino[0] = m.sort_values(["_a", "_b"], na_position="last").drop(columns=["_a", "_b"]).reset_index(drop=True)
        if len(destino[0]) != len(a) or len(a) != c:
            avisos.append(aviso(var, "revisar", "Los factores no coinciden del todo entre bloques; quedaron vacíos"))
    tablas = []
    for t, claves in grupos:
        if claves:
            orden = claves + ["_n"] + [c for c in t.columns if c not in claves + ["_n"]]
            t = t[orden].drop(columns="_n")
        tablas.append(_limpiar_tabla(_separar_codigos(t, avisos), avisos).convert_dtypes())
    tablas = [t for t in tablas if len(t.columns)]
    if unir and len(tablas) > 1:
        from .juntar import emparejar
        tablas = emparejar(tablas, avisos)
    vistos = set()  # los bloques que salen de una misma tabla repiten sus avisos
    return tablas, [a for a in avisos if a["tipo"] == "revisar" or (k := (a["celda"], a["detalle"])) not in vistos and not vistos.add(k)]


def _pestanas(nombres):
    """Nombres válidos para Excel: sin signos prohibidos, de 31 letras como mucho y sin repetir."""
    out = []
    for n in nombres:
        base = re.sub(r"[\[\]:*?/\\']", " ", str(n)).strip()[:31] or "datos"
        n, k = base, 2
        while n.lower() in {x.lower() for x in out}:
            n, k = f"{base[:28]}_{k}", k + 1
        out.append(n)
    return out


def a_excel(tablas, nombres=None):
    """Solo datos: encabezado en la primera fila y nada más."""
    nombres = _pestanas(nombres) if nombres else ["datos"] if len(tablas) == 1 else [f"datos_{i}" for i in range(1, len(tablas) + 1)]
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as w:
        for n, t in zip(nombres, tablas):
            t.to_excel(w, sheet_name=n, index=False)
    return salida.getvalue()


def informe(tablas, avisos):
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as w:
        for i, t in enumerate(tablas, 1):
            diccionario(t).to_excel(w, sheet_name=f"diccionario_{i}", index=False)
        pd.DataFrame(avisos, columns=["celda", "tipo", "detalle"]).to_excel(w, sheet_name="cambios", index=False)
    return salida.getvalue()


def perdidos(g, tablas, fuera=()):
    """Números de la hoja que no están en ninguna tabla ni se quitaron a propósito: [(fila, columna)].

    fuera: celdas quitadas por ser promedios o totales."""
    fuera = set(fuera)
    hay = Counter()
    for t in tablas:
        for c in t.columns:
            hay.update(round(n, 6) for v in t[c].dropna() if (n := numero(v)) is not None)
    nombres = {n for t in tablas for c in t.columns for n in re.findall(r"\d+", str(c))}
    faltan = []
    for f, fila in enumerate(g):
        for c, v in enumerate(fila):
            n = numero(v)
            if n is None or (f, c) in fuera:
                continue
            # «741,894» puede haberse guardado como 741.894 o como 741894
            posibles = [n] + ([float(v.replace(",", ""))] if isinstance(v, str) and re.fullmatch(r"\d{1,3}(,\d{3})+", v.strip()) else [])
            esta = next((round(x, 6) for x in posibles if hay[round(x, 6)] > 0), None)
            if esta is not None:
                hay[esta] -= 1
            elif str(int(n) if n == int(n) else n) not in nombres:
                faltan.append((f, c))
    return faltan
