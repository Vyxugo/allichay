import copy
import json
import threading
from pathlib import Path

import pandas as pd
import streamlit as st

from allichay import acierto, diseno, ia as memoria, idioma, motor, vista
from allichay.forma import acomodar
from allichay.ia import Clasificador, recuerdos, slug
from allichay.juntar import a_filas, con_varios, contradicciones, para_filas, separar, unir_hojas
from allichay.recorrido import escena, seguir

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PAPELES = {"identificador": "Describe la fila", "repeticion": "Repetición: pasa a filas",
           "variable": "Medida", "resumen": "Promedio o total: se quita"}
PAGINAS = (("Inicio", "home"), ("Subir", "upload_file"), ("Resultado", "fact_check"))
ICONO = {i: f":material/{i}:" for i in ("home", "upload_file", "fact_check", "visibility", "download", "csv", "description", "restart_alt",
                                        "edit_note", "tune", "psychology", "delete", "table_rows", "grid_on", "layers", "route")}

st.set_page_config(page_title="Allichay", page_icon=str(Path(__file__).with_name("logo") / "allichay.png"), layout="wide")
s = st.session_state
s.setdefault("paso", 1)
s.setdefault("version", 0)
s.setdefault("lengua", "es")


def _(texto, **valores):
    """El texto en el idioma elegido."""
    t = idioma.traducir(texto, s.lengua)
    return t.format(**valores) if valores else t


@st.cache_resource(show_spinner="Preparando… / Getting ready…")
def cargar_ia():
    return Clasificador()


@st.cache_resource(show_spinner=False)
def precalentar():
    """Carga scikit-learn por detrás mientras la persona elige su archivo."""
    if not vista.WEB:
        threading.Thread(target=__import__, args=("sklearn.linear_model",), daemon=True).start()
    return True


@st.cache_data(show_spinner="Leyendo el archivo… / Reading the file…", max_entries=3)
def leer(nombre, contenido):
    return motor.leer(nombre, contenido)


def guardar():
    """Al cambiar de página o de hoja se guarda lo corregido, para encontrarlo igual al volver."""
    s.setdefault("papeles", {}).update(s.pop("papeles_ahora", {}))
    s.setdefault("editadas", {}).update(s.pop("editadas_ahora", {}))


def ir(paso):
    guardar()
    s.paso = paso


def abrir(nombre, contenido):
    olvidar()
    s.nombre, s.contenido, s.paso = nombre, contenido, 3


def olvidar():
    for k in ("nombre", "contenido", "finales", "avisos", "escenas", "papeles", "papeles_ahora", "editadas", "editadas_ahora",
              "modelo", "giros", "nombres", "separadas", "hoja", "abiertas", "solas", "todas"):
        s.pop(k, None)


def ver_ejemplo():
    s.pop("diseno", None)  # el diseño escrito es de otro ensayo
    abrir("ejemplo.csv", vista.EJEMPLO)


def de_nuevo():
    olvidar()
    s.pop("diseno", None)
    s.version += 1
    s.paso = 2


def hablar(lengua):
    s.lengua = lengua


def navegacion():
    """Nombre, páginas, idioma e icono de Git."""
    with st.container(key="nav", horizontal=True, vertical_alignment="center"):
        st.html(vista.NOMBRE)
        with st.container(key="paginas", horizontal=True, gap=None):
            for i, (nombre, dibujo) in enumerate(PAGINAS, 1):
                st.button(_(nombre), icon=ICONO[dibujo], key=f"{'aqui' if i == s.paso else 'hecha' if i < s.paso else 'pagina'}{i}", type="tertiary",
                          disabled=i == 3 and "contenido" not in s, on_click=ir, args=(i,))
        with st.container(key="lenguas", horizontal=True, gap=None):
            for k, nombre in idioma.IDIOMAS.items():
                st.button(k.upper(), key=f"{'habla' if k == s.lengua else 'lengua'}_{k}", type="tertiary", help=nombre, on_click=hablar, args=(k,))
        st.html(vista.git(_("Código en GitHub")))


def pagina_inicio():
    with st.container(key="frente"):
        st.html(vista.campo(_("Parcelas de cultivo vistas desde arriba")))
        portada = st.container(key="portada")
    with portada:
        st.html(vista.texto(_("Ordena tu libro de campo"), dibujo="home")
                + vista.significado("Allichay", _("En quechua: arreglar, poner en orden."))
                + vista.parrafo(_("Allichay convierte tu Excel desordenado en una tabla lista para analizar: una fila por dato y una columna por variable.")))
        with st.container(key="botones", horizontal=True):
            st.button(_("Subir mi archivo"), icon=ICONO["upload_file"], type="primary", on_click=ir, args=(2,))
            st.button(_("Ver un ejemplo"), icon=ICONO["visibility"], on_click=ver_ejemplo)
        st.html(vista.nota(_("Tu archivo original no cambia y nada sale de esta computadora."), "lock"))
    with st.container(key="escenario"):
        vista.tablero(json.loads(vista.MUESTRA.read_text("utf-8")), "muestra", s.lengua)
    with st.container(key="arreglos"):
        st.html(vista.fondo("laboratorio", _("Mesas de laboratorio con microscopios")))
        st.html(vista.arreglos(_("Qué arregla en tu hoja"), _))


