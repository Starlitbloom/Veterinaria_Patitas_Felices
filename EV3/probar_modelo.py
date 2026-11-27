"""Prueba rápida: ¿tu key de OpenRouter acepta este modelo?

  set OPENROUTER_API_KEY=...            (en CMD; sin comillas)
  python probar_modelo.py nvidia/nemotron-3-ultra-550b-a55b:free
"""
import os
import sys

from langchain_openai import ChatOpenAI

modelo = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("OPENROUTER_JUDGE_MODEL", "")
if not modelo:
    sys.exit("Indica el modelo: python probar_modelo.py <id-del-modelo>")
if not os.environ.get("OPENROUTER_API_KEY"):
    sys.exit("Falta OPENROUTER_API_KEY (set OPENROUTER_API_KEY=tu_key).")
llm = ChatOpenAI(model=modelo, base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"],
                 max_tokens=300, timeout=60)
try:
    print("Respuesta del modelo:", llm.invoke("Responde solo con la palabra: ok").content)
    print("OK: tu key acepta", modelo)
except Exception as e:
    print("ERROR con", modelo, "->", type(e).__name__, str(e)[:300])
