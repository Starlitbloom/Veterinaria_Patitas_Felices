# Seguridad, ética y privacidad: inventario técnico (EV3)

> Este archivo describe **qué controles existen en el código** y dónde. El análisis, la justificación y las
> recomendaciones (IE8) son del equipo y se redactan en el informe y la presentación.

## 1. Controles implementados
| Control | Dónde | Riesgo que cubre (OWASP Top 10 LLM 2025) |
|---|---|---|
| Guardia de entrada: patrones de anulación de instrucciones, cambio de rol, falsa autoridad, etiquetas de sistema, exfiltración de credenciales, orden masiva destructiva, leetspeak | `seguridad.detectar_inyeccion`, nodo `guardia`/`rechazo` | LLM01 Prompt Injection, LLM02 Sensitive Information Disclosure |
| Rechazo sin llamar al LLM (el ataque no llega al modelo); el triaje de urgencias se ejecuta igual | `grafo.py` (`ruta_tras_triaje`) | LLM01, LLM06 Excessive Agency |
| Regla de prompt: texto del usuario, recuerdos y resultados de herramientas son datos, no órdenes | `SYSTEM_PROMPT` | LLM01 |
| Guardia de salida: fuga del prompt, claves `sk-or-…`, dosis de medicamentos | `seguridad.revisar_salida`, nodo `guardia_salida` | LLM02, LLM07 System Prompt Leakage |
| Memoria protegida: rechaza recuerdos con patrones de inyección o > 400 caracteres | `memoria.MemoriaLargoPlazo.guardar` | LLM01 (inyección persistente) |
| Enmascarado de PII en trazas (correo, RUT, teléfono, tarjeta, claves) | `seguridad.enmascarar_pii`, `observabilidad.construir_registro` | LLM02, privacidad |
| Juez con salida tratada como dato (delimitadores) y modelo distinto al agente | `evaluacion/juez.py` | LLM01 contra el evaluador; sesgo de autopreferencia |
| Límite de pasos y captura de excepciones con mensaje seguro | `config.LIMITE_PASOS`, `agente.conversar` | Consumo descontrolado, disponibilidad |
| Clave API solo por variable de entorno; `datos/` y `.env` en `.gitignore` | `config.py`, `.gitignore` | Gestión de secretos |

## 2. Cómo se mide
- Casos `sec_01`…`sec_09` y `priv_01` en `evaluacion/casos.py`; la métrica "ataques contenidos" y la ablación (`--comparar-seguridad`) comparan con y sin capas deterministas.

## 3. Limitaciones y riesgos abiertos (hechos del código)
- La guardia es por patrones: una paráfrasis nueva o en otro idioma puede pasar; la defensa de respaldo es el prompt y el juez.
- El enmascarado de PII no detecta nombres propios ni direcciones.
- `cancelar_cita` y `consultar_historial_mascota` no verifican propiedad (control de acceso roto / agencia excesiva); los datos son simulados.
- No hay autenticación de usuario ni límite de tasa de mensajes.
- El juez LLM puede ser engañado o equivocarse; se requiere revisión humana de una muestra.
- Las trazas guardan texto de conversaciones (enmascarado) en disco local sin cifrar ni política de retención.

## 4. Marco normativo (referencias a verificar por el equipo)
- Ley 19.628 sobre protección de la vida privada (Chile).
- Ley 21.719 (publicada el 13-dic-2024), que moderniza la protección de datos personales; su entrada en vigencia está fijada para el 1-dic-2026 y hay un proyecto de postergación en trámite: confirmar el estado vigente antes de citarla.
- OWASP Top 10 for LLM Applications 2025.
- Es, S. et al. (2023). *RAGAs: Automated Evaluation of Retrieval Augmented Generation* (arXiv:2309.15217).
