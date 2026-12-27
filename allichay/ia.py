"""Clasificador local del papel de cada columna. Aprende de las correcciones."""
import hashlib
import json
import os
import random
import re
import sys
import threading
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROLES = ["identificador", "repeticion", "variable", "resumen"]
ARCHIVO = Path(__file__).resolve().parent.parent / "aprendido.jsonl"
EJEMPLOS = Path(__file__).resolve().parent.parent / "datos" / "columnas.xlsx"
MODELO = Path(__file__).resolve().parent / "modelo.joblib"
if sys.platform == "emscripten":  # página web: /mnt se guarda en el navegador de la persona
    ARCHIVO, MODELO = Path("/mnt/aprendido.jsonl"), Path("/mnt/modelo.joblib")
VARIANTES, PESO_VARIANTE = 6, 0.3
PESO_SIN_NOMBRE = 0.5  # cada ejemplo se repite sin su nombre, para aprender también de los valores solos
PERFIL = ("enteros", "distintos", "pocos", "parejo", "iguales", "sube", "paso", "largo")


def slug(texto):
    return _slug(str(texto))


@lru_cache(200_000)
def _slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_") or "columna"


def ejemplos():
    """Los ejemplos de columnas de datos/columnas.xlsx: (fuente, nombre, serie, num, rol, perfil de sus valores o None, lugar o None).

    El lugar sale del orden de las filas: las columnas de un mismo archivo van seguidas, como en su hoja.

    «vocabulario» son nombres comunes del campo; las demás fuentes son archivos etiquetados. Si el Excel cambia, se vuelve a leer."""
    return _ejemplos(EJEMPLOS.stat().st_mtime_ns)


@lru_cache(1)
def _ejemplos(_cambio):
    from openpyxl import load_workbook
    libro = load_workbook(EJEMPLOS, read_only=True)
    try:
        filas = [([str(v).strip() if v is not None else "" for v in (*f, *[None] * 5)[:5]], f[5:5 + len(PERFIL)]) for f in libro["columnas"].iter_rows(min_row=2, values_only=True)]
    finally:
        libro.close()
    # Una fila a medio llenar o con un papel mal escrito no se usa.
    out = [(fuente or "propio", nombre, slug(serie) == "si", slug(num) == "si", slug(rol),
             dict(zip(PERFIL, map(float, p))) if len(p) == len(PERFIL) and all(isinstance(v, (int, float)) for v in p) else None)
            for (fuente, nombre, rol, serie, num), p in filas
            if nombre and slug(rol) in ROLES]
    suyas = {}
    for i, x in enumerate(out):
        if x[0] not in ("vocabulario", "propio"):
            suyas.setdefault(x[0], []).append(i)
    sitio = {i: s for filas_ in suyas.values() for i, s in zip(filas_, lugares([out[i][3] for i in filas_]))}
    return [(*x, sitio.get(i)) for i, x in enumerate(out)]


def lugares(numericas):
    """Dónde está cada columna: (orden, cuántas hay, si la de antes es de números, si lo es la de después)."""
    n = len(numericas)
    return [(i, n, numericas[i - 1] if i else None, numericas[i + 1] if i + 1 < n else None) for i in range(n)]


def desordenar(nombre, cuantos):
    """El mismo nombre como lo escribiría alguien con prisa: abreviado, pegado o con una errata. Siempre da lo mismo."""
    azar, palabras, salen = random.Random(nombre), slug(nombre).split("_"), []
    for _ in range(cuantos):
        p = list(palabras)
        largas = [i for i, x in enumerate(p) if len(x) > 4]
        modo = azar.choice(("abreviar", "pegar", "errata", "vocales"))
        if modo == "pegar" and len(p) > 1:
            p = ["".join(p)]
        elif largas:
            i = azar.choice(largas)
            x, k = p[i], azar.randrange(1, len(p[i]) - 1)
            p[i] = {"errata": x[:k] + x[k + 1] + x[k] + x[k + 2:], "vocales": x[0] + re.sub("[aeiou]", "", x[1:])}.get(modo, x[:azar.choice((3, 4))])
        salen.append("_".join(p))
    return [x for x in dict.fromkeys(salen) if x != slug(nombre)]


