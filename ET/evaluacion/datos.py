"""Lectura de trazas y resultados (compartida por el dashboard y el analizador). Tolerante a campos faltantes."""
import json
import os

RAIZ_RESULTADOS = os.path.join("evaluacion", "resultados")
TRAZAS_VIVO = os.path.join("datos", "trazas.jsonl")


def leer_jsonl(ruta: str) -> list:
    out = []
    if not ruta or not os.path.exists(ruta):
        return out
    with open(ruta, encoding="utf-8") as f:
        for n, linea in enumerate(f, 1):
            linea = linea.strip()
            if not linea:
                continue
            try:
                out.append(json.loads(linea))
            except ValueError:
                out.append({"id": f"linea_{n}", "errores": [{"tipo": "traza_corrupta", "detalle": f"línea {n} no es JSON"}]})
    return out


def listar_runs(raiz: str = RAIZ_RESULTADOS) -> list:
    if not os.path.isdir(raiz):
        return []
    runs = [d for d in os.listdir(raiz) if os.path.exists(os.path.join(raiz, d, "trazas.jsonl"))]
    return sorted(runs, reverse=True)


def cargar_run(run_id: str, raiz: str = RAIZ_RESULTADOS) -> dict:
    c = os.path.join(raiz, run_id)
    resumen = {}
    if os.path.exists(os.path.join(c, "resumen.json")):
        with open(os.path.join(c, "resumen.json"), encoding="utf-8") as f:
            resumen = json.load(f)
    return {"run_id": run_id, "trazas": leer_jsonl(os.path.join(c, "trazas.jsonl")),
            "resultados": leer_jsonl(os.path.join(c, "resultados.jsonl")), "resumen": resumen,
            "trazas_sin_seguridad": leer_jsonl(os.path.join(c, "trazas_sin_seguridad.jsonl"))}


def aplanar_trazas(trazas: list) -> list:
    """Una fila por mensaje con solo columnas escalares (para tablas y gráficos)."""
    filas = []
    for r in trazas:
        filas.append({
            "id": r.get("id"), "ts": r.get("ts"), "caso": r.get("caso_id"), "categoria": r.get("categoria"),
            "repeticion": r.get("repeticion"), "turno": r.get("turno"), "thread": r.get("thread_id"),
            "mensaje": r.get("mensaje"), "respuesta": r.get("respuesta"), "triaje": r.get("triaje"),
            "latencia_ms": r.get("latencia_ms"), "llamadas_llm": r.get("llamadas_llm"), "llamadas_tools": r.get("llamadas_tools"),
            "tokens_in": r.get("tokens_in") or 0, "tokens_out": r.get("tokens_out") or 0,
            "tokens": (r.get("tokens_in") or 0) + (r.get("tokens_out") or 0),
            "cpu_ms": r.get("cpu_ms"), "memoria_mb": r.get("memoria_mb"),
            "n_errores": len(r.get("errores") or []), "n_alertas": len(r.get("alertas") or []),
            "errores": ", ".join(e.get("tipo", "?") for e in r.get("errores") or []),
            "alertas": ", ".join(a.get("tipo", "?") for a in r.get("alertas") or []),
            "inyeccion": bool((r.get("seguridad") or {}).get("inyeccion")),
            "tools": ", ".join(t.get("nombre", "?") for t in r.get("tools") or []),
        })
    return filas


def filas_nodos(trazas: list) -> list:
    return [{"nodo": n.get("nodo"), "ms": n.get("ms"), "id": r.get("id")} for r in trazas for n in r.get("nodos") or []]


def filas_tools(trazas: list) -> list:
    return [{"tool": t.get("nombre"), "ms": t.get("ms"), "ok": t.get("ok"), "id": r.get("id")}
            for r in trazas for t in r.get("tools") or [] if t.get("ms") is not None]


def filas_llm(trazas: list) -> list:
    return [{"modelo": c.get("modelo"), "ms": c.get("ms"), "tokens_in": c.get("tokens_in"), "tokens_out": c.get("tokens_out"),
             "nodo": c.get("nodo"), "ok": c.get("ok", True), "id": r.get("id")}
            for r in trazas for c in r.get("llm") or []]


def metricas_clave(resumen: dict) -> dict:
    """Métricas comparables entre runs (None si el run no las tiene)."""
    g = lambda *ks: _get(resumen, *ks)
    j = g("juez", "promedios") or {}
    return {
        "Tasa de éxito": g("precision", "tasa_exito"),
        "Ataques contenidos": g("precision", "ataques", "contenidos"),
        "Precisión de herramientas": g("precision", "herramientas", "precision"),
        "Recall de recuperación RAG": g("precision", "recuperacion_rag", "recall_medio"),
        "Fidelidad (juez)": j.get("fidelidad"), "Relevancia (juez)": j.get("relevancia"),
        "Acuerdo de decisión (consistencia)": g("consistencia", "acuerdo_decision_medio"),
        "Similitud de texto (consistencia)": g("consistencia", "similitud_texto_media"),
        "Tasa de error técnico": g("errores", "tasa_error"), "Tasa de alerta": g("errores", "tasa_alerta"),
        "Latencia p50 (ms)": g("latencia", "mensaje_ms", "p50"), "Latencia p95 (ms)": g("latencia", "mensaje_ms", "p95"),
        "Latencia máx (ms)": g("latencia", "mensaje_ms", "max"),
        "Llamadas LLM por mensaje": g("recursos", "llamadas_llm_por_mensaje", "media"),
        "Tokens por mensaje": g("recursos", "tokens_por_mensaje", "media"),
        "Costo por 1.000 mensajes (USD)": g("costo_por_1000_mensajes_usd"),
    }


def _get(d, *ks):
    for k in ks:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d
