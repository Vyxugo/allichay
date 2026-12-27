import json
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).parents[1]
sys.path.insert(0, str(RAIZ))
from allichay import motor, vista


def boton(a, texto):
    return next(b for b in a.button if b.label == texto)


def plegables(a):
    return [e.label for e in [*a.expander, *a.get("status")]]  # el simulador llama «status» a los que llevan icono


def test_las_tres_paginas(monkeypatch):
    vistas = []  # el simulador de Streamlit no dibuja componentes propios: se revisan sus datos
    monkeypatch.setattr(vista, "tablero", lambda datos, clave, lengua: vistas.append(datos))
    a = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60).run()
    assert not a.exception and a.session_state.paso == 1
    assert boton(a, "Resultado").disabled  # todavía no hay archivo
    boton(a, "Subir mi archivo").click().run()
    assert not a.exception and a.session_state.paso == 2
    boton(a, "Ver un ejemplo").click().run()
    assert not a.exception and a.session_state.paso == 3
    assert vistas[-1]["despues"]["total"] == 8 and len(vistas[-1]["vuelos"]) > 40
    assert list(a.session_state.finales[0].columns)[-1] == "hojas_por_planta"
    assert [b.label for b in a.get("download_button")] == ["Descargar Excel", "Descargar CSV", "Descargar informe de cambios"]
    for texto, paso in (("Inicio", 1), ("Resultado", 3), ("Subir", 2), ("Resultado", 3)):  # barra de navegación
        boton(a, texto).click().run()
        assert not a.exception and a.session_state.paso == paso
    boton(a, "Subir otro archivo").click().run()
    assert not a.exception and a.session_state.paso == 2 and boton(a, "Resultado").disabled


def test_en_ingles_no_queda_texto_en_espanol(monkeypatch):
    monkeypatch.setattr(vista, "tablero", lambda *_: None)
    a = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60).run()
    boton(a, "EN").click().run()
    for siguiente in ("Upload my file", "See an example", None):
        assert not a.exception
        textos = [b.label for b in [*a.button, *a.get("download_button"), *a.tabs]] + plegables(a) + [str(x.proto.body) for x in a.get("html")]
        textos += [e.value for e in [*a.caption, *a.markdown]]
        textos += [str(v) for t in a.dataframe if "detail" in t.value.columns for v in [*t.value.columns, *t.value.iloc[:, -1]]]
        for palabra in ("Descarga", "Revisa", "Sube", "fila", "celda", "archivo", "Cumple", "columna", "dudos", "tabla ", "Medida", "hoja "):
            assert not [t for t in textos if palabra in t and "<style>" not in t], palabra
        if siguiente:
            boton(a, siguiente).click().run()


def test_todos_los_avisos_del_motor_tienen_ingles():
    import re
    from allichay import idioma
    for f in ("allichay/motor.py", "allichay/forma.py", "allichay/juntar.py", "allichay/diseno.py", "app.py"):
        codigo = (RAIZ / f).read_text("utf-8")
        for t in re.findall(r'"(?:corregido|revisar)",\s*f?"([^"]+)"', codigo):
            ejemplo = re.sub(r"\{[^}]*\}", "7", t).replace("7: 7", "7: Nombre de resumen")
            assert idioma.traducir(ejemplo, "en") != ejemplo, t


def test_el_texto_del_archivo_se_escapa():
    assert "<script" not in vista.control([("x", False, "<script>")]) + vista.texto("<script>", "<script>")


def test_marcas():
    from allichay.ia import Clasificador
    g = [["Variedad", "R", "P1", "P2", "Promedio"], ["Caturra", 1, 18, 0, 9], [None, 2, "1 5", 73, 44], ["Typica", 1, 4, 5, 4.5]]
    b, a1 = motor.analizar(g, Clasificador("nada"))
    _, a2 = motor.ordenar(b)
    m = motor.marcas(g, b, a1 + a2)
    assert m[2, 0] == ("rellena", "Caturra") and m[2, 2][0] == "dudosa" and m[1, 4][0] == "quitada"


def test_la_muestra_guardada_es_la_que_calcula_el_motor():
    from allichay.ia import Clasificador
    assert json.loads(vista.MUESTRA.read_text("utf-8")) == vista.muestra(Clasificador("nada"))


