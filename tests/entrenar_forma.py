"""Aprende a reconocer tablas acostadas (una variable por fila) con las tablas de la carpeta datos/.

Uso: python tests/entrenar_forma.py   -> escribe allichay/forma.json
Para enseñarle más, copiar un Excel en datos/; si sus tablas están acostadas, poner «acostada» en el nombre del archivo.
Las tablas de examen no se usan. Cada tabla se usa también girada: así hay tantas acostadas como derechas,
y la respuesta se conoce sin etiquetar a mano.
"""
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from sklearn.linear_model import LogisticRegression

from allichay import forma, motor
from reparto import DATOS, reparto, uso

X, y, nombres, girada = [], [], [], []


def sumar(g, acostada, nombre):
    """La tabla y, si al girarla sigue pareciendo una tabla sencilla, también su versión girada."""
    tamano, g = (len(g), len(g[0]) if g else 0), [f[:forma.MIRA] for f in g[:forma.MIRA]]  # el resto no cambia la decisión
    for k, (h, si, t) in enumerate(((g, acostada, tamano), ([list(x) for x in zip(*g)], not acostada, tamano[::-1]))):
        if forma._sencilla(h) and len(h[0]) > 2:
            X.append(forma.rasgos(h, t)); y.append(si); nombres.append(nombre); girada.append(k)


def leer(p):
    return {h: g for h, (g, _) in motor.leer(p.name, p.read_bytes()).items()}


for d in reparto()[0]:
    pasos = [x["operator"] for x in json.loads(d.pasos)]
    if pasos[0] != "pivot":  # las fichas no están ni derechas ni acostadas
        sumar(leer(d.desordenado)["datos"], pasos[0] == "transpose", d.nombre)
for p in sorted(DATOS.glob("*.xls[xm]")):
    if p.stem in ("columnas", "indice") or p.name.startswith(("~$", "web_")) or uso(p) != "aprender":  # en los de la web no se sabe cuáles están acostadas
        continue
    for h, g in leer(p).items():
        sumar(g, "acostada" in p.stem.lower(), f"{p.stem}/{h}")
claves = list(X[0])
A, y = np.array([[x[k] for k in claves] for x in X]), np.array(y)
media, desvio = A.mean(0), A.std(0) + 1e-9
Z = (A - media) / desvio
nombres, girada = np.array(nombres), np.array(girada)
PESO = 0.1  # las giradas ayudan, pero mandan las tablas tal como llegaron
pesos = np.where(girada == 1, PESO, 1.0)


def ajustar(Z, y, pesos):
    return LogisticRegression(C=1, max_iter=1000).fit(Z, y, sample_weight=pesos)


def fuera_de(usa):
    """Probabilidad de cada tabla con un modelo que no la vio, ni a ella ni a su versión girada."""
    return np.array([ajustar(Z[q], y[q], pesos[q]).predict_proba(Z[i:i + 1])[0, 1] for i in range(len(y)) for q in [(nombres != nombres[i]) & usa]])


real = girada == 0
print(f"{real.sum()} tablas, {y[real].sum()} acostadas, y {(~real).sum()} giradas a propósito. Dejando una fuera cada vez:")
for texto, usa in (("sin las giradas", real), ("con las giradas", real | True)):
    fuera = fuera_de(usa) >= .5
    print(f"  {texto}: reconoce {(fuera & y)[real].sum()}/{y[real].sum()} acostadas; gira por error {(fuera & ~y)[real].sum()}/{(~y)[real].sum()}"
          f" | en las giradas a propósito, acierta {(fuera == y)[~real].sum()}/{(~real).sum()}")
print("  no vistas:", nombres[real & y & ~fuera].tolist(), "\n  de más:", nombres[real & ~y & fuera].tolist())
m = ajustar(Z, y, pesos)
forma.MODELO.write_text(json.dumps({"base": float(m.intercept_[0]), "pesos": dict(zip(claves, map(float, m.coef_[0]))),
                                    "media": dict(zip(claves, map(float, media))), "desvio": dict(zip(claves, map(float, desvio)))}, indent=1), "utf-8")
print("  pesos:", {k: round(float(v), 2) for k, v in zip(claves, m.coef_[0])})
