import io
import sys
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

DATOS = Path(__file__).parents[1] / "datos"
sys.path.insert(0, str(DATOS.parent))
from allichay import motor
from allichay.forma import acomodar
from allichay.ia import Clasificador


@pytest.fixture
def ia(tmp_path):
    return Clasificador(tmp_path / "a.jsonl")


def correr(g, ia):
    b, a1 = motor.analizar(g, ia)
    t, a2 = motor.ordenar(b)
    return t, a1 + a2


def test_ejemplo_agents(ia):
    g = [["Variedad", "R", "P1", "P2", "Promedio"], ["Caturra", 1, 18, 0, 9], [None, 2, 15, 73, 44]]
    (t,), _ = correr(g, ia)
    assert t.iloc[:, :3].values.tolist() == [["Caturra", 1, 1], ["Caturra", 1, 2], ["Caturra", 2, 1], ["Caturra", 2, 2]]
    assert t.iloc[:, 3].tolist() == [18, 0, 15, 73]


def test_titulos_encima_y_dos_factores(ia):
    g = []
    for tit, m in (("Ancho de fruto", 1), ("Longitud de fruto", 2)):
        g += [[tit] + [None] * 5, ["Boro ml ", "Potasio ml", "Bloque", "R1", "R2", "Prom."],
              ["0", "0", "I", 1 * m, 2 * m, 1.5 * m], [None, None, "II", 3 * m, 4 * m, 3.5 * m],
              ["100", "150", "I", 5 * m, 6 * m, 5.5 * m], [None, None, "II", 7 * m, 8 * m, 7.5 * m], [None] * 6]
    (t,), _ = correr(g, ia)
    assert list(t.columns) == ["boro_ml", "potasio_ml", "bloque", "repeticion", "ancho_de_fruto", "longitud_de_fruto"]
    assert len(t) == 8 and t.potasio_ml.tolist() == [0] * 4 + [150] * 4
    assert t.longitud_de_fruto.tolist() == [2, 4, 6, 8, 10, 12, 14, 16]


def test_tabla_ya_ordenada_no_cambia(ia):
    g = [["especie", "D1", "D2", "peso"], ["a", 1, 2, 3.5], ["b", 0, 4, None], ["a", 2, 2, 1]]
    (t,), _ = correr(g, ia)
    assert list(t.columns) == ["especie", "d1", "d2", "peso"]
    assert len(t) == 3 and pd.isna(t.peso[1])


def test_valor_dudoso_se_marca(ia):
    g = [["trat", "R1", "R2"], ["a", "1,5", "2 3"], ["b", 4, 5], ["c", 6, 7]]
    (t,), av = correr(g, ia)
    assert t.iloc[0, -1] == 1.5 and pd.isna(t.iloc[1, -1])
    assert any(a["celda"] == "C2" and a["tipo"] == "revisar" for a in av)


def test_claves_repetidas_no_multiplican(ia):
    g = []
    for tit in ("Alto", "Ancho"):
        g += [[tit, None, None], ["trat", "R1", "R2"], ["a", 1, 2], ["a", 3, 4], [None] * 3]
    (t,), av = correr(g, ia)
    assert len(t) == 4 and any("mismos factores" in a["detalle"] for a in av)


def test_aprende_y_recuerda(tmp_path):
    ruta = tmp_path / "a.jsonl"
    ia = Clasificador(ruta)
    assert ia.predecir("D3", True, True)[0] == "variable"
    ia.aprender([{"nombre": "D3", "en_serie": True, "numerica": True, "rol": "repeticion"}])
    assert Clasificador(ruta).predecir("D7", True, True)[0] == "repeticion"


def test_excel_combinado_y_original_intacto(ia):
    w = Workbook()
    h = w.active
    for f in [["Variedad", "R1", "R2"], ["x", 1, 2], [None, 3, 4], ["y", 5, 6]]:
        h.append(f)
    h.merge_cells("A2:A3")
    b = io.BytesIO()
    w.save(b)
    original = b.getvalue()
    g, _ = motor.leer("a.xlsx", original)["Sheet"]
    (t,), av = correr(g, ia)
    assert t.variedad.tolist() == ["x"] * 4 + ["y"] * 2
    assert original == b.getvalue()
    assert load_workbook(io.BytesIO(motor.a_excel([t]))).sheetnames == ["datos"]
    assert "cambios" in load_workbook(io.BytesIO(motor.informe([t], av))).sheetnames


def test_reglas_de_los_articulos(ia):
    import datetime as dt
    g = [["Variedad", "Fecha", "Altura", "Peso", "Vacia"], ["Caturra", dt.datetime(2024, 5, 3), "12 cm", 1, None],
         ["caturra", dt.datetime(2024, 5, 4), "13,5 cm", "N/A", None], ["Caturra", dt.datetime(2024, 5, 5), "14 cm", 3, None]]
    (t,), av = correr(g, ia)
    assert list(t.columns) == ["variedad", "fecha", "altura_cm", "peso"]
    assert t.variedad.nunique() == 1 and t.fecha[0] == "2024-05-03"
    assert t.altura_cm.tolist() == [12, 13.5, 14] and pd.isna(t.peso[1])
    assert not any(a["tipo"] == "revisar" for a in av)
    assert [c for c, ok, _ in motor.comprobar(t) if not ok] == ["Hay celdas vacías"]


