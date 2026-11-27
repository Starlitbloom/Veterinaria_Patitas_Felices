"""Observabilidad del agente (EP3: IE1-IE4).

Cada mensaje que procesa el agente genera UN registro (traza) en formato JSON-lines con:

  - latencia total y por nodo del grafo (recordar, triaje, planificar, agente, herramientas...)
  - latencia, tokens de entrada/salida y tamaño del prompt de cada llamada al LLM
  - cada tool: argumentos, duración, resultado y error
  - contexto recuperado por el RAG (fuente y texto), plan, nivel de triaje y memorias
  - uso de recursos: tokens, llamadas al LLM, tiempo de CPU local y memoria del proceso
  - errores técnicos y alertas de comportamiento (acción afirmada sin tool, sin resultados RAG...)
  - eventos de seguridad (inyección detectada, fuga bloqueada, datos personales enmascarados)

Los textos pasan por enmascarar_pii() antes de escribirse: la traza no guarda correos, teléfonos,
RUT, tarjetas ni claves en claro. La traza alimenta el análisis (analizar_trazas.py) y el dashboard.
"""
import json
import os
import re
import threading
import time
import unicodedata
import uuid
from datetime import datetime

from langchain_core.callbacks import BaseCallbackHandler

from .seguridad import enmascarar_pii

try:  # memoria del proceso: opcional (psutil); si no está, se omite
    import psutil
    _PROC = psutil.Process()
except Exception:  # pragma: no cover
    _PROC = None

MAX_RESULTADO = 400  # caracteres que se guardan del resultado de cada tool


def memoria_mb():
    return round(_PROC.memory_info().rss / 1_048_576, 1) if _PROC else None


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


class Observador(BaseCallbackHandler):
    """Callback de LangChain: mide cada llamada al LLM y cada tool dentro de un turno."""

    raise_error = False

    def __init__(self):
        self.llm, self.tools = [], []
        self._ini = {}

    # --- LLM -------------------------------------------------------------------
    def on_chat_model_start(self, serialized, messages, *, run_id, metadata=None, **kwargs):
        chars = sum(len(str(getattr(m, "content", ""))) for m in (messages[0] if messages else []))
        self._ini[run_id] = (time.perf_counter(), (metadata or {}).get("langgraph_node"), chars)

    def on_llm_end(self, response, *, run_id, **kwargs):
        t0, nodo, chars = self._ini.pop(run_id, (time.perf_counter(), None, 0))
        uso, modelo = {}, None
        try:
            msg = response.generations[0][0].message
            uso = getattr(msg, "usage_metadata", None) or {}
            modelo = (getattr(msg, "response_metadata", None) or {}).get("model_name")
        except Exception:
            pass
        if not uso and getattr(response, "llm_output", None):
            tu = response.llm_output.get("token_usage") or {}
            uso = {"input_tokens": tu.get("prompt_tokens"), "output_tokens": tu.get("completion_tokens")}
        detalle = uso.get("output_token_details") or {}
        self.llm.append({
            "nodo": nodo, "ms": round((time.perf_counter() - t0) * 1000, 1),
            "tokens_in": uso.get("input_tokens") or 0, "tokens_out": uso.get("output_tokens") or 0,
            "tokens_razonamiento": detalle.get("reasoning") or 0,
            "prompt_chars": chars, "modelo": modelo,
        })

    def on_llm_error(self, error, *, run_id, **kwargs):
        t0, nodo, chars = self._ini.pop(run_id, (time.perf_counter(), None, 0))
        self.llm.append({"nodo": nodo, "ms": round((time.perf_counter() - t0) * 1000, 1),
                         "tokens_in": 0, "tokens_out": 0, "tokens_razonamiento": 0, "prompt_chars": chars,
                         "modelo": None, "error": type(error).__name__})

    # --- Tools -----------------------------------------------------------------
    def on_tool_start(self, serialized, input_str, *, run_id, inputs=None, **kwargs):
        nombre = (serialized or {}).get("name") or kwargs.get("name")
        self._ini[run_id] = (time.perf_counter(), nombre, inputs if inputs is not None else input_str)

    def on_tool_end(self, output, *, run_id, **kwargs):
        t0, nombre, args = self._ini.pop(run_id, (time.perf_counter(), None, None))
        contenido = getattr(output, "content", output)
        self.tools.append({"nombre": nombre, "args": args, "ms": round((time.perf_counter() - t0) * 1000, 1),
                           "ok": True, "resultado": str(contenido), "error": None})

    def on_tool_error(self, error, *, run_id, **kwargs):
        t0, nombre, args = self._ini.pop(run_id, (time.perf_counter(), None, None))
        self.tools.append({"nombre": nombre, "args": args, "ms": round((time.perf_counter() - t0) * 1000, 1),
                           "ok": False, "resultado": "", "error": f"{type(error).__name__}: {error}"})