def pagina_subir():
    with st.container(key="entrada"):
        st.html(vista.fondo("trigo", _("Espigas de trigo verde")))
        izq, der = st.columns([5, 6])
    with izq, st.container(key="consejos"):
        st.html(vista.texto(_("Sube tu archivo"), dibujo="upload_file"))
        st.html(vista.lista([(i, _(x)) for i, x in vista.CONSEJOS]))
    with der, st.container(key="caja"):
        archivo = st.file_uploader(_("Archivo de Excel o CSV"), type=["xlsx", "xlsm", "csv", "txt"],
                                   label_visibility="collapsed", key=f"subir{s.version}")
        if archivo:
            try:
                leer(archivo.name, archivo.getvalue())
            except Exception:
                st.error(_("Este archivo no se puede abrir. Guárdalo como .xlsx o .csv, sin contraseña, y súbelo otra vez."))
            else:
                abrir(archivo.name, archivo.getvalue())
                st.rerun()
        with st.container(key="ejemplo", horizontal=True):
            st.button(_("Ver un ejemplo"), icon=ICONO["visibility"], on_click=ver_ejemplo, type="tertiary")
    with st.container(key="extras"):
        pedir_diseno()
        lo_aprendido()


def pedir_diseno():
    """Casillas opcionales: con lo que la persona cuenta de su ensayo, la app no tiene que adivinarlo."""
    guardado = s.setdefault("diseno", {})

    def casilla(campo, dibujar, etiqueta, dibujo, **k):
        clave = f"diseno_{campo}"
        if clave not in s:  # Streamlit olvida las casillas al cambiar de página
            s[clave] = guardado.get(campo)
        guardado[campo] = dibujar(f":material/{dibujo}: {_(etiqueta)}", key=clave, **k)

    with st.expander(_("Contar mi diseño (opcional)"), icon=ICONO["edit_note"]):
        st.write(_("Ayuda a la app a entender tu hoja y a comprobar que no falte nada. Llena solo lo que sepas."))
        casilla("factores", st.text_input, "Qué comparaste", "compare_arrows", placeholder=_("variedad, dosis de nitrógeno"))
        casilla("medidas", st.text_input, "Qué mediste", "straighten", placeholder=_("altura de planta, severidad"))
        casilla("tipo", st.selectbox, "Qué diseño usaste", "grid_view", options=list(diseno.TIPOS), index=None, format_func=_, placeholder=_("no lo sé"))
        a, b = st.columns(2)
        with a:
            casilla("tratamientos", st.number_input, "Cuántos tratamientos", "category", value=None, min_value=1, step=1)
        with b:
            casilla("repeticiones", st.number_input, "Cuántas repeticiones o bloques", "repeat", value=None, min_value=1, step=1)


def frases_diseno(t, ia, elegido):
    """El diseño experimental que se ve en la tabla: se sugiere, no se afirma."""
    r, out = diseno.reconocer(t, ia), []
    if elegido and not diseno.coincide(elegido, r):
        out.append(_("Dijiste «{d}», pero la tabla no lo muestra con claridad. Revisa que estén las columnas de bloque, repetición, fila o columna.", d=_(elegido)))
    if not r:
        return out or [_("No veo un diseño claro en la tabla. Si es un ensayo, cuéntalo en «Contar mi diseño».")]
    out.append(_("Parece: {d}.", d=" ".join([_(r["base"]), *map(_, r["aparte"])])) + " " + _(r["explica"], **r["valores"]) + ".")
    if r["falta"]:
        lista = ", ".join(r["falta"][:8]) + ("…" if len(r["falta"]) > 8 else "")
        out.append(_("Faltan {n} parcelas para completarlo: {lista}.", n=len(r["falta"]), lista=lista))
    if r["duda"] and not elegido:
        out.append(_(r["duda"]))
    return out


def entendido(t, bloques, antes):
    """Qué entendió el modelo de cada columna: [(nombre, papel, seguridad o None, dudosa)]. antes: {nombre de ahora: el que tenía}."""
    suyas, titulos = {}, {slug(b.titulo) for b in bloques if b.titulo}
    for c in (c for b in bloques for c in b.columnas if not (c.serie and c.rol == "repeticion")):
        suyas.setdefault(slug(c.nombre), c)
    out = []
    for n in map(str, t.columns):
        previo = antes.get(n, n)
        c = suyas.get(slug(previo))
        if c is None:
            out.append((n, _("Medida") if slug(previo) in titulos or previo.startswith("variable_") else _("Sale de los encabezados"), None, False))
        elif c.motivo == "Corregido por ti":
            out.append((n, _(PAPELES[c.rol]), None, False))
        else:
            out.append((n, _(PAPELES[c.rol]), round(100 * c.confianza), c.confianza < 0.6))
    return out


