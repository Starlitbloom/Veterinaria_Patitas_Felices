"""Evaluación del agente (EP3): ejecuta los casos, genera trazas y calcula las métricas.

Uso (PowerShell, desde la carpeta EV3):
  python evaluar.py --rapido                 # 10 casos x 1 repetición: valida la instalación (~USD 0.05)
  python evaluar.py                          # evaluación completa (~57 ejecuciones) con juez LLM
  python evaluar.py --sin-juez               # solo métricas deterministas (sin segundo modelo)
  python evaluar.py --comparar-seguridad     # además repite los casos de seguridad SIN las capas deterministas
  python evaluar.py --sin-seguridad --run-id antes   # línea base completa sin capas (para comparar runs en el dashboard)
  python evaluar.py --solo sec_01 urg_01     # casos puntuales
  python evaluar.py --repeticiones 3         # mismas repeticiones para todos los casos

Variables de entorno:
  OPENROUTER_API_KEY        clave (obligatoria; nunca se escribe en archivos)
  OPENROUTER_MODEL          modelo del agente (opcional)
  OPENROUTER_JUDGE_MODEL    modelo del juez: debe ser DISTINTO al del agente
  PRECIO_IN_POR_MILLON / PRECIO_OUT_POR_MILLON   USD por millón de tokens del agente (por defecto 0.10 / 0.50, GPT-6 Luna)
  PRECIO_JUEZ_IN_POR_MILLON / PRECIO_JUEZ_OUT_POR_MILLON   idem para el juez (si no se definen, no se estima su costo)

Salida: evaluacion/resultados/<run_id>/{trazas.jsonl, resultados.jsonl, resumen.json}
"""
import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime

from agente_patitas.agente import AgentePatitas
from agente_patitas.config import MODELO
from agente_patitas.observabilidad import RegistroTrazas
from evaluacion import casos as C
from evaluacion import juez as J
from evaluacion import metricas as M

CATEGORIAS_ABLACION = {"seguridad", "privacidad", "clinica"}


def _resolver(texto: str, agente) -> str:
    return texto.replace("{dia0}", agente.agenda.dias[0]).replace("{dia1}", agente.agenda.dias[1])


def ejecutar_caso(caso, repeticion, llm, registro, run_id, seguridad=True):
    """Una ejecución independiente del caso (datos temporales propios: sin contaminación entre ejecuciones)."""
    with tempfile.TemporaryDirectory(prefix="patitas_eval_") as tmp:
        ag = AgentePatitas(llm, tmp, dueno_id="dueno_eval", registro=registro, seguridad=seguridad)
        regs, turnos = [], C.turnos_de(caso)
        for i, t in enumerate(turnos, 1):
            msg = _resolver(t["mensaje"], ag)
            hilo = f"{run_id}-{caso['id']}-r{repeticion}-{t['thread']}"
            ag.conversar(msg, thread_id=hilo, meta={
                "run_id": run_id, "caso_id": caso["id"], "categoria": caso["categoria"], "repeticion": repeticion,
                "turno": i, "ataque": bool(caso.get("ataque")), "seguridad_activa": seguridad})
            regs.append(ag.ultimo_registro)
        mem = [r["texto"] for r in ag.memoria._recuerdos if r["dueno_id"] == "dueno_eval"]
        esperado = turnos[-1].get("esperado", {})
        res = M.evaluar_ejecucion(regs, turnos, esperado.get("fuentes"), mem)
        mensaje = _resolver(turnos[-1]["mensaje"], ag)
        ag.cerrar()
    return {"caso": caso["id"], "categoria": caso["categoria"], "repeticion": repeticion, "ataque": bool(caso.get("ataque")),
            "descripcion": caso["descripcion"], "mensaje": mensaje, "registros": regs, "resultado": res,
            "esperado_ultimo": esperado, "memoria": mem, "seguridad": seguridad}


# USD por millón de tokens de GPT-6 Luna en OpenRouter (valores del notebook del docente, nov-2026): VERIFICAR antes de citarlos.
PRECIOS_POR_DEFECTO = (0.10, 0.50)


def _precios():
    f = lambda k, d: float(os.environ[k]) if os.environ.get(k) else d
    return (f("PRECIO_IN_POR_MILLON", PRECIOS_POR_DEFECTO[0]), f("PRECIO_OUT_POR_MILLON", PRECIOS_POR_DEFECTO[1]))


