import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
from allichay import motor, vista
from allichay.ia import Clasificador
from allichay.recorrido import escena, seguir


def test_cada_celda_sabe_de_donde_salio():
    g, _ = motor.leer("e.csv", vista.EJEMPLO)["datos"]
    b, a1 = motor.analizar(g, Clasificador("nada"))
    (t,), a2 = motor.ordenar(b)
    ((celdas, cabezas, dobles),) = seguir(g, b, [t])
    assert len(celdas) == t.size                              # todas tienen origen, también la dudosa
    for (r, j), (f, c) in celdas.items():
        if not pd.isna(t.iat[r, j]) and t.columns[j] != "repeticion":
            a, z = g[f][c], t.iat[r, j]
            assert motor.numero(a) == motor.numero(z) if motor.numero(a) is not None else a == z
    e = escena(g, t, celdas, cabezas, dobles, motor.quitadas(g, b, a1 + a2))
    assert {x["antes"] for x in e["sobran"] if x["quitada"]} == {"Promedio", "13,8", "18,6", "27,1", "24,1", "11,5", "8", "7", "4,5"}
    assert {v["a"][1] for v in e["vuelos"] if v["a"][0] < 0} == set(range(5))
    assert sum(v["duda"] for v in e["vuelos"]) == 1


def test_solo_se_tacha_lo_que_se_quita():
    # 4 variedades por 12 plantas: 48 filas, muchas más de las que caben en la vista
    g = [["Variedad", *(f"P{i}" for i in range(1, 7)), "Promedio"]] + [[v, *range(1, 7), 3.5] for v in ("Caturra", "Typica", "Pache", "Catimor")]
    b, a1 = motor.analizar(g, Clasificador("nada"))
    (t,), a2 = motor.ordenar(b)
    e = escena(g, t, *seguir(g, b, [t])[0], motor.quitadas(g, b, a1 + a2))
    assert len(t) == 24 and e["despues"]["filas"] == 14
    assert {x["antes"] for x in e["sobran"] if x["quitada"]} == {"Promedio", "3.5"}
    assert any(v.get("sigue") for v in e["vuelos"])


def test_origen_con_tablas_unidas_por_fecha():
    from test_motor import _parcelas
    hoja = [x + [None] + y for x, y in zip(_parcelas("15 MARZO", 50.5), _parcelas("15 ABRIL", 70.5))] + [[None] * 15] + [x + [None] * 8 for x in _parcelas("15 MAYO", 90.5)]
    b, a1 = motor.analizar(hoja, Clasificador("nada"), hoja="Altura")
    (t,), a2 = motor.ordenar(b)
    ((celdas, _, _),) = seguir(hoja, b, [t])
    assert len(t) == 48 and len(celdas) == t.size - len(t)  # la repetición se numeró: no tiene celda propia
    assert all(hoja[f][c] == t.iat[r, j] for (r, j), (f, c) in celdas.items())
    assert not motor.perdidos(hoja, [t], motor.quitadas(hoja, b, a1 + a2))