def perfil(valores):
    """Cómo son los valores de una columna, sin guardar ninguno: «1 2 3 1 2 3» no se parece a «13.4 18.2 9.7»."""
    from .motor import numero
    v = [x for x in valores if x is not None][:400]
    n = len(v)
    if n < 4:
        return None
    cuenta = Counter(str(x).strip().lower() for x in v)
    num, k = [y for x in v if (y := numero(x)) is not None], len(cuenta)
    seguidos = list(zip(num, num[1:])) if len(num) > 0.9 * n else []
    return dict(zip(PERFIL, (
        sum(x == int(x) for x in num if abs(x) < 1e15) / len(num) if num else 0.0,
        k / n,
        float(k <= 12 and n >= 2 * k),
        sum(abs(q - n / k) <= max(1, 0.15 * n / k) for q in cuenta.values()) / k if 1 < k <= 0.5 * n else 0.0,  # cada nivel, las mismas veces
        sum(a == b for a, b in zip(v, v[1:])) / (n - 1),
        sum(b >= a for a, b in seguidos) / len(seguidos) if seguidos else 0.0,
        sum(b - a == 1 for a, b in seguidos) / len(seguidos) if seguidos else 0.0,
        min(1.0, sum(len(str(x)) for x in v) / n / 20))))


def rasgos(nombre, en_serie, numerica, valores=None, lugar=None):
    """`valores`: el perfil de la columna. En R1, R2, R3 los valores no dicen nada: solo cuenta el nombre.

    `lugar`: lo que describe la fila suele ir a la izquierda y las medidas a la derecha."""
    s = re.sub(r"\d+", "#", slug(nombre))
    f = {f"nombre={s}": 2.0, "en_serie": float(en_serie), "numerica": float(numerica)}
    for t in s.split("_"):
        f[f"palabra={t}"] = 1.0
    p = f"^{s}$"
    for n in (2, 3, 4):
        for i in range(len(p) - n + 1):
            f[f"g={p[i:i + n]}"] = 0.5
    if lugar:
        i, n, antes, despues = lugar
        f |= {"con_lugar": 1.0, "izquierda": 1 - i / max(1, n - 1), "primera": float(i == 0), "al_inicio": float(i < 3)}
        f |= {f"{lado}={int(x)}": 0.7 for lado, x in (("antes", antes), ("despues", despues)) if x is not None}
    if valores and not en_serie:
        t, v = int(numerica), valores
        f["con_valores"] = 1.0
        for k in PERFIL:
            f[f"v_{k}"] = f[f"v_{k}_{t}"] = v[k]
        f[f"distintos_{t}={min(4, int(v['distintos'] * 5))}"] = 1.0
        f[f"forma_{t}={int(v['enteros'] >= .99)}{int(v['pocos'])}{int(v['parejo'] > .6)}{int(v['paso'] > .5)}"] = 1.0
    return f


GENERICO = re.compile(r"(columna|variable|medida)_[a-z0-9]+|grupo|tabla|observacion|numero|ocasion|serie")
VACIAS = {"de", "del", "la", "el", "los", "las", "en", "por", "of", "the", "in", "per"}


def clave(nombre):
    """«Altura de planta 2» y «altura planta 7» se recuerdan como la misma columna."""
    p = [re.sub(r"\d+", "#", x) for x in slug(nombre).split("_")]
    return "_".join(x for x in p if x not in VACIAS) or slug(nombre)


def firma(textos):
    """Resumen irreversible de los encabezados: sirve para reconocer un formato sin guardar lo que dice."""
    return hashlib.sha256("|".join(slug(x) for x in textos).encode()).hexdigest()[:16]


def _lados(g):
    """Firma del encabezado y de la primera columna. Si la tabla está acostada, los nombres están en esa columna."""
    lados = ([v for v in g[0] if v is not None], [f[0] for f in g if f and f[0] is not None]) if g else ((), ())
    return [n + firma(x) for n, x in zip(("fila:", "columna:"), lados) if len({slug(v) for v in x}) >= 3]


def recuerdos(archivo, tipo):
    """Lo aprendido de un tipo: «papel», «nombre» o «giro». No necesita cargar el modelo."""
    archivo = Path(archivo)
    if not archivo.exists():
        return []
    todos = [json.loads(x) for x in archivo.read_text("utf-8").splitlines() if x.strip()]
    return [x for x in todos if x.get("tipo", "papel") == tipo]


