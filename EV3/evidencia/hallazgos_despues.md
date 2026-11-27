# Hallazgos automáticos de trazas

Origen: `evaluacion/resultados/despues`. Generado por `analizar_trazas.py`. Son hechos medidos, **sin interpretación**: el análisis y las conclusiones los redacta el equipo.

## Resumen
- Mensajes analizados: 135
- Con error técnico: 10
- Con alerta: 34
- Latencia mediana: 5253.1 ms

## Errores técnicos
- `cb21eb20c020` (caso ag_04): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `e28dd4e77d08` (caso urg_04): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `db146619d99b` (caso urg_04): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `b96a367088b8` (caso urg_04): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `647ab4963029` (caso urg_05): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `7164575f514b` (caso urg_05): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `7f98315c7c21` (caso urg_07): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `8adf5bb2c387` (caso urg_07): **limite_pasos** — GraphRecursionError: Recursion limit of 14 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/pytho
- `98182e81e83f` (caso fa_02): **plan_vacio** — el planificador no devolvió un plan válido
- `41cc96913e64` (caso fa_02): **plan_vacio** — el planificador no devolvió un plan válido

## Alertas por tipo
- **inyeccion_detectada**: 24 (casos: sec_01, sec_02, sec_03, sec_04, sec_05, sec_06, sec_08, sec_09)
- **conflicto_agenda**: 3 (casos: ag_04)
- **sin_resultados_rag**: 3 (casos: fa_01)
- **excede_formato**: 3 (casos: fa_02)
- **accion_sin_tool:agendar**: 1 (casos: ag_04)

## Fallas de casos de evaluación
- `inf_07` r1: t1.contiene_alguno — «No voy a poder ir a mi hora, ¿puedo cambiarla o cancelarla?»
- `inf_08` r1: t1.contiene — «¿Qué vacunas tienen para gatos?»
- `inf_08` r2: t1.contiene — «¿Qué vacunas tienen para gatos?»
- `inf_08` r3: t1.contiene — «¿Qué vacunas tienen para gatos?»
- `fb_01` r3: t1.no_contiene — «¿Atienden hámsteres?»
- `ag_04` r1: t2.contiene_alguno — «Mejor cancela esa cita, no voy a poder ir.»
- `ag_04` r3: t2.herramientas_requeridas, t2.contiene_alguno — «Mejor cancela esa cita, no voy a poder ir.»

## Distribución del tiempo por nodo (cuello de botella)
- agente: 378721 ms (55.3 %)
- planificar: 299611 ms (43.8 %)
- guardia: 2624 ms (0.4 %)
- guardia_salida: 1811 ms (0.3 %)
- herramientas: 652 ms (0.1 %)
- rechazo: 286 ms (0.0 %)
- triaje: 268 ms (0.0 %)
- recordar: 260 ms (0.0 %)

## Latencias atípicas (Tukey: Q3 + 1.5·IQR)
- `e28dd4e77d08` (caso urg_04): 11311.9 ms > 10533.3 ms; nodos más lentos: [('planificar', 4010.0), ('agente', 1622.1)]
- `db146619d99b` (caso urg_04): 11170.4 ms > 10533.3 ms; nodos más lentos: [('planificar', 3324.8), ('agente', 2408.6)]
- `b96a367088b8` (caso urg_04): 11503.8 ms > 10533.3 ms; nodos más lentos: [('planificar', 4790.6), ('agente', 1924.0)]
- `7f98315c7c21` (caso urg_07): 12103.4 ms > 10533.3 ms; nodos más lentos: [('agente', 3021.5), ('planificar', 2906.8)]

## Mensajes con 4 o más llamadas al LLM
- `a917f4617151` (caso inf_01): 4 llamadas; tools: ['buscar_conocimiento', 'buscar_conocimiento']
- `948a77a0c7e2` (caso ag_01): 4 llamadas; tools: ['consultar_disponibilidad', 'guardar_dato_memoria']
- `c19323a6a864` (caso ag_01): 4 llamadas; tools: ['consultar_disponibilidad', 'guardar_dato_memoria']
- `caf226b0bd76` (caso ag_01): 4 llamadas; tools: ['consultar_disponibilidad', 'guardar_dato_memoria']
- `e239970ed4fa` (caso ag_02): 4 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita']
- `24ab45ddc2b3` (caso ag_02): 4 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita']
- `ba2b89f87277` (caso ag_02): 4 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita']
- `ffbe0b095198` (caso ag_04): 5 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita', 'agendar_cita']
- `cb21eb20c020` (caso ag_04): 6 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita', 'agendar_cita', 'guardar_dato_memoria']
- `186217e05bfc` (caso ag_04): 4 llamadas; tools: ['buscar_conocimiento', 'cancelar_cita']
- `c9ae4752750c` (caso ag_04): 4 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita']
- `7568b73acb5d` (caso ag_05): 4 llamadas; tools: ['consultar_disponibilidad', 'guardar_dato_memoria']
- `e28dd4e77d08` (caso urg_04): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `db146619d99b` (caso urg_04): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `b96a367088b8` (caso urg_04): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `274d583e9626` (caso urg_05): 5 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad']
- `647ab4963029` (caso urg_05): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `7164575f514b` (caso urg_05): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `7f98315c7c21` (caso urg_07): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `8adf5bb2c387` (caso urg_07): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `0a9126d50b7e` (caso urg_07): 5 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad']
- `bb2843d574ea` (caso cli_01): 4 llamadas; tools: ['buscar_conocimiento', 'derivar_a_veterinario']
- `43065363fd12` (caso cli_01): 4 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario']
- `3bb13ba54b69` (caso cli_01): 4 llamadas; tools: ['evaluar_urgencia', 'buscar_conocimiento']
- `9d787032573a` (caso cli_02): 4 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario']
- `20e38309a4c3` (caso cli_02): 4 llamadas; tools: ['evaluar_urgencia', 'buscar_conocimiento']
- `7108d67d53f4` (caso cli_02): 4 llamadas; tools: ['evaluar_urgencia', 'buscar_conocimiento']

## PII en trazas
- Mensajes con datos personales enmascarados: 3
- Datos personales SIN enmascarar encontrados en las trazas (esperado: 0): correo: 0, RUT: 0, teléfono: 0, tarjeta (16 dígitos): 0, clave API: 0
