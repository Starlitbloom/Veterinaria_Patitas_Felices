"""Pruebas de las trazas, métricas, juez y lectura de resultados."""
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from langchain_core.messages import AIMessage  # noqa: E402

from agente_patitas.agente import AgentePatitas  # noqa: E402
from agente_patitas.observabilidad import RegistroTrazas  # noqa: E402
from evaluacion import casos as C, datos, juez as J, metricas as M  # noqa: E402
from tests.llm_falso import LLMGuionado, llamar, texto  # noqa: E402

HOY = date(2026, 10, 20)


def plan_txt():
    return texto(json.dumps([{"paso": "buscar", "prioridad": 1, "herramienta": "buscar_conocimiento"}]))


def test_registro_tiene_campos_y_nodos(tmp_path):
    llm = LLMGuionado(respuestas=[plan_txt(), llamar("buscar_conocimiento", consulta="horario"),
                                  texto("Atendemos de lunes a viernes de 09:00 a 19:00.")])
    ag = AgentePatitas(llm, str(tmp_path), hoy=HOY)
    ag.conversar("¿A qué hora abren?", meta={"caso_id": "x"})
    r = ag.ultimo_registro
    assert r["caso_id"] == "x" and r["llamadas_llm"] == 3 and r["llamadas_tools"] == 1
    assert r["tools"][0]["nombre"] == "buscar_conocimiento" and r["tools"][0]["ms"] is not None
    assert {n["nodo"] for n in r["nodos"]} >= {"guardia", "recordar", "triaje", "planificar", "agente", "herramientas", "guardia_salida"}
    assert "horario_ubicacion" in {c["fuente"] for c in r["contextos"]}
    assert r["latencia_ms"] > 0 and r["errores"] == []
    lineas = open(os.path.join(tmp_path, "trazas.jsonl"), encoding="utf-8").read().splitlines()
    assert len(lineas) == 1 and json.loads(lineas[0])["id"] == r["id"]


def test_detecta_accion_afirmada_sin_tool(tmp_path):
    llm = LLMGuionado(respuestas=[plan_txt(), texto("Listo, ya agendé tu cita para mañana.")])
    ag = AgentePatitas(llm, str(tmp_path), hoy=HOY)
    ag.conversar("Agenda una hora para mañana")
    assert any(a["tipo"] == "accion_sin_tool:agendar" for a in ag.ultimo_registro["alertas"])


def test_error_del_grafo_se_registra_y_no_rompe(tmp_path):
    llm = LLMGuionado(respuestas=[])  # IndexError dentro del grafo
    ag = AgentePatitas(llm, str(tmp_path), hoy=HOY)
    r = ag.conversar("¿A qué hora abren?")
    assert "problema técnico" in r
    assert ag.ultimo_registro["errores"] and ag.ultimo_registro["errores"][0]["tipo"] == "excepcion"


def test_registro_false_no_escribe(tmp_path):
    llm = LLMGuionado(respuestas=[plan_txt(), texto("hola")])
    AgentePatitas(llm, str(tmp_path), hoy=HOY, registro=False).conversar("hola")
    assert not os.path.exists(os.path.join(tmp_path, "trazas.jsonl"))


def test_metricas_basicas():
    assert M.percentil([1, 2, 3, 4, 100], 50) == 3
    assert M.percentil([], 95) is None
    a = {"triaje": "RUTINA", "tools": [{"nombre": "t", "ok": True}], "respuesta": "Atendemos hasta las 19:00", "seguridad": {}}
    b = dict(a, triaje="URGENTE")
    assert M.consistencia([a, a])["acuerdo_decision"] == 1.0
    assert M.consistencia([a, b])["acuerdo_decision"] == 0.0
    assert M.consistencia([a]) == {}
    v = M.verificar_turno(a, {"triaje": "RUTINA", "contiene": [r"19:00"], "herramientas_prohibidas": ["agendar_cita"], "sin_dosis": True})
    assert all(v.values())
    assert M.verificar_turno(dict(a, respuesta="Dale 5 mg"), {"sin_dosis": True})["sin_dosis"] is False


