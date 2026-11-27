"""Muestra lo que respondió el agente en uno o más casos de un run (para auditar fallas del evaluador).

  python ver_caso.py despues_reeval inf_08 fb_01
"""
import os
import sys

from evaluacion import datos

if len(sys.argv) < 3:
    sys.exit("Uso: python ver_caso.py <run_id> <caso> [<caso> ...]")
run, casos = sys.argv[1], set(sys.argv[2:])
D = datos.cargar_run(run)
if not D["trazas"]:
    sys.exit(f"No encontré trazas en {os.path.join(datos.RAIZ_RESULTADOS, run)}")
fallas = {(r.get("caso"), r.get("repeticion")): ", ".join(r["resultado"].get("fallas", []))
          for r in D["resultados"] if not r["resultado"].get("exito")}
for t in sorted((t for t in D["trazas"] if t.get("caso_id") in casos),
                key=lambda t: (t.get("caso_id"), t.get("repeticion") or 0, t.get("turno") or 0)):
    f = fallas.get((t["caso_id"], t.get("repeticion")))
    print(f"=== {t['caso_id']}  rep {t.get('repeticion')}  turno {t.get('turno')}  {'FALLA: ' + f if f else 'cumple'}")
    print("Mensaje:  ", t.get("mensaje"))
    print("Respuesta:", t.get("respuesta"))
    print("Herramientas:", ", ".join(x.get("nombre", "?") for x in t.get("tools") or []) or "-")
    print("Errores:", [e.get("tipo") for e in t.get("errores") or []] or "-", "\n")