def medir_acierto(finales, clave):
    """La persona sube su versión ordenada a mano y ve cuánto coincide con la tabla de la app."""
    with st.expander(_("Medir el acierto"), icon=ICONO["fact_check"]):
        st.write(_("Sube la misma hoja, pero ordenada por ti. La app la compara con la tabla que ves arriba, celda por celda."))
        archivo = st.file_uploader(_("Tu versión ordenada"), type=["xlsx", "xlsm", "csv", "txt"], key=f"acierto|{clave}")
        if not archivo:
            st.caption(_("No importa el orden de las filas ni cómo se llamen las columnas. No se guarda."))
            return
        try:
            r = acierto.mejor(motor.leer(archivo.name, archivo.getvalue()), finales)
        except Exception:
            st.error(_("Este archivo no se puede abrir. Guárdalo como .xlsx o .csv, sin contraseña, y súbelo otra vez."))
            return
        if not r:
            st.warning(_("Tu archivo no se parece a esta tabla. Revisa que sea de la misma hoja."))
            return
        hoja, i, x = r
        st.html(vista.acierto(int(1000 * x["bien"] / x["total"]) / 10, _("de las celdas coinciden"), _("{a} de {b} celdas", a=x["bien"], b=x["total"]),
                              [y for y in (_("Hoja «{h}» contra la tabla {n}", h=hoja, n=i + 1) if len(finales) > 1 else "",
                                           _("{n} filas tuyas no están en la tabla", n=x["faltan"]) if x["faltan"] else "",
                                           _("{n} filas de la tabla no están en la tuya", n=x["sobran"]) if x["sobran"] else "") if y]))
        a, b = st.columns(2, gap="medium")
        a.caption(_("Por columna"))
        a.dataframe(pd.DataFrame([(c, de or _("no está"), 100 * bien / max(1, n)) for c, de, bien, n in x["columnas"]], columns=["tuya", "app", "ok"]), hide_index=True,
                    column_config={"tuya": _("la tuya"), "app": _("en la app"), "ok": st.column_config.NumberColumn(_("acierto"), format="%.0f %%", width="small")})
        if x["distintas"]:
            b.caption(_("Celdas distintas") + (f" ({_('se muestran {a} de {b}', a=200, b=len(x['distintas']))})" if len(x["distintas"]) > 200 else ""))
            b.dataframe(pd.DataFrame([(f, c, *("" if pd.isna(v) else str(v) for v in (p, q))) for f, c, p, q in x["distintas"][:200]],
                                     columns=[_("fila"), _("columna"), _("tú"), _("app")]), hide_index=True)
        st.caption(_("Cuenta la tabla como está ahora, con lo que hayas corregido. Para medir solo a la app, hazlo antes de corregir."))


def mi_diseno():
    d = s.get("diseno", {})
    return diseno.Diseno(diseno.separar(d.get("factores")), diseno.separar(d.get("medidas")),
                         int(d.get("tratamientos") or 0), int(d.get("repeticiones") or 0), d.get("tipo") or "")


def lo_aprendido():
    """Todo lo que la app recuerda de esta persona, y cómo borrarlo."""
    papeles, nombres, giros = (recuerdos(memoria.ARCHIVO, x) for x in ("papel", "nombre", "giro"))
    papeles, nombres = {x["nombre"]: x["rol"] for x in papeles}, {x["antes"]: x["despues"] for x in nombres}
    giros = len({tuple(x["formatos"]) for x in giros})
    partidas = {x["nombre"]: x["separar"] for x in recuerdos(memoria.ARCHIVO, "separar")}
    if not papeles and not nombres and not giros and not partidas:
        return
    with st.expander(_("Lo que la app aprendió de ti"), icon=ICONO["psychology"]):
        filas = [(n, _(PAPELES[r])) for n, r in papeles.items()] + [(a, _("Se llama «{n}»", n=b)) for a, b in nombres.items()]
        filas += [(n, _("Sus valores se separan en filas")) for n, si in partidas.items() if si]
        if filas:
            st.dataframe(pd.DataFrame(filas, columns=[_("columna"), _("lo que recuerda")]), hide_index=True)
        if giros:
            st.write(_("1 formato de hoja que se gira") if giros == 1 else _("{n} formatos de hoja que se giran", n=giros))
        st.caption(_("Está en esta computadora. Son solo nombres de columnas, nunca tus datos."))
        with st.popover(_("Olvidar todo"), icon=ICONO["delete"]):
            st.write(_("La app vuelve a empezar de cero. Tus archivos no cambian."))
            st.button(_("Sí, olvidar todo"), type="primary", on_click=lambda: cargar_ia().olvidar())


def corregir_nombres(tablas, clave):
    """La persona puede cambiar el nombre de cada columna. Devuelve las tablas y lo que cambió."""
    guardados = s.setdefault("nombres", {})
    unicos = list(dict.fromkeys(str(c) for t in tablas for c in t.columns))
    base = pd.DataFrame({"antes": unicos, "despues": [guardados.get((clave, c), c) for c in unicos]})
    st.write(_("Si un nombre no te gusta, escribe otro."))
    editada = st.data_editor(base, hide_index=True, key=f"nombres|{clave}|{'-'.join(unicos)}|{s.lengua}", disabled=["antes"],
                             column_config={"antes": _("nombre que puso la app"), "despues": _("nombre en tu tabla")})
    cambios = {a: slug(b) for a, b in zip(editada.antes, editada.despues) if str(b or "").strip() and slug(b) != a}
    nuevas = [t.rename(columns=cambios) for t in tablas]
    if not all(t.columns.is_unique for t in nuevas):
        st.error(_("Dos columnas no pueden llamarse igual. Cambia uno de los nombres."))
        return tablas, {}
    return nuevas, cambios


