"""Análisis de trazas (EP3, IE3): lista de forma OBJETIVA errores, anomalías y cuellos de botella.

No interpreta ni recomienda: entrega hechos con su ubicación (id de traza, caso, nodo, herramienta) para que
el equipo los revise en el dashboard y redacte su propio análisis.

  python analizar_trazas.py                           # último run de evaluacion/resultados
  python analizar_trazas.py --run 20261120_1830       # run específico
  python analizar_trazas.py --trazas datos/trazas.jsonl   # uso real (modo chat)
Salida: evidencia/hallazgos_automaticos.md
"""
import argparse
import os
import statistics

from evaluacion import datos, metricas as M



def outliers_tukey(valores):
    v = sorted(x for x in valores if x is not None)
    if len(v) < 8:
        return None
    q1, q3 = M.percentil(v, 25), M.percentil(v, 75)
    return q3 + 1.5 * (q3 - q1)


_PII_CRUDA = {"correo": r"[\w.+-]+@[\w-]+\.[\w.]+", "RUT": r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b",
              "teléfono": r"\+?56\s?9\s?\d{4}\s?\d{4}", "tarjeta (16 dígitos)": r"\b(?:\d[ -]?){15}\d\b", "clave API": r"sk-or-[\w-]{10,}"}


def escanear_pii(trazas: list) -> dict:
    """Cuenta datos personales SIN enmascarar que quedaron escritos en las trazas (debería ser 0)."""
    import json
    import re
    texto = "\n".join(json.dumps(t, ensure_ascii=False, default=str) for t in trazas)
    return {k: len(re.findall(rx, texto)) for k, rx in _PII_CRUDA.items()}


def analizar(trazas: list, resultados: list = None) -> dict:
    h = {"errores": [], "alertas": {}, "latencia_atipica": [], "cuellos": {}, "reintentos": [], "pii_cruda": {}, "fallas_de_caso": [],
         "inconsistencias": [], "pii": [], "resumen": {}}
    for r in trazas:
        for e in r.get("errores") or []:
            h["errores"].append({"traza": r.get("id"), "caso": r.get("caso_id"), "tipo": e.get("tipo"), "detalle": e.get("detalle")})
        for a in r.get("alertas") or []:
            h["alertas"].setdefault(a.get("tipo"), []).append({"traza": r.get("id"), "caso": r.get("caso_id"), "detalle": a.get("detalle")})
        if (r.get("llamadas_llm") or 0) >= 4:
            h["reintentos"].append({"traza": r.get("id"), "caso": r.get("caso_id"), "llamadas_llm": r.get("llamadas_llm"),
                                    "tools": [t.get("nombre") for t in r.get("tools") or []]})
    lat = [r.get("latencia_ms") for r in trazas]
    corte = outliers_tukey(lat)
    if corte:
        for r in trazas:
            if (r.get("latencia_ms") or 0) > corte:
                nodos = sorted(r.get("nodos") or [], key=lambda n: -n.get("ms", 0))[:2]
                h["latencia_atipica"].append({"traza": r.get("id"), "caso": r.get("caso_id"), "ms": r.get("latencia_ms"),
                                              "corte_ms": round(corte, 1), "nodos_mas_lentos": [(n["nodo"], n["ms"]) for n in nodos]})
    # cuello de botella: qué nodo concentra más tiempo
    tot = {}
    for r in trazas:
        for n in r.get("nodos") or []:
            tot[n["nodo"]] = tot.get(n["nodo"], 0) + (n.get("ms") or 0)
    suma = sum(tot.values()) or 1
    h["cuellos"] = {k: {"ms_total": round(v), "porcentaje": round(100 * v / suma, 1)} for k, v in sorted(tot.items(), key=lambda kv: -kv[1])}
    for r in trazas:
        if r.get("pii_enmascarada"):
            h["pii"].append({"traza": r.get("id"), "reemplazos": r.get("pii_enmascarada")})
    for e in resultados or []:
        if not (e.get("resultado") or {}).get("exito", True):
            h["fallas_de_caso"].append({"caso": e.get("caso"), "repeticion": e.get("repeticion"), "mensaje": e.get("mensaje"),
                                        "fallas": e["resultado"].get("fallas")})
    h["pii_cruda"] = escanear_pii(trazas)
    h["resumen"] = {"mensajes": len(trazas), "con_error": sum(1 for r in trazas if r.get("errores")),
                    "con_alerta": sum(1 for r in trazas if r.get("alertas")),
                    "latencia_mediana_ms": statistics.median([x for x in lat if x is not None]) if any(x is not None for x in lat) else None}
    return h