def app_con_memoria(monkeypatch, tmp_path, cambios):
    """La app con una memoria de prueba. cambios: {tabla de corrección: {columna: valor nuevo}}."""
    import streamlit as st
    from allichay import ia
    monkeypatch.setattr(ia, "ARCHIVO", tmp_path / "aprendido.jsonl")  # nunca el archivo real del usuario
    monkeypatch.setattr(vista, "tablero", lambda *_: None)
    original, bajar, descargas = st.data_editor, st.download_button, {}

    def editor(datos, **k):  # simula lo que la persona escribe en las tablas de corrección
        original(datos, **k)
        for fila, valor in cambios.get(str(k.get("key", "")).split("|")[0], {}).items():
            datos = datos.copy()
            datos.loc[datos.iloc[:, 0] == fila, datos.columns[1]] = valor
        return datos

    def boton_de_bajar(texto, archivo, *a, **k):
        descargas[texto] = archivo
        return bajar(texto, archivo, *a, **k)

    monkeypatch.setattr(st, "data_editor", editor)
    monkeypatch.setattr(st, "download_button", boton_de_bajar)
    st.cache_resource.clear()
    return AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60).run(), descargas, ia.ARCHIVO


def test_aprende_al_descargar_y_puede_olvidar(monkeypatch, tmp_path):
    from allichay.ia import Clasificador
    cambios = {"roles": {"Bloque": "Medida"}, "nombres": {"altura_de_planta": "Altura (cm)"}}
    a, descargas, memoria = app_con_memoria(monkeypatch, tmp_path, cambios)
    boton(a, "Ver un ejemplo").click().run()
    assert not a.exception and not memoria.exists()  # mirar no enseña nada: aprende cuando la persona descarga
    assert "altura_cm" in a.session_state.finales[0].columns
    assert descargas["Descargar CSV"]().decode("utf-8-sig").splitlines()[0].count("altura_cm") == 1
    texto = memoria.read_text("utf-8")
    assert "Testigo" not in texto and "13.4" not in texto  # nombres de columnas, nunca datos
    m = Clasificador(memoria)
    assert m.predecir("Bloque", False, True)[0] == "variable" and m.nombre(["x"], "altura_de_planta") == "altura_cm"
    n = len(texto.splitlines())
    descargas["Descargar Excel"]()
    assert len(memoria.read_text("utf-8").splitlines()) == n  # lo mismo no se aprende dos veces
    cambios.clear()
    boton(a, "Subir otro archivo").click().run()
    assert "Lo que la app aprendió de ti" in plegables(a)
    boton(a, "Ver un ejemplo").click().run()
    assert not a.exception and "altura_cm" in a.session_state.finales[0].columns  # ahora sin corregir nada
    boton(a, "Subir otro archivo").click().run()
    boton(a, "Sí, olvidar todo").click().run()
    assert not a.exception and not memoria.exists() and "Lo que la app aprendió de ti" not in plegables(a)


def test_si_no_quiere_no_aprende(monkeypatch, tmp_path):
    a, descargas, memoria = app_con_memoria(monkeypatch, tmp_path, {"roles": {"Bloque": "Medida"}})
    boton(a, "Ver un ejemplo").click().run()
    a.checkbox(key="recordar").uncheck().run()
    descargas["Descargar Excel"]()
    assert not a.exception and not memoria.exists()


def test_el_diseno_es_opcional_y_comprueba_la_tabla(monkeypatch, tmp_path):
    a, _, _ = app_con_memoria(monkeypatch, tmp_path, {})
    boton(a, "Ver un ejemplo").click().run()

    def control():
        return " ".join(str(x.proto.body) for x in a.get("html"))
    assert not a.exception and "diseño" not in control()  # vacío: no se comprueba ni se pide nada
    a.text_input(key="diseno_factores").set_value("tratamiento").run()
    a.text_input(key="diseno_medidas").set_value("altura, hojas, clorofila").run()
    a.number_input(key="diseno_tratamientos").set_value(2).run()
    a.number_input(key="diseno_repeticiones").set_value(4).run()
    assert not a.exception
    assert "Está todo lo que nombraste en tu diseño: falta clorofila" in control()
    assert "2 en la tabla, 2 en tu diseño" in control() and "2 tratamientos × 4 repeticiones = 8; hay 8 filas" in control()
    boton(a, "Inicio").click().run()
    boton(a, "Resultado").click().run()
    assert a.text_input(key="diseno_factores").value == "tratamiento"  # no se pierde al cambiar de página