def corregir_columnas(bloques, clave):
    """Tabla para decirle a la app qué es cada columna. Cambia los bloques al momento y devuelve lo que la persona cambió."""
    columnas = {}
    for b in bloques:
        for c in b.columnas:
            columnas.setdefault((slug(c.nombre), bool(c.serie)), []).append(c)
    papeles = {k: _(v) for k, v in PAPELES.items()}
    guardados = s.get("papeles", {})
    propios = [v[0].rol for v in columnas.values()]
    iniciales = [guardados.get((clave, *k), r) for k, r in zip(columnas, propios)]
    propuesta = pd.DataFrame({"columna": [v[0].nombre for v in columnas.values()], "que": [papeles[r] for r in iniciales],
                              "seguridad": [round(100 * v[0].confianza) for v in columnas.values()]})
    st.write(_("Si una columna está mal, cámbiala en «qué es». La tabla se vuelve a ordenar al momento."))
    editada = st.data_editor(
        propuesta, hide_index=True, key=f"roles|{clave}|{s.version}|{s.lengua}", disabled=["columna", "seguridad"],
        column_config={"columna": _("columna"),
                       "que": st.column_config.SelectboxColumn(_("qué es"), options=list(papeles.values()), required=True),
                       "seguridad": st.column_config.ProgressColumn(_("seguridad"), min_value=0, max_value=100, format="%d%%")})
    roles = {v: k for k, v in papeles.items()}
    cambios, ahora = [], {}
    for k, cols, nuevo, propio in zip(columnas, columnas.values(), editada["que"], propios):
        if roles[nuevo] != propio:
            c = cols[0]
            cambios.append({"nombre": c.nombre, "en_serie": bool(c.serie), "numerica": c.numerica, "rol": roles[nuevo]})
            for c in cols:
                c.rol, c.motivo = roles[nuevo], "Corregido por ti"
        ahora[clave, *k] = roles[nuevo]
    s.papeles_ahora = ahora
    return cambios


def pasar_a_filas(tablas, clave, ia, i, propuesta):
    """La persona elige qué columnas de la tabla i son grupos de una misma medida («rojo, verde, azul») y pasan a filas.

    Devuelve las tablas, cómo volver de cada celda nueva a la de antes (o None) y lo que hay que recordar."""
    t = tablas[i]
    opciones = list(map(str, t.columns))
    antes, grupo, valor = ia.filas(opciones)
    caja, guardadas = f"filas|{clave}", s.setdefault("en_filas", {})
    s[caja] = [c for c in (s[caja] if caja in s else guardadas.get(clave, antes)) if c in opciones]
    if propuesta:
        lista = ", ".join(propuesta[:6]) + ("…" if len(propuesta) > 6 else "")
        st.write(_("Estas columnas parecen grupos de una misma medida: {lista}. Para analizarlas conviene una fila por grupo.", lista=lista))
        if s[caja] != propuesta:
            st.button(_("Pasarlas a filas"), icon=ICONO["table_rows"], on_click=lambda: s.update({caja: propuesta}))
    elegidas = guardadas[clave] = st.multiselect(_("Columnas que son grupos de una misma medida"), opciones, key=caja, placeholder=_("Ninguna"))
    elegidas = [c for c in opciones if c in elegidas]
    if len(elegidas) < 2:
        return tablas, None, (opciones, [], "grupo", "valor") if antes else None
    a, b = st.columns(2)
    grupo = slug(a.text_input(_("Cómo se llaman los grupos"), grupo, key=f"grupo|{clave}")) or "grupo"
    valor = slug(b.text_input(_("Cómo se llama la medida"), valor, key=f"valor|{clave}")) or "valor"
    nueva, atras = a_filas(t, elegidas, grupo, valor)
    st.caption(_("De {a} filas pasó a {b}.", a=len(t), b=len(nueva)))
    leccion = (opciones, elegidas, grupo, valor) if (elegidas, grupo, valor) != ia.filas(opciones) else None
    return [nueva if k == i else x for k, x in enumerate(tablas)], atras, leccion


def separar_valores(tablas, clave, ia):
    """La persona elige qué columnas con varios valores por celda pasan a una fila por valor.

    Devuelve las tablas, de qué fila salió cada fila nueva (o None), las columnas separadas y lo que hay que recordar."""
    opciones = list(dict.fromkeys(c for t in tablas for c in con_varios(t.head(5000))))
    if not opciones:
        return tablas, [None] * len(tablas), [], []
    caja, guardadas = f"separar|{clave}", s.setdefault("separadas", {})
    antes = s[caja] if caja in s else guardadas.get(clave, [c for c in opciones if ia.separa(c)])
    s[caja] = [c for c in antes if c in opciones]
    st.write(_("Si una celda tiene varios valores, como «rojo, verde», la app puede hacer una fila para cada uno."))
    elegidas = guardadas[clave] = st.multiselect(_("Columnas que quieres separar en filas"), opciones, key=caja, placeholder=_("Ninguna"))
    lecciones = [(c, c in elegidas) for c in opciones if ia.separa(c) != (c in elegidas)]
    if not elegidas:
        return tablas, [None] * len(tablas), [], lecciones
    pares = [separar(t, elegidas) if set(elegidas) & set(t.columns) else (t, None) for t in tablas]
    st.caption(_("De {a} filas pasó a {b}. Lo demás de cada fila se repite: tenlo en cuenta antes de sumar o promediar.",
                 a=sum(map(len, tablas)), b=sum(len(t) for t, _de in pares)))
    return [t for t, _de in pares], [de for _t, de in pares], elegidas, lecciones