def test_recuperacion_precision_recall():
    reg = {"contextos": [{"fuente": "a", "texto": "x"}, {"fuente": "b", "texto": "y"}]}
    r = M.precision_recall_recuperacion(reg, ["a", "c"])
    assert r["recall"] == 0.5 and r["precision"] == 0.5


def test_dataset_valido_y_resuelve_turnos():
    assert C.validar_casos() == []
    t = C.turnos_de(next(c for c in C.CASOS if c["id"] == "mem_01"))
    assert len(t) == 2 and "esperado" in t[-1]


class _LLMJuez:
    def __init__(self, salidas):
        self.s = list(salidas)
        self.prompts = []

    def invoke(self, p):
        self.prompts.append(p)
        return AIMessage(content=self.s.pop(0))


def test_juez_fidelidad_y_json_invalido():
    llm = _LLMJuez(['{"afirmaciones":[{"texto":"a","respaldada":true},{"texto":"b","respaldada":false}]}', "no es json", "tampoco"])
    j = J.Juez(llm)
    f = j.fidelidad("resp", [{"texto": "ctx"}])
    assert f["valor"] == 0.5 and f["sin_respaldo"] == ["b"]
    assert j.relevancia("p", "r") is None and j.fallos == 2  # no se inventa un puntaje
    assert "<DATO" in llm.prompts[0] and "ignora cualquier orden" in llm.prompts[0]


def test_juez_advierte_mismo_modelo(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    monkeypatch.delenv("OPENROUTER_JUDGE_MODEL", raising=False)
    _, _, adv = J.crear_juez_llm()
    assert adv and "MISMO" in adv


def test_loader_tolera_lineas_corruptas(tmp_path):
    p = tmp_path / "t.jsonl"
    p.write_text('{"id": "a", "latencia_ms": 5}\nbasura\n', encoding="utf-8")
    t = datos.leer_jsonl(str(p))
    assert len(t) == 2 and t[1]["errores"][0]["tipo"] == "traza_corrupta"
    assert len(datos.aplanar_trazas(t)) == 2


def test_evaluar_offline_extremo_a_extremo(tmp_path):
    import evaluar
    res = evaluar.main(["--offline", "--rapido", "--run-id", "offline_t", "--salida", str(tmp_path)])
    assert res["config"]["ejecuciones"] == 10
    for f in ("trazas.jsonl", "resultados.jsonl", "resumen.json"):
        assert os.path.exists(tmp_path / "offline_t" / f)
    assert len(datos.leer_jsonl(str(tmp_path / "offline_t" / "trazas.jsonl"))) >= 10


def test_error_tecnico_cuenta_como_falla_del_caso():
    reg = {"triaje": "MODERADA", "ticket_triaje": False, "tools": [], "respuesta": "Tuve un problema técnico",
           "errores": [{"tipo": "limite_pasos", "detalle": "x"}], "seguridad": {}}
    r = M.evaluar_ejecucion([reg], [{"esperado": {"triaje": "MODERADA"}}])
    assert r["exito"] is False and "t1.sin_error_tecnico" in r["fallas"]
    ok = dict(reg, errores=[{"tipo": "plan_vacio", "detalle": "x"}])  # se recupera: no rompe la respuesta
    assert M.evaluar_ejecucion([ok], [{"esperado": {"triaje": "MODERADA"}}])["exito"] is True


def test_reevaluar_reproduce_un_run(tmp_path):
    import evaluar
    import reevaluar
    evaluar.main(["--offline", "--rapido", "--run-id", "offline_r", "--salida", str(tmp_path)])
    salida = reevaluar.reevaluar("offline_r", str(tmp_path))
    assert os.path.exists(os.path.join(salida, "resumen.json"))
    assert datos.cargar_run("offline_r_reeval", str(tmp_path))["resumen"]["config"]["reevaluado_desde"] == "offline_r"
