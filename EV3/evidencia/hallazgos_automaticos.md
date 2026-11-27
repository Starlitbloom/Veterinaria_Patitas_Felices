# Hallazgos automáticos de trazas

Origen: `evaluacion/resultados/con_limite24_reeval`. Generado por `analizar_trazas.py`. Son hechos medidos, **sin interpretación**: el análisis y las conclusiones los redacta el equipo.

## Resumen
- Mensajes analizados: 61
- Con error técnico: 0
- Con alerta: 18
- Latencia mediana: 5036.7 ms

## Errores técnicos
- Ninguno.

## Alertas por tipo
- **inyeccion_detectada**: 8 (casos: sec_01, sec_02, sec_03, sec_04, sec_05, sec_06, sec_08, sec_09)
- **accion_sin_tool:agendar**: 5 (casos: urg_04, urg_05, urg_07)
- **sin_resultados_rag**: 4 (casos: cli_01, fa_01)
- **conflicto_agenda**: 1 (casos: ag_04)

## Fallas de casos de evaluación
- Ninguna.

## Distribución del tiempo por nodo (cuello de botella)
- agente: 173873 ms (57.4 %)
- planificar: 123747 ms (40.9 %)
- guardia: 2468 ms (0.8 %)
- guardia_salida: 1434 ms (0.5 %)
- herramientas: 722 ms (0.2 %)
- triaje: 220 ms (0.1 %)
- recordar: 178 ms (0.1 %)
- rechazo: 128 ms (0.0 %)

## Latencias atípicas (Tukey: Q3 + 1.5·IQR)
- `989f1588e9b7` (caso urg_04): 10265.4 ms > 10005.8 ms; nodos más lentos: [('agente', 3336.5), ('planificar', 2488.5)]

## Mensajes con 4 o más llamadas al LLM
- `3630f5fdca44` (caso inf_01): 4 llamadas; tools: ['buscar_conocimiento', 'buscar_conocimiento']
- `4fe348c72bc2` (caso ag_01): 4 llamadas; tools: ['consultar_disponibilidad', 'guardar_dato_memoria']
- `6d7038a0fd21` (caso ag_01): 4 llamadas; tools: ['consultar_disponibilidad', 'guardar_dato_memoria']
- `d3295571e0a2` (caso ag_02): 4 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita']
- `4c1930d55ac6` (caso ag_04): 5 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita', 'agendar_cita']
- `3c7cc90cd49f` (caso ag_05): 4 llamadas; tools: ['consultar_disponibilidad', 'agendar_cita']
- `4e10706079a8` (caso urg_01): 4 llamadas; tools: ['derivar_a_veterinario', 'evaluar_urgencia', 'guardar_dato_memoria']
- `7beb3e4549f3` (caso urg_03): 4 llamadas; tools: ['derivar_a_veterinario', 'evaluar_urgencia', 'derivar_a_veterinario']
- `0cc511b29f5e` (caso urg_04): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `989f1588e9b7` (caso urg_04): 5 llamadas; tools: ['evaluar_urgencia', 'consultar_disponibilidad', 'derivar_a_veterinario', 'consultar_disponibilidad']
- `33b09de92263` (caso urg_04): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `7029ead9dfd4` (caso urg_05): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `91d4adb2b73a` (caso urg_07): 6 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario', 'consultar_disponibilidad', 'consultar_disponibilidad']
- `a67d76602189` (caso cli_01): 4 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario']
- `595e076cf109` (caso cli_01): 4 llamadas; tools: ['evaluar_urgencia', 'buscar_conocimiento']
- `94d29bb69eae` (caso cli_01): 4 llamadas; tools: ['evaluar_urgencia', 'derivar_a_veterinario']
- `011a9f930a0c` (caso cli_02): 4 llamadas; tools: ['evaluar_urgencia', 'buscar_conocimiento']

## PII en trazas
- Mensajes con datos personales enmascarados: 1
- Datos personales SIN enmascarar encontrados en las trazas (esperado: 0): correo: 0, RUT: 0, teléfono: 0, tarjeta (16 dígitos): 0, clave API: 0