def quitar_repetidas(tablas, origen, clave, sitio):
    """Muestra las filas idénticas y las quita solo si la persona lo pide: dos plantas pueden medir lo mismo."""
    iguales = [t.duplicated(keep=False) for t in tablas]
    if not any(x.any() for x in iguales):
        return tablas, origen, 0
    with sitio.container(key="panel_repetidas"):
        st.html(vista.rotulo(_("Filas repetidas"), "content_copy"))
        for i, (t, x) in enumerate(zip(tablas, iguales), 1):
            if x.any():
                if len(tablas) > 1:
                    st.caption(_("Tabla {n}", n=i))
                ver_ = t[x].sort_values(list(t.columns), key=lambda c: c.astype(str), kind="stable")
                ver_.insert(0, _("fila"), ver_.index + 1)
                st.dataframe(ver_.head(200), hide_index=True, height=min(248, 35 * (min(200, len(ver_)) + 1) + 3))
        st.caption(_("Son idénticas en todas las columnas. Pueden ser una copia por error o dos plantas que midieron igual: tú decides."))
        if not st.checkbox(_("Quitar las copias y dejar una de cada fila"), key=f"repetidas|{clave}"):
            return tablas, origen, 0
    nuevas, de_donde = [], []
    for t, (atras, de) in zip(tablas, origen):
        quedan = [r for r, copia in enumerate(t.duplicated()) if not copia]
        nuevas.append(t.iloc[quedan].reset_index(drop=True))
        de_donde.append((atras, [de[r] if de else r for r in quedan]))
    return nuevas, de_donde, sum(map(len, tablas)) - sum(map(len, nuevas))


def poner_nombres(crudas, ia, d):
    """Nombres recordados y del diseño. Devuelve las tablas, los avisos y los nombres que tenía cada columna."""
    columnas = [list(map(str, t.columns)) for t in crudas]
    recordados = [{c: n for c in cs if (n := ia.nombre(cs, c)) and n not in cs} for cs in columnas]
    tablas, avisos = diseno.nombrar([t.rename(columns=r) for t, r in zip(crudas, recordados)], d)
    tablas = [t if t.columns.is_unique else c for t, c in zip(tablas, crudas)]
    avisos += [motor.aviso("hoja", "revisar", f"La columna «{a}» no tenía nombre: usé «{b}», como la última vez")
               for r in recordados for a, b in r.items() if memoria.GENERICO.fullmatch(a)]
    return tablas, avisos, columnas


def ordenar_sola(original, ia, d, hoja=""):
    """Una hoja que la persona no ha abierto: se ordena igual que las demás, sin preguntar nada."""
    forma = acomodar(original, ia.giro(original))
    bloques, _a = motor.analizar(forma.g, ia, forma.una, hoja)
    if not bloques:
        return []
    diseno.aplicar(bloques, d)
    tablas = poner_nombres(motor.ordenar(bloques)[0], ia, d)[0]
    tablas = [a_filas(t, *ia.filas(list(map(str, t.columns))))[0] for t in tablas]
    return [separar(t, [c for c in con_varios(t.head(5000)) if ia.separa(c)])[0] for t in tablas]


def todas_las_hojas(hojas, ia, d):
    """Ordena el libro entero y lo entrega en un solo Excel, con una pestaña por tabla."""
    with st.container(key="panel_hojas"):
        st.html(vista.rotulo(_("Todas las hojas del archivo"), "layers"))
        if not s.get("todas"):
            st.write(_("Tu archivo tiene {n} hojas. Puedes ordenarlas todas y bajarlas juntas en un solo Excel.", n=len(hojas)))
            st.button(_("Ordenar las {n} hojas", n=len(hojas)), icon=ICONO["layers"], on_click=lambda: s.update(todas=True))
            return
        solas, resumen, listas = s.setdefault("solas", {}), [], {}
        with st.spinner(_("Ordenando las hojas…")):
            for h, (g, _a) in hojas.items():
                if h in s.abiertas:
                    listas[h], estado = s.abiertas[h][0], "La abriste"
                else:
                    if (h, str(d)) not in solas:
                        try:
                            solas[h, str(d)] = ordenar_sola(g, ia, d, h)
                        except Exception:  # una hoja rara no debe impedir bajar las demás: se dice cuál falló
                            solas[h, str(d)] = None
                    listas[h], estado = solas[h, str(d)] or [], "Falta que la abras"
                    if not listas[h]:
                        estado = "No se pudo ordenar" if solas[h, str(d)] is None else "Sin ninguna tabla"
                resumen.append((h, len(listas[h]), sum(map(len, listas[h])), _(estado)))
        st.dataframe(pd.DataFrame(resumen, columns=[_("hoja"), _("tablas"), _("filas"), _("revisión")]), hide_index=True)
        if any(h not in s.abiertas and listas[h] for h in listas):
            st.caption(_("Las hojas que no has abierto se ordenaron solas. Elígelas en «Hoja del archivo» para comprobarlas."))
        choques = contradicciones(listas)
        if choques:
            st.warning(_("Hay datos que no coinciden entre hojas. La app no los cambia: revisa cuál es el correcto."))
            st.dataframe(pd.DataFrame([(f"{x} · {c}", f"{a}: {va}", f"{b}: {vb}") for c, x, a, va, b, vb in choques],
                                      columns=[_("dato"), _("en una hoja"), _("en otra hoja")]), hide_index=True)
        sueltas = [(h, t) for h, ts in listas.items() for t in ts]
        unidas = unir_hojas(listas)
        if len(unidas) < len(sueltas) and st.checkbox(_("Unir las hojas que tienen las mismas columnas"), key="unir",
                                                      help=_("Una columna nueva, «hoja», dice de dónde viene cada fila.")):
            sueltas = unidas
        if sueltas:
            boton_bajar(_("Descargar todas las hojas"), lambda: motor.a_excel([t for _h, t in sueltas], [h for h, _t in sueltas]),
                        f"{s.nombre.rsplit('.', 1)[0]}_ordenado_completo.xlsx", XLSX, [x for _t, x in s.abiertas.values()],
                        icon=ICONO["download"], type="primary")


