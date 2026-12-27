"""Piezas visuales de la app: estilo, encabezado, tabla que se ordena y pie."""
import json
import sys
from functools import cache
from html import escape
from pathlib import Path
from urllib.parse import quote

from . import idioma, motor
from .forma import acomodar
from .recorrido import escena, seguir

AQUI = Path(__file__).parent
WEB = sys.platform == "emscripten"  # la página web: todo corre en el navegador, sin servidor ni hilos
ESTATICO = "static" if WEB else "app/static"
MUESTRA = AQUI / "muestra.json"
EJEMPLO = """Altura de planta;;;;
Tratamiento;Bloque;R1;R2;Promedio
Testigo;1;13,4;14,2;13,8
;2;18,2;1 9;18,6
Compost;1;24,8;29,4;27,1
;2;23,8;24,4;24,1
;;;;
Hojas por planta;;;;
Tratamiento;Bloque;R1;R2;Promedio
Testigo;1;11;12;11,5
;2;9;7;8
Compost;1;8;6;7
;2;5;4;4,5
""".encode()
HERRAMIENTAS = [
    ("Tarpuy", "tarpuy", "https://inkaverse-tarpuy.share.connect.posit.cloud/"),
    ("Yupana", "yupana", "https://inkaverse-yupana.share.connect.posit.cloud/"),
    ("inti", "inti", "https://inkaverse.com/"),
    ("Quipu", "quipu", "https://vyxugo.github.io/QuipuDocs/"),
    ("huito", "huito", "https://huito.inkaverse.com/"),
    ("Tocapu", "tocapu", "https://tocapu.inkaverse.com/"),
    ("GerminaR", "germinar", "https://germinar.inkaverse.com/"),
    ("Panpa", "panpa", "https://eoct-234.github.io/Panpa/"),
    ("Orisemia", "orisemia", "https://flozanoisla.github.io/orisemia/"),
]