def test_fecha_vacia_no_rompe(ia):
    import datetime as dt
    g = [["Variedad", "Fecha", "Peso"], ["a", dt.datetime(2024, 5, 3), 1], ["b", None, 2]]
    (t,), _ = correr(g, ia)
    assert t.fecha[0] == "2024-05-03" and pd.isna(t.fecha[1])


def test_csv_punto_y_coma():
    g, _ = motor.leer("a.csv", "año;peso\n2020;1,5\n".encode("latin-1"))["datos"]
    assert g == [["año", "peso"], ["2020", "1,5"]]


@pytest.mark.parametrize("nombre", ["cerveza", "cafe"])
def test_reales(nombre, ia):
    p = DATOS / f"prueba_{nombre}_desordenado.csv"
    if not p.exists():
        pytest.skip("datos/ no se publica")
    (t,), av = correr(motor.leer(p.name, p.read_bytes())["datos"][0], ia)
    ok = total = 0
    for col, ref in pd.read_csv(DATOS / f"prueba_{nombre}_ordenado.csv", encoding="utf-8-sig").items():
        assert len(ref) == len(t)
        for x, y in zip(t[col].tolist(), ref):
            total += 1
            if not pd.isna(x) and abs(x - y) <= 0.00501:
                ok += 1
            else:
                print("DIFERENCIA", col, x, y)
    print(f"{nombre}: {ok}/{total} = {ok / total:.1%}; columnas {list(t.columns)}")
    print([a for a in av if a["tipo"] == "revisar"])
    assert ok / total > 0.99


def _tabla_de(g):
    from allichay.forma import acomodar
    f = acomodar(g)
    b, a1 = motor.analizar(f.g, Clasificador("nada"), f.una)
    ts, a2 = motor.ordenar(b)
    return ts, f.avisos + a1 + a2


def test_formas_de_tabla():
    # años y meses como columnas
    (t,), _ = _tabla_de([["Cultivo", 2021, 2022], ["Papa", 10, 12], ["Maíz", 8, 9], ["Quinua", 5, 6]])
    assert t.values.tolist()[:2] == [["Papa", 2021, 10], ["Papa", 2022, 12]] and t.columns[1] == "anio"
    # varias medidas en las mismas ocasiones
    (t,), _ = _tabla_de([["Lote", "peso_1", "peso_2", "altura_1", "altura_2"], ["A", 1, 2, 30, 40], ["B", 3, 4, 50, 60], ["C", 5, 6, 70, 80]])
    assert list(t.columns) == ["lote", "ocasion", "peso", "altura"] and t.values.tolist()[1] == ["A", 2, 2, 40]
    # subtítulos entre filas y grupos escritos una vez
    (t,), _ = _tabla_de([["Parcela", "Peso", "Altura"], ["Bloque norte", None, None], ["p uno", 3, 20], ["p dos", 4, 21], ["Bloque sur", None, None], ["p tres", 5, 22]])
    assert t.values.tolist()[2] == ["Bloque sur", "p tres", 5, 22]
    # tabla acostada
    (t,), _ = _tabla_de([["Dato", "Lote 1", "Lote 2", "Lote 3", "Lote 4", "Lote 5"], ["Variedad", "Caturra", "Typica", "Pache", "Geisha", "Catimor"],
                         ["Altura", 120, 130, 125, 140, 118], ["Suelo", "franco", "arcilla", "franco", "arena", "franco"], ["Rendimiento", 3.2, 2.8, 3.1, 1.9, 4.0]])
    assert t.shape == (5, 5) and t.iloc[0].tolist() == ["Lote 1", "Caturra", 120, "franco", 3.2]


def test_no_se_borran_palabras_ni_miles():
    (t,), _ = _tabla_de([["Lote", "Nota", "Area"], ["A", 1, "4,887,871"], ["B", 2, "737,438"], ["C", "plaga fuerte", "1,200,000"], ["D", 4, "900,100"]])
    assert t["nota"].tolist()[2] == "plaga fuerte" and t["area"].tolist() == [4887871, 737438, 1200000, 900100]
    (t,), _ = _tabla_de([["Lote", "Peso"], ["A", "1,250"], ["B", "2,5"], ["C", "3,75"]])
    assert t["peso"].tolist() == [1.25, 2.5, 3.75]


