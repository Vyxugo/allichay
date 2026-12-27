"""La página web (index.html) lleva todo lo que la app necesita."""
import re
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PAGINA = (RAIZ / "index.html").read_text("utf-8")


def test_la_pagina_lleva_todos_los_archivos():
    lista = set(re.findall(r'"([^"]+)"', PAGINA.split("const ARCHIVOS = [")[1].split("];")[0]))
    assert all((RAIZ / a).is_file() for a in lista)
    propios = {f"allichay/{p.name}" for p in (RAIZ / "allichay").iterdir() if p.suffix in {".py", ".json", ".css", ".html", ".js"}}
    assert propios | {"app.py", "datos/columnas.xlsx", "logo/allichay.png"} == lista
    assert (RAIZ / ".nojekyll").exists()


def test_la_pagina_tiene_los_mismos_colores():
    tema = tomllib.loads((RAIZ / ".streamlit/config.toml").read_text("utf-8"))["theme"]
    for k, v in tema.items():
        if isinstance(v, str):
            assert f'"theme.{k}": "{v}"' in PAGINA
