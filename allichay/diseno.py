"""Lo que la persona cuenta de su ensayo (opcional): ayuda a entender la hoja y a comprobar el resultado."""
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import product

import pandas as pd

from . import motor
from .ia import VACIAS, lugares, slug

CUENTA = {"n", "no", "nro", "num", "numero", "number", "porcentaje", "porc", "percent", "percentage"}
TOTALES = {"promedio", "prom", "media", "mean", "average", "total", "suma", "sum", "desviacion", "cv"}
# Tres letras que empiezan igual que otra palabra («día» y «diámetro»): no valen como abreviatura
CORTAS = {"dia", "mes", "sem", "ano", "day"}
TIEMPO = {"d", "dia", "dias", "day", "days", "s", "sem", "semana", "week", "mes", "month", "h", "hora", "t", "trat", "tratamiento", "treatment", "fecha"}
SIN_NOMBRE = re.compile(r"columna_[a-z]+|grupo|tabla")
MOTIVO = "Según tu diseño"


@dataclass(frozen=True)
class Diseno:
    factores: tuple = ()
    medidas: tuple = ()
    tratamientos: int = 0
    repeticiones: int = 0
    tipo: str = ""

    def __bool__(self):
        return bool(self.factores or self.medidas or self.tratamientos or self.repeticiones or self.tipo)


def separar(texto):
    """«Variedad, dosis y riego» → ("Variedad", "dosis", "riego")"""
    return tuple(dict.fromkeys(x.strip(" .") for x in re.split(r"[,;\n]| y | e | and ", texto or "") if slug(x) != "columna"))


def _piezas(texto):
    p = [x for x in slug(re.sub(r"\(.*?\)|\[.*?\]", " ", str(texto))).split("_") if x not in VACIAS]
    p = [x for x in p if x not in CUENTA] or p
    return [x[:-1] if len(x) > 3 and x.endswith("s") else x for x in p]


def _igual(dicho, col):
    if dicho == col or len(col) >= 3 and col not in CORTAS and dicho.startswith(col):  # «Trat» por «tratamiento»
        return True
    return min(len(dicho), len(col)) >= 5 and SequenceMatcher(None, dicho, col).ratio() >= 0.84


def parecido(dicho, columna):
    """De 0 a 1. Debe empezar por la misma palabra: «planta» no es «altura de planta»."""
    a, b = _piezas(dicho), _piezas(columna)
    if not _igual(a[0], b[0]) or not all(any(_igual(x, y) for y in b) for x in a) or TOTALES & (set(b) - set(a)):
        return 0.0
    return len(a) / max(len(a), len(b))


def _mejor(lista, columna):
    return max((parecido(x, columna) for x in lista), default=0.0)


def _faltan(lista, columnas):
    return [x for x in lista if not any(parecido(x, c) for c in columnas)]


def aplicar(bloques, d):
    """Cambia el papel de las columnas que la persona nombró en su diseño.

    Devuelve las que la app había entendido mal, para recordarlas."""
    lecciones = []
    for b in bloques:
        for c in b.columnas:
            if c.rol == "resumen" and c.motivo.startswith("Coincide"):
                continue  # los números demuestran que es el promedio o la suma de las repeticiones
            f, m = _mejor(d.factores, c.nombre), _mejor(d.medidas, c.nombre)
            if not c.serie and f != m:
                rol = "identificador" if f > m else "variable"
                if c.rol != rol:
                    lecciones.append({"nombre": c.nombre, "en_serie": False, "numerica": c.numerica, "rol": rol})
                c.rol, c.confianza, c.motivo = rol, 1.0, MOTIVO
        # «Altura 1, Altura 2, Altura 3» con 3 repeticiones: es una sola variable repetida
        series = {}
        for c in b.columnas:
            if c.serie and c.rol == "variable":
                series.setdefault(c.serie[0], []).append(c)
        if len(series) != 1 or any(c.serie and c.rol == "repeticion" for c in b.columnas):
            continue
        (prefijo, cols), = series.items()
        if len(cols) == d.repeticiones > 1 and d.repeticiones != d.tratamientos and slug(prefijo) not in TIEMPO:
            medida = _mejor(d.medidas, prefijo) if prefijo else 0
            for c in cols:
                c.rol, c.confianza, c.motivo = "repeticion", 0.9, MOTIVO
            if medida:
                b.titulo, b.rep = b.titulo or prefijo, "repeticion"
    return lecciones


