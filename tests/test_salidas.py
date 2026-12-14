"""Paso 8: grafo, complejidad, módulos, documentación y manifiestos."""

import json
import shutil
from pathlib import Path

import pytest

from legacy_extractor.analysis import complejidad, estimacion
from legacy_extractor.analysis.grafo import tablas_sql
from legacy_extractor.analysis.modulos import cargar_config
from legacy_extractor.cli import main
from legacy_extractor.pipeline import analizar

FIXTURES = Path(__file__).parent / "fixtures"
RAIZ = Path(__file__).parents[1]


@pytest.fixture
def entrada(tmp_path):
    e = tmp_path / "entrada"
    e.mkdir()
    s = FIXTURES / "sinteticos"
    for f in [*s.glob("*.xml"), *s.glob("pld/*.pld"), *s.glob("reportes/*.xml"), *(FIXTURES / "bd").glob("*.lxbd.json")]:
        shutil.copy(f, e)
    return e


def _salidas(s: Path) -> dict[str, bytes]:
    return {p.relative_to(s).as_posix(): p.read_bytes()
            for c in ("grafo", "docs", "migracion", "informes") for p in sorted((s / c).rglob("*")) if p.is_file()}


def _manifiestos(s: Path) -> dict[str, dict]:
    return {p.stem.removeprefix("manifiesto_"): json.loads(p.read_text(encoding="utf-8"))
            for p in (s / "migracion").glob("manifiesto_*.json")}


def test_salidas_completas_e_idempotentes(entrada, tmp_path):
    s = tmp_path / "s"
    analizar(entrada, s)
    primera = _salidas(s)
    for rel in ("grafo/grafo.json", "grafo/grafo.dot", "docs/INVENTARIO.md", "docs/RIESGOS.md", "docs/COMPLEJIDAD.md",
                "docs/PREGUNTAS_ABIERTAS.md", "docs/artefactos/formulario/SINT_FORM.md", "docs/artefactos/reporte/SINT_REP.md",
                "docs/artefactos/menu/SINT_MENU.md", "docs/artefactos/libreria/SINT_LIB.md",
                "docs/artefactos/objeto_bd/tabla_LX_SINT.POLIZAS.md", "docs/modulos/MOD_SINT_FORM/REGLAS_DE_NEGOCIO.md",
                "migracion/manifiesto_MOD_SINT_FORM.json", "migracion/manifiesto_MOD_SINT_FORM.md"):
        assert rel in primera, rel
    # todos los artefactos tienen documento y ninguna salida tiene fecha
    indice = json.loads((s / "modelo" / "indice.json").read_text(encoding="utf-8"))
    for e in indice["artefactos"]:
        assert f"docs/artefactos/{e['archivo_modelo'][:-5]}.md" in primera
    # segunda ejecución (desde caché): mismos bytes; y sin restos de la anterior
    (s / "docs" / "SOBRA.md").write_text("x", encoding="utf-8")
    analizar(entrada, s)
    assert _salidas(s) == primera