def ver(original, forma, bloques, crudas, tablas, avisos, clave, origen):
    """Escena de cada tabla y números del archivo que no llegaron a ninguna. Se calcula de nuevo solo si algo cambió."""
    huella = (clave, forma.girada, tuple(c.rol for b in bloques for c in b.columnas), tuple(c for t in tablas for c in t.columns), tuple(map(len, tablas)))
    if s.get("escenas", (None,))[0] != huella:
        quitadas = {forma.sitio(x) for x in motor.quitadas(forma.g, bloques, avisos)} | forma.quitadas
        pasos = forma.recorridos(seguir(forma.g, bloques, crudas, limite=4000))
        for i, (atras, de) in enumerate(origen):
            if atras or de:  # al separar valores o pasar columnas a filas, varias filas nuevas salen de la misma fila
                celdas, cabezas, dobles = pasos[i]
                antes = {}
                for r in range(min(200, len(tablas[i]))):
                    for j in range(len(tablas[i].columns)):
                        x = (de[r] if de else r, j)
                        antes[r, j] = atras(*x) if atras else x
                pasos[i] = ({k: celdas[x] for k, x in antes.items() if x in celdas},
                            {j: cabezas[x[1]] for (r, j), x in antes.items() if r == 0 and x and x[1] in cabezas},
                            {k: dobles[x] for k, x in antes.items() if x in dobles})
        s.escenas = (huella, [escena(original, t, *x, quitadas) for t, x in zip(tablas, pasos)],
                     [motor.celda(*x) for x in motor.perdidos(original, crudas, quitadas)])
    return s.escenas[1:]