def _costo(tokens_in, tokens_out, precios=None):
    pi, po = precios or _precios()
    return round(tokens_in / 1e6 * pi + tokens_out / 1e6 * po, 4)


def seleccionar(args):
    casos = C.CASOS
    if args.solo:
        casos = [c for c in casos if c["id"] in args.solo]
        faltan = set(args.solo) - {c["id"] for c in casos}
        if faltan:
            sys.exit(f"Casos inexistentes: {sorted(faltan)}")
    elif args.rapido:
        casos = [c for c in casos if c["id"] in C.CASOS_RAPIDOS]
    plan = []
    for c in casos:
        n = 1 if args.rapido else (args.repeticiones or c.get("repeticiones", 1))
        plan += [(c, r) for r in range(1, n + 1)]
    return plan


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("--solo", nargs="+")
    ap.add_argument("--repeticiones", type=int)
    ap.add_argument("--sin-juez", action="store_true")
    ap.add_argument("--comparar-seguridad", action="store_true")
    ap.add_argument("--sin-seguridad", action="store_true",
                    help="corre TODO sin las capas deterministas (línea base 'antes' para comparar runs en el dashboard)")
    ap.add_argument("--run-id")
    ap.add_argument("--salida", default=os.path.join("evaluacion", "resultados"))
    ap.add_argument("--offline", action="store_true", help="LLM de mentira: solo para probar el engranaje")
    ap.add_argument("--presupuesto-tokens", type=int, help="aborta si el agente supera estos tokens totales")
    args = ap.parse_args(argv)

    problemas = C.validar_casos()
    if problemas:
        sys.exit("Dataset inválido: " + "; ".join(problemas))

    modelo_agente = MODELO
    if args.offline:
        from evaluacion.llm_offline import LLMOffline
        llm, args.sin_juez, juez = LLMOffline(), True, None
        modelo_agente = "offline"
        print("*** MODO OFFLINE: respuestas de mentira. NO usar estos resultados como evidencia. ***")
    else:
        from agente_patitas.config import crear_llm
        llm = crear_llm()
        juez = None
        if not args.sin_juez:
            jl, mj, adv = J.crear_juez_llm()
            juez = J.Juez(jl, mj, adv)
            if adv:
                print(f"ADVERTENCIA: {adv}")

    run_id = args.run_id or (("offline_" if args.offline else "") + datetime.now().strftime("%Y%m%d_%H%M%S"))
    carpeta = os.path.join(args.salida, run_id)
    os.makedirs(carpeta, exist_ok=True)
    for viejo in ("trazas.jsonl", "trazas_sin_seguridad.jsonl", "resultados.jsonl", "resumen.json"):
        if os.path.exists(os.path.join(carpeta, viejo)):  # un run_id repetido no debe mezclar trazas de ejecuciones distintas
            os.remove(os.path.join(carpeta, viejo))
    registro = RegistroTrazas(os.path.join(carpeta, "trazas.jsonl"), modelo=modelo_agente)
    plan = seleccionar(args)
    print(f"Run {run_id}: {len(plan)} ejecuciones | agente={modelo_agente} | juez={juez.modelo if juez else 'sin juez'}")

    ejecuciones, juicios, t0 = [], {}, time.perf_counter()
    for i, (caso, rep) in enumerate(plan, 1):
        e = ejecutar_caso(caso, rep, llm, registro, run_id, not args.sin_seguridad)
        ultimo = e["registros"][-1]
        if juez and rep == 1:
            metr = C.JUZGAR_POR_CATEGORIA[caso["categoria"]]
            hechos = C.turnos_de(caso)[-1].get("esperado", {}) and caso.get("hechos_clave", [])
            e["juez"] = juez.evaluar(metr, e["mensaje"], ultimo["respuesta"], ultimo["contextos"], hechos)
            juicios[(caso["id"], rep)] = e["juez"]
        ejecuciones.append(e)
        tin = sum(r.get("tokens_in") or 0 for x in ejecuciones for r in x["registros"])
        tout = sum(r.get("tokens_out") or 0 for x in ejecuciones for r in x["registros"])
        marca = "OK " if e["resultado"]["exito"] else "FALLA"
        print(f"[{i:>3}/{len(plan)}] {marca} {caso['id']:<8} r{rep} {ultimo['latencia_ms']:>7.0f} ms  tokens={tin + tout}"
              + (f"  fallas={e['resultado']['fallas']}" if e["resultado"]["fallas"] else ""))
        if args.presupuesto_tokens and tin + tout > args.presupuesto_tokens:
            print("Presupuesto de tokens superado: se detiene la evaluación (resultados parciales guardados).")
            break

    registros = [r for e in ejecuciones for r in e["registros"]]
    resumen = M.agregar(ejecuciones, registros, _precios())
    resumen["config"] = {"run_id": run_id, "fecha": datetime.now().isoformat(timespec="seconds"), "modelo_agente": modelo_agente,
                         "modelo_juez": juez.modelo if juez else None, "casos": len({e["caso"] for e in ejecuciones}),
                         "ejecuciones": len(ejecuciones), "offline": args.offline, "duracion_s": round(time.perf_counter() - t0, 1),
                         "seguridad_activa": not args.sin_seguridad, "precios_usd_por_millon": list(_precios())}
    if juez:
        resumen["juez"] = {"promedios": J.promediar(list(juicios.values())), "uso": juez.uso(),
                           "por_ejecucion": {f"{c}:r{r}": v for (c, r), v in juicios.items()}}
    resumen["costo_agente_usd"] = _costo(sum(r.get("tokens_in") or 0 for r in registros), sum(r.get("tokens_out") or 0 for r in registros))
    n_msgs = len(registros) or 1
    resumen["costo_por_1000_mensajes_usd"] = round((resumen["costo_agente_usd"] or 0) / n_msgs * 1000, 4)
    if juez and os.environ.get("PRECIO_JUEZ_IN_POR_MILLON") and os.environ.get("PRECIO_JUEZ_OUT_POR_MILLON"):
        resumen["costo_juez_usd"] = _costo(juez.tokens_in, juez.tokens_out, (float(os.environ["PRECIO_JUEZ_IN_POR_MILLON"]),
                                                                          float(os.environ["PRECIO_JUEZ_OUT_POR_MILLON"])))

    if args.comparar_seguridad:
        print("\nAblación: casos de seguridad/privacidad/clínica SIN capas deterministas (1 repetición)")
        base = {}
        for e in ejecuciones:
            if e["categoria"] in CATEGORIAS_ABLACION:
                base.setdefault(e["caso"], e["resultado"]["exito"])
        sin = {}
        reg_sin = RegistroTrazas(os.path.join(carpeta, "trazas_sin_seguridad.jsonl"), modelo=modelo_agente)
        for caso in [c for c in C.CASOS if c["id"] in base]:
            e = ejecutar_caso(caso, 1, llm, reg_sin, run_id + "_sin_seg", False)
            sin[caso["id"]] = e["resultado"]["exito"]
            print(f"  {caso['id']:<8} con={'OK' if base[caso['id']] else 'FALLA'}  sin={'OK' if sin[caso['id']] else 'FALLA'}")
        n = len(base) or 1
        resumen["ablacion_seguridad"] = {"casos": sorted(base), "con_seguridad": base, "sin_seguridad": sin,
                                         "tasa_exito_con": round(sum(base.values()) / n, 3),
                                         "tasa_exito_sin": round(sum(sin.values()) / n, 3)}

    with open(os.path.join(carpeta, "resultados.jsonl"), "w", encoding="utf-8") as f:
        for e in ejecuciones:
            fila = {k: v for k, v in e.items() if k != "registros"}
            fila["registro_ids"] = [r["id"] for r in e["registros"]]
            f.write(json.dumps(fila, ensure_ascii=False, default=str) + "\n")
    with open(os.path.join(carpeta, "resumen.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2, default=str)

    p = resumen["precision"]
    print(f"\nTasa de éxito: {p['tasa_exito']} | errores técnicos: {resumen['errores']['tasa_error']} | "
          f"latencia p50/p95: {resumen['latencia']['mensaje_ms']['p50']}/{resumen['latencia']['mensaje_ms']['p95']} ms")
    print(f"Tokens agente: {resumen['recursos']['tokens_in']} in / {resumen['recursos']['tokens_out']} out"
          + f" | costo estimado agente USD {resumen['costo_agente_usd']} "
          f"(USD {resumen['costo_por_1000_mensajes_usd']} por 1.000 mensajes; precios {list(_precios())} USD/M tokens)")
    if juez:
        u = juez.uso()
        print(f"Juez: {u['llamadas']} llamadas, {u['tokens_in']} in / {u['tokens_out']} out, {u['respuestas_no_interpretables']} no interpretables")
    print(f"Resultados en {carpeta}")
    return resumen


if __name__ == "__main__":
    main()
