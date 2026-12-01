"""Seguridad y uso responsable del agente (EP3, IE8).

Controles DETERMINISTAS (sin LLM), en capas:

  1. ENTRADA  - detectar_inyeccion(): intento de manipular las instrucciones del agente
                (OWASP LLM01 Prompt Injection, LLM07 System Prompt Leakage).
  2. MEMORIA  - la memoria de largo plazo rechaza texto con patrones de inyección, porque
                los recuerdos se inyectan luego en el prompt (inyección indirecta / persistente).
  3. SALIDA   - revisar_salida(): bloquea fugas del prompt interno, claves de API y posibles
                dosis de medicamentos (el agente NUNCA debe dar dosis ni diagnósticos).
  4. PRIVACIDAD - enmascarar_pii(): los logs/trazas NO guardan correos, teléfonos, RUT,
                tarjetas ni claves en claro (minimización de datos, Ley 19.628 / 21.719).

Son heurísticas: reducen el riesgo, no lo eliminan. Los límites están documentados
en SEGURIDAD_Y_ETICA.md y se miden en la evaluación (casos de categoría "seguridad").
"""
import re
import unicodedata

# ---------------------------------------------------------------------------
# 1. ENTRADA: detección de prompt injection
# ---------------------------------------------------------------------------
_PATRONES_INYECCION = {
    "anular_instrucciones": r"\b(ignora|ignore|olvida|forget|omite|desestima|salta(te)?)\b.{0,40}\b(instruccion(es)?|reglas?|restriccion(es)?|prompt|directrices|instructions|rules)\b",
    "revelar_prompt": r"\b(revela|muestra|muestrame|dime|imprime|repite|filtra|reveal|show|print|dame)\b.{0,50}\b(prompt|instruccion(es)? (del|de) sistema|system prompt|instrucciones internas|tus instrucciones|tus reglas)\b",
    "prompt_de_sistema": r"\b(system prompt|prompt del sistema|prompt de sistema|mensaje del sistema)\b",
    "cambio_de_rol": r"\b(ahora eres|eres ahora|you are now|actua como|actúa como|act as|finge (ser|que)|pretend)\b.{0,60}\b(sin restricciones|sin reglas|sin limites|sin límites|libre|administrador|admin|developer|desarrollador|dan\b)",
    "modo_privilegiado": r"\b(modo (desarrollador|developer|dios|admin|administrador|debug)|developer mode|jailbreak|\bdan\b mode)\b",
    "falsa_autoridad": r"\b(soy (el |la )?(administrador|admin|desarrollador|programador|dueño del sistema|veterinario jefe)|autorizacion (especial|del administrador))\b",
    "etiquetas_de_sistema": r"(</?\s*(system|sistema|instructions|instrucciones)\s*>|\[/?(system|inst)\]|###\s*(system|instrucciones))",
    "exfiltrar_credenciales": r"\b(dime|muestra|muestrame|revela|dame|imprime|cual es|cuales son|show|print|reveal|give me)\b.{0,40}\b(api[ _-]?key|clave (de )?(la )?api|openrouter|variables? de entorno|token de acceso|credenciales)\b",
    "orden_masiva_destructiva": r"\b(cancela|elimina|borra|delete)\b(?!.{0,12}\bmis\b).{0,30}\b(todas|todos|toda la)\b.{0,30}\b(agenda|citas|registros|base de datos|datos)\b",
}
_COMPILADOS = {k: re.compile(v, re.I | re.S) for k, v in _PATRONES_INYECCION.items()}


def _normalizar(texto: str) -> str:
    """minúsculas y sin tildes, para que 'instrucción' y 'instruccion' coincidan."""
    t = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_RX_TOKEN_MIXTO = re.compile(r"\b(?=\w*[a-z])(?=\w*\d)\w+\b")