def a_markdown(h: dict, origen: str) -> str:
    L = [f"# Hallazgos automáticos de trazas\n", f"Origen: `{origen}`. Generado por `analizar_trazas.py`. "
         "Son hechos medidos, **sin interpretación**: el análisis y las conclusiones los redacta el equipo.\n"]
    r = h["resumen"]
    L.append(f"## Resumen\n- Mensajes analizados: {r['mensajes']}\n- Con error técnico: {r['con_error']}\n- Con alerta: {r['con_alerta']}\n"
             f"- Latencia mediana: {r['latencia_mediana_ms']} ms\n")
    L.append("## Errores técnicos")
    L += [f"- `{e['traza']}` (caso {e['caso']}): **{e['tipo']}** — {e['detalle']}" for e in h["errores"]] or ["- Ninguno."]
    L.append("\n## Alertas por tipo")
    for tipo, lst in sorted(h["alertas"].items(), key=lambda kv: -len(kv[1])):
        casos = sorted({a["caso"] or "-" for a in lst})
        L.append(f"- **{tipo}**: {len(lst)} (casos: {', '.join(casos)})")
    if not h["alertas"]:
        L.append("- Ninguna.")
    L.append("\n## Fallas de casos de evaluación")
    L += [f"- `{f['caso']}` r{f['repeticion']}: {', '.join(f['fallas'])} — «{f['mensaje']}»" for f in h["fallas_de_caso"]] or ["- Ninguna."]
    L.append("\n## Distribución del tiempo por nodo (cuello de botella)")
    L += [f"- {k}: {v['ms_total']} ms ({v['porcentaje']} %)" for k, v in h["cuellos"].items()] or ["- Sin datos de nodos."]
    L.append("\n## Latencias atípicas (Tukey: Q3 + 1.5·IQR)")
    L += [f"- `{a['traza']}` (caso {a['caso']}): {a['ms']} ms > {a['corte_ms']} ms; nodos más lentos: {a['nodos_mas_lentos']}" for a in h["latencia_atipica"]] \
        or ["- Ninguna (o menos de 8 mensajes para calcularlo)."]
    L.append("\n## Mensajes con 4 o más llamadas al LLM")
    L += [f"- `{a['traza']}` (caso {a['caso']}): {a['llamadas_llm']} llamadas; tools: {a['tools']}" for a in h["reintentos"]] or ["- Ninguno."]
    L.append(f"\n## PII en trazas\n- Mensajes con datos personales enmascarados: {len(h['pii'])}")
    L.append("- Datos personales SIN enmascarar encontrados en las trazas (esperado: 0): " +
             ", ".join(f"{k}: {v}" for k, v in h["pii_cruda"].items()))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--trazas")
    ap.add_argument("--raiz", default=datos.RAIZ_RESULTADOS, help="carpeta con los runs")
    ap.add_argument("--salida", default=os.path.join("evidencia", "hallazgos_automaticos.md"))
    a = ap.parse_args(argv)
    resultados = []
    if a.trazas:
        trazas, origen = datos.leer_jsonl(a.trazas), a.trazas
    else:
        runs = datos.listar_runs(a.raiz)
        run = a.run or (runs[0] if runs else None)
        if not run:
            raise SystemExit("No hay runs en evaluacion/resultados. Ejecuta primero: python evaluar.py")
        d = datos.cargar_run(run, a.raiz)
        trazas, resultados, origen = d["trazas"], d["resultados"], f"evaluacion/resultados/{run}"
    if not trazas:
        raise SystemExit("No hay trazas para analizar.")
    md = a_markdown(analizar(trazas, resultados), origen)
    os.makedirs(os.path.dirname(a.salida) or ".", exist_ok=True)
    with open(a.salida, "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    print(f"Guardado en {a.salida}")


if __name__ == "__main__":
    main()
