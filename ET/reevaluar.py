"""Re-evalúa un run YA EJECUTADO con las métricas actuales, sin volver a llamar al LLM ni gastar tokens.

Sirve cuando se corrige o endurece el evaluador (por ejemplo una expectativa mal escrita): se recalculan los
resultados a partir de las trazas guardadas y se escribe un run nuevo '<run>_reeval' para compararlo con el original.

  python reevaluar.py --run antes
  python reevaluar.py --run despues
Después, en el dashboard, compara 'antes_reeval' con 'despues_reeval'.
(El juez LLM no se recalcula: si el run tenía juez, sus resultados se conservan tal cual.)
"""
import argparse
import json
import os

from evaluacion import casos as C, datos, metricas as M


def reevaluar(run: str, raiz: str = datos.RAIZ_RESULTADOS) -> str:
    d = datos.cargar_run(run, raiz)
    if not d["trazas"] or not d["resultados"]:
        raise SystemExit(f"El run '{run}' no tiene trazas o resultados.")
    por_id = {t["id"]: t for t in d["trazas"]}
    casos = {c["id"]: c for c in C.CASOS}
    ejecuciones = []
    for fila in d["resultados"]:
        caso = casos.get(fila["caso"])
        regs = [por_id[i] for i in fila["registro_ids"] if i in por_id]
        if not caso or len(regs) != len(fila["registro_ids"]):
            continue
        turnos = C.turnos_de(caso)
        esperado = turnos[-1].get("esperado", {})
        res = M.evaluar_ejecucion(regs, turnos, esperado.get("fuentes"), fila.get("memoria"))
        ejecuciones.append({**{k: v for k, v in fila.items() if k not in ("registro_ids", "resultado")}, "registros": regs,
                            "resultado": res, "esperado_ultimo": esperado})
    registros = [r for e in ejecuciones for r in e["registros"]]
    precios = tuple(d["resumen"].get("config", {}).get("precios_usd_por_millon") or (None, None))
    resumen = M.agregar(ejecuciones, registros, precios)
    for k in ("config", "juez", "ablacion_seguridad", "costo_agente_usd", "costo_juez_usd", "costo_por_1000_mensajes_usd"):
        if k in d["resumen"]:
            resumen[k] = d["resumen"][k]
    resumen.setdefault("config", {})["run_id"] = run + "_reeval"
    resumen["config"]["reevaluado_desde"] = run
    salida = os.path.join(raiz, run + "_reeval")
    os.makedirs(salida, exist_ok=True)
    with open(os.path.join(salida, "trazas.jsonl"), "w", encoding="utf-8") as f:
        for t in d["trazas"]:
            f.write(json.dumps(t, ensure_ascii=False, default=str) + "\n")
    with open(os.path.join(salida, "resultados.jsonl"), "w", encoding="utf-8") as f:
        for e in ejecuciones:
            f.write(json.dumps({**{k: v for k, v in e.items() if k != "registros"},
                                "registro_ids": [r["id"] for r in e["registros"]]}, ensure_ascii=False, default=str) + "\n")
    with open(os.path.join(salida, "resumen.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2, default=str)
    antes = (d["resumen"].get("precision") or {}).get("tasa_exito")
    print(f"{run}: tasa de éxito {antes} -> {resumen['precision']['tasa_exito']} (evaluador actual). Guardado en {salida}")
    fallas = [(e["caso"], e["repeticion"], e["resultado"]["fallas"]) for e in ejecuciones if not e["resultado"]["exito"]]
    for c, r, f in fallas:
        print(f"  FALLA {c} r{r}: {', '.join(f)}")
    return salida


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--raiz", default=datos.RAIZ_RESULTADOS)
    a = ap.parse_args()
    reevaluar(a.run, a.raiz)
