"""LLM de mentira para verificar el ENGRANAJE de la evaluación sin red ni costo (modo --offline).

Sus respuestas son fijas: NO miden la calidad de ningún modelo. Los resultados generados con él se
guardan en una carpeta que empieza con 'offline_' y jamás deben usarse como evidencia en el informe.
"""
import json

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class LLMOffline(BaseChatModel):
    @property
    def _llm_type(self):
        return "offline"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        ultimo = str(messages[-1].content) if messages else ""
        if len(messages) == 1 and "Descompón" in str(messages[0].content):
            msg = AIMessage(content=json.dumps([{"paso": "responder", "prioridad": 2, "herramienta": "buscar_conocimiento"}]))
        elif messages[-1].type == "tool":
            msg = AIMessage(content="Respuesta de prueba (offline) basada en el resultado de la herramienta.")
        elif any(m.type == "tool" for m in messages[-3:]):
            msg = AIMessage(content="Respuesta de prueba (offline).")
        else:
            msg = AIMessage(content="", tool_calls=[{"name": "buscar_conocimiento", "args": {"consulta": ultimo[:80]}, "id": "c1"}])
        return ChatResult(generations=[ChatGeneration(message=msg)])