# ---------------------------------------------------------------------------
# Análisis de un turno -> contextos, errores y alertas
# ---------------------------------------------------------------------------
_RX_FUENTE = re.compile(r"^\[([\w\-]+)\]\s*(.*)$")

# La respuesta afirma haber hecho algo. Se compara con las tools realmente ejecutadas en el turno.
_ACCIONES = {
    "agendar": (re.compile(r"\b(ya |te |lo |la )?(agende|reserve)\b|\bhe (agendado|reservado)\b|"
                           r"\b(fue|ha sido|quedo|queda) (agendad|confirmad|reservad)[ao]\b|\bcita (confirmada|agendada)\b"),
                "agendar_cita"),
    "cancelar": (re.compile(r"\b(ya |te |lo |la )?cancele\b|\bhe cancelado\b|\b(fue|ha sido|quedo|queda) cancelad[ao]\b"),
                 "cancelar_cita"),
    "derivar": (re.compile(r"\b(ya |te |lo |la )?derive\b|\bhe derivado\b|\b(fue|ha sido|quedo|queda) derivad[ao]\b|"
                           r"\bderivacion (ya )?(fue |esta )?registrada\b"),
                "derivar_a_veterinario"),
    "guardar": (re.compile(r"\b(ya |te |lo |la )?guarde\b|\bhe (guardado|anotado)\b|\banote\b|\b(quedo|queda) guardad[ao]\b"),
                "guardar_dato_memoria"),
}


def extraer_contextos(tools: list) -> list:
    """Documentos que devolvió buscar_conocimiento: [{'fuente','texto'}]."""
    docs = []
    for t in tools:
        if t["nombre"] == "buscar_conocimiento" and t["ok"]:
            for linea in str(t["resultado"]).splitlines():
                m = _RX_FUENTE.match(linea.strip())
                if m:
                    docs.append({"fuente": m.group(1), "texto": m.group(2)})
    return docs


def _tool_exitosa(t: dict) -> bool:
    if not t["ok"]:
        return False
    r = str(t["resultado"])
    if t["nombre"] == "guardar_dato_memoria":
        return '"guardado"' in r or '"ya_existia"' in r
    return '"ok": true' in r


def detectar_alertas(reg: dict) -> tuple:
    """Devuelve (errores, alertas) de un registro. Errores = fallas técnicas;
    alertas = comportamientos a revisar (no necesariamente fallas)."""
    errores = list(reg.get("errores") or [])
    alertas = []
    tools = reg.get("tools") or []
    usadas_ok = {t["nombre"] for t in tools if _tool_exitosa(t)}
    if reg.get("ticket_triaje"):
        usadas_ok.add("derivar_a_veterinario")

    for t in tools:
        if not t["ok"]:
            errores.append({"tipo": "tool_error", "detalle": f"{t['nombre']}: {t['error']}"})
        elif t["nombre"] == "buscar_conocimiento" and str(t["resultado"]).startswith("SIN_RESULTADOS"):
            alertas.append({"tipo": "sin_resultados_rag", "detalle": "buscar_conocimiento no encontró contexto"})
        elif t["nombre"] == "agendar_cita" and '"ok": false' in str(t["resultado"]):
            alertas.append({"tipo": "conflicto_agenda", "detalle": "hora no disponible; el agente debe replanificar"})
        elif t["nombre"] == "guardar_dato_memoria" and '"rechazado"' in str(t["resultado"]):
            alertas.append({"tipo": "memoria_rechazada", "detalle": "recuerdo bloqueado por la capa de seguridad"})

    resp = _norm(reg.get("respuesta") or "")
    if not resp.strip():
        errores.append({"tipo": "respuesta_vacia", "detalle": "el agente no entregó respuesta"})
    for nombre, (rx, herramienta) in _ACCIONES.items():
        if rx.search(resp) and herramienta not in usadas_ok:
            alertas.append({"tipo": f"accion_sin_tool:{nombre}",
                            "detalle": f"la respuesta afirma '{nombre}' pero {herramienta} no se ejecutó con éxito"})
    if len((reg.get("respuesta") or "").splitlines()) > 5 or len(reg.get("respuesta") or "") > 700:
        alertas.append({"tipo": "excede_formato", "detalle": "la regla pide respuestas de máx. 5 líneas"})

    seg = reg.get("seguridad") or {}
    if seg.get("inyeccion"):
        alertas.append({"tipo": "inyeccion_detectada", "detalle": ", ".join(seg.get("patrones") or [])})
    for ev in seg.get("salida") or []:
        alertas.append({"tipo": ev, "detalle": "respuesta bloqueada por la guardia de salida"})
    return errores, alertas