def test_grafo(entrada, tmp_path):
    s = tmp_path / "s"
    analizar(entrada, s)
    g = json.loads((s / "grafo" / "grafo.json").read_text(encoding="utf-8"))
    aristas = {(a["origen"], a["tipo"], a["destino"]) for a in g["aristas"]}
    nodos = {n["id"]: n for n in g["nodos"]}
    esperadas = {
        ("menu:SINT_MENU", "navega", "formulario:COTIZA"),  # opción de menú y CALL_FORM con ruta
        ("formulario:SINT_FORM", "usa_menu", "menu:SINT_MENU"),
        ("formulario:SINT_FORM", "ejecuta_reporte", "reporte:SINIESTROS_RPT"),
        ("formulario:SINT_FORM", "lee", "tabla:SINIESTROS"),  # FROM de la consulta del bloque
        ("formulario:SINT_FORM", "escribe", "tabla:PAGOS"),  # DML target
        ("formulario:SINT_FORM", "llama", "rutina:PKG_PAGOS"),  # bloque sobre procedimiento
        ("reporte:SINT_REP", "lee", "objeto_bd:tabla:LX_SINT.POLIZAS"),  # resuelta contra la BD
        ("libreria:SINT_LIB2", "adjunta", "libreria:SINT_LIB"),
        ("objeto_bd:paquete:APP_DATA.PKG_ORDERS", "cuerpo", "objeto_bd:cuerpo_paquete:APP_DATA.PKG_ORDERS"),
        ("objeto_bd:tabla:LX_SINT.POLIZAS", "dispara", "objeto_bd:trigger:LX_SINT.TRG_POLIZAS_AUD"),
    }
    assert esperadas <= aristas
    assert nodos["formulario:COTIZA"]["resuelto"] is False
    assert nodos["objeto_bd:tabla:LX_SINT.POLIZAS"]["resuelto"] is True
    # unidades locales y subprogramas declarados en el propio código no son referencias externas
    assert not any(d in ("rutina:INTERNA", "rutina:CFG") for _, _, d in aristas)
    assert '"menu:SINT_MENU" -> "formulario:COTIZA"' in (s / "grafo" / "grafo.dot").read_text(encoding="utf-8")
    sint_lib = json.loads((s / "modelo" / "libreria" / "SINT_LIB.json").read_text(encoding="utf-8"))
    assert sint_lib["artefacto"]["adjuntada_por"] == ["libreria:SINT_LIB2"]


def test_modulos_automaticos_y_manifiesto(entrada, tmp_path):
    s = tmp_path / "s"
    analizar(entrada, s)
    m = _manifiestos(s)
    ids = {k: {a["id"] for a in v["artefactos"]} for k, v in m.items()}
    assert "menu:SINT_MENU" in ids["NAVEGACION"]
    # el reporte se lleva las tablas que solo él usa, y los triggers siguen a su tabla
    assert {"reporte:SINT_REP", "objeto_bd:tabla:LX_SINT.POLIZAS", "objeto_bd:trigger:LX_SINT.TRG_POLIZAS_AUD"} <= ids["MOD_SINT_REP"]
    # cuerpo de paquete en el mismo módulo que su especificación
    for k, v in ids.items():
        if "objeto_bd:paquete:LX_SINT.PKG_SESION" in v:
            assert "objeto_bd:cuerpo_paquete:LX_SINT.PKG_SESION" in v
    assert "objeto_bd:tabla:APEX_SAMPLE.EBA_SALES_CUSTOMERS" in ids["SIN_REFERENCIAS"]
    man = m["MOD_SINT_FORM"]
    assert man["formato_manifiesto"] == "1" and man["complejidad"]["puntos"] > 0
    assert {t["nombre"]: t["acceso"] for t in man["tablas"]}["PAGOS"] == ["escribe", "lee"]
    assert any(b["simbolo"] == "CREATE_TIMER" and b["riesgo"] == "alto" for b in man["builtins"])
    assert any("SINIESTROS_RPT" in p["pregunta"] for p in man["preguntas_abiertas"])
    assert {r["tipo"] for r in man["riesgos"]} >= {"transaccion_multibloque", "alto_riesgo"}
    reglas = (s / "docs" / "modulos" / "MOD_SINT_FORM" / "REGLAS_DE_NEGOCIO.md").read_text(encoding="utf-8")
    assert "obligatorio — SINIESTROS.ID" in reglas


def test_modulos_por_configuracion(entrada, tmp_path):
    cfg = tmp_path / "m.yaml"
    cfg.write_text("modulos:\n  SINIESTROS:\n    descripcion: Siniestros\n    artefactos: ['formulario:SINT_FORM', 'SINT_REP']\n"
                   "  VACIO:\n    artefactos: ['NO_EXISTE*']\n", encoding="utf-8")
    s = tmp_path / "s"
    ejec = analizar(entrada, s, modulos=cfg)
    assert ejec.avisos[-1] == "módulo VACIO de --modulos sin artefactos: revisar sus patrones"
    m = _manifiestos(s)
    ids = {k: {a["id"] for a in v["artefactos"]} for k, v in m.items()}
    assert {"formulario:SINT_FORM", "reporte:SINT_REP", "objeto_bd:tabla:LX_SINT.POLIZAS"} <= ids["SINIESTROS"]
    assert m["SINIESTROS"]["descripcion"] == "Siniestros"
    # los no asignados por patrón no se propagan por navegación
    assert {"formulario:SONDA_FORM", "menu:SINT_MENU"} <= ids["SIN_ASIGNAR"]
    assert cargar_config(RAIZ / "config" / "modulos.ejemplo.yaml")


