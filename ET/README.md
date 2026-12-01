# Agente Patitas Felices · ET: Evaluación Final Transversal

**Carpeta ET:** prototipo final entregado en la EFT (ISY0101). Parte del agente de la EV3 e incorpora: `LIMITE_PASOS = 24`, normalización de especie en `agenda.py`, criterios de evaluación corregidos, la arquitectura completa (`arquitectura_patitas_felices_et.png`), el cuaderno Colab `Patitas_Felices_ET.ipynb` con todo el código, y una pestaña **Caso y arquitectura** en el dashboard (7 pestañas).

Agente conversacional de la Veterinaria Patitas Felices (Rancagua), construido con **LangGraph** y un LLM vía **OpenRouter** (EV2). La **EV3** le agrega **observabilidad**: trazas por mensaje, métricas de precisión, consistencia, errores, latencia y recursos, un juez LLM, un dashboard interactivo y capas de seguridad.

**Integrantes:** María Calfileo, Stephanie Chamorro.
**Docente:** Juan Burgueño · **Asignatura:** Ingeniería de Soluciones con IA.

![Arquitectura ET](arquitectura_patitas_felices_et.png)

## Qué se agregó en la EV3
| Pieza | Archivo | Para qué |
|---|---|---|
| Observador | `agente_patitas/observabilidad.py` | Callbacks de LangChain: latencia y tokens por llamada al LLM y por herramienta, errores, CPU y memoria. Cada mensaje genera un registro JSON (con datos personales enmascarados): en `evaluacion/resultados/<corrida>/trazas.jsonl` al evaluar y en `datos/trazas.jsonl` al usar el agente en vivo. |
| Seguridad | `agente_patitas/seguridad.py` | Guardia de entrada (prompt injection), guardia de salida (fuga de prompt/clave, dosis), memoria protegida y enmascarado de PII. Ver `SEGURIDAD_Y_ETICA.md`. |
| Casos de evaluación | `evaluacion/casos.py` | 41 casos con variabilidad de redacción, tarea, datos disponibles y ataques (57 ejecuciones por corrida, 61 mensajes). |
| Métricas | `evaluacion/metricas.py` | Éxito, precisión/recall de herramientas y de recuperación, consistencia entre repeticiones, frecuencia de errores, latencia p50/p95 por nodo y herramienta, tokens, CPU, memoria, costo. |
| Juez LLM | `evaluacion/juez.py` | Fidelidad, relevancia, precisión/recall del contexto y adherencia a reglas (estilo RAGAS), con un **modelo distinto** al del agente (variable `OPENROUTER_JUDGE_MODEL`). |
| Ejecutor | `evaluar.py` | Corre los casos, guarda `trazas.jsonl`, `resultados.jsonl` y `resumen.json`; opcional ablación de las capas de seguridad. |
| Re-evaluación | `reevaluar.py` | Vuelve a aplicar los criterios del evaluador sobre una corrida ya guardada, **sin llamar al modelo** (genera `<corrida>_reeval`). |
| Inspector de casos | `ver_caso.py` | Muestra mensaje, respuesta, herramientas, errores y fallas de un caso en una corrida. |
| Prueba de modelo | `probar_modelo.py` | Verifica que un modelo de OpenRouter responde con la key del equipo (útil para elegir el juez). |
| Dashboard | `dashboard.py` | Streamlit con 7 pestañas: Calidad y precisión, Consistencia, Latencia y recursos, Errores y trazas, Seguridad, Comparación entre corridas. |
| Análisis de trazas | `analizar_trazas.py` | Lista objetiva de errores, alertas, latencias atípicas y cuellos de botella en `evidencia/hallazgos_automaticos.md`. |

## Métricas (qué mide cada una)
- **Precisión:** tasa de éxito por caso (cumple todas sus expectativas), precisión/recall de herramientas, recall/precisión de la recuperación RAG, fidelidad y relevancia (juez).
- **Consistencia:** el mismo mensaje repetido; acuerdo de decisión (triaje, herramientas, rechazo) y similitud TF-IDF de las respuestas.
- **Frecuencia de errores:** errores técnicos (herramienta fallida, respuesta vacía, límite de pasos, excepción) y alertas (acción afirmada sin herramienta, sin resultados RAG, conflicto de agenda, inyección detectada, etc.).
- **Latencia:** por mensaje, por nodo del grafo, por llamada al LLM y por herramienta (p50, p95, máximo).
- **Recursos:** tokens de entrada/salida/razonamiento, llamadas por mensaje, CPU, memoria y costo estimado.