def pagina_revisar():
    # Copia del modelo para este archivo: lo que se aprenda al descargar no cambia la tabla que ya está en pantalla
    ia = s.modelo = s.get("modelo") or copy.copy(cargar_ia())
    hojas = leer(s.nombre, s.contenido)
    with st.container(key="resultado"):
        lado, der = st.columns([3, 9])
    izq = lado.container(key="lateral")
    titulo = izq.empty()
    izq.html(vista.nota(s.nombre, "description"))
    nombres = list(hojas)
    hoja = nombres[0]
    if len(nombres) > 1:
        previa = next((i for i, h in enumerate(nombres) if "original" in h.lower()), 0)
        previa = nombres.index(s.hoja) if s.get("hoja") in nombres else previa
        hoja = s.hoja = izq.selectbox(f"{ICONO['layers']} {_('Hoja del archivo')}", nombres, index=previa, on_change=guardar)
    original, avisos = hojas[hoja]
    clave = f"{s.nombre}|{hoja}|{len(s.contenido)}"
    giros = s.setdefault("giros", {})
    forma = acomodar(original, giros.get(clave, ia.giro(original)))
    bloques, a_forma = motor.analizar(forma.g, ia, forma.una, hoja)
    if not bloques:
        titulo.html(vista.texto(_("Esta hoja no tiene ninguna tabla"), _("Elige otra hoja o sube otro archivo."), dibujo="fact_check"))
        izq.button(_("Subir otro archivo"), icon=ICONO["restart_alt"], on_click=de_nuevo)
        return
    # Se dibujan en este orden, aunque se calculen en otro: primero el diagnóstico con su tabla y al final los ajustes
    arriba, datos_, ajustes, medir_, libro = (der.container(key=k) for k in ("arriba", "datos", "ajustes", "medir", "libro"))
    with ajustes:
        pedir_diseno()
        d = mi_diseno()
        lecciones = {"papeles": diseno.aplicar(bloques, d)}
        dudosas = len({slug(c.nombre) for b in bloques for c in b.columnas if c.confianza < 0.6})
        corregir = st.expander(_("Corregir lo que la app entendió") + (
            f" ({_('1 columna dudosa') if dudosas == 1 else _('{n} columnas dudosas', n=dudosas)})" if dudosas else ""), icon=ICONO["tune"])
    with corregir:
        lecciones["papeles"] += corregir_columnas(bloques, clave)
        crudas, a_datos = motor.ordenar(bloques)
        tablas, a_nombres, columnas = poner_nombres(crudas, ia, d)
        puestos = [dict(zip(map(str, t.columns), cs)) for t, cs in zip(tablas, columnas)]
        tablas, cambiados = corregir_nombres(tablas, clave)
        lecciones["nombres"] = [(cs, p[a], b) for cs, p in zip(columnas, puestos) for a, b in cambiados.items() if a in p]
        if forma.girada is not None:
            girar = st.toggle(_("Girar la tabla: las filas pasan a ser columnas"), value=forma.girada, key=f"giro|{clave}")
            if clave in giros:
                lecciones["giro"] = (original, giros[clave])
            if girar != forma.girada:
                giros[clave] = girar
                st.rerun()
    # Si la app cree que una columna trae varios valores por celda, la opción va a la vista; si no, con las demás correcciones
    internos = a_forma + a_datos
    varios = [a for a in internos if "varios valores" in a["detalle"]]
    propuestas = [para_filas(t, ia) for t in tablas]
    cual = next((i for i, x in enumerate(propuestas) if x), diseno.principal(tablas))
    with (arriba.container(key="panel_filas") if propuestas[cual] else corregir):
        if propuestas[cual]:
            st.html(vista.rotulo(_("Columnas que pueden ser filas"), "table_rows"))
        tablas, atras, lecciones["filas"] = pasar_a_filas(tablas, clave, ia, cual, propuestas[cual])
    if atras:
        a_nombres.append(motor.aviso("hoja", "corregido", "Columnas pasadas a filas, porque lo pediste"))
    with (arriba.container(key="panel_valores") if varios else corregir):
        if varios:
            st.html(vista.rotulo(_("Varios valores en una celda"), "call_split"))
        tablas, origen, partidas, lecciones["separar"] = separar_valores(tablas, clave, ia)
    origen = [(atras if i == cual else None, de) for i, de in enumerate(origen)]
    tablas, origen, copias = quitar_repetidas(tablas, origen, clave, arriba)
    if copias:
        a_nombres.append(motor.aviso("hoja", "corregido", f"{copias} filas repetidas quitadas, porque lo pediste"))
    a_nombres += [motor.aviso("hoja", "corregido", f"Valores de «{c}» separados en filas, porque lo pediste") for c in partidas]
    if partidas:
        internos = [a for a in internos if a not in varios]
    avisos = avisos + forma.avisos + forma.traducir(internos) + a_nombres
    revisar = [a for a in avisos if a["tipo"] == "revisar"]
    filas, n = sum(map(len, tablas)), 0
    if len(tablas) > 1:
        n = izq.selectbox(f"{ICONO['table_rows']} {_('Tabla encontrada')}", range(len(tablas)),
                          format_func=lambda i: f"{_('Tabla {n}', n=i + 1)}: {', '.join(map(str, tablas[i].columns[:3]))}")
    irregular = len(tablas) > 1 or sum(str(c).startswith(("columna_", "variable_")) for t in tablas for c in t.columns) > 2
    frases = []
    if revisar:
        frases.append(_("Hay 1 punto por revisar más abajo.") if len(revisar) == 1 else _("Hay {n} puntos por revisar más abajo.", n=len(revisar)))
    titulo.html(vista.texto(_("1 fila ordenada") if filas == 1 else _("{n} filas ordenadas", n=filas), *frases, dibujo="fact_check"))
    if irregular:
        izq.warning(_("Esta hoja es muy irregular y puede haber quedado mal. Compárala con el original antes de usarla."))
    descargas = izq.container(key="panel_bajar")
    izq.button(_("Subir otro archivo"), icon=ICONO["restart_alt"], on_click=de_nuevo, key="otro")
    escenas, perdidos = ver(original, forma, bloques, crudas, tablas, internos, clave, origen)
    with datos_:
        ordenada, recorrido = st.tabs([f"{ICONO['table_rows']} {_('Tabla ordenada')}", f"{ICONO['route']} {_('Antes y después')}"])
    with recorrido:
        vista.tablero(escenas[n], f"tablero{n}", s.lengua)
        st.caption(_("Mueve la barra para ver de dónde salió cada dato."))
        vistas = escenas[n]["despues"]["filas"]
        if len(tablas[n]) > vistas:
            st.caption(_("Se muestran {a} de {b} filas. La tabla completa está en «Tabla ordenada».", a=vistas, b=len(tablas[n])))
        with st.expander(_("Ver tu archivo completo"), icon=ICONO["grid_on"]):
            hoja_original = pd.DataFrame(original, columns=[motor.letra(c) for c in range(len(original[0]))], index=range(1, len(original) + 1))
            st.dataframe(hoja_original.astype(object).where(hoja_original.notna(), None).map(lambda v: None if v is None else str(v)), placeholder="")
            st.caption(_("Así está tu archivo. Aquí no cambia nada."))
    finales, s.editadas_ahora, sitios = [], {}, []
    with ordenada:
        for i, t in enumerate(tablas, 1):
            sitios.append(st.container(key=f"panel_control{i}"))  # el diagnóstico va encima, pero cuenta lo que se escriba en la tabla
            huella = f"{clave}|{i}|" + "-".join(map(str, t.columns)) + str(len(t))
            final = st.data_editor(s.get("editadas", {}).get(huella, t), hide_index=True, placeholder=_("falta"), key=f"tabla|{huella}",
                                   height=min(458, 35 * (len(t) + 1) + 3))
            finales.append(final)
            s.editadas_ahora[huella] = final
        st.caption(_("Puedes escribir en cualquier celda para corregirla."))
        if revisar:
            with st.container(key="panel_revisar"):
                st.html(vista.rotulo(_("Por revisar"), "flag") + vista.avisos([(_(a["celda"]), _(a["detalle"])) for a in revisar]))
                if len(revisar) > 200:
                    st.caption(_("Se muestran {a} de {b}. Todos están en el informe de cambios.", a=200, b=len(revisar)))
    for i, (t, sitio) in enumerate(zip(finales, sitios)):
        pruebas, frases = motor.comprobar(t), []
        if i == diseno.principal(finales):
            lista = ", ".join(perdidos[:8]) + ("…" if len(perdidos) > 8 else "")
            pruebas.append(("Todos los números de tu hoja están en la tabla", not perdidos, f"{len(perdidos)} sin incluir: {lista}" if perdidos else ""))
            pruebas += diseno.comprobar(t, d, [c for x in finales for c in x.columns])
            frases = frases_diseno(t, ia, d.tipo)
        antes = {cambiados.get(a, a): b for a, b in puestos[i].items()} if i < len(puestos) else {}
        columnas_ = entendido(t, bloques, antes)
        bien = not revisar and all(ok for _x, ok, _y in pruebas) and not any(x[3] for x in columnas_)
        with sitio:
            st.html(vista.diagnostico(
                _("Diagnóstico de la tabla {n}", n=i + 1) if len(finales) > 1 else _("Diagnóstico"),
                _("Lista para analizar") if bien else _("Revísala antes de usarla"), bien,
                _("Qué entendió de cada columna y con qué seguridad"), columnas_, _("Diseño del ensayo"), frases,
                _("Comprobación"), [(_(x), ok, _(y)) for x, ok, y in pruebas],
                _("1 comprobación bien") if sum(x[1] for x in pruebas) == 1 else _("{n} comprobaciones bien", n=sum(x[1] for x in pruebas)), _("Cumple"), _("Revisa"), _("dudosa")))
            if any(x[3] for x in columnas_):
                st.caption(_("Las columnas dudosas se cambian abajo, en «Corregir lo que la app entendió»."))
    with medir_:
        medir_acierto(finales, clave)
    with libro:
        s.setdefault("abiertas", {})[hoja] = (finales, lecciones)
        if len(nombres) > 1:
            todas_las_hojas(hojas, ia, d)
        st.write(_("Para analizarla en Yupana, sube la copia a Google Sheets y pega allí su enlace."))
    s.finales, s.avisos = finales, avisos
    descargar(descargas, lecciones)