def test_lo_ya_ordenado_no_cambia():
    g = [["trat", "r", "altura", "ph_1", "ph_2", "dia_1", "dia_7"]] + [[f"T{i % 3 + 1}", i // 3 + 1, 10 + i, 5.1, 5.2, 7, 8] for i in range(9)]
    (t,), _ = _tabla_de(g)
    assert t.shape == (9, 7)


def hoja(texto):
    return [[None if x in ("", " ") else x for x in f.split(";")] for f in texto.strip("\n").splitlines()]


def ordena(texto, d=None):
    from allichay import diseno
    f = acomodar(hoja(texto))
    b, a1 = motor.analizar(f.g, Clasificador("nada"), f.una)
    lecciones = diseno.aplicar(b, d) if d else []
    t, a2 = motor.ordenar(b)
    return t, [x["detalle"] for x in a1 + a2], lecciones


def test_tablas_iguales_una_debajo_de_otra():
    t, avisos, _ = ordena("""
Abril;;
Variedad;Bloque;Altura
Caturra;1;10
Typica;1;12
;;
Mayo;;
Variedad;Bloque;Altura
Caturra;1;14
Typica;1;17
""")
    assert len(t) == 1 and len(t[0]) == 4 and list(t[0].iloc[:, 0]) == ["Abril", "Abril", "Mayo", "Mayo"]
    assert any("tablas iguales unidas" in a for a in avisos)


def test_promedio_puede_ser_un_dato():
    # Antes se borraban las filas con «average», que aquí es un nivel de ruido
    filas = "\n".join(f"bar{i};{n};{i}" for i, n in enumerate(["average", "quiet", "average", "loud", "average", "average"] * 3))
    t, _, _ = ordena("Lugar;Ruido;Visitas\n" + filas)
    assert len(t[0]) == 18


def test_numeros_perdidos():
    import pandas as pd
    g = [["a", "b"], [1, "741,894"], [2, 5.5], [3, 9]]
    assert motor.perdidos(g, [pd.DataFrame({"a": [1, 2, 3], "b": [741894, 5.5, 9]})]) == []
    assert motor.perdidos(g, [pd.DataFrame({"a": [1, 2], "b": [741894, 5.5]})], fuera={(3, 0)}) == [(3, 1)]


def test_diseno():
    from allichay.diseno import Diseno, comprobar, nombrar, parecido, separar
    assert separar("Variedad, dosis de N y riego") == ("Variedad", "dosis de N", "riego") and separar("") == ()
    assert parecido("variedad", "Variedades") and parecido("altura", "Altura de planta (cm)") and parecido("tratamiento", "Trat.")
    assert parecido("hojas", "N° de hojas") and parecido("severidad", "% severidad") and parecido("nitrogeno", "nitrojeno")
    assert parecido("severidad", "Porcentaje de severidad de roya por planta")
    assert not parecido("planta", "Altura de planta") and not parecido("diámetro", "Día") and not parecido("altura", "Altura promedio")
    texto = "Variedad;Muestra 1;Muestra 2;Muestra 3\nCaturra;10;11;12\nTypica;20;21;22"
    d = Diseno(("variedad",), ("rendimiento",), 2, 3)
    (t,), _, _ = ordena(texto, d)
    (t,), avisos = nombrar([t], d)
    assert t.shape == (6, 3) and "rendimiento" in t.columns and len(avisos) == 1
    assert all(ok for _, ok, _ in comprobar(t, d))
    assert not all(ok for _, ok, _ in comprobar(t, Diseno(("variedad",), ("rendimiento",), 4, 3)))
    # «Severidad» es aquí el promedio de las plantas: nombrarla en el diseño no la convierte en un dato
    con = "Severidad;;;;;\nVariedad;R;P1;P2;P3;Severidad\nCaturra;1;10;20;30;20\nCaturra;2;11;12;16;13\nTypica;1;5;6;10;7\nTypica;2;8;9;13;10"
    (sin,), _, _ = ordena(con)
    (t,), _, lecciones = ordena(con, Diseno(("variedad",), ("severidad",), 2, 2))
    assert t.equals(sin) and len(t) == 12 and not lecciones
    # Series que no son repeticiones, aunque la cantidad coincida
    (t,), _, _ = ordena("Variedad;D1;D7;D14\nCaturra;10;11;12\nTypica;20;21;22", d)
    assert len(t) == 2


def test_recuerda_nombres_y_giro(ia):
    ia.aprender(nombres=[(["columna_a", "peso"], "columna_a", "variedad"), (["x"], "variable_1", "altura"), (["x"], "pso", "peso")], giro=([["a", "b", "c"]], True))
    otra = type(ia)(ia.archivo)
    assert otra.nombre(["columna_a", "peso"], "columna_a") == "variedad" and otra.nombre(["columna_a", "altura"], "columna_a") is None
    assert otra.nombre(["x"], "variable_1") is None and otra.nombre(["otro"], "pso") == "peso"
    assert otra.giro([["a", "b", "c"], [1, 2, 3]]) is True and otra.giro([["a", "b", "d"]]) is None
    assert '"b"' not in ia.archivo.read_text("utf-8")


def test_separar_respeta_miles_y_fechas():
    import pandas as pd
    from allichay.juntar import con_varios, separar
    t = pd.DataFrame({"id": [1, 2, 3], "color": ["rojo, verde", "azul", "verde y claro, rojo"], "fecha": ["March 5, 2010", "May 1, 2011", "June 3, 2012"],
                      "aforo": ["Rose (92,542)", "Sur (1,200)", "Este (900)"], "dia": ["2/3/2008", "4/3/2008", "5/3/2008"]})
    assert con_varios(t) == ["color"]
    x, de = separar(t, ["color"])
    assert list(x.color) == ["rojo", "verde", "azul", "verde y claro", "rojo"] and de == [0, 0, 1, 2, 2] and list(x.id) == [1, 1, 2, 3, 3]


def test_unir_tablas_de_las_mismas_muestras():
    """Una tabla repite el tiempo sin numerar las repeticiones y la otra las numera: es el mismo ensayo."""
    import pandas as pd
    from allichay.juntar import emparejar
    a = pd.DataFrame({"grupo": ["X"] * 4 + ["Y"] * 4, "horas": ["f0", "f0", "f24", "f24"] * 2, "azucar": [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5]})
    b = pd.DataFrame({"grupo": ["X"] * 4 + ["Y"] * 4, "tiempo": [0, 0, 24, 24] * 2, "repeticion": ["1", "2"] * 4, "ph": [6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8]})
    avisos = []
    (t,) = emparejar([a, b], avisos)
    assert t.shape == (8, 5) and list(t.azucar) == list(a.azucar) and list(t.ph) == list(b.ph)
    assert [x["tipo"] for x in avisos] == ["revisar"]  # se supuso el orden de las filas: hay que decirlo
    b["tiempo"] = [5, 5, 9, 9] * 2
    assert len(emparejar([a, b], [])) == 2  # otros tiempos: no son las mismas muestras


# ---------- Cuaderno de campo: fechas, dosis en el encabezado, pies de tabla ----------

def _parcelas(tit, base, r=("R1", "R2", "R3", "R4"), iguales=True):
    """2 variedades × 2 dosis × 4 parcelas, con la variedad escrita una sola vez."""
    g = [[tit] + [None] * 6, ["Parcela", "Variedad", "Dosis", *r]]
    for i in range(16):
        x = base + i
        g.append([f"P{i + 1:02}", {0: "Caturra", 8: "Typica"}.get(i), 80 * (i // 4 % 2), *([x] * 4 if iguales else [x, x + 1, x + 2, x + 4])])
    return g


def test_fechas_apiladas_con_repeticiones_copiadas(ia):
    marzo, abril = _parcelas("15 MARZO", 50.5), _parcelas("15 ABRIL", 70.5)
    marzo[4][3:] = ["52,5 cm"] * 4
    marzo[5][3:] = ["perdida"] * 4
    marzo += [["Promedio", None, None, 60, 60, 60, 60], ["CV", None, None, 7.1, None, None, None], ["??", None, None, 91.2, None, None, None]]
    abril += [[None] * 7] * 3
    b, a1 = motor.analizar([x + [None, None] + y for x, y in zip(marzo, abril)], ia, hoja="Altura")
    (t,), a2 = motor.ordenar(b)
    assert list(t.columns) == ["fecha", "parcela", "variedad", "dosis", "repeticion", "altura"]
    assert len(t) == 32 and t.fecha.unique().tolist() == ["15 MARZO", "15 ABRIL"]
    assert t.repeticion.tolist() == [1, 2, 3, 4] * 8 and t.variedad.tolist() == (["Caturra"] * 8 + ["Typica"] * 8) * 2
    assert t.altura[2] == 52.5 and pd.isna(t.altura[3]) and t.altura.isna().sum() == 1
    assert any("mismo valor" in a["detalle"] and a["tipo"] == "revisar" for a in a1 + a2)


def test_repeticiones_distintas_no_se_juntan(ia):
    b, _ = motor.analizar(_parcelas("Altura", 50, iguales=False), ia)
    (t,), _ = motor.ordenar(b)
    assert len(t) == 64 and t.repeticion.tolist()[:4] == [1, 2, 3, 4]


def test_dosis_en_el_encabezado_y_en_la_fila(ia):
    g = []
    for tit, m in (("Peso de frutos", 1), ("Numero de frutos", 100)):
        g += [[tit] + [None] * 7, ["Variedad", "Dosis", 0, None, None, 80, None, None], ["Variedad", "Dosis"] + ["R1", "R2", "R3"] * 2]
        for i, v in enumerate(("Caturra", "Typica")):
            x = [m * (10 * i + k) for k in range(1, 7)]
            g += [[v, 0, *x[:3], None, None, None], [None, 80, None, None, None, *x[3:]]]
        g += [["Promedio", None, 5, *[None] * 5], ["CV", None, 1.5, *[None] * 5]]
    (t,), _ = correr(g, ia)
    assert list(t.columns) == ["variedad", "dosis", "repeticion", "peso_de_frutos", "numero_de_frutos"]
    assert t.dosis.tolist() == [0, 0, 0, 80, 80, 80] * 2 and t.repeticion.tolist() == [1, 2, 3] * 4
    assert t.peso_de_frutos.tolist() == [1, 2, 3, 4, 5, 6, 11, 12, 13, 14, 15, 16]
    assert (t.numero_de_frutos == 100 * t.peso_de_frutos).all()


def test_un_hueco_suelto_no_se_rellena(ia):
    g = [["id", "pais", "R1", "R2"]] + [[f"P{i}", None if i == 3 else f"pais {i % 2}", i, i + 1] for i in range(8)]
    (t,), _ = correr(g, ia)
    assert t[t.id == "P3"].pais.isna().all()


def test_coma_y_barra_separan_lo_mismo():
    from allichay.juntar import separar
    t = pd.DataFrame({"p": ["P1", "P2"], "plaga": ["broca, roya / minador", "minador, broca / roya, broca"]})
    assert separar(t, ["plaga"])[0].plaga.tolist() == ["broca", "roya", "minador", "minador", "broca", "roya", "broca"]


def test_avisa_si_dos_hojas_no_coinciden():
    from allichay.juntar import contradicciones
    a = pd.DataFrame({"parcela": [f"P{i}" for i in range(6)], "variedad": ["Caturra"] * 3 + ["Typica"] * 3})
    b = a.assign(variedad=["CATURRA"] * 4 + ["Typica"] * 2)
    assert contradicciones({"x": [a], "y": [b]}) == [("variedad", "P3", "x", "Typica", "y", "CATURRA")]


def test_categorias_repetidas_pasan_a_filas():
    (t,), _ = _tabla_de(hoja("""
Variedad;R1;R2;R3
Canchan;sano;enfermo;sano
Yungay;enfermo;enfermo;sano
Unica;sano;sano;enfermo
Huayro;sano;enfermo;enfermo
"""))
    assert len(t) == 12 and t.iloc[1].tolist() == ["Canchan", 2, "enfermo"]


def test_medida_numerada_pasa_a_filas():
    (t,), _ = _tabla_de(hoja("""
Tratamiento;altura_1;altura_2;altura_3
T1;10,2;11,1;12,5
T2;14,3;13,8;15,9
T3;9,7;8,8;10,1
T4;16,2;17,3;15,4
"""))
    assert len(t) == 12 and len(t.columns) == 3 and t.iloc[1].tolist()[::2] == ["T1", 11.1]


def test_titulo_con_su_grupo():
    ts, _ = _tabla_de(hoja("""
Corral: A;;
Animal;Peso;Leche
uno;320;12
dos;340;14
tres;310;11
;;
Corral: B;;
Animal;Peso;Leche
uno;300;10
dos;355;15
tres;333;13
"""))
    (t,) = ts
    assert t["corral"].tolist() == ["A"] * 3 + ["B"] * 3 and len(t.columns) == 4


def test_fila_vacia_tras_el_encabezado_y_margenes():
    (t,), _ = _tabla_de(hoja("""
;Lote;Peso;Color
;;;
;L1;3,2;rojo
;L2;4,1;verde
;L3;5,5;rojo
"""))
    assert list(t.columns) == ["lote", "peso", "color"] and t["peso"].tolist() == [3.2, 4.1, 5.5]


def test_el_perfil_de_los_valores_ayuda_y_no_guarda_datos():
    from allichay.ia import PERFIL, ejemplos, perfil
    m = Clasificador("nada")
    assert m.predecir("xx", False, True, [1, 2, 3] * 8)[0] == "identificador"
    assert m.predecir("xx", False, True, [13.4, 18.2, 9.7, 11.1, 8.3, 15.2])[0] == "variable"
    assert perfil([1, None, 2]) is None and set(perfil(["a", "b", "a", "b"])) == set(PERFIL)
    assert sum(x[5] is not None for x in ejemplos()) > 900


def test_resumen_sin_nombre_con_la_cuenta_rapida():
    from allichay.juntar import _Lleva, _resume
    import random
    a = random.Random(3)
    for _ in range(300):
        xs, v = [a.choice((0, a.uniform(-50, 1e4), a.randint(0, 9))) for _ in range(a.randint(0, 9))], None
        l = _Lleva()
        for x in xs:
            l.suma_uno(x)
        for v in (a.uniform(-50, 1e4), sum(xs), sum(xs) / max(1, len(xs)), l.m2 ** 0.5, 0):
            assert l.resume(v) == _resume(v, xs)


def test_formulas_sin_resultado():
    w = Workbook()
    w.active.append(["Lote", "Peso", "Doble"])
    for i in range(1, 5):
        w.active.append([f"L{i}", i, f"=B{i + 1}*2"])
    b = io.BytesIO()
    w.save(b)
    g = motor.leer("a.xlsx", b.getvalue())["Sheet"][0]
    assert [f[:2] for f in g[1:]] == [[f"L{i}", i] for i in range(1, 5)]


def test_mayusculas_no_duplican_filas():
    ts, _ = _tabla_de(hoja("""
;Rendimiento;;Peso;
Tratamiento;R1;R2;R1;R2
Testigo;10;12;1,5;1,7
TESTIGO;11;13;1,6;1,8
Compost;20;22;2,5;2,7
compost;21;23;2,6;2,8
"""))
    (t,) = ts
    assert len(t) == 8 and sorted(t["tratamiento"].unique()) == ["Compost", "Testigo"] and t.notna().all().all()


def test_fila_vacia_en_tablas_de_palabras():
    (t,), _ = _tabla_de(hoja("""
Sexo;R1;R2;R3
hembra;gorda;gorda;flaca
;;;
macho;flaca;normal;normal
cria;normal;gorda;flaca
"""))
    assert len(t) == 9 and set(t["sexo"]) == {"hembra", "macho", "cria"}
    # acostada, con una fila vacía en medio
    (t,), _ = _tabla_de(hoja("""
hongo;Botrytis;Botrytis;Botrytis;Fusarium;Fusarium;Fusarium;Fusarium;Botrytis
repeticion;1;2;3;1;2;3;4;4
diametro;48,1;43,2;46,8;55,3;47,3;56,2;53,1;42,9
;;;;;;;;
olor;suave;suave;fuerte;suave;fuerte;fuerte;suave;suave
"""))
    assert t.shape == (8, 4) and t["olor"].tolist()[:3] == ["suave", "suave", "fuerte"]


def test_nota_al_pie_no_es_un_dato():
    (t,), av = _tabla_de(hoja("""
Lote;Peso;Color
A;1,2;rojo
B;2,3;verde
C;3,4;rojo
Nota: datos por revisar;;
"""))
    assert len(t) == 3 and any("Texto fuera" in a["detalle"] for a in av)


def test_no_gira_medidas_numeradas():
    from allichay.forma import acomodar
    g = hoja("""
hongo;diametro_1;diametro_2;diametro_3;germinacion_1;germinacion_2;germinacion_3
Trichoderma;8,6;9;8,5;75;69;51
Fusarium;37,2;36,3;30,7;1;13;6
Botrytis;57,2;51,9;51,1;63;58;63
""")
    assert acomodar(g).girada is False
    (t,), _ = _tabla_de(g)
    assert len(t) == 9 and {"diametro", "germinacion"} <= set(t.columns)


def test_a_filas_sabe_de_donde_viene_cada_celda():
    from allichay.juntar import a_filas
    t = pd.DataFrame({"producto": ["silla", "mesa"], "rojo": [1, 2], "verde": [3, 4], "nota": ["x", "y"]})
    n, atras = a_filas(t, ["rojo", "verde"], "color", "precio")
    assert n.values.tolist() == [["silla", "x", "rojo", 1], ["silla", "x", "verde", 3], ["mesa", "y", "rojo", 2], ["mesa", "y", "verde", 4]]
    for f in range(4):
        for c in range(4):
            de = atras(f, c)
            assert de is None if c == 2 else t.iloc[de] == n.iloc[f, c]


def test_reconoce_los_disenos_experimentales():
    import pandas as pd
    from allichay.diseno import TIPOS, coincide, reconocer
    from allichay.ia import Clasificador
    from allichay.idioma import EN
    from disenos import DISENOS, dbca, ensayo_de
    ia = Clasificador("nada")
    espera = {"dca": "Completamente", "dca_desbalanceado": "Completamente", "dbca": "Bloques completos", "cuadrado_latino": "Cuadrado latino", "grecolatino": "Cuadrado greco",
              "aumentado": "Diseño aumentado", "latice": "Látice", "alfa_latice": "Alfa", "bloques_incompletos": "Bloques incompletos bal", "anidado": "Diseño anidado",
              "cruzado": "Diseño cruzado", "varias_localidades": "Bloques completos", "medidas_repetidas": "Bloques completos"}
    for s in range(len(DISENOS)):
        _, bien, d, _ = ensayo_de(s)
        r = reconocer(pd.DataFrame(bien[1:], columns=bien[0]), ia)
        assert r and r["base"].startswith(espera.get(d, "Factorial")) and not r["falta"], (d, r)
        assert all(x in EN for x in (r["base"], r["explica"], *r["aparte"], *filter(None, [r["duda"]])))
        r["explica"].format(**r["valores"]), EN[r["explica"]].format(**r["valores"])
    assert all(x in EN for x in TIPOS)
    t = pd.DataFrame([[b, v, 10.5 + b] for b in (1, 2, 3) for v in ("Canchán", "Yungay", "Unica", "Huayro")], columns=["bloque", "variedad", "altura"])
    r = reconocer(t.drop(index=5), ia)
    assert r["falta"] == ["Yungay (bloque 2)"] and coincide("Bloques completos al azar (DBCA)", r) and not coincide("Cuadrado latino", r)
    assert reconocer(t[["altura"]], ia) is None


def test_hojas_de_ensayos_quedan_ordenadas():
    from medir_disenos import medir
    assert all(medir(s)[3] >= 0.95 for s in range(34))


def test_media_puede_ser_un_grado_o_un_promedio(ia):
    def filas(g):
        return motor.ordenar(motor.analizar(g, ia)[0])[0][0].iloc[:, 0].tolist()
    con_total = [["finca", "peso"], ["Alto", 10.5], ["Bajo", 12.1], ["Centro", 9.3], ["Total", 31.9]]
    assert filas(con_total) == ["Alto", "Bajo", "Centro"]
    grados = [["tratamiento", "repeticion", "severidad"], *[[t, r, s] for t in ("Urea", "Biol") for r, s in ((1, "alta"), (2, "media"), (3, "baja"))]]
    assert len(filas(grados)) == 6


def test_no_inventa_un_diseno_donde_no_lo_hay():
    import pandas as pd
    from allichay.diseno import reconocer
    from allichay.ia import Clasificador
    ia = Clasificador("nada")
    encuesta = pd.DataFrame({"id": range(1, 21), "sexo": ["F", "M"] * 10, "edad": range(20, 40), "acepta": [1, 2, 3, 4] * 5})
    diccionario = pd.DataFrame({"tipo": ["a", "a", "b", "b", "c", "c"], "codigo": list("uvwxyz"), "descripcion": [f"cosa {i}" for i in range(6)]})
    repetido = pd.DataFrame([[b, t, 1.5 * b] for b in (1, 2, 3) for t in "ABC" for _ in range(3)], columns=["bloque", "tratamiento", "peso"])
    assert not reconocer(encuesta, ia) and not reconocer(diccionario, ia) and not reconocer(repetido, ia)


def test_medir_el_acierto():
    from allichay.acierto import comparar, mejor
    suya = pd.DataFrame({"Variedad": ["Yungay", "Yungay", "Unica", "Unica"], "Bloque": [1, 2, 1, 2], "Altura": [10.5, 11, 12.1, 13.4]}, dtype=object)
    # Otro orden, otros nombres y mayúsculas: es la misma tabla
    app = pd.DataFrame({"alto": [13.4, 12.1, 11, 10.5], "bloque": [2, 1, 2, 1], "variedad": ["unica", "Unica", "Yungay", "Yungay"]})
    r = comparar(suya, app)
    assert (r["bien"], r["total"], r["faltan"], r["sobran"], r["distintas"]) == (12, 12, 0, 0, [])
    app.loc[0, "alto"] = 99
    r = comparar(suya, app)
    assert (r["bien"], r["total"]) == (11, 12) and r["distintas"] == [(5, "Altura", 13.4, 99)]
    r = comparar(suya, app.iloc[1:].drop(columns="bloque"))
    assert r["faltan"] == 1 and r["bien"] == 6 and r["total"] == 12 and r["columnas"][1][1] is None
    hojas = {"otra": ([["x"], ["y"]], []), "bien": ([list(suya.columns), *suya.to_numpy().tolist()], [])}
    assert mejor(hojas, [suya.iloc[:1], suya])[:2] == ("bien", 1) and mejor({"nada": ([[None]], [])}, [suya]) is None


def test_el_lugar_y_los_valores_ayudan_a_entender_un_nombre_corto(ia):
    assert ia.predecir("N", False, True, [1.2, 1.5, 0.9, 2.2, 1.8], (6, 9, True, True))[0] == "variable"
    assert ia.predecir("N", False, True, list(range(1, 30)), (0, 9, None, False))[0] == "identificador"
    assert ia.es_medida("Altura de planta") and not ia.es_medida("Amarilis") and not ia.es_medida("goteo")


def _de_csv(ia, *filas):
    from allichay.forma import acomodar
    g = [[None if v == "" else v for v in f.split(";")] for f in filas]
    f = acomodar(g)
    return motor.ordenar(motor.analizar(f.g, ia, f.una)[0])[0]


def test_total_de_un_grupo_no_queda_entre_los_datos(ia):
    t, = _de_csv(ia, "Zona;Finca;Área", "Norte;A;10", "Norte;B;12", "Norte;C;8", "Total Norte;;30", "Sur;D;5", "Sur;E;9", "Total Sur;;14", "Total general;;44")
    assert t["finca"].tolist() == list("ABCDE") and t["area"].sum() == 44


def test_un_nombre_con_total_no_se_borra(ia):
    t, = _de_csv(ia, "Muestra;Variable;Valor", *(f"M{i};{v};{i + 3}" for i in range(4) for v in ("Biomasa total", "Acidez total", "Altura")))
    assert len(t) == 4 and t["biomasa_total"].tolist() == [3, 4, 5, 6] and "acidez_total" in t.columns


def test_ordinales_pasan_a_filas(ia):
    t, = _de_csv(ia, "Tratamiento;1er corte;2do corte;3er corte", "T1;12.1;13.4;11", "T2;14.2;15.1;12.2", "T3;10;11.7;9.8")
    assert len(t) == 9 and t["corte"].tolist()[:3] == [1, 2, 3]
    t, = _de_csv(ia, "Variedad;Primera evaluación;Segunda evaluación", "Yungay;alta;media", "Única;media;alta", "Canchán;alta;alta")
    assert len(t) == 6 and set(t["evaluacion"]) == {1, 2}
    t, = _de_csv(ia, "Persona;Primer nombre;Segundo nombre", "1;Ana;Luz", "2;Juan;Pablo", "3;Rosa;Inés")
    assert len(t) == 3


def test_variables_en_filas_y_meses_en_columnas(ia):
    t, = _de_csv(ia, "Mes;Ene;Feb;Mar;Abr", "Temperatura (°C);18;18.5;17;16", "Precipitación (mm);120;135;98;40", "Humedad relativa (%);78;80;76;70")
    assert len(t) == 4 and "temperatura_c" in t.columns
    t, = _de_csv(ia, "Variedad;Ene;Feb;Mar;Abr", "Yungay;12;14;13;15", "Canchán;11;10;14;13", "Única;9;12;12;11")
    assert len(t) == 12 and "mes" in t.columns


def test_codigos_de_parcela_no_se_borran(ia):
    t, = _de_csv(ia, "Parcela;Altura", "101;12.1", "102;13.2", "103A;14", "104B;11.8", *(f"{105 + i};{12 + i / 10}" for i in range(16)))
    assert {"103A", "104B"} <= set(map(str, t["parcela"]))


def test_fichas_con_dos_puntos_en_una_celda(ia):
    t, = _de_csv(ia, *(x for i in range(3) for x in (f"Parcela: {i + 1}", "Plaga: trips", f"Incidencia: {10 + i}")))
    assert list(t.columns) == ["parcela", "plaga", "incidencia"] and len(t) == 3


def test_propone_partes_de_la_planta_y_no_medidas_distintas(ia):
    import pandas as pd
    from allichay.juntar import para_filas
    x = pd.DataFrame({"tratamiento": list("abcd"), "peso_hoja": [12., 14, 10, 13], "peso_tallo": [13., 15, 11, 12], "peso_raiz": [11., 12, 9, 10]})
    assert para_filas(x, ia) == ["peso_hoja", "peso_tallo", "peso_raiz"]
    assert not para_filas(x.set_axis(["tratamiento", "peso_fresco", "peso_seco", "peso_total"], axis=1), ia)


def test_el_total_quitado_no_cuenta_como_numero_perdido(ia):
    from allichay.forma import acomodar
    g = [["Zona", "Parcela", "Peso"], ["Norte", 101, 12.1], ["Norte", "103A", 14.5], ["Norte", "103B", 10.2], ["Total Norte", None, 36.8], ["Sur", 201, 11.4], ["Sur", 202, 13.3], ["Total Sur", None, 24.7]]
    f = acomodar(g)
    b, a = motor.analizar(f.g, ia, f.una)
    (t,), a2 = motor.ordenar(b)
    assert len(t) == 5 and f.quitadas == {(4, 0), (4, 2), (7, 0), (7, 2)}
    assert not motor.perdidos(g, [t], {f.sitio(x) for x in motor.quitadas(f.g, b, a + a2)} | f.quitadas)
    assert dict((c, ok) for c, ok, _ in motor.comprobar(t))["Ninguna columna mezcla números y texto"]


def test_hojas_tipicas_del_campo(ia):
    import sys
    sys.path.insert(0, "tests")
    from hojas_campo import HOJAS, prueba
    assert [n for n in HOJAS if not prueba(n, ia)[0]] == []


def test_cada_mes_con_sus_filas(ia):
    """El título del mes pegado a la tabla de arriba, sin repetir el encabezado: el mes no puede quedar con el de antes."""
    dias = ["", "", "Hojas", "Flores"]
    def lote(sitio, copa, a):
        return [[sitio if i == 0 else "", copa, str(a + i), str(a * 3 + 2 * i)] for i in range(4)]
    def sin_medir(sitio, copa):
        return [[sitio if i == 0 else "", copa, "no se colectó", ""] for i in range(4)]
    vacia = [""] * 4
    hoja = [["Abril", "", "", ""], dias, *lote("Alto", "Con sombra", 5), vacia, *lote("Bajo", "Sin sombra", 11), vacia,
            ["Junio", "", "", ""], dias, *lote("Alto", "Con sombra", 21), vacia, *lote("Bajo", "Sin sombra", 31),
            ["Julio", "", "", ""], *sin_medir("Alto", "Con sombra"), dias, *lote("Bajo", "Sin sombra", 41)]
    t = motor.ordenar(motor.analizar([[v or None for v in f] for f in hoja], ia)[0])[0][0]
    mes = t.columns[0]
    assert t.groupby(mes, sort=False).size().to_dict() == {"Abril": 8, "Junio": 8, "Julio": 8}
    julio = t[t[mes] == "Julio"]
    assert julio["hojas"].isna().sum() == 4 and sorted(julio["hojas"].dropna()) == [41, 42, 43, 44]