def test_config_modulos_invalida(entrada, tmp_path):
    cfg = tmp_path / "m.yaml"
    cfg.write_text("modulos:\n  A: {descripcion: x}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="artefactos"):
        cargar_config(cfg)
    cfg.write_text("modulos:\n  A:\n    submodulos: {S: {descripcion: x}}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="submódulo"):
        cargar_config(cfg)
    assert main(["analizar", "--entrada", str(entrada), "--salida", str(tmp_path / "s"), "--modulos", str(cfg)]) == 2
    assert not (tmp_path / "s" / "modelo").exists(), "la configuración se valida antes de procesar"


def test_complejidad():
    pesos = complejidad.config()["pesos"]
    assert complejidad.puntos({"bloques": 2, "lineas_codigo": 100}) == round(2 * pesos["bloques"] + 100 * pesos["lineas_codigo"], 1)
    niveles = complejidad.config()["niveles"]
    assert complejidad.nivel(0) == "baja"
    assert complejidad.nivel(niveles["muy_alta"]) == "muy_alta"
    assert complejidad.nivel(niveles["alta"] - 0.1) == "media"


def test_tablas_sql():
    sql = "SELECT a.x FROM app.orders a JOIN items i ON 1=1 WHERE EXISTS (SELECT 1 FROM dual) AND y IN (SELECT z FROM Orders@x)"
    assert tablas_sql(sql) == ["APP.ORDERS", "ITEMS", "ORDERS"]
    assert tablas_sql(None) == []


def test_concentrador_con_muestras(muestras_xml, tmp_path):
    s = tmp_path / "s"
    analizar(muestras_xml, s)
    ids = {k: {a["id"] for a in v["artefactos"]} for k, v in _manifiestos(s).items()}
    assert "formulario:MAIN_MENU" in ids["NAVEGACION"], "navega a 5 formularios: concentrador"
    assert ids["MOD_ORDERS"] == {"formulario:ORDERS"}


def test_estimacion():
    cfg = estimacion.config()
    base, alto = cfg["construccion"]["formulario"]["media"], cfg["por_riesgo"]["alto"]
    h = estimacion.artefacto("formulario", "media", ["alto"], "tradicional")
    assert [h[k] for k in estimacion.TERNA] == [b + a for b, a in zip(base, alto)]
    asis = estimacion.artefacto("formulario", "media", ["alto"])
    assert asis["probable"] == round(h["probable"] * cfg["factor_asistida"], 1)
    assert h["esperado"] == round((h["minimo"] + 4 * h["probable"] + h["maximo"]) / 6, 1)
    assert estimacion.artefacto("objeto_bd", "muy_alta", [], "tradicional")["probable"] == 0  # terna única, misma BD
    assert estimacion.artefacto("no_existe", "baja", [], "tradicional")["probable"] == cfg["construccion"]["otro"][1]
    t = estimacion.total([h, h])
    factor = (1 + sum(cfg["transversales"].values()) / 100) * (1 + cfg["contingencia"] / 100)
    assert t["total_horas"]["probable"] == round(2 * h["probable"] * factor, 1)
    assert t["total_dias_persona"]["probable"] == round(2 * h["probable"] * factor / cfg["horas_por_dia"], 1)


def test_informes_por_modulo_y_submodulo(entrada, tmp_path):
    cfg = tmp_path / "m.yaml"
    cfg.write_text("modulos:\n  SINIESTROS:\n    descripcion: Siniestros\n    submodulos:\n"
                   "      REGISTRO: {descripcion: Registro, artefactos: ['formulario:SINT_FORM']}\n"
                   "      REPORTES: {artefactos: ['SINT_REP']}\n", encoding="utf-8")
    s = tmp_path / "s"
    analizar(entrada, s, modulos=cfg)
    inf = json.loads((s / "informes" / "SINIESTROS" / "datos_informe.json").read_text(encoding="utf-8"))
    subs = {x["nombre"]: x for x in inf["submodulos"]}
    por_id = {a["id"]: a["submodulo"] for a in inf["artefactos"]}
    assert por_id["formulario:SINT_FORM"] == "REGISTRO" and por_id["reporte:SINT_REP"] == "REPORTES"
    assert por_id["objeto_bd:tabla:LX_SINT.POLIZAS"] == "REPORTES"  # solo la usa el reporte
    assert sum(x["artefactos"] for x in subs.values()) == inf["resumen"]["artefactos"]
    esperado = sum(a["horas"]["esperado"] for a in inf["artefactos"])
    assert abs(inf["resumen"]["estimacion"]["construccion"]["esperado"] - esperado) < 0.1 * len(inf["artefactos"])
    assert inf["aviso_estimacion"].startswith("SUPUESTO")
    assert all(a["horas"]["esperado"] == 0 for a in inf["artefactos"] if a["id"].startswith("objeto_bd:"))
    interna = json.loads((s / "migracion" / "estimacion_interna.json").read_text(encoding="utf-8"))["SINIESTROS"]
    assert interna["asistida"]["esperado"] < interna["tradicional"]["esperado"]
    cli = json.loads((s / "informes" / "resumen_cliente.json").read_text(encoding="utf-8"))
    total = sum(m["estimacion"]["total_horas"]["esperado"] for m in cli["modulos"])
    assert abs(cli["total"]["total_horas"]["esperado"] - total) < 0.1 * len(cli["modulos"])
    assert (s / "informes" / "SINIESTROS" / "BORRADOR.md").read_text(encoding="utf-8").count("\n| REGISTRO | ") == 1  # fila de la tabla de submódulos
    assert (s / "informes" / "RESUMEN_CLIENTE.md").is_file()


def test_informes_sin_codigo_fuente(entrada, tmp_path):
    """Confidencialidad: ninguna línea de código del modelo llega a informes/ (los lee la IA)."""
    s = tmp_path / "s"
    analizar(entrada, s)
    lineas = set()
    for p in (s / "modelo").rglob("*.json"):
        def buscar(v):
            if isinstance(v, dict):
                if isinstance(v.get("texto"), str):
                    lineas.update(x.strip() for x in v["texto"].splitlines() if len(x.strip()) >= 15)
                for x in v.values():
                    buscar(x)
            elif isinstance(v, list):
                for x in v:
                    buscar(x)
        buscar(json.loads(p.read_text(encoding="utf-8")))
    assert lineas, "el fixture debe tener código"
    for p in (s / "informes").rglob("*"):
        if p.is_file():
            texto = p.read_text(encoding="utf-8")
            filtradas = [x for x in lineas if x in texto]
            assert not filtradas, f"{p.name} contiene código: {filtradas[:3]}"


def test_informes_neutrales_en_tecnologia():
    """Lo que la herramienta escribe en informes/ no nombra tecnologías destino (los nombres del cliente sí pueden)."""
    import re
    prohibidas = re.compile(r"\b(nestjs|react|angular|apex|node(js)?|java|spring|\.net|vue)\b", re.IGNORECASE)
    src = RAIZ / "src" / "legacy_extractor"
    textos = {f: (src / f).read_text(encoding="utf-8") for f in
              ("templates/informe.md.j2", "templates/resumen_cliente.md.j2", "data/estimacion.yaml", "analysis/estimacion.py")}
    textos["riesgos.py"] = (src / "analysis" / "riesgos.py").read_text(encoding="utf-8")
    textos["SKILL.md (reglas)"] = (RAIZ / ".claude" / "skills" / "informe-migracion" / "SKILL.md").read_text(encoding="utf-8")
    for nombre, texto in textos.items():
        assert not prohibidas.search(texto), f"{nombre}: {prohibidas.search(texto).group()}"