def bajar(archivo, lecciones):
    """El archivo se arma al pulsar el botón, con lo que la persona haya corregido. Al descargar, la app aprende de eso."""
    maestra, permiso = cargar_ia(), s.get("recordar", s.get("permiso", True))

    def armar():
        listo = archivo()
        for x in lecciones if permiso else ():
            if any(x.values()):
                try:
                    maestra.aprender(**x)
                except OSError:  # sin permiso para escribir: la descarga no debe fallar por eso
                    pass
        return listo
    return armar


def boton_bajar(texto, archivo, nombre, tipo, lecciones=(), **k):
    """En la página web el archivo va ya hecho, porque allí no se puede armar al pulsar; aprender sigue siendo al descargar."""
    if vista.WEB:
        st.download_button(texto, archivo(), nombre, tipo, on_click=bajar(lambda: None, lecciones), **k)
    else:
        st.download_button(texto, bajar(archivo, lecciones), nombre, tipo, on_click="ignore", **k)


def descargar(sitio, lecciones):
    raiz = s.nombre.rsplit(".", 1)[0]
    finales, avisos = s.finales, [{**a, "detalle": _(a["detalle"])} for a in s.avisos]
    ancho = {"width": "stretch"}
    with sitio:
        st.html(vista.rotulo(_("Descarga tu copia"), "download"))
        boton_bajar(_("Descargar Excel"), lambda: motor.a_excel(finales), f"{raiz}_ordenado.xlsx", XLSX, [lecciones],
                    icon=ICONO["download"], type="primary", **ancho)
        if len(finales) == 1:
            boton_bajar(_("Descargar CSV"), lambda: finales[0].to_csv(index=False).encode("utf-8-sig"),
                        f"{raiz}_ordenado.csv", "text/csv", [lecciones], icon=ICONO["csv"], **ancho)
        boton_bajar(_("Descargar informe de cambios"), lambda: motor.informe(finales, avisos), f"{raiz}_informe.xlsx", XLSX,
                    icon=ICONO["description"], **ancho)
        if any(any(x.values()) for _t, x in (s.abiertas.values() if s.get("todas") else [(0, lecciones)])):
            s.permiso = st.checkbox(_("Recordar mis correcciones para otros archivos"), value=s.get("permiso", True), key="recordar",
                                    help=_("Al descargar se guardan en esta computadora. Son solo nombres de columnas, nunca tus datos."))


if s.paso == 3 and "contenido" not in s:
    s.paso = 1
st.html(vista.estilo(_))
navegacion()
{1: pagina_inicio, 2: pagina_subir, 3: pagina_revisar}[s.paso]()
st.html(vista.pie())
precalentar()