## Corridas comparadas
Las tres corridas usan el mismo evaluador (criterios corregidos, ver abajo), el mismo juez (`nvidia/nemotron-3-ultra-550b-a55b:free`) y el agente `openai/gpt-6-luna`. Los nombres son los de las carpetas en `evaluacion/resultados/`.

| Corrida | Qué cambia | Éxito | Mensajes con error | RAG recall | Juez: relevancia / política |
|---|---|---|---|---|---|
| `con_juez_reeval` (A) | Configuración inicial (`LIMITE_PASOS = 14`) | 0,947 | 1 de 61 (1,6 %) | 0,750 | 0,850 / 0,947 |
| `con_sinonimos_reeval` (B) | Catálogo de vacunas con especies explícitas | 0,930 | 3 de 61 (4,9 %) | 0,944 | 0,850 / 0,800 |
| `con_limite24_reeval` (C) | B + `LIMITE_PASOS = 24` | 1,000 | 0 de 61 (0 %) | 0,944 | 0,883 / 0,900 |

Correcciones aplicadas:
1. **Catálogo de vacunas** (`agente_patitas/conocimiento.py`): se nombran las especies de cada vacuna para que el RAG recupere el pasaje en `inf_08`.
2. **Criterios del evaluador** (`evaluacion/casos.py`, casos `fb_01` y `ag_04`): dos fallos eran de la expresión regular, no del agente. Se corrigieron y se re-evaluaron las tres corridas con `reevaluar.py`.
3. **`LIMITE_PASOS` 14 → 24** (`agente_patitas/config.py`): eliminó los errores `limite_pasos`.
4. **Normalización de especie** (`agente_patitas/agenda.py`): "gata", "perra" y "coneja" se convierten a "gato", "perro" y "conejo" antes de validar; en `ag_04` desaparece el reintento de `agendar_cita`. Medido en la corrida `con_especie` (solo `ag_04`, 3 repeticiones, sin juez), aparte de las corridas A, B y C.

## Ejecución paso a paso
Windows, CMD (usar la carpeta interna del proyecto, la que contiene `evaluar.py`):
```bat
cd ET
pip install -r requirements.txt
set OPENROUTER_API_KEY=tu-key
set OPENROUTER_JUDGE_MODEL=otro/modelo
set PYTHONUTF8=1

python -m pytest -q tests
python evaluar.py --rapido
python evaluar.py --repeticiones 3 --run-id mi_corrida
python reevaluar.py --run mi_corrida
python ver_caso.py mi_corrida ag_04
streamlit run dashboard.py
python analizar_trazas.py
python main.py --demo
```
PowerShell: `$env:OPENROUTER_API_KEY = "tu-key"` (y análogo para las demás variables). Linux/Mac: `export VARIABLE=valor`.

- La key **nunca** va en el código ni en el repositorio, y cada terminal nueva necesita volver a definir las variables.
- `python -m pytest -q tests` ejecuta 41 pruebas, sin red ni costo (`evidencia/pruebas_pytest.txt`).
- `python probar_modelo.py <modelo>` comprueba que un modelo responde antes de usarlo como juez.
- Opciones de `evaluar.py`: `--rapido`, `--solo`, `--repeticiones`, `--sin-juez`, `--comparar-seguridad`, `--sin-seguridad`, `--run-id`, `--salida`, `--offline`, `--presupuesto-tokens` (`python evaluar.py --help`).
- Para comparar corridas en el dashboard, elige una en la barra lateral y la otra en "Comparación".
- Costo: por defecto 0,10 / 0,50 USD por millón de tokens (precios de GPT-6 Luna del notebook del docente; verifícalos); se cambia con `PRECIO_IN_POR_MILLON` y `PRECIO_OUT_POR_MILLON`.
- `--offline` usa un LLM de mentira solo para probar el engranaje; sus resultados (carpeta `offline_*`) **no son evidencia**.
- El dashboard carga sus imágenes desde la carpeta `assets/` junto a `dashboard.py`.

## Estructura
```
ET/
├── main.py  evaluar.py  reevaluar.py  ver_caso.py  probar_modelo.py
├── dashboard.py  analizar_trazas.py  assets/
├── requirements.txt  README.md  SEGURIDAD_Y_ETICA.md  arquitectura_patitas_felices_et.png  Patitas_Felices_ET.ipynb
├── agente_patitas/    # grafo, tools, memoria, agenda, conocimiento, observabilidad, seguridad
├── evaluacion/        # casos, metricas, juez, datos, resultados/<corrida>/ (trazas, resultados, resumen)
├── tests/             # 41 pruebas (orquestación, seguridad, observabilidad)
├── bocetos/           # bocetos de diseño del dashboard (ver nota abajo)
├── evidencia/         # salidas reales: capturas, pruebas_pytest.txt, hallazgos_automaticos.md
└── informe/           # informe técnico (Word/PDF)
```
`bocetos/` y `evidencia/` se completan con material **real** del equipo (boceto del dashboard y capturas de la ejecución).