ESTILO = """<style>
:root {--hoja:#3d6b1f; --hoja-2:#2c5015; --tinta:#23291d; --gris:#5f6856; --linea:#e3e7da; --aji:#b52d1c; --papel:#f8f9f4; --suave:#f1f4ea; --foco:#a06800; --amarillo:#f4d020;
  /* Colores del campo: maíz, quinua, flor de papa y tierra, cada uno con su tono claro */
  --maiz:#946000; --quinua:#a3305f; --papa:#6e4a8c; --tierra:#8a4b1f; --maiz-c:#fdf6e3; --quinua-c:#fbf0f4; --papa-c:#f5f1f8; --tierra-c:#faf2ec; --hoja-c:#eff5e9;
  /* Una letra delgada para los títulos; el texto usa la del tema */
  --titulo:"Candara Light", Candara, Optima, "Segoe UI Light", "Segoe UI", sans-serif;
  --lado:max(clamp(18px, 4vw, 56px), calc((100vw - 1280px) / 2))}
.stAppHeader {display:none}
/* La misma familia en toda la app; dentro de las tablas sigue la del tema, que alinea mejor los números */
.stApp :is(p, li, dt, dd, label, input, textarea, button, summary, .pie a) {font-family:Candara, Optima, "Segoe UI", sans-serif; font-variant-numeric:lining-nums}
.stApp .stHtml dd {font-family:var(--titulo)}
.stApp {background:#fff}
.stHtml h1, .stHtml h2, .stHtml dd {font-variant-numeric:lining-nums !important}
.stMain {overflow-x:hidden}
.stMainBlockContainer {max-width:none; padding:0 var(--lado)}
.ico {font-family:"Material Symbols Rounded"; font-weight:300; font-style:normal; font-size:1.25em; line-height:1; display:inline-block; width:1em; height:1em; overflow:hidden; white-space:nowrap; flex:none; color:var(--hoja); font-feature-settings:"liga"; user-select:none}

/* Barra: lo único de color fuerte. Va de esquina a esquina y se queda arriba al bajar; las páginas son puntos de un tallo que se llena al avanzar */
:has(> .st-key-nav):not(.stVerticalBlock) {position:sticky; top:0; z-index:90}
.st-key-nav {margin:0 calc(-1 * var(--lado)); width:calc(100% + 2 * var(--lado)) !important; max-width:none !important; padding:0 var(--lado); min-height:68px; gap:0 20px; background:rgba(38,71,17,.9); backdrop-filter:blur(14px) saturate(1.3); box-shadow:0 14px 34px -16px rgba(20,38,10,.7), inset 0 -1px 0 rgba(255,255,255,.14); flex-wrap:nowrap}
.st-key-nav > * {width:auto !important; flex:none}
.stHtml .nombre {display:flex; align-items:center; gap:12px; font:300 28px/1.2 var(--titulo); color:#fff}
.stHtml .nombre img {width:36px; height:42px}
.st-key-nav > :has(.st-key-paginas), .st-key-nav > .st-key-paginas {flex:1 1 auto}
.st-key-paginas {gap:0 !important; align-items:center; justify-content:center; flex-wrap:nowrap}
.st-key-paginas > * {width:auto !important; flex:none}
.st-key-paginas > * + * {position:relative; padding-left:clamp(28px, 6vw, 92px)}
.st-key-paginas > * + *::before {content:""; position:absolute; left:4px; right:calc(100% - clamp(28px, 6vw, 92px) + 4px); top:50%; height:2px; border-radius:2px; background:#5b7d43}
.st-key-paginas .stButton button {min-height:52px; padding:0 8px; border:0; border-radius:99px; background:none; color:#dfe8d5; box-shadow:none}
.st-key-paginas .stButton button p {font-size:18px; font-weight:400; padding-left:10px}
.st-key-paginas .stButton [data-testid=stIconMaterial] {display:grid; place-items:center; box-sizing:border-box; width:38px; min-width:38px; height:38px; max-width:none; flex:none; font-size:20px; border-radius:50%; box-shadow:inset 0 0 0 1.5px #7d9c66; transition:background-color .2s, box-shadow .2s}
.st-key-paginas .stButton button:hover:not(:disabled) {background:none; color:#fff} .st-key-paginas .stButton button:hover:not(:disabled) [data-testid=stIconMaterial] {background:#46702a}
.st-key-paginas .stButton button:disabled {color:#a5ba93; background:none; cursor:not-allowed} .st-key-paginas .stButton button:disabled [data-testid=stIconMaterial] {box-shadow:inset 0 0 0 1.5px #55753e}
.st-key-paginas [class*=st-key-hecha] [data-testid=stIconMaterial] {background:#46702a; box-shadow:none}
.st-key-paginas [class*=st-key-aqui] .stButton button {color:#fff}
.st-key-paginas [class*=st-key-aqui] [data-testid=stIconMaterial], .st-key-paginas [class*=st-key-aqui] .stButton button:hover:not(:disabled) [data-testid=stIconMaterial] {background:var(--amarillo); color:var(--hoja-2); box-shadow:0 0 0 5px rgba(244,208,32,.2), 0 0 22px rgba(244,208,32,.55); animation:brota .45s cubic-bezier(.2,1.5,.4,1)}
.st-key-paginas > :is([class*=st-key-aqui], [class*=st-key-hecha], :has([class*=st-key-aqui]), :has([class*=st-key-hecha]))::before {background:var(--amarillo)}
@keyframes brota {from {transform:scale(.5)}}
.st-key-lenguas {gap:0 !important; padding:3px; border-radius:99px; background:#24430f}
.st-key-lenguas .stButton button {min-height:34px; min-width:40px; padding:0; border:0; border-radius:99px; background:none; color:#b9caa9}
.st-key-lenguas .stButton button p {font-size:15px; font-weight:400}
.st-key-lenguas .stButton button:hover {background:none; color:#fff}
.st-key-lenguas [class*=st-key-habla] .stButton button {background:#fff; color:var(--hoja-2)}
.stHtml .git {display:block; width:22px; height:22px; opacity:.85}
.st-key-nav button:focus-visible {outline-color:#fff !important; outline-offset:-2px}

/* Títulos: letra delgada, siempre a la izquierda */
.stHtml .texto h1 {font:300 clamp(42px, 4.6vw, 66px)/1.04 var(--titulo); letter-spacing:-.022em; color:var(--hoja-2); margin:0 0 20px; padding:0; text-wrap:balance}
.stHtml .texto h1 .ico {display:block; font-size:32px; margin:0 0 18px; letter-spacing:0}
.stHtml .texto p {font-size:20px; line-height:1.6; max-width:30em; margin:0 0 4px; color:var(--gris); text-wrap:pretty}
.stHtml h2.rotulo {display:flex; align-items:center; gap:10px; font:300 28px/1.2 var(--titulo); letter-spacing:-.008em; margin:0; padding:0; color:var(--hoja-2)}
.stHtml h2.rotulo .ico {font-size:23px}
.stHtml .nota {display:flex; gap:9px; align-items:flex-start; margin:2px 0 0; font-size:17px; line-height:1.45; color:var(--gris); overflow-wrap:anywhere}
.st-key-resultado {padding-top:clamp(32px, 4.4vw, 64px)}

/* Sin esto, el espacio entre columnas las manda una debajo de otra */
:is(.st-key-entrada, .st-key-resultado) > div > [data-testid=stHorizontalBlock], :is(.st-key-entrada, .st-key-resultado) > [data-testid=stHorizontalBlock] {flex-wrap:nowrap}
:is(.st-key-entrada, .st-key-resultado) [data-testid=stColumn] {min-width:0}

/* Portada: el campo visto desde arriba, con una malla de hoja de cálculo que lo recorre como un escáner */
.st-key-frente {position:relative; margin:-84px calc(-1 * var(--lado)) 0; padding:clamp(150px, 17vh, 190px) var(--lado) clamp(150px, 24vh, 250px); width:calc(100% + 2 * var(--lado)) !important; max-width:none !important; min-height:min(800px, 92vh); overflow:hidden; background:#33431f}
.st-key-frente > :has(.campo), .st-key-frente .stHtml:has(.campo) {position:absolute; inset:0; width:100% !important; height:100%}
.stHtml .campo {position:absolute; inset:0; overflow:hidden}
.stHtml .campo img {position:absolute; inset:0; width:100%; height:100%; object-fit:cover; object-position:50% 100%}
.stHtml .campo::after {content:""; position:absolute; inset:0; background:linear-gradient(90deg, rgba(22,38,12,.62), transparent 58%), linear-gradient(180deg, rgba(22,38,12,.86) 0%, rgba(22,38,12,.66) 38%, rgba(22,38,12,.12) 74%, transparent)}
.stHtml .malla {position:absolute; z-index:1; left:-60%; right:-60%; top:52%; height:150%; transform-origin:50% 0; transform:perspective(520px) rotateX(58deg);
  background:linear-gradient(rgba(255,255,255,.5) 1px, transparent 1px) 0 0 / 110px 74px, linear-gradient(90deg, rgba(255,255,255,.5) 1px, transparent 1px) 50% 0 / 110px 74px;
  -webkit-mask:linear-gradient(180deg, transparent, #000 22%); mask:linear-gradient(180deg, transparent, #000 22%)}
.stHtml .malla i {position:absolute; width:109px; height:73px; background:rgba(244,208,32,.5); animation:celda 9s infinite both}
.stHtml .escaner {position:absolute; inset:0; animation:escaner 9s infinite cubic-bezier(.45,.05,.35,1) both; background:linear-gradient(180deg, transparent, rgba(244,208,32,.16) 92%, rgba(255,236,130,.95) 99.2%, transparent) 0 0 / 100% 190px no-repeat}
@keyframes escaner {0% {transform:translateY(-190px); opacity:0} 8% {opacity:1} 55% {opacity:1} 62%, 100% {transform:translateY(100%); opacity:0}}
@keyframes celda {0%, 6% {opacity:0} 14% {opacity:1} 70% {opacity:.55} 92%, 100% {opacity:0}}
.st-key-portada {position:relative; z-index:2}
.st-key-portada .texto h1 {font-size:clamp(48px, 6.6vw, 96px); max-width:11em; color:#fff} .st-key-portada .texto h1 .ico {color:var(--amarillo)}
.st-key-portada .texto p, .st-key-portada .nota {color:#eef3e6} .st-key-portada .nota .ico {color:var(--amarillo)}
.stHtml .significado {display:flex; flex-wrap:wrap; align-items:baseline; gap:2px 14px; margin:0 0 22px; padding-left:16px; border-left:2px solid var(--amarillo); font-size:21px; line-height:1.35; color:#fff}
.stHtml .significado b {font:300 30px/1.2 var(--titulo); color:var(--amarillo)}
.st-key-botones {gap:12px !important; padding:14px 0 6px}
.st-key-botones .stButton button[kind=primary], .st-key-botones .stButton button[kind=primary]:hover {background:var(--amarillo); border-color:var(--amarillo); color:#22380f} .st-key-botones .stButton button[kind=primary]:hover {box-shadow:0 0 0 6px rgba(244,208,32,.25)}
.st-key-botones .stButton button:not([kind=primary]) {background:rgba(255,255,255,.1); border-color:rgba(255,255,255,.6); color:#fff; backdrop-filter:blur(8px)} .st-key-botones .stButton button:not([kind=primary]):hover {background:rgba(255,255,255,.22); color:#fff}
.st-key-escenario {max-width:1000px; margin:clamp(44px, 6vw, 84px) auto 0}
.st-key-arreglos {position:relative; margin:clamp(56px, 7vw, 100px) calc(-1 * var(--lado)) 0; padding:clamp(56px, 7vw, 96px) var(--lado); width:calc(100% + 2 * var(--lado)) !important; max-width:none !important; overflow:hidden; background:#33431f}
.st-key-arreglos > :has(.fondo), .st-key-arreglos .stHtml:has(.fondo) {position:absolute; inset:0; width:100% !important; height:100%}
/* La foto ocupa solo la franja de arriba, para que se vean los microscopios; debajo se funde con el verde */
.st-key-arreglos .stHtml .fondo img {height:max(47vw, 400px); -webkit-mask:linear-gradient(#000 62%, transparent); mask:linear-gradient(#000 62%, transparent)}
.st-key-arreglos .stHtml .fondo::after {background:linear-gradient(180deg, rgba(22,38,12,.72), rgba(22,38,12,.1) 260px)}
.st-key-arreglos > :has(.arreglos-caja) {position:relative; z-index:2}
.stMainBlockContainer:has(.st-key-arreglos) .stHtml .pie {margin-top:0; border:0}

/* Subir: el campo de fondo, como en la portada, y el archivo en un panel blanco */
.st-key-entrada {position:relative; margin:-84px calc(-1 * var(--lado)) 0; padding:clamp(150px, 18vh, 190px) var(--lado) clamp(56px, 9vh, 96px); width:calc(100% + 2 * var(--lado)) !important; max-width:none !important; min-height:min(760px, 90vh); overflow:hidden; background:#33431f}
.st-key-entrada > :has(.fondo), .st-key-entrada .stHtml:has(.fondo) {position:absolute; inset:0; width:100% !important; height:100%}
.stHtml .fondo {position:absolute; inset:0} .stHtml .fondo img {position:absolute; inset:0; width:100%; height:100%; object-fit:cover}
.stHtml .fondo::after {content:""; position:absolute; inset:0; background:linear-gradient(90deg, rgba(22,38,12,.84), rgba(22,38,12,.6) 46%, rgba(22,38,12,.12)), linear-gradient(180deg, rgba(22,38,12,.6), transparent 40%)}
.st-key-entrada > div > [data-testid=stHorizontalBlock], .st-key-entrada > [data-testid=stHorizontalBlock] {position:relative; z-index:2; gap:clamp(40px, 6vw, 96px); align-items:center}
.st-key-consejos .texto h1 {color:#fff; font-size:clamp(46px, 5.4vw, 80px)} .st-key-consejos .consejos {margin:0} .stHtml .consejos li {color:#eef3e6} .stHtml .consejos .ico {color:var(--amarillo)}
.st-key-caja {padding:24px 24px 14px; border-radius:22px; background:#fff; box-shadow:0 30px 70px -30px rgba(10,22,4,.75), 0 0 0 6px rgba(255,255,255,.16)}
.st-key-ejemplo {justify-content:center; margin:0} .st-key-ejemplo .stButton button {background:none; border-color:transparent}
.st-key-extras {max-width:820px; margin:44px auto 0}

/* Revisa: el lateral con el resultado y las descargas acompaña mientras se baja por la tabla */
.st-key-resultado > div > [data-testid=stHorizontalBlock], .st-key-resultado > [data-testid=stHorizontalBlock] {gap:clamp(36px, 4.4vw, 68px)}
.st-key-lateral .texto h1 {font-size:clamp(40px, 3.7vw, 54px); margin-bottom:12px} .st-key-lateral .texto p {font-size:18px}
.st-key-panel_bajar {gap:8px; margin:12px 0 4px; padding-top:22px; border-top:1px solid var(--linea)} .st-key-panel_bajar h2.rotulo {font-size:23px; margin-bottom:6px} .st-key-panel_bajar h2.rotulo .ico {display:none}
.st-key-panel_bajar .stDownloadButton button[kind=primary] {min-height:52px}
.st-key-panel_bajar .stDownloadButton button:not([kind=primary]), .st-key-otro .stButton button {border-color:transparent; background:none; min-height:40px; padding-inline:12px; justify-content:flex-start}
.st-key-panel_bajar .stDownloadButton button:not([kind=primary]):hover, .st-key-otro .stButton button:hover {background:var(--suave)}
.st-key-panel_bajar .stDownloadButton button:not([kind=primary]) > div, .st-key-otro .stButton button > div {justify-content:flex-start; text-align:left}
.st-key-otro {width:100% !important; border-top:1px solid var(--linea); padding-top:12px}
.st-key-medir [data-testid=stFileUploaderDropzone] {min-height:150px; height:auto} .stHtml .acierto {display:flex; align-items:center; gap:18px; margin:8px 0} .stHtml .acierto b {font-family:var(--titulo); font-weight:300; font-size:52px; line-height:1; color:var(--hoja)}
.stHtml .acierto p {margin:0; font-size:18px} .stHtml .acierto span {display:block; font-size:16px; color:var(--gris)} .stHtml .acierto-nota {margin:4px 0; font-size:16.5px}
.stHtml .diagnostico header {display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:4px 24px} .stHtml .diagnostico h2.rotulo {margin:0}
.stHtml .diagnostico header p {display:flex; align-items:center; gap:9px; margin:0; font-size:18px} .stHtml .diagnostico .bien {color:var(--hoja)} .stHtml .diagnostico .ojo, .stHtml .diagnostico .ojo .ico {color:var(--aji)}
.stHtml .diagnostico h3 {margin:20px 0 8px; padding:0; font-family:inherit; font-size:16px; font-weight:400; color:var(--gris)}
.stHtml .entendido {list-style:none; margin:0; padding:0; display:flex; flex-wrap:wrap; gap:8px; max-height:236px; overflow:auto; scrollbar-width:thin}
.stHtml .entendido li {margin:0; padding:8px 14px; border:1px solid var(--linea); border-radius:14px; display:grid; grid-template-columns:auto auto; gap:0 14px; font-size:15.5px; line-height:1.35}
.stHtml .entendido b {grid-column:1/-1; font-weight:600; overflow-wrap:anywhere} .stHtml .entendido span {color:var(--gris)} .stHtml .entendido em {font-style:normal; color:var(--hoja); text-align:right}
.stHtml .entendido .duda {border-color:var(--aji)} .stHtml .entendido .duda em {color:var(--aji)}
.stHtml .diagnostico .dos {display:grid; grid-template-columns:repeat(auto-fit, minmax(290px, 1fr)); gap:0 48px} .stHtml .diagnostico .dos p {margin:0 0 8px; font-size:17px; line-height:1.45; text-wrap:pretty}
.stHtml .diagnostico .control {margin:0; font-size:17px} .stHtml .diagnostico .control li {padding:7px 0; border:0} .stHtml .diagnostico summary {cursor:pointer; padding:7px 0; font-size:17px; color:var(--hoja)}
.st-key-panel_revisar {margin-top:22px}
[class*=st-key-panel_control] {margin-bottom:10px} .stElementContainer ~ [class*=st-key-panel_control], .stLayoutWrapper ~ .stLayoutWrapper > [class*=st-key-panel_control] {margin-top:34px}
.st-key-panel_valores, .st-key-panel_repetidas, .st-key-panel_hojas {padding-bottom:26px; margin-bottom:20px; border-bottom:1px solid var(--linea)} .st-key-panel_hojas {margin-top:32px}
.st-key-ajustes {margin-top:30px}


/* Un poco de color: cada página, consejo y arreglo tiene su tono */
.st-key-consejos .texto h1 .ico {color:var(--amarillo)} .st-key-lateral .texto h1 .ico {color:var(--quinua)}
.st-key-panel_revisar h2.rotulo .ico, .st-key-panel_revisar .avisos b {color:var(--aji)} .st-key-panel_valores h2.rotulo .ico {color:var(--maiz)} .st-key-panel_hojas h2.rotulo .ico {color:var(--papa)}
.st-key-ejemplo [data-testid=stIconMaterial] {color:var(--tierra)}
.stTabs [data-baseweb=tab]:nth-of-type(2) [data-testid=stIconMaterial] {color:var(--quinua)} .stTabs [data-baseweb=tab]:nth-of-type(3) [data-testid=stIconMaterial] {color:var(--maiz)}

[data-testid=stExpander] details {background:none; border:0; border-top:1px solid var(--linea); border-radius:0}
[data-testid=stExpander] summary {min-height:60px; padding-inline:2px; border-radius:0; background:none} [data-testid=stExpander] summary p {font-size:19px; font-weight:400}
[data-testid=stExpander] summary:hover {color:var(--hoja)}
[data-testid=stExpander] summary [data-testid=stIconMaterial]:not(:first-child) {color:var(--hoja)}
[data-testid=stCaptionContainer], [data-testid=stCaptionContainer] p {color:var(--gris) !important; opacity:1; font-size:16.5px}
.stTabs [data-baseweb=tab] {min-height:46px} .stTabs [data-baseweb=tab] p {font-size:18px} .stTabs [data-baseweb=tab-list] {gap:28px} .stTabs [data-baseweb=tab-panel] {padding-top:24px}

.stHtml .control, .stHtml .avisos, .stHtml .consejos {list-style:none; margin:14px 0 0; padding:0; font-size:17.5px; line-height:1.45}
.stHtml .control li, .stHtml .avisos li {margin:0; padding:11px 0; border-bottom:1px solid var(--linea); display:flex; gap:14px; align-items:baseline} .stHtml .control li:last-child, .stHtml .avisos li:last-child {border:0}
.stHtml .control li {align-items:flex-start} .stHtml .control .ico {font-size:22px; margin-top:1px}
.stHtml .control .falta .ico {color:var(--aji)} .stHtml .control .falta span:last-child {font-weight:600}
.stHtml .oculto {position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap}
.stHtml .avisos {max-height:640px; overflow:auto; padding-right:6px; scrollbar-width:thin}
.stHtml .avisos b {flex:none; min-width:46px; font-weight:600; font-size:15px; color:var(--hoja)}
.stHtml .avisos span {min-width:0; overflow-wrap:anywhere}
.stHtml .consejos li {margin:0; padding:13px 0; display:grid; grid-template-columns:auto 1fr; gap:14px; text-wrap:pretty} .stHtml .consejos .ico {font-size:22px; margin-top:1px}

/* Los arreglos, en tarjetas sobre la foto: un pedazo de hoja antes y después, qué encuentra y qué hace */
.stHtml .arreglos-caja h2.rotulo {font-size:clamp(38px, 4.2vw, 60px); line-height:1.08; color:#fff; margin:0 0 clamp(170px, 19vw, 300px)}
.stHtml .arreglos {margin:0; padding:0; font-size:16px; line-height:1.45; display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:22px}
.stHtml .arreglos > div {margin:0; padding:20px 20px 24px; border-radius:18px; background:#fff; box-shadow:0 26px 50px -30px rgba(10,22,4,.8); display:grid; grid-template-rows:186px auto 1fr; align-items:center}
.stHtml .arreglos dt {margin:14px 0 4px; font-weight:400; font-size:17px; line-height:1.35; color:var(--gris); text-wrap:balance} .stHtml .arreglos dd {margin:0; align-self:start; font:300 25px/1.2 var(--titulo); text-wrap:balance}
.stHtml .paso {display:grid; grid-template-columns:1fr 20px 1fr; gap:8px; align-items:center}
.stHtml .paso > .ico {font-size:20px; justify-self:center; color:var(--tono)}
.stHtml .arreglos dd {color:var(--tono)} .stHtml .arreglos > div {--tono:var(--hoja); --claro:var(--hoja-c)}
.stHtml .arreglos > div:nth-child(2) {--tono:var(--maiz); --claro:var(--maiz-c)} .stHtml .arreglos > div:nth-child(3) {--tono:var(--papa); --claro:var(--papa-c)}
.stHtml .arreglos > div:nth-child(4) {--tono:var(--tierra); --claro:var(--tierra-c)} .stHtml .arreglos > div:nth-child(5) {--tono:var(--quinua); --claro:var(--quinua-c)} .stHtml .arreglos > div:nth-child(6) {--tono:var(--aji); --claro:#fbe9e6}
/* Antes: apagado, con el problema marcado. Después: encabezado de color lleno y columnas teñidas */
.stHtml .mini {display:grid; gap:1px; border-radius:8px; overflow:hidden; font-size:13px; line-height:1; --raya:#dfe3d6; background:var(--raya); border:1px solid var(--raya)}
.stHtml .mini i {font-style:normal; min-height:32px; padding:0 8px; display:flex; align-items:center; background:#fff; white-space:nowrap; overflow:hidden; color:var(--tinta)}
.stHtml .antes i {background:#fafaf7; color:var(--gris)} .stHtml .antes .h {background:#eceee6; font-weight:600}
.stHtml .antes .t, .stHtml .antes .v {background:color-mix(in srgb, var(--tono) 16%, #fff); color:var(--tono); font-weight:600}
.stHtml .antes .x {background:repeating-linear-gradient(135deg, color-mix(in srgb, var(--tono) 16%, #fff) 0 1px, #fff 1px 6px)}
.stHtml .antes .q {background:color-mix(in srgb, var(--tono) 9%, #fff); color:var(--tono); text-decoration:line-through 1px}
.stHtml .despues {--raya:color-mix(in srgb, var(--tono) 22%, #fff); box-shadow:0 12px 24px -18px var(--tono)}
.stHtml .despues .h {background:var(--tono); color:#fff; font-weight:600} .stHtml .despues .v {background:color-mix(in srgb, var(--tono) 17%, #fff); font-weight:600} .stHtml .despues .m {background:color-mix(in srgb, var(--tono) 6%, #fff)}
.stHtml .mini .d {background:var(--aji); color:#fff; font-weight:600}

/* Botones y casillas */
.stButton button, .stDownloadButton button, [data-testid=stPopover] button {min-height:46px; padding-inline:22px; border-radius:99px; border:1px solid #b9c7a9; color:var(--hoja-2); background:#fff; transition:background-color .15s, border-color .15s}
.stButton button p, .stDownloadButton button p, [data-testid=stPopover] button p {font-size:18px; font-weight:400}
.stButton button:hover, .stDownloadButton button:hover, [data-testid=stPopover] button:hover {background:var(--suave); border-color:var(--hoja); color:var(--hoja-2)}
.stButton button[kind=primary], .stDownloadButton button[kind=primary] {background:var(--hoja); border-color:var(--hoja); color:#fff}
.stButton button[kind=primary]:hover, .stDownloadButton button[kind=primary]:hover {background:var(--hoja-2); border-color:var(--hoja-2); color:#fff}
.st-key-botones .stButton button {min-height:52px; padding-inline:26px}
button:focus-visible, a:focus-visible, summary:focus-visible, .avisos:focus-visible {outline:2px solid var(--foco) !important; outline-offset:2px}
.stTextInput label p, .stNumberInput label p, .stSelectbox label p, .stMultiSelect label p {font-size:15px; color:var(--gris)}
.stTextInput label [data-testid=stIconMaterial], .stNumberInput label [data-testid=stIconMaterial], .stSelectbox label [data-testid=stIconMaterial], .stMultiSelect label [data-testid=stIconMaterial], .stTabs [data-testid=stIconMaterial] {color:var(--hoja)}
.stTextInput [data-baseweb=input], .stTextInput [data-baseweb=base-input], .stNumberInput [data-testid=stNumberInputContainer], .stNumberInput [data-baseweb], .stSelectbox [data-baseweb=select] > div, .stMultiSelect [data-baseweb=select] > div {background:#fff; border-color:#cfd7c3}
.stTextInput [data-baseweb=input]:focus-within, .stNumberInput [data-testid=stNumberInputContainer]:focus-within, .stSelectbox [data-baseweb=select] > div:focus-within, .stMultiSelect [data-baseweb=select] > div:focus-within {outline:2px solid var(--foco); outline-offset:1px}
[data-testid=stFileUploaderDropzone] {flex-direction:column; justify-content:center; align-items:center; gap:16px; min-height:340px; padding:24px; border:1px solid #cfd7c3; border-radius:12px; background:linear-gradient(#edf0e6 1px, transparent 1px) 0 -1px / 100% 34px, linear-gradient(90deg, #edf0e6 1px, transparent 1px) -1px 0 / 116px 100%, #fff; transition:background-color .15s, border-color .15s}
[data-testid=stFileUploaderDropzone]:hover {border-color:var(--amarillo); background-color:#fffdf0; box-shadow:0 0 0 5px rgba(244,208,32,.28)}
[data-testid=stFileUploaderDropzoneInstructions] {display:none}
[data-testid=stFileUploaderDropzone]::after {content:"O arrástralo hasta aquí. Excel o CSV, hasta 50 MB."; font-size:15px; color:var(--gris); text-align:center; background:#fff; padding:4px 12px}
[data-testid=stFileUploaderDropzone] button {font-size:0; background:var(--hoja); border:0; border-radius:99px; min-height:54px; padding-inline:30px; gap:9px}
[data-testid=stFileUploaderDropzone] button::before {content:"upload_file"; font-family:"Material Symbols Rounded"; font-size:22px; font-weight:300; line-height:1; color:#fff}
[data-testid=stFileUploaderDropzone] button::after {content:"Elegir archivo"; font-size:19px; font-weight:400; color:#fff}
[data-testid=stFileUploaderDropzone] button > * {display:none}
[data-testid=stFileUploaderDropzone] button:hover {background:var(--hoja-2)}

.stHtml .pie {margin:clamp(56px, 8vw, 104px) calc(-1 * var(--lado)) 0; padding:24px var(--lado) 34px; border-top:1px solid var(--linea)}
.stHtml .pie ul {display:flex; flex-wrap:wrap; justify-content:space-between; gap:12px 20px; list-style:none; margin:0; padding:0}
.stHtml .pie li {margin:0} .pie a {display:flex; align-items:center; gap:8px; min-height:44px; color:var(--gris); text-decoration:none; font-size:16px}
.pie img {height:34px; width:34px; object-fit:contain} .pie a:hover {text-decoration:underline; color:var(--tinta)}
@media (hover:none) {[data-testid=stFileUploaderDropzone]::after {content:"Excel o CSV, hasta 50 MB."}}
@media (prefers-reduced-motion:reduce) {.stButton button, .stDownloadButton button, [data-testid=stPopover] button, [data-testid=stFileUploaderDropzone] {transition:none} .st-key-paginas [data-testid=stIconMaterial] {animation:none !important; transition:none} .stHtml .escaner {display:none} .stHtml .malla i {animation:none; opacity:.6}}
@media (min-width:961px) {
  [data-testid=stColumn]:has(> div > .st-key-lateral), [data-testid=stColumn]:has(> div > div > .st-key-lateral) {position:sticky; top:98px; align-self:flex-start}
}
@media (max-width:1180px) {
  .stHtml .arreglos {grid-template-columns:repeat(2, minmax(0, 1fr))}
}
@media (max-width:960px) {
  :is(.st-key-entrada, .st-key-resultado) > div > [data-testid=stHorizontalBlock], :is(.st-key-entrada, .st-key-resultado) > [data-testid=stHorizontalBlock] {flex-direction:column; gap:36px}
  .st-key-entrada > div > [data-testid=stHorizontalBlock], .st-key-entrada > [data-testid=stHorizontalBlock] {align-items:stretch}
  :is(.st-key-entrada, .st-key-resultado) [data-testid=stColumn] {width:100%; flex:1 1 auto; min-width:0}
}
@media (max-width:700px) {
  .stHtml .arreglos {grid-template-columns:1fr; gap:14px} .stHtml .arreglos > div {padding:16px 14px 20px; grid-template-rows:auto auto auto}
}
@media (max-width:760px) {
  /* En el celular el recorrido queda abajo, cerca del pulgar */
  /* sin el vidrio: con él, el recorrido fijo se colocaría dentro de la barra */
  .st-key-nav {backdrop-filter:none; background:var(--hoja-2); min-height:58px; gap:0 12px} .st-key-nav > :first-child {margin-right:auto}
  .stHtml .nombre {font-size:25px} .stHtml .nombre img {width:31px; height:36px}
  .st-key-paginas {position:fixed; z-index:95; left:14px; right:14px; bottom:12px; width:auto !important; height:auto; padding:7px 10px; border-radius:99px; background:var(--hoja-2); box-shadow:0 10px 30px -10px rgba(28,52,12,.6)}
  .st-key-paginas > * + * {padding-left:26px} .st-key-paginas > * + *::before {left:2px; right:calc(100% - 24px)}
  .st-key-paginas .stButton button {min-height:46px; padding:0 4px} .st-key-paginas .stButton button p {font-size:16px; padding-left:7px}
  .st-key-paginas .stButton [data-testid=stIconMaterial] {width:32px; min-width:32px; height:32px; font-size:18px}
  .stHtml .pie {padding-bottom:100px}
}
@media (max-width:920px) {.stHtml .pie ul {display:grid; grid-template-columns:repeat(3, auto)}}
@media (max-width:560px) {
  .stHtml .mini {font-size:12.5px} .stHtml .mini i {padding:0 6px} .stHtml .paso {gap:6px}
  .st-key-caja {padding:14px 14px 8px}
  .stHtml .pie ul {display:grid; grid-template-columns:1fr 1fr}
  .st-key-botones .stButton, .st-key-botones button, [class*=st-key-panel] .stButton, [class*=st-key-panel] .stButton button, [class*=st-key-panel] .stDownloadButton, [class*=st-key-panel] .stDownloadButton button {width:100%}
  .stTabs [data-baseweb=tab-list] {gap:18px}
  [data-testid=stFileUploaderDropzone] {min-height:240px} [data-testid=stFileUploaderDropzone] > * {margin-inline:auto}
}
</style>"""