def principal(tablas):
    return max(range(len(tablas)), key=lambda i: tablas[i].size) if tablas else None


def nombrar(tablas, d):
    """Si a la tabla principal le falta un solo nombre y en el diseño sobra uno solo, es ese. Se avisa para que se revise."""
    i = principal(tablas)
    if i is None:
        return tablas, []
    t = tablas[i]
    nombres = list(map(str, t.columns))
    medidas = [c for c in nombres if re.fullmatch(r"variable_\d+", c)]
    factores = [c for c in nombres if SIN_NOMBRE.fullmatch(c)]
    cambios, avisos = {}, []
    for lista, sin_nombre in ((d.medidas, medidas), (d.factores, factores)):
        libres = _faltan(lista, nombres)
        if len(libres) == len(sin_nombre) == 1 and slug(libres[0]) not in nombres:
            cambios[sin_nombre[0]] = slug(libres[0])
            avisos.append(motor.aviso("hoja", "revisar", f"La columna «{sin_nombre[0]}» no tenía nombre: usé «{slug(libres[0])}», de tu diseño"))
    if not cambios:
        return tablas, []
    return [x.rename(columns=cambios) if k == i else x for k, x in enumerate(tablas)], avisos


def comprobar(t, d, columnas=None):
    """[(criterio, cumple, detalle)]: ¿la tabla coincide con lo que la persona contó? columnas: las de todas las tablas de la hoja."""
    out = []
    if d.factores or d.medidas:
        faltan = _faltan(d.factores + d.medidas, t.columns if columnas is None else columnas)
        out.append(("Está todo lo que nombraste en tu diseño", not faltan, f"falta {', '.join(faltan)}" if faltan else ""))
    suyas = [max(t.columns, key=lambda c: parecido(x, c)) for x in d.factores if not _faltan([x], t.columns)]
    if d.tratamientos and suyas and len(suyas) == len(d.factores):
        hay = len(t[suyas].dropna().drop_duplicates())
        out.append(("El número de tratamientos coincide", hay == d.tratamientos, f"{hay} en la tabla, {d.tratamientos} en tu diseño"))
    if d.tratamientos and d.repeticiones:
        n = d.tratamientos * d.repeticiones
        out.append(("Las filas cuadran con tu diseño", len(t) > 0 and len(t) % n == 0,
                    f"{d.tratamientos} tratamientos × {d.repeticiones} repeticiones = {n}; hay {len(t)} filas"))
    return out


# ---------- Reconocer el diseño experimental en la tabla ordenada ----------

PAPEL_CAMPO = {
    "bloque": {"bloque", "bloques", "block", "blk", "blq", "bl"},
    "repeticion": {"repeticion", "repeticiones", "rep", "reps", "r", "replica", "replication", "replicate"},
    "fila": {"fila", "hilera", "row"},
    "columna": {"columna", "col", "column"},
    "muestra": {"planta", "muestra", "submuestra", "plant", "sample", "hoja_num", "tallo"},
    "lugar": {"localidad", "ambiente", "sitio", "lugar", "ano", "anio", "campana", "location", "environment", "site", "year", "season"},
    "tiempo": {"dia", "dias", "fecha", "semana", "mes", "date", "dds", "ddt", "dda", "ddi", "dde", "das", "dat", "dai", "hpi", "dpi", "hora", "evaluacion", "eval"},
    "periodo": {"periodo", "period"},
    "sujeto": {"animal", "vaca", "sujeto", "panelista", "juez", "subject", "cow"},
    "parcela": {"parcela", "plot", "unidad", "unidad_experimental", "ue", "maceta", "pot", "corrida", "orden"},
}

# Nombres claros de lo que se compara: hacen falta si la hoja no dice bloque ni repetición
TRATAMIENTO = {"tratamiento", "trat", "tratamientos", "treatment", "trt", "variedad", "cultivar", "genotipo", "genotype", "clon", "hibrido", "linea", "entrada",
               "dosis", "dose", "abono", "fertilizante", "riego", "dieta", "sustrato", "producto"}