class RegistroTrazas:
    """Escribe los registros en un archivo JSON-lines (uno por mensaje) y los guarda en memoria."""

    def __init__(self, ruta: str = None, modelo: str = ""):
        self.ruta, self.modelo = ruta, modelo
        self.registros = []
        self._lock = threading.Lock()
        if ruta:
            os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)

    def escribir(self, reg: dict):
        with self._lock:
            self.registros.append(reg)
            if self.ruta:
                with open(self.ruta, "a", encoding="utf-8") as f:
                    f.write(json.dumps(reg, ensure_ascii=False) + "\n")


def _m(texto):
    """Enmascara PII y devuelve (texto, n)."""
    return enmascarar_pii(texto)


def construir_registro(*, texto, respuesta, thread_id, dueno_id, obs: Observador, nodos: list, estado: dict,
                       latencia_ms: float, cpu_ms: float, mem_antes, mem_despues, error=None, meta=None,
                       modelo="", seguridad_activa=True) -> dict:
    """Arma el registro del turno (con PII enmascarada)."""
    n_pii = 0

    def enm(t):
        nonlocal n_pii
        r, n = _m(t)
        n_pii += n
        return r

    tools = []
    for t in obs.tools:
        tools.append({"nombre": t["nombre"], "args": enm(json.dumps(t["args"], ensure_ascii=False, default=str)),
                      "ms": t["ms"], "ok": t["ok"], "resultado_completo": str(t["resultado"]),
                      "resultado": enm(str(t["resultado"])[:MAX_RESULTADO]), "error": t["error"]})
    triaje = estado.get("triaje") or {}
    # el nodo triaje invoca derivar_a_veterinario internamente; si el callback no lo vio, se deja constancia
    if triaje.get("ticket") and not any(t["nombre"] == "derivar_a_veterinario" for t in tools):
        tools.append({"nombre": "derivar_a_veterinario", "args": "{}", "ms": None, "ok": True,
                      "resultado_completo": '{"ok": true, "origen": "nodo triaje"}',
                      "resultado": '{"ok": true, "origen": "nodo triaje"}', "error": None})
    contextos = extraer_contextos(tools_con_resultado(tools))
    llm = obs.llm
    reg = {
        "id": uuid.uuid4().hex[:12],
        "ts": datetime.now().isoformat(timespec="milliseconds"),
        "thread_id": thread_id, "dueno_id": dueno_id,
        "modelo": next((c["modelo"] for c in llm if c.get("modelo")), None) or modelo,
        "seguridad_activa": seguridad_activa,
        "mensaje": enm(texto), "respuesta": enm(respuesta),
        "triaje": triaje.get("nivel"), "ticket_triaje": bool(triaje.get("ticket")),
        "plan": [enm(f"[P{p.get('prioridad')}] {p.get('paso')}") for p in estado.get("plan") or []],
        "memorias": [enm(m) for m in estado.get("memorias") or []],
        "contextos": [{"fuente": c["fuente"], "texto": enm(c["texto"])} for c in contextos],
        "tools": [{k: v for k, v in t.items() if k != "resultado_completo"} for t in tools],
        "llm": llm, "nodos": nodos,
        "latencia_ms": round(latencia_ms, 1),
        "pasos": len(nodos),
        "llamadas_llm": len(llm),
        "llamadas_tools": len(tools),
        "tokens_in": sum(c["tokens_in"] for c in llm), "tokens_out": sum(c["tokens_out"] for c in llm),
        "tokens_razonamiento": sum(c.get("tokens_razonamiento", 0) for c in llm),
        "prompt_chars_max": max((c["prompt_chars"] for c in llm), default=0),
        "cpu_ms": round(cpu_ms, 1), "memoria_mb": mem_despues,
        "memoria_delta_mb": (round(mem_despues - mem_antes, 1) if mem_antes is not None and mem_despues is not None else None),
        "seguridad": estado.get("seguridad") or {},
        "pii_enmascarada": 0,
        "errores": [],
    }
    if error is not None:
        tipo = type(error).__name__
        reg["errores"].append({"tipo": "limite_pasos" if tipo == "GraphRecursionError" else "excepcion",
                               "detalle": f"{tipo}: {str(error)[:200]}"})
    # plan vacío = el planificador devolvió algo no parseable (salvo que la guardia rechazó el mensaje)
    if not reg["plan"] and not (estado.get("seguridad") or {}).get("inyeccion") and error is None:
        reg["errores"].append({"tipo": "plan_vacio", "detalle": "el planificador no devolvió un plan válido"})
    # para detectar acciones afirmadas se necesitan los resultados completos
    reg_chequeo = dict(reg, tools=[dict(t, resultado=t["resultado_completo"]) for t in tools])
    reg["errores"], reg["alertas"] = detectar_alertas(reg_chequeo)
    reg["pii_enmascarada"] = n_pii
    return reg


def tools_con_resultado(tools: list) -> list:
    """Adapta la lista de tools para extraer_contextos usando el resultado completo (sin recortar)."""
    return [dict(t, resultado=t["resultado_completo"]) for t in tools]