def test_girar_a_mano_y_recordarlo(monkeypatch, tmp_path):
    a, descargas, memoria = app_con_memoria(monkeypatch, tmp_path, {})
    csv = b"Lote,Altura,Peso,Hojas\nA,10,1.5,4\nB,12,1.7,5\nC,11,1.6,6\n"

    def subir():
        a.session_state["nombre"], a.session_state["contenido"], a.session_state["paso"] = "lotes.csv", csv, 3
        a.run()
        assert not a.exception
        return a.session_state.finales[0]
    assert subir().shape == (3, 4) and not a.toggle[0].value
    a.toggle[0].set_value(True).run()
    assert not a.exception and list(a.session_state.finales[0].columns) == ["lote", "a", "b", "c"]
    descargas["Descargar Excel"]()
    assert "lotes" not in memoria.read_text("utf-8")
    boton(a, "Subir otro archivo").click().run()
    assert list(subir().columns) == ["lote", "a", "b", "c"]  # el mismo formato ya llega girado


def abrir(a, nombre, contenido):
    a.session_state["nombre"], a.session_state["contenido"], a.session_state["paso"] = nombre, contenido, 3
    a.run()
    assert not a.exception
    return a


def test_separar_valores_solo_si_lo_pide_y_recordarlo(monkeypatch, tmp_path):
    a, descargas, memoria = app_con_memoria(monkeypatch, tmp_path, {})
    csv = "Parcela,Plagas,Altura\nA,\"trips, mosca\",10\nB,\"mosca, pulgón\",12\nC,\"trips, pulgón\",11\nD,trips,14\nE,\"mosca, trips\",13\n".encode()
    abrir(a, "plagas.csv", csv)
    assert len(a.session_state.finales[0]) == 5  # sin pedirlo no se separa nada
    assert "Varios valores en una celda" in " ".join(str(x.proto.body) for x in a.get("html"))  # la opción está a la vista
    a.multiselect[0].set_value(["plagas"]).run()
    assert not a.exception
    t = a.session_state.finales[0]
    assert len(t) == 9 and set(t.plagas) == {"trips", "mosca", "pulgón"} and list(t.altura[:2]) == [10, 10]
    boton(a, "Inicio").click().run()
    boton(a, "Resultado").click().run()
    assert "puedes separarlos" not in str(a.session_state.avisos) and "porque lo pediste" in str(a.session_state.avisos)
    assert a.multiselect[0].value == ["plagas"]  # no se pierde al cambiar de página
    descargas["Descargar Excel"]()
    assert "trips" not in memoria.read_text("utf-8")
    boton(a, "Subir otro archivo").click().run()
    abrir(a, "otra.csv", csv)
    assert len(a.session_state.finales[0]) == 9  # la próxima vez ya llega separada, y se puede deshacer
    a.multiselect[0].set_value([]).run()
    assert not a.exception and len(a.session_state.finales[0]) == 5


def test_ordenar_todas_las_hojas(monkeypatch, tmp_path):
    from io import BytesIO
    import pandas as pd
    a, descargas, _ = app_con_memoria(monkeypatch, tmp_path, {})
    libro = BytesIO()
    with pd.ExcelWriter(libro) as w:
        for sede, k in (("Cusco", 1), ("Puno", 2)):
            pd.DataFrame({"Variedad": ["A", "B", "C"], "R1": [k, 4, 5], "R2": [2, 3, 6]}).to_excel(w, sheet_name=sede, index=False)
        pd.DataFrame({"Nota": ["solo un texto"]}).to_excel(w, sheet_name="Leeme", index=False)
    abrir(a, "sedes.xlsx", libro.getvalue())
    boton(a, "Ordenar las 3 hojas").click().run()
    assert not a.exception
    hojas = pd.read_excel(BytesIO(descargas["Descargar todas las hojas"]()), sheet_name=None)
    assert {"Cusco", "Puno"} <= set(hojas) and len(hojas["Cusco"]) == len(hojas["Puno"]) == 6
    resumen = next(t.value for t in a.dataframe if "revisión" in t.value.columns)
    assert list(resumen["revisión"])[:2] == ["La abriste", "Falta que la abras"]
    a.checkbox(key="unir").check().run()
    hojas = pd.read_excel(BytesIO(descargas["Descargar todas las hojas"]()), sheet_name=None)
    junta = next(t for t in hojas.values() if "hoja" in t.columns)
    assert not a.exception and len(junta) == 12 and set(junta.hoja) == {"Cusco", "Puno"}