@lru_cache(1)
def _palabras_de_medida(_cambio):
    """Palabras que en los ejemplos nombran sobre todo medidas: «altura», «peso», «ph»."""
    veces = {}
    for x in ejemplos():
        for p in {p for p in slug(x[1]).split("_") if p not in VACIAS and not p.isdigit()}:
            veces.setdefault(p, Counter())[x[4] == "variable"] += 1
    return {p for p, c in veces.items() if c[True] > c[False]}


@lru_cache(4)
def _ajustar(cambio, excluir, variantes, corregidas):
    """El modelo ya entrenado se guarda en `modelo.joblib`: solo se vuelve a entrenar si cambian los ejemplos, el código o lo corregido."""
    if excluir:
        return _entrenar(excluir, variantes, corregidas)
    import joblib
    import sklearn.linear_model  # entero y antes de abrir el modelo: la app lo está cargando también por detrás
    partes = (EJEMPLOS.read_bytes(), Path(__file__).read_bytes(), repr((variantes, corregidas, sklearn.__version__)).encode())
    huella = hashlib.sha256(b"|".join(hashlib.sha256(x).digest() for x in partes)).hexdigest()
    try:
        guardada, *modelo = joblib.load(MODELO)
        if guardada == huella:
            return tuple(modelo)
    except Exception:
        pass  # no está, es de otra versión o quedó a medias: se entrena
    modelo = _entrenar(excluir, variantes, corregidas)
    try:
        temporal = MODELO.with_suffix(f".{os.getpid()}.tmp")
        joblib.dump((huella, *modelo), temporal, compress=3)
        temporal.replace(MODELO)
    except OSError:
        pass  # carpeta sin permiso para escribir: funciona igual, solo tarda más en abrir
    return modelo


def _entrenar(excluir, variantes, corregidas):
    """Entrena con columnas.xlsx y con lo corregido. Con los mismos ejemplos no se repite."""
    # Se importa aquí porque tarda varios segundos y la portada no lo necesita.
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    X, y, pesos = [], [], []
    for fuente, n, serie, num, rol, valores, lugar in ejemplos():
        if fuente in excluir:
            continue
        for i, x in enumerate([n, *desordenar(n, variantes)]):
            X.append(rasgos(x, serie, num, valores, lugar))
            y.append(rol)
            pesos.append(PESO_VARIANTE if i else 1.0)
        if valores and not serie:
            X.append(rasgos("columna", serie, num, valores, lugar))
            y.append(rol)
            pesos.append(PESO_SIN_NOMBRE)
    for nombre, serie, num, rol in corregidas:
        X.append(rasgos(nombre, serie, num))
        y.append(rol)
        pesos.append(1.0)
    vec = DictVectorizer()
    return vec, LogisticRegression(C=2, max_iter=2000, tol=1e-3).fit(vec.fit_transform(X), y, sample_weight=pesos)


