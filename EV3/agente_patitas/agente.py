"""Ensamblado del agente: memoria, agenda, tools, grafo, checkpointer SQLite y observabilidad (EP3)."""
import os
import sqlite3
import time
from datetime import date

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from .agenda import Agenda
from .config import LIMITE_PASOS, MODELO
from .grafo import construir_grafo
from .memoria import MemoriaLargoPlazo
from .observabilidad import Observador, RegistroTrazas, construir_registro, memoria_mb
from .tools import crear_tools

MENSAJE_FALLA_TECNICA = ("Tuve un problema técnico al procesar tu mensaje. Intenta de nuevo en un momento "
                         "o llama a la clínica.")


class AgentePatitas:
    def __init__(self, llm, datos_dir: str = "datos", dueno_id: str = "dueno_demo", hoy: date = None,
                 registro=None, seguridad: bool = True):
        """registro: RegistroTrazas donde se escriben las trazas. None = datos/trazas.jsonl; False = no registrar.
        seguridad: False desactiva las capas deterministas (solo para medir su aporte en la evaluación)."""
        os.makedirs(datos_dir, exist_ok=True)
        self.datos_dir, self.dueno_id, self.seguridad = datos_dir, dueno_id, seguridad
        self.agenda = Agenda(os.path.join(datos_dir, "agenda.json"), hoy)
        self.memoria = MemoriaLargoPlazo(os.path.join(datos_dir, "memoria_largo_plazo.json"), proteger=seguridad)
        self.tools = crear_tools(self.agenda, self.memoria, dueno_id, datos_dir)
        # Memoria de corto plazo: historial por thread_id persistido en SQLite
        self._conn = sqlite3.connect(os.path.join(datos_dir, "historial.sqlite"), check_same_thread=False)
        self.grafo = construir_grafo(llm, self.tools, self.memoria, dueno_id,
                                     checkpointer=SqliteSaver(self._conn), hoy=hoy, seguridad=seguridad)
        if registro is None:
            registro = RegistroTrazas(os.path.join(datos_dir, "trazas.jsonl"), modelo=MODELO)
        self.registro = registro or None
        self.ultimo_registro = None

    def conversar(self, texto: str, thread_id: str = "sesion-1", traza: list = None, meta: dict = None) -> str:
        """Envía un mensaje y devuelve la respuesta. Si se pasa `traza`, se llena con los eventos del flujo.
        Cada llamada genera un registro de observabilidad (self.ultimo_registro), con `meta` agregado
        (por ejemplo run_id, caso_id, repeticion). Si el grafo falla, se registra el error y se devuelve
        un mensaje seguro en vez de romper la conversación."""
        obs = Observador()
        config = {"configurable": {"thread_id": thread_id}, "recursion_limit": LIMITE_PASOS, "callbacks": [obs]}
        estado = {"plan": [], "memorias": [], "triaje": {}, "seguridad": {}}
        nodos, ultimo, error = [], "", None
        mem0, cpu0, t0 = memoria_mb(), time.process_time(), time.perf_counter()
        t_prev = t0
        try:
            for evento in self.grafo.stream({"messages": [HumanMessage(content=texto)]}, config,
                                            stream_mode="updates"):
                ahora = time.perf_counter()
                for nodo, upd in evento.items():
                    # el tiempo entre eventos consecutivos es lo que tardó el nodo (corren en serie)
                    nodos.append({"nodo": nodo, "ms": round((ahora - t_prev) * 1000, 1)})
                    for k in ("plan", "memorias", "triaje", "seguridad"):
                        if upd and k in upd:
                            estado[k] = upd[k]
                    if traza is not None:
                        traza.append(self._resumir(nodo, upd))
                    for m in (upd or {}).get("messages", []):
                        if m.type == "ai" and not getattr(m, "tool_calls", None):
                            ultimo = m.content
                t_prev = ahora
        except Exception as e:  # GraphRecursionError (límite de pasos), fallas de red/API, etc.
            error = e
            ultimo = MENSAJE_FALLA_TECNICA
            if traza is not None:
                traza.append(f"ERROR: {type(e).__name__}: {str(e)[:160]}")
        reg = construir_registro(
            texto=texto, respuesta=ultimo, thread_id=thread_id, dueno_id=self.dueno_id, obs=obs, nodos=nodos,
            estado=estado, latencia_ms=(time.perf_counter() - t0) * 1000,
            cpu_ms=(time.process_time() - cpu0) * 1000, mem_antes=mem0, mem_despues=memoria_mb(),
            error=error, meta=meta, modelo=MODELO, seguridad_activa=self.seguridad)
        reg.update(meta or {})
        self.ultimo_registro = reg
        if self.registro:
            self.registro.escribir(reg)
        return ultimo

    @staticmethod
    def _resumir(nodo, upd):
        upd = upd or {}
        if nodo == "guardia":
            s = upd.get("seguridad", {})
            return ("GUARDIA (entrada): INYECCIÓN detectada -> " + ", ".join(s.get("patrones", []))
                    if s.get("inyeccion") else "GUARDIA (entrada): sin hallazgos")
        if nodo == "rechazo":
            return "RECHAZO: respuesta fija por intento de inyección (sin llamar al LLM)"
        if nodo == "guardia_salida":
            ev = upd.get("seguridad", {}).get("salida", [])
            return f"GUARDIA (salida): bloqueó {ev}" if ev else "GUARDIA (salida): sin hallazgos"
        if nodo == "planificar":
            return f"PLAN: " + " -> ".join(f"[P{p.get('prioridad')}] {p['paso']}" for p in upd.get("plan", []))
        if nodo == "triaje":
            t = upd.get("triaje", {})
            return f"TRIAJE (reglas): {t.get('nivel')}" + (" -> ticket de derivación creado" if t.get("ticket") else "")
        if nodo == "recordar":
            return f"MEMORIA RECUPERADA: {upd.get('memorias') or 'ninguna'}"
        for m in upd.get("messages", []):
            if m.type == "ai" and getattr(m, "tool_calls", None):
                return "TOOL CALL: " + "; ".join(f"{c['name']}({c['args']})" for c in m.tool_calls)
            if m.type == "tool":
                return f"TOOL RESULT [{m.name}]: {str(m.content)[:160]}"
        return f"{nodo}"

    def cerrar(self):
        self._conn.close()