def test_pasar_columnas_a_filas_y_recordarlo(monkeypatch, tmp_path):
    from allichay.ia import Clasificador
    a, descargas, memoria = app_con_memoria(monkeypatch, tmp_path, {})
    a.session_state.nombre, a.session_state.contenido = "colores.csv", "producto;rojo;verde;azul;negro\nsilla;100;173;114;143\nmesa;90;120;99;101\nbanco;80;75;93;88\n".encode()
    a.session_state.paso = 3
    a.run()
    assert not a.exception and list(a.session_state.finales[0].columns) == ["producto", "rojo", "verde", "azul", "negro"]  # sola no cambia nada
    boton(a, "Pasarlas a filas").click().run()
    assert not a.exception
    next(x for x in a.text_input if x.label == "Cómo se llaman los grupos").input("color").run()
    t = a.session_state.finales[0]
    assert list(t.columns) == ["producto", "color", "valor"] and len(t) == 12 and t.iloc[5].tolist() == ["mesa", "verde", 120]
    descargas["Descargar CSV"]()
    assert "silla" not in memoria.read_text("utf-8")
    assert Clasificador(memoria).filas(["producto", "rojo", "verde", "azul", "negro"]) == (["rojo", "verde", "azul", "negro"], "color", "valor")


def test_el_diagnostico_esta_junto_a_la_tabla(monkeypatch, tmp_path):
    a, _, _ = app_con_memoria(monkeypatch, tmp_path, {})
    boton(a, "Ver un ejemplo").click().run()
    assert not a.exception and len(a.tabs) == 2
    dentro = " ".join(str(x.proto.body) for x in a.tabs[0].get("html"))
    for x in ("Diagnóstico", "Describe la fila", "Medida", "Parece: Bloques completos al azar", "Hay celdas vacías: 1", "Revísala antes de usarla", "Por revisar"):
        assert x in dentro, x


def test_las_filas_repetidas_se_quitan_solo_si_lo_pide(monkeypatch, tmp_path):
    a, _, _ = app_con_memoria(monkeypatch, tmp_path, {})
    a.session_state["nombre"], a.session_state["paso"] = "copias.csv", 3
    a.session_state["contenido"] = "variedad,bloque,altura\nYungay,1,10.5\nUnica,1,12.1\nYungay,1,10.5\nUnica,2,13.4\n".encode()
    a.run()
    assert not a.exception and len(a.session_state["finales"][0]) == 4
    next(x for x in a.checkbox if x.label.startswith("Quitar las copias")).check().run()
    assert not a.exception and a.session_state["finales"][0]["altura"].tolist() == [10.5, 12.1, 13.4]
    assert any("1 filas repetidas quitadas" in x["detalle"] for x in a.session_state["avisos"])


def test_en_la_pagina_web_el_archivo_va_hecho_y_aprende_al_pulsar(monkeypatch, tmp_path):
    import streamlit as st
    monkeypatch.setattr(vista, "WEB", True)
    a, descargas, memoria = app_con_memoria(monkeypatch, tmp_path, {"roles": {"Bloque": "Medida"}})
    pulsar, original = {}, st.download_button
    monkeypatch.setattr(st, "download_button", lambda texto, *x, **k: (pulsar.update({texto: k["on_click"]}), original(texto, *x, **k))[1])
    boton(a, "Ver un ejemplo").click().run()
    assert not a.exception
    assert all(isinstance(x, bytes) for x in descargas.values()) and len(descargas) == 3
    assert not memoria.exists()
    pulsar["Descargar Excel"]()
    assert memoria.exists()