class Clasificador:
    """Decide qué es cada columna. Lo que la persona corrige se recuerda en `aprendido.jsonl`, en su computadora."""

    def __init__(self, archivo=None, excluir=(), variantes=VARIANTES):
        self.archivo, self.excluir, self.variantes = Path(archivo or ARCHIVO), excluir, variantes
        self._turno = threading.Lock()
        self.entrenar()

    def entrenar(self):
        # Si una columna se corrigió varias veces, vale la última. Pesa como cualquier otro ejemplo:
        # con más peso, lo corregido en un archivo empeoraba los archivos distintos.
        papeles = {(clave(c["nombre"]), c["en_serie"]): c for c in recuerdos(self.archivo, "papel")}
        suyos = tuple((c["nombre"], c["en_serie"], c["numerica"], c["rol"]) for c in papeles.values())
        vec, modelo = _ajustar(EJEMPLOS.stat().st_mtime_ns, tuple(self.excluir), self.variantes, suyos)
        self._listo = vec, modelo, {k: c["rol"] for k, c in papeles.items()}
        self._nombres = {(x["formato"], x["antes"]): x["despues"] for x in recuerdos(self.archivo, "nombre")}
        self._separar = {clave(x["nombre"]): x["separar"] for x in recuerdos(self.archivo, "separar")}
        self._filas = {x["formato"]: x for x in recuerdos(self.archivo, "filas")}
        self._giros = {k: x["girar"] for x in recuerdos(self.archivo, "giro") for k in x["formatos"]}

    def corregida(self, nombre, en_serie):
        return (clave(nombre), bool(en_serie)) in self._listo[2]

    def predecir(self, nombre, en_serie, numerica, valores=None, lugar=None):
        vec, modelo, memoria = self._listo
        if (rol := memoria.get((clave(nombre), bool(en_serie)))) is not None:
            return rol, 0.95
        p = modelo.predict_proba(vec.transform([rasgos(nombre, en_serie, numerica, valores and perfil(valores), lugar)]))[0]
        i = p.argmax()
        return str(modelo.classes_[i]), float(p[i])

    def es_medida(self, nombre):
        """«altura» o «pH» sí; «Canchán» o «goteo» no. Un nombre que no se conoce no se da por medida, aunque el modelo se incline a eso."""
        conocidas = _palabras_de_medida(EJEMPLOS.stat().st_mtime_ns)
        return any(p in conocidas for p in slug(nombre).split("_")) and self.predecir(str(nombre), False, True)[0] == "variable"

    def nombre(self, columnas, c):
        """Cómo llamó la persona a esta columna la última vez, o None. Los nombres genéricos solo valen para el mismo formato."""
        return self._nombres.get((firma(columnas), c)) or (None if GENERICO.fullmatch(c) else self._nombres.get(("", c)))

    def giro(self, g):
        """¿La persona giró antes una hoja con este formato? True, False o None si no se sabe."""
        return next((self._giros[k] for k in _lados(g) if k in self._giros), None)

    def separa(self, columna):
        """¿La persona pidió antes separar en filas los valores de esta columna?"""
        return self._separar.get(clave(columna), False)

    def filas(self, columnas):
        """Qué columnas de esta misma tabla pasó la persona a filas: (columnas, nombre del grupo, nombre de la medida)."""
        x = self._filas.get(firma(columnas))
        return ([c for c in columnas if c in x["columnas"]], x["grupo"], x["valor"]) if x else ([], "grupo", "valor")

    def aprender(self, papeles=(), nombres=(), giro=None, separar=(), filas=None):
        """papeles: [{nombre, en_serie, numerica, rol}]; nombres: [(columnas, antes, después)]; giro: (hoja, girar);
        separar: [(columna, sí o no)]; filas: (columnas de la tabla, las que pasan a filas, nombre del grupo, nombre de la medida).

        Nunca guarda datos: solo nombres de columnas y firmas. Devuelve cuántas cosas nuevas aprendió."""
        with self._turno:
            nuevas = [{"tipo": "papel", **p} for p in papeles
                      if not GENERICO.fullmatch(slug(p["nombre"])) and self._listo[2].get((clave(p["nombre"]), p["en_serie"])) != p["rol"]]
            for columnas, antes, despues in nombres:
                if re.fullmatch(r"variable_\d+", antes):
                    continue  # dos hojas iguales pueden medir cosas distintas: ese nombre no se puede adivinar
                formatos = [firma(columnas)] + ([] if GENERICO.fullmatch(antes) else [""])
                nuevas += [{"tipo": "nombre", "formato": f, "antes": antes, "despues": despues} for f in formatos
                           if self._nombres.get((f, antes), antes) != despues]
            nuevas += [{"tipo": "separar", "nombre": c, "separar": si} for c, si in separar if self.separa(c) != si]
            if filas and self.filas(filas[0]) != (list(filas[1]), *filas[2:]):
                nuevas.append({"tipo": "filas", "formato": firma(filas[0]), "columnas": list(filas[1]), "grupo": filas[2], "valor": filas[3]})
            if giro and _lados(giro[0]) and self.giro(giro[0]) != giro[1]:
                nuevas.append({"tipo": "giro", "formatos": _lados(giro[0]), "girar": giro[1]})
            if nuevas:
                with self.archivo.open("a", encoding="utf-8") as f:
                    f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in nuevas)
                self.entrenar()
            return len(nuevas)

    def olvidar(self):
        with self._turno:
            self.archivo.unlink(missing_ok=True)
            self.entrenar()