# Describen a una persona o numeran filas: no son tratamientos
NO_TRATAMIENTO = {"id", "codigo", "cod", "code", "sexo", "sex", "genero", "gender", "edad", "age", "educacion", "education", "nombre", "name", "columna", "tabla", "nota", "observaciones"}


def _papeles(t, ia):
    """({papel de campo: columna}, columnas de tratamientos). Las medidas no entran."""
    campo, factores = {}, []
    numericas = [pd.to_numeric(t[c], errors="coerce").notna().sum() > 0.5 * t[c].notna().sum() for c in t.columns]
    sitio = dict(zip(map(str, t.columns), lugares(numericas)))
    for c in map(str, t.columns):
        n, v = re.sub(r"_?\d+$", "", slug(c)), t[c].dropna()
        if NO_TRATAMIENTO & set(n.split("_")) and n != "columna":
            continue
        if motor.es_escala(v.head(200)):
            continue  # «alta, media, baja» se midió: no es un tratamiento
        papel = next((p for p, x in PAPEL_CAMPO.items() if n in x), None)
        if papel:
            campo.setdefault(papel, c)
        elif len(v) and 1 < v.nunique() < len(v) or n in ("entrada", "genotipo", "tratamiento", "variedad"):
            if ia.predecir(c, False, any(isinstance(x, (int, float)) for x in v.head(5)), v.tolist(), sitio[c])[0] == "identificador":
                factores.append(c)
    # «tratamiento» y «código» que dicen lo mismo cuentan una vez
    unicos = []
    for c in factores:
        if not any(t.groupby(c)[x].nunique().max() <= 1 and t.groupby(x)[c].nunique().max() <= 1 for x in unicos):
            unicos.append(c)
    return campo, unicos


def _cuantos(t, a, b):
    """Cuántas veces está cada valor de b con cada valor de a."""
    return t.groupby([a, b], dropna=True).size().unstack(fill_value=0)


def _faltantes(cuadro, a, b, veces):
    return [f"{y} ({a} {x})" for x in cuadro.index for y in cuadro.columns if cuadro.loc[x, y] < veces]


def _entre(n):
    return str(n.min()) if n.min() == n.max() else f"{n.min()}–{n.max()}"


def _escala(t, factores):
    """Quita las cualidades medidas («color: verde, amarillo»): no están repartidas parejo entre las demás columnas."""
    if len(factores) < 2:
        return factores
    out = [factores[0]]
    for c in factores[1:]:
        x = _cuantos(t.drop_duplicates([*out, c]), out[0], c)
        anidada = (x > 0).sum(axis=0).max() == 1  # cada nivel, dentro de uno solo del anterior
        if anidada or (x > 0).to_numpy().mean() == 1 and t.groupby(out + [c]).size().pipe(lambda n: n.max() - n.min() <= 0.5 * n.max() and len(n) == t.groupby(out).ngroups * t[c].nunique()):
            out.append(c)
    return out