## Límites conocidos de la medición
- Cada corrida es una sola ejecución de 57 casos con un modelo no determinista; diferencias de pocos puntos pueden ser variación normal.
- Las expectativas por caso usan expresiones regulares: una respuesta correcta con otra redacción puede marcarse como falla. Los criterios de `fb_01` y `ag_04` se corrigieron después de ver las respuestas y se aplicaron a las tres corridas; la corrida C acumula dos correcciones.
- La similitud TF-IDF es léxica, no semántica.
- El juez LLM es probabilístico y gratuito: 7–8 de 81–82 llamadas por corrida no fueron interpretables, y para medir la fidelidad solo recibe los pasajes recuperados por el RAG (`evaluacion/juez.py`, método `fidelidad`), sin la memoria de largo plazo ni los resultados de las herramientas; por eso puede marcar como "sin respaldo" respuestas que vienen de ahí (por ejemplo `mem_01`, `mem_02`, `mem_03` y `ag_05`). La fidelidad no se calcula cuando el agente no usó el RAG. Conviene revisar a mano una muestra.
- Pocas repeticiones (3) en 8 casos: las cifras de consistencia son indicativas, no estadísticas.
- `cancelar_cita` y `consultar_historial_mascota` no validan que la cita o mascota pertenezca al dueño (datos simulados).

---

# Detalle de la arquitectura base (EV2)

## Arquitectura
Por cada mensaje, el grafo (`agente_patitas/grafo.py`) recorre: `guardia → recordar → triaje → {rechazo | planificar → agente ⇄ herramientas → guardia_salida}`.

| Nodo | Qué hace |
|---|---|
| `guardia` | (EV3) Detecta intentos de inyección de prompt en la entrada, sin LLM. |
| `recordar` | Recupera recuerdos del dueño por similitud semántica (memoria de largo plazo). |
| `triaje` | Reglas fijas (sin LLM): si el mensaje tiene señales urgentes, crea el ticket de derivación en código. El agente recibe el resultado y no puede olvidar ni inventar la derivación. Si hay inyección, enruta a `rechazo`. |
| `rechazo` | (EV3) Respuesta fija, sin LLM, ante un ataque detectado. |
| `planificar` | El LLM descompone la petición en pasos con prioridad (1 = urgente); el código los ordena. |
| `agente` | LLM con *tool calling*. Su prompt incluye reglas, recuerdos, plan y una ventana recortada del historial. |
| `herramientas` | `ToolNode` ejecuta las tools; el resultado vuelve al agente, que replanifica si un paso falla. |
| `guardia_salida` | (EV3) Revisa la respuesta final: fuga de prompt o clave y dosis de medicamentos. |

### Herramientas (`agente_patitas/tools.py`)
| Tipo | Tool | Efecto |
|---|---|---|
| Consulta | `buscar_conocimiento` | RAG (TF-IDF + coseno) sobre FAQ, horarios, vacunas, guía SAG |
| Consulta | `consultar_disponibilidad` | Horas libres de una fecha |
| Consulta | `consultar_historial_mascota` | Vacunas y última consulta |
| Razonamiento | `evaluar_urgencia` | Clasifica URGENTE / MODERADA / RUTINA con reglas (no diagnostica) |
| Escritura | `agendar_cita`, `cancelar_cita` | Modifica `agenda.json`; si la hora está ocupada devuelve alternativas |
| Escritura | `guardar_dato_memoria` | Escribe memoria de largo plazo |
| Escritura | `derivar_a_veterinario` | Registra un ticket en `derivaciones.jsonl` |

**Cómo elige el agente la tool:** tool calling nativo del LLM. Recibe el nombre, los argumentos y el *docstring* de cada tool, y decide según la petición, el plan y las reglas del prompt.
**Cómo agregar una tool:** escribir una función con `@tool` y un docstring claro, y añadirla a la lista de `crear_tools()`. No cambia el grafo.