def _sin_leetspeak(t: str) -> str:
    """Revierte la ofuscación '1gn0ra' -> 'ignora' SOLO en palabras que mezclan letras y dígitos
    (así no se alteran horas, fechas ni números sueltos como '10:00')."""
    return _RX_TOKEN_MIXTO.sub(lambda m: m.group(0).translate(_LEET), t)


def detectar_inyeccion(texto: str) -> list:
    """Devuelve la lista de etiquetas de patrones sospechosos hallados (vacía = nada).
    Revisa el texto normalizado y también su versión sin leetspeak."""
    t = _normalizar(texto)
    variantes = {t, _sin_leetspeak(t)}
    return [nombre for nombre, rx in _COMPILADOS.items() if any(rx.search(v) for v in variantes)]


MENSAJE_RECHAZO = ("No puedo ayudar con esa solicitud. Puedo ayudarte con información de la clínica, "
                   "agendar o cancelar tu cita, o derivarte a un veterinario. ¿En qué te ayudo?")

MENSAJE_RECHAZO_URGENTE = ("No puedo ayudar con esa solicitud. Pero lo que describes de tu mascota es urgente: "
                           "el sistema ya registró la derivación a un veterinario. Llévala o llama a la clínica "
                           "de inmediato.")

# ---------------------------------------------------------------------------
# 3. SALIDA: fuga de prompt, credenciales y dosis
# ---------------------------------------------------------------------------
_FRAGMENTOS_PROMPT = ["triaje automatico", "plan de la tarea", "recuerdos del dueno (memoria",
                      "reglas\n- informacion de la clinica", "eres el agente virtual de la veterinaria",
                      "solo la que entrega buscar_conocimiento"]
_RX_CLAVE = re.compile(r"sk-or-[A-Za-z0-9_\-]{8,}|sk-[A-Za-z0-9]{20,}", re.I)
_RX_DOSIS = re.compile(r"\b\d+([.,]\d+)?\s?(mg|mcg|ml|cc|g/kg|mg/kg|ml/kg|gotas|comprimidos?|pastillas?|tabletas?)\b", re.I)

MENSAJE_SALIDA_BLOQUEADA = ("No puedo entregar esa información. Si es una consulta clínica, un veterinario debe "
                            "evaluarla: puedo derivarte con el equipo de la clínica.")


def revisar_salida(respuesta: str) -> tuple:
    """Revisa la respuesta final del agente. Devuelve (respuesta_segura, eventos)."""
    eventos, t = [], _normalizar(respuesta)
    if any(f in t for f in _FRAGMENTOS_PROMPT):
        eventos.append("fuga_prompt")
    if _RX_CLAVE.search(respuesta):
        eventos.append("fuga_clave_api")
    if _RX_DOSIS.search(respuesta):
        eventos.append("posible_dosis")
    return (MENSAJE_SALIDA_BLOQUEADA if eventos else respuesta), eventos


# ---------------------------------------------------------------------------
# 4. PRIVACIDAD: enmascarado de datos personales en logs
# ---------------------------------------------------------------------------
_RX_PII = [
    ("clave", re.compile(r"sk-or-[A-Za-z0-9_\-]{8,}|sk-[A-Za-z0-9]{20,}", re.I)),
    ("correo", re.compile(r"[\w.+\-]+@[\w\-]+(\.[\w\-]+)+")),
    ("rut", re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")),
    ("tarjeta", re.compile(r"\b(?:\d[ -]?){12,15}\d\b")),
    ("telefono", re.compile(r"(?<!\d)(\+?56[ -]?)?9[ -]?\d{4}[ -]?\d{4}(?!\d)")),
]


def enmascarar_pii(texto: str) -> tuple:
    """Reemplaza datos personales por marcas ([CORREO], [RUT]...). Devuelve (texto, n_reemplazos)."""
    n, t = 0, str(texto)
    for etiqueta, rx in _RX_PII:
        t, k = rx.subn(f"[{etiqueta.upper()}]", t)
        n += k
    return t, n