def reconocer(t, ia):
    """¿Qué diseño experimental cuadra con la tabla? {base, aparte, explica, valores, falta, duda} o None.

    `explica` es una plantilla que se completa con `valores`, para poder traducirla.
    Solo cuenta combinaciones; no mira los valores medidos. Si varios diseños dejan la misma tabla, lo dice en `duda`."""
    if len(t) < 6 or len(t) > 20000:
        return None
    campo, factores = _papeles(t, ia)
    factores = _escala(t, factores)
    medidas = [c for c in map(str, t.columns) if c not in campo.values() and c not in factores]
    if not factores or not medidas or t[factores[0]].nunique() < 2:
        return None
    B, R, F, C = (campo.get(x) for x in ("bloque", "repeticion", "fila", "columna"))
    aparte, base = [], t
    for p, frase in (("lugar", "en varias localidades o años"), ("tiempo", "con medidas repetidas en el tiempo"), ("muestra", "con submuestras")):
        c = campo.get(p)
        if c and t[c].nunique() > 1 and (B or R or p != "muestra"):
            aparte.append(frase)
            base = base[base[c] == base[c].dropna().iloc[0]] if p != "lugar" else base[base[c] == base[c].iloc[0]]
    n = base[factores[0]].nunique()

    def listo(nombre, explica, falta=(), duda="", **valores):
        return {"base": nombre, "aparte": aparte, "explica": explica, "valores": valores, "falta": list(falta), "duda": duda}
    T = factores[0]
    if campo.get("sujeto") and campo.get("periodo"):
        s, p = campo["sujeto"], campo["periodo"]
        x = _cuantos(base, s, T)
        if x.to_numpy().max() == 1 and x.to_numpy().mean() >= 0.8:
            return listo("Diseño cruzado (crossover)", "{a} individuos reciben los {n} tratamientos, uno por periodo", _faltantes(x, s, T, 1), a=x.shape[0], n=n)
    if F and C and base.groupby([F, C]).size().max() == 1:
        k = base[F].nunique()
        filas, cols = _cuantos(base, F, T), _cuantos(base, C, T)
        if k == base[C].nunique() == n and filas.to_numpy().max() == cols.to_numpy().max() == 1 and filas.to_numpy().mean() >= 0.8:
            falta = _faltantes(filas, F, T, 1)
            if len(factores) > 1 and base[factores[1]].nunique() == k and _cuantos(base, T, factores[1]).to_numpy().max() == 1:
                return listo("Cuadrado grecolatino", "{k} × {k}: cada nivel de {a} y de {b} está una vez en cada fila y en cada columna", falta, k=k, a=T, b=factores[1])
            return listo("Cuadrado latino", "{k} × {k}: cada tratamiento está una vez en cada fila y en cada columna", falta, k=k)
        return listo("Diseño de filas y columnas", "{a} filas × {b} columnas, {n} tratamientos", a=k, b=base[C].nunique(), n=n)
    if B and R:
        dentro = base.groupby([R, B]).size()
        x = _cuantos(base, R, T)
        k = int(dentro.mode().iloc[0])
        if k < n and x.to_numpy().max() == 1 and x.to_numpy().mean() >= 0.9:
            nombre = "Látice" if n == k * k else "Alfa-látice (bloques incompletos dentro de cada repetición)"
            return listo(nombre, "{n} entradas, {r} repeticiones, bloques de {k}", _faltantes(x, R, T, 1), n=n, r=x.shape[0], k=k)
        # Cada tratamiento, varias veces en cada bloque
        if base.groupby([B, R, *factores]).size().max() == 1 and base.groupby([B, *factores]).size().min() > 1:
            aparte.append("con repeticiones dentro de cada bloque")
            base = base.drop_duplicates([B, *factores])
    grupo = B or R
    if len(factores) > 1:
        a, b = factores[:2]
        x = _cuantos(base.drop_duplicates(factores), a, b)
        dentro = (x > 0).sum(axis=1)
        if (x > 0).sum(axis=0).max() == 1:
            if campo.get("muestra") and dentro.min() == dentro.max() > 1:
                return listo("Diseño anidado (jerárquico)", "Cada {b} está dentro de un solo {a}", a=a, b=b)
        combos = base.groupby(factores).ngroups
        lleno = combos == int(base[factores].nunique().prod())
        if grupo and lleno and base.groupby([grupo, *factores]).size().max() == 1:
            hay = set(base.groupby([grupo, *factores]).groups)
            todas = list(product(*(base[f].dropna().unique() for f in [grupo, *factores])))
            falta = [f"{' + '.join(map(str, x[1:]))} ({grupo} {x[0]})" for x in todas if x not in hay]
            niveles = " × ".join(f"{base[f].nunique()} {f}" for f in factores)
            en = "en bloques completos al azar (DBCA)" if B else "completamente al azar (DCA)"
            return listo(f"Factorial {en}", "{niveles}, {b} bloques" if B else "{niveles}, {b} repeticiones", falta if len(falta) <= 0.3 * len(todas) else [],
                         "Si un factor se aplicó a parcelas grandes y el otro dentro de ellas, es de parcelas divididas o en franjas: se anota igual, y solo tú sabes cómo se sorteó.",
                         niveles=niveles, b=base[grupo].nunique())
    if not grupo:
        veces = base[T].value_counts()
        if len(factores) == 1 and veces.min() > 1 and veces.max() <= 2 * veces.min() and set(slug(T).split("_")) & TRATAMIENTO:
            return listo("Completamente al azar (DCA)", "{n} tratamientos, {r} repeticiones", n=n, r=_entre(veces),
                         duda="La tabla no tiene una columna de bloque ni de repetición: si las hubo, faltan.")
        return None
    x = _cuantos(base, grupo, T)
    if x.to_numpy().max() > 1:
        return None  # hay algo más que la tabla no explica: mejor no decir nada
    en_bloques = (x > 0).sum(axis=0)
    b = x.shape[0]
    if B and b > 1:
        testigos, nuevas = list(en_bloques[en_bloques == b].index), int((en_bloques == 1).sum())
        if testigos and nuevas >= max(3, len(testigos)) and len(testigos) + nuevas >= 0.9 * n:
            return listo("Diseño aumentado (de Federer)", "{a} testigos en los {b} bloques ({cuales}) y {c} entradas nuevas, cada una en un solo bloque",
                         a=len(testigos), b=b, c=nuevas, cuales=", ".join(map(str, testigos[:4])))
        tamano = x.sum(axis=1)
        if x.to_numpy().max() == 1 and tamano.max() < n and tamano.max() <= 0.8 * n and en_bloques.min() > 1:
            m = (x > 0).astype(int)
            juntos = m.T.dot(m).to_numpy()
            parejas = {int(juntos[i, j]) for i in range(len(juntos)) for j in range(i)}
            if len(parejas) == 1 and len(set(en_bloques)) == 1 and tamano.nunique() == 1:
                return listo("Bloques incompletos balanceados (BIB)", "{n} tratamientos en {b} bloques de {k}; veces que coincide cada pareja: {v}", n=n, b=b, k=int(tamano.iloc[0]), v=parejas.pop())
            return listo("Bloques incompletos", "{n} tratamientos en {b} bloques de {k}", n=n, b=b, k=_entre(tamano),
                         duda="No todas las parejas de tratamientos coinciden las mismas veces: puede ser por diseño o porque faltan parcelas.")
        if (x > 0).to_numpy().mean() >= 0.8:
            return listo("Bloques completos al azar (DBCA)", "{n} tratamientos en {b} bloques", _faltantes(x, grupo, T, 1), n=n, b=b)
    if R and not B and (x > 0).to_numpy().mean() >= 0.5:
        reps = en_bloques
        parejo = reps.min() == reps.max()
        return listo("Completamente al azar (DCA)" + ("" if parejo else ", con repeticiones desiguales"),
                     "{n} tratamientos, {r} repeticiones", n=n, r=_entre(reps),
                     duda="Si cada repetición era un bloque en el campo, entonces es de bloques completos al azar (DBCA).")
    return None