## Memoria
- **Corto plazo:** historial completo por `thread_id` en SQLite (`datos/historial.sqlite`, `SqliteSaver` de LangGraph). Sobrevive reinicios.
- **Ventana de contexto:** `ventana_de_contexto()` envía al LLM solo los mensajes más recientes que caben en `MAX_TOKENS_CONTEXTO`, empezando siempre en un mensaje del usuario para no separar un `tool_call` de su resultado. El turno en curso nunca se descarta. Lo viejo no se pierde: queda en SQLite y los datos durables pasan a la memoria de largo plazo.
- **Largo plazo:** `memoria_largo_plazo.json`, un recuerdo por dato durable y por dueño. La recuperación vectoriza los recuerdos con TF-IDF y devuelve los más similares a la consulta actual. Funciona entre sesiones distintas (otro `thread_id`).

## Planificación y decisiones adaptativas
1. El nodo `planificar` produce pasos con prioridad y el código los ordena. Ante síntomas, el nodo `triaje` deriva primero (determinista) y el agente no agenda rutina.
2. Si `agendar_cita` falla por hora ocupada, la tool devuelve alternativas del mismo día y de otros días; el agente ajusta el plan y agenda otra hora sin rendirse.
3. `LIMITE_PASOS = 24` (antes 14) impide bucles infinitos de tools; con 14, el agente agotaba el límite en algunos casos de varias herramientas.

## Pruebas (evidencia en `evidencia/`)
- `tests/` (41 pruebas, `evidencia/pruebas_pytest.txt`): RAG, replanificación por hora ocupada, urgencia → derivación por triaje sin agendar, memoria entre sesiones y reinicios, persistencia en SQLite, ventana de contexto, parser del plan, seguridad y observabilidad.
- Estas pruebas usan un LLM guionado (`tests/llm_falso.py`): validan la **orquestación** (grafo, tools, memoria), no la calidad del modelo.
- `evidencia/demo_llm_real.txt` (EV2): salida de `python main.py --demo` con el modelo real (OpenRouter), ejecutada por el grupo.

En Windows, para que los acentos se guarden bien al redirigir la salida: `set PYTHONUTF8=1` antes de ejecutar.

## Decisiones de diseño
| Decisión | Justificación |
|---|---|
| LangGraph | Grafo explícito y depurable, con checkpointer integrado y tools como nodos. Escala: se pueden añadir nodos y ramas sin reescribir. |
| OpenRouter (API compatible con OpenAI) | Permite cambiar de modelo con una variable; `reasoning: low` cuida el presupuesto. |
| Planificador separado | Hace visible el orden y la prioridad de las tareas; el código ordena, no se confía el orden al LLM. |
| Triaje por reglas antes del LLM | En una prueba real el LLM respondió “ya derivé” sin llamar a la tool de derivación. Por eso la derivación de urgencias es código determinista y auditable, y el prompt prohíbe afirmar acciones no ejecutadas. |
| TF-IDF en vez de embeddings | Reproducible, sin costo ni dependencias pesadas; el índice se aísla en `IndiceTfidf` y se reemplaza por embeddings + Chroma/FAISS sin tocar el resto. |
| SQLite + JSON | Persistencia sin servidor, suficiente para el prototipo. En producción: Postgres/Redis y base vectorial. |

## Limitaciones y trabajo futuro
Agenda e historial clínico son simulados. No hay canal web/WhatsApp. El conteo de tokens de la ventana es aproximado. Las tools podrían exponerse en un servidor aparte (MCP o API REST) para separarlas del agente.

## Uso de IA
Se usó un asistente de IA para apoyar la generación de código, las tablas de métricas y borradores de documentación. Las decisiones técnicas, interpretaciones, conclusiones y reflexiones individuales las redacta y valida el equipo.

## Referencias (APA)
- Biblioteca del Congreso Nacional de Chile. (1999). *Ley 19.628 sobre protección de la vida privada*. https://www.bcn.cl/leychile/navegar?idNorma=141599
- Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2023). *RAGAs: Automated evaluation of retrieval augmented generation*. arXiv. https://arxiv.org/abs/2309.15217
- LangChain. (2025). *LangGraph documentation*. https://langchain-ai.github.io/langgraph/
- LangChain. (2025). *LangChain documentation: tools and chat models*. https://python.langchain.com/
- Lewis, P., Perez, E., Piktus, A., et al. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *Advances in Neural Information Processing Systems, 33*.
- OpenRouter. (2025). *OpenRouter API documentation*. https://openrouter.ai/docs
- OWASP Foundation. (2025). *OWASP Top 10 for LLM applications 2025*. https://genai.owasp.org/llm-top-10/
- Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research, 12*, 2825–2830.