REPOSITORIO = "https://github.com/Vyxugo/allichay"
GIT = ("M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94"
       "-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07"
       "-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27"
       ".68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95"
       ".29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z")
NOMBRE = f'<div class="nombre"><img src="{ESTATICO}/logos/allichay.webp" alt="" width="45" height="52">Allichay</div>'


def git(titulo):
    dibujo = quote(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="#ffffff" d="{GIT}"/></svg>')
    return (f'<a href="{REPOSITORIO}" target="_blank" rel="noopener" title="{escape(titulo)}">'
            f'<img class="git" src="data:image/svg+xml,{dibujo}" alt="{escape(titulo)}" width="26" height="26"></a>')


def estilo(traducir=str):
    """El cargador de archivos de Streamlit está en inglés: su texto se pone desde el estilo."""
    css = ESTILO
    for t in ("O arrástralo hasta aquí. Excel o CSV, hasta 50 MB.", "Elegir archivo", "Excel o CSV, hasta 50 MB."):
        css = css.replace(f'content:"{t}"', f'content:"{traducir(t)}"')
    return css


def icono(nombre):
    """Dibujo de la letra de iconos que Streamlit ya trae: no se descarga nada."""
    return f'<span class="ico" aria-hidden="true">{nombre}</span>' if nombre else ""


def campo(descripcion):
    """La foto de la portada con su malla: unas cuantas celdas se encienden cuando pasa el escáner."""
    celdas = "".join(f'<i style="left:calc(50% + {110 * c + 1}px);top:{74 * f + 1}px;animation-delay:{f * .28:.2f}s"></i>'
                     for f, c in ((1, -5), (1, 3), (2, -1), (3, -4), (3, 1), (4, 4), (5, -2), (5, 2), (6, -5), (7, 0)))
    return (f'<div class="campo"><img src="{ESTATICO}/fotos/parcelas.webp" alt="{escape(descripcion)}">'
            f'<div class="malla" aria-hidden="true">{celdas}<div class="escaner"></div></div></div>')


def significado(palabra, sentido):
    """Qué quiere decir el nombre de la app, como en un diccionario."""
    return f'<p class="significado"><b lang="qu">{escape(palabra)}</b><span>{escape(sentido)}</span></p>'


def parrafo(frase):
    return f'<div class="texto"><p>{escape(frase)}</p></div>'


def fondo(nombre, descripcion):
    return f'<div class="fondo"><img src="{ESTATICO}/fotos/{nombre}.webp" alt="{escape(descripcion)}"></div>'


def rotulo(texto, dibujo=""):
    return f'<h2 class="rotulo">{icono(dibujo)}{escape(texto)}</h2>'


def texto(titulo, *parrafos, dibujo=""):
    return f'<div class="texto"><h1>{icono(dibujo)}<span>{escape(titulo)}</span></h1>{"".join(f"<p>{escape(p)}</p>" for p in parrafos)}</div>'


# Cada arreglo con su muestra: (qué encuentra, qué hace, columnas y celdas de antes, columnas y celdas de después)
# «h» encabezado, «v» columna arreglada, «t» lo que está fuera de sitio, «x» hueco, «m» medida, «q» se quita, «d» dudoso
ARREGLOS = [
    ("Celdas combinadas o grupos escritos una sola vez", "Repite el nombre en cada fila",
     (2, "h:trat. h:planta v:Testigo :1 x: :2 x: :3"), (2, "h:trat. h:planta v:Testigo :1 v:Testigo :2 v:Testigo :3")),
    ("R1, R2, R3, meses o años como columnas", "Los pasa a filas",
     (3, "h:trat. t:R1 t:R2 :Testigo m:13 m:14 :Compost m:18 m:19"), (3, "h:trat. h:rep h:valor :Testigo v:1 m:13 :Testigo v:2 m:14 :Compost v:1 m:18 :Compost v:2 m:19")),
    ("Varias tablas en una misma hoja", "Las une por variedad, bloque o tratamiento",
     (2, "t:Altura x: :Testigo m:13 t:Hojas x: :Testigo m:11"), (3, "h:trat. h:altura h:hojas :Testigo v:13 m:11")),
    ("Subtítulos en medio de las filas", "Los pasa a una columna",
     (2, "t:Abril x: :Testigo m:13 t:Mayo x: :Testigo m:18"), (3, "h:mes h:trat. h:valor v:Abril :Testigo m:13 v:Mayo :Testigo m:18")),
    ("Promedios y totales mezclados con los datos", "Los quita",
     (3, "h:R1 h:R2 q:Prom. m:13 m:14 q:13,5 m:18 m:19 q:18,5"), (2, "h:R1 h:R2 v:13 m:14 v:18 m:19")),
    ("Valores dudosos, como «1 9»", "Los marca para que decidas; no inventa datos",
     (2, "h:trat. h:valor :Testigo m:13,4 :Compost d:1_9"), (2, "h:trat. h:valor :Testigo m:13,4 :Compost d:falta")),
]
CONSEJOS = [
    ("grid_on", "Súbelo como lo tengas: con celdas combinadas, promedios o varias tablas en una hoja."),
    ("layers", "Si tiene varias hojas, puedes ordenar una o todas juntas."),
    ("lock", "Tu archivo original no cambia y nada sale de esta computadora."),
]


def mini(columnas, celdas, traducir=str, clase=""):
    """Un pedazo de hoja: cada celda es «clase:texto» y «_» es un espacio."""
    partes = [x.split(":", 1) for x in celdas.split()]
    return f'<div class="mini {clase}" style="grid-template-columns:repeat({columnas}, auto)">' + "".join(
        f'<i class="{k}">{escape(traducir(v.replace("_", " ")) if k == "d" else v)}</i>' for k, v in partes) + "</div>"


def arreglos(titulo, traducir=str):
    return f'<div class="arreglos-caja">{rotulo(titulo)}<dl class="arreglos">' + "".join(
        f"""<div><div class="paso" aria-hidden="true">{mini(*x, traducir, 'antes')}{icono("arrow_forward")}{mini(*y, traducir, 'despues')}</div>"""
        f"<dt>{escape(traducir(a))}</dt><dd>{escape(traducir(b))}</dd></div>" for a, b, x, y in ARREGLOS) + "</dl></div>"


def nota(frase, dibujo):
    return f'<p class="nota">{icono(dibujo)}<span>{escape(frase)}</span></p>'


def avisos(filas, tope=200):
    """Lo que hay que revisar: la celda del archivo y qué pasó."""
    return '<ul class="avisos" tabindex="0">' + "".join(f"<li><b>{escape(c)}</b><span>{escape(d)}</span></li>" for c, d in filas[:tope]) + "</ul>"


def lista(frases):
    return '<ul class="consejos">' + "".join(f"<li>{icono(i)}<span>{escape(x)}</span></li>" for i, x in frases) + "</ul>"


def control(pruebas, cumple="Cumple", revisa="Revisa"):
    """Primero lo que falla."""
    filas = "".join(f'<li class="{"" if ok else "falta"}">{icono("check_circle" if ok else "error")}'
                    f'<span class="oculto">{escape(cumple if ok else revisa)}: </span><span>{escape(n)}{": " + escape(d) if d else ""}</span></li>'
                    for n, ok, d in sorted(pruebas, key=lambda x: bool(x[1])))
    return f'<ul class="control">{filas}</ul>'


def acierto(porciento, texto, detalle, notas):
    return (f'<div class="acierto"><b>{porciento:g} %</b><p>{escape(texto)}<span>{escape(detalle)}</span></p></div>'
            + "".join(f'<p class="acierto-nota">{escape(x)}</p>' for x in notas))


def diagnostico(titulo, veredicto, bien, t_columnas, columnas, t_diseno, frases, t_control, pruebas, resumen, cumple, revisa, dudosa):
    """Lo que el modelo entendió y si la tabla está lista, en un solo bloque encima de ella. Lo que está bien queda plegado."""
    cols = "".join(f'<li class="{"duda" if mal else ""}"><b>{escape(n)}</b><span>{escape(p)}</span>'
                   + (f'<em>{seguro} %{" " + escape(dudosa) if mal else ""}</em>' if seguro is not None else "") + "</li>" for n, p, seguro, mal in columnas)
    malas, buenas = [x for x in pruebas if not x[1]], [x for x in pruebas if x[1]]
    parte = f'<div><h3>{escape(t_diseno)}</h3>{"".join(f"<p>{escape(x)}</p>" for x in frases)}</div>' if frases else ""
    pliegue = f"<details><summary>{escape(resumen)}</summary>{control(buenas, cumple, revisa)}</details>" if buenas else ""
    return (f'<section class="diagnostico"><header>{rotulo(titulo, "fact_check")}<p class="{"bien" if bien else "ojo"}">{icono("check_circle" if bien else "error")}{escape(veredicto)}</p></header>'
            f'<h3>{escape(t_columnas)}</h3><ul class="entendido">{cols}</ul>'
            f'<div class="dos">{parte}<div><h3>{escape(t_control)}</h3>{control(malas, cumple, revisa) if malas else ""}{pliegue}</div></div></section>')


def pie():
    def logo(a):
        return f'<img src="{ESTATICO}/logos/{a}.webp" alt="" width="46" height="46">'
    logos = "".join(
        f'<li><a href="{u}" target="_blank" rel="noopener">{logo(a)}{n}</a></li>' for n, a, u in HERRAMIENTAS)
    return f'<footer class="pie"><ul>{logos}</ul></footer>'


@cache
def _componente():
    import streamlit as st
    return st.components.v2.component("tablero", **{k: (AQUI / f"tablero.{k}").read_text("utf-8") for k in ("html", "css", "js")})


def tablero(datos, clave, lengua="es"):
    """La tabla original que se convierte en la ordenada delante de la persona."""
    _componente()(data={**datos, "textos": idioma.tablero(lengua)}, key=clave)


def muestra(ia):
    g, _ = motor.leer("ejemplo.csv", EJEMPLO)["datos"]
    f = acomodar(g)
    bloques, a1 = motor.analizar(f.g, ia, f.una)
    (t, *_), a2 = motor.ordenar(bloques)
    pasos = f.recorridos(seguir(f.g, bloques, [t]))[0]
    return escena(g, t, *pasos, {f.sitio(x) for x in motor.quitadas(f.g, bloques, a1 + a2)} | f.quitadas)


if __name__ == "__main__":  # python -m allichay.vista: guarda la muestra para que la portada cargue al instante
    from .ia import Clasificador
    MUESTRA.write_text(json.dumps(muestra(Clasificador("sin_correcciones")), ensure_ascii=False), "utf-8")