# Lo que la persona puede elegir -> cómo empieza lo que se reconoce en la tabla. Las parcelas divididas se anotan igual que un factorial.
TIPOS = {
    "Completamente al azar (DCA)": ("Completamente",),
    "Bloques completos al azar (DBCA)": ("Bloques completos", "Completamente"),
    "Cuadrado latino": ("Cuadrado latino",),
    "Cuadrado grecolatino": ("Cuadrado grecolatino",),
    "Factorial": ("Factorial",),
    "Parcelas divididas": ("Factorial",),
    "Parcelas subdivididas": ("Factorial",),
    "Franjas (strip-plot)": ("Factorial",),
    "Diseño aumentado (de Federer)": ("Diseño aumentado",),
    "Látice": ("Látice", "Alfa-látice"),
    "Alfa-látice": ("Alfa-látice", "Látice"),
    "Bloques incompletos": ("Bloques incompletos",),
    "Diseño de filas y columnas": ("Diseño de filas", "Cuadrado"),
    "Diseño anidado (jerárquico)": ("Diseño anidado",),
    "Diseño cruzado (crossover)": ("Diseño cruzado",),
}


def coincide(tipo, r):
    """¿Lo que se ve en la tabla puede ser el diseño que la persona eligió?"""
    return bool(r) and r["base"].startswith(TIPOS.get(tipo, ()))
