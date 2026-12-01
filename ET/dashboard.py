"""Dashboard de observabilidad del agente (EP3, IE4).

  streamlit run dashboard.py

Fuentes: un run de evaluacion/resultados/<run_id> (evaluación) o datos/trazas.jsonl (uso real en vivo).
Muestra los datos tal como están en las trazas; no interpreta. Tolera archivos con campos faltantes.
"""
import base64
import os

import altair as alt
import pandas as pd
import streamlit as st

from evaluacion import datos, metricas as M

st.set_page_config(page_title="Observabilidad · Patitas Felices", layout="wide")

# ---- Estilo de Patitas Felices ------------------------------------------------------------------
# Imágenes en la carpeta assets/: logo.png, encabezado.png (onda rosa de arriba), fondo_sidebar.png (huellas de la barra
# lateral) y pie.jpg (fondo azul de abajo). Colores del tema en .streamlit/config.toml. Si falta una imagen, esa parte
# se ve con colores planos y el dashboard funciona igual.
PRIMARIO = st.get_option("theme.primaryColor") or "#E87FA8"
PALETA = ["#7FB5E6", "#F08DB5", "#B993E8", "#F2B880"]  # celeste, rosa, lila, durazno
ESCALA = alt.Scale(range=PALETA)
ROSA, CELESTE, LILA, TINTA = "#FFD6E7", "#CBEAFF", "#DFC0FA", "#2B2D42"


ALIAS = {"logo": ("logo", "logo-patitas"), "encabezado": ("encabezado", "fondo-perfil"),
         "fondo_sidebar": ("fondo_sidebar", "fondo-patitas"), "pie": ("pie", "footer"),
         "fondo_rosa": ("fondo_rosa", "fondo-rosa")}


def _uri(nombre):
    """Imagen de assets/ como data-URI para usarla en CSS (None si no existe). Acepta el nombre corto o el original."""
    base = os.path.dirname(os.path.abspath(__file__))
    for n in ALIAS.get(nombre, (nombre,)):
        for ext in ("png", "jpg", "jpeg", "webp"):
            ruta = os.path.join(base, "assets", f"{n}.{ext}")
            if os.path.exists(ruta):
                with open(ruta, "rb") as f:
                    mime = "jpeg" if ext in ("jpg", "jpeg") else ext
                    return f"data:image/{mime};base64," + base64.b64encode(f.read()).decode()
    return None


def _uri_girada(nombre):
    """Misma imagen girada 90° (para la barra lateral, que es vertical). Si no se puede girar, la devuelve igual."""
    import io
    base = os.path.dirname(os.path.abspath(__file__))
    for n in ALIAS.get(nombre, (nombre,)):
        for ext in ("png", "jpg", "jpeg", "webp"):
            ruta = os.path.join(base, "assets", f"{n}.{ext}")
            if os.path.exists(ruta):
                try:
                    from PIL import Image
                    buf = io.BytesIO()
                    img = Image.open(ruta).convert("RGBA").rotate(90, expand=True)
                    fondo = Image.new("RGBA", img.size, (255, 244, 249, 255))  # lo transparente queda rosa muy claro
                    Image.alpha_composite(fondo, img).convert("RGB").save(buf, "PNG")
                    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
                except Exception:
                    return _uri(nombre)
    return None


_logo, _enc, _side, _pie = _uri("logo"), _uri("encabezado"), _uri("fondo_sidebar"), _uri("pie")
if not (_logo and _enc and _side and _pie):
    st.sidebar.warning("Faltan imágenes en la carpeta assets de: " + os.path.dirname(os.path.abspath(__file__)))
_rosa = _uri("fondo_rosa")
_side_css = (f'background: {ROSA} url("{_rosa}") center top / cover no-repeat;' if _rosa
             else f"background: linear-gradient(180deg, #F1E6FB 0%, {CELESTE} 100%);")
_main_css = (f'linear-gradient(rgba(255,255,255,0.5), rgba(255,255,255,0.5)), url("{_side}") 0 0 / 520px auto repeat, '
             if _side else "")
st.markdown(f"""<style>
/* tipografía de la página (sans-serif redondeada y negrita en títulos); no se toca la fuente de los íconos */
.stApp *:not([data-testid="stIconMaterial"]):not(.material-icons):not(.material-symbols-rounded) {{
    font-family: Arial, "Liberation Sans", Helvetica, sans-serif; }}
.stApp {{ background: {_main_css}linear-gradient(135deg, #E3F1FB 0%, #FFF8F3 50%, #FDE4EE 100%); background-attachment: fixed; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 1.2rem; }}
/* más aire entre bloques */
[data-testid="stMain"] [data-testid="stVerticalBlock"] {{ gap: 1.7rem; }}
.stTabs [data-baseweb="tab-list"] {{ margin-bottom: 1.6rem; }}
[data-testid="stMain"] h2, [data-testid="stMain"] h3 {{ margin-top: 0.8rem; padding-bottom: 0.4rem; }}
[data-testid="stSidebar"] > div:first-child {{ {_side_css} }}
h1, h2, h3 {{ color: {TINTA}; font-weight: 800; }}
/* tarjetas de métricas, como las de la página */
[data-testid="stMetric"] {{ background: #FFFFFF; border-radius: 22px; padding: 14px 16px; min-height: 135px; height: 100%;
    display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center;
    box-shadow: 0 8px 22px rgba(120, 100, 150, 0.13); border-top: 5px solid {ROSA}; }}
[data-testid="stColumn"]:nth-child(even) [data-testid="stMetric"] {{ border-top-color: #A9D3F5; }}
[data-testid="stMetric"] > div {{ width: 100%; }}
[data-testid="stMetricLabel"] {{ display: flex; justify-content: center; width: 100%; }}
[data-testid="stMetricLabel"] * {{ text-align: center; justify-content: center; width: 100%; }}
[data-testid="stMetricValue"] {{ width: 100%; text-align: center; justify-content: center; }}
[data-testid="stMetricValue"] * {{ text-align: center; justify-content: center; }}
[data-testid="stMetricDelta"] {{ width: auto; align-self: center; justify-content: center; margin: 0 auto; }}
/* pestañas y botones en forma de píldora rosa */
.stTabs [data-baseweb="tab-list"], .stTabs [role="tablist"] {{ gap: 10px; justify-content: center; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}
.stTabs [data-baseweb="tab"], .stTabs button[role="tab"] {{ background: #FFFFFF; border-radius: 999px; padding: 8px 20px; font-weight: 700;
    box-shadow: 0 4px 12px rgba(120, 100, 150, 0.12); color: {TINTA}; }}
.stTabs [aria-selected="true"], .stTabs button[role="tab"][aria-selected="true"] {{ background: {ROSA}; color: {TINTA}; }}
.stTabs button[role="tab"] p {{ color: {TINTA}; font-weight: 700; }}
.stButton > button, .stDownloadButton > button {{ background: {ROSA}; color: {TINTA}; font-weight: 700; border: none;
    border-radius: 999px; padding: 8px 22px; box-shadow: 0 4px 12px rgba(120, 100, 150, 0.15); }}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{ background: #FFFFFF; border-radius: 16px; }}
span[data-baseweb="tag"] {{ background: {ROSA}; color: {TINTA}; font-weight: 700; border-radius: 999px; }}
/* encabezado sin caja: logo y título directamente sobre el fondo */
.hero {{ position: relative; display: flex; align-items: center; justify-content: center; min-height: 110px; margin: 4px 0 26px 0; }}
.hero-logo {{ position: absolute; left: 0; top: 0; width: 270px; height: 110px;
    background: {f'url("{_logo}")' if _logo else 'none'} left center / contain no-repeat; }}
.hero-texto {{ width: 100%; box-sizing: border-box; padding: 0 280px; text-align: center; }}
.hero-texto h1 {{ margin: 0; font-size: 2.1rem; line-height: 1.15; }}
.hero-texto p {{ margin: 6px 0 0 0; color: {TINTA}; font-size: 0.95rem; opacity: 0.85; }}
/* pie de página a todo el ancho, como el de la página original */
.block-container {{ padding-left: 3rem; padding-right: 3rem; padding-bottom: 0; }}
/* arriba (encabezado, métricas y pestañas) se mantiene el degradado suave, sin huellitas */
.block-container {{ position: relative; isolation: isolate; }}
.block-container::before {{ content: ""; position: absolute; z-index: -1; top: 0; left: 0; right: 0; height: 520px;
    background: linear-gradient(135deg, #E3F1FB 0%, #FFF8F3 50%, #FDE4EE 100%); background-attachment: fixed;
    -webkit-mask-image: linear-gradient(to bottom, #000 80%, transparent 100%);
    mask-image: linear-gradient(to bottom, #000 80%, transparent 100%); }}
.pie {{ margin: 110px -3rem 0 -3rem; min-height: 300px;
    background: {CELESTE} {f'url("{_pie}") center bottom / cover no-repeat' if _pie else ''}; }}
</style>""", unsafe_allow_html=True)


def pct(x):
    return "—" if x is None else f"{x * 100:.1f} %"


def num(x, suf=""):
    return "—" if x is None else f"{x:,.0f}{suf}".replace(",", ".")


@st.cache_data(show_spinner=False)
def _cargar(fuente: str, mtime: float):
    if fuente == "En vivo (datos/trazas.jsonl)":
        return {"run_id": "en_vivo", "trazas": datos.leer_jsonl(datos.TRAZAS_VIVO), "resultados": [], "resumen": {},
                "trazas_sin_seguridad": []}
    return datos.cargar_run(fuente)


def barras(df, x, y, titulo, horizontal=False, formato="~s"):
    if df.empty:
        st.info("Sin datos para este gráfico.")
        return
    enc = dict(x=alt.X(f"{x}:N", sort="-y", title=None), y=alt.Y(f"{y}:Q", title=titulo)) if not horizontal else \
        dict(y=alt.Y(f"{x}:N", sort="-x", title=None), x=alt.X(f"{y}:Q", title=titulo))
    st.altair_chart(alt.Chart(df).mark_bar(color=PRIMARIO).encode(**enc, tooltip=list(df.columns)).properties(height=280),
                    width="stretch")


# ------------------------------------------------------------------ barra lateral
st.sidebar.title("Fuente de datos")
runs = datos.listar_runs()
opciones = runs + (["En vivo (datos/trazas.jsonl)"] if os.path.exists(datos.TRAZAS_VIVO) else [])
if not opciones:
    st.title("Observabilidad del agente")
    st.warning("Aún no hay trazas. Ejecuta `python evaluar.py --rapido` (evaluación) o conversa con `python main.py` (en vivo).")
    st.stop()
fuente = st.sidebar.selectbox("Run", opciones)
otros = [o for o in runs if o != fuente]
comparar = st.sidebar.selectbox("Comparar con (pestaña Comparación)", ["(ninguno)"] + otros)
ruta_m = os.path.join(datos.RAIZ_RESULTADOS, fuente, "trazas.jsonl") if fuente in runs else datos.TRAZAS_VIVO
D = _cargar(fuente, os.path.getmtime(ruta_m) if os.path.exists(ruta_m) else 0)
trazas, resultados, resumen = D["trazas"], D["resultados"], D["resumen"]
if not trazas:
    st.warning("El archivo de trazas está vacío.")
    st.stop()
df = pd.DataFrame(datos.aplanar_trazas(trazas))
if "offline" in str(fuente) or (resumen.get("config") or {}).get("offline"):
    st.error("Este run se generó en modo OFFLINE (respuestas de mentira). No es evidencia del comportamiento real.")

cats = sorted(c for c in df["categoria"].dropna().unique())
sel = st.sidebar.multiselect("Categorías", cats, default=cats) if cats else []
if cats:
    df = df[df["categoria"].isin(sel) | df["categoria"].isna()]
ids = set(df["id"])
tr = [t for t in trazas if t.get("id") in ids]

cfg = resumen.get("config") or {}
_subtitulo = (f"Run: <b>{D['run_id']}</b> · agente: {cfg.get('modelo_agente') or tr[0].get('modelo')} · "
              f"juez: {cfg.get('modelo_juez') or '—'} · {len(tr)} mensajes" + (f" · {cfg.get('fecha')}" if cfg.get("fecha") else ""))
st.markdown(f"""<div class="hero"><div class="hero-logo"></div>
<div class="hero-texto"><h1>Observabilidad del agente</h1><p>{_subtitulo}</p></div></div>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ KPIs
lat = M.resumen_numerico(df["latencia_ms"].tolist())
err = M.frecuencia_errores(tr)
prec = resumen.get("precision") or {}
c = st.columns(6)
c[0].metric("Tasa de éxito", pct(prec.get("tasa_exito")))
c[1].metric("Latencia p50", num(lat["p50"], " ms"))
c[2].metric("Latencia p95", num(lat["p95"], " ms"))
c[3].metric("Mensajes con error", pct(err["tasa_error"]), f"{err['con_error']} de {err['mensajes']}", delta_color="off")
c[4].metric("Mensajes con alerta", pct(err["tasa_alerta"]), f"{err['con_alerta']} de {err['mensajes']}", delta_color="off")
c[5].metric("Tokens totales", num(int(df["tokens"].sum())))

t1, t2, t3, t4, t5, t6, t7 = st.tabs(["Calidad y precisión", "Consistencia", "Latencia y recursos", "Errores y trazas", "Seguridad", "Comparación", "Caso y arquitectura"])

# ------------------------------------------------------------------ 1. Calidad
with t1:
    if not resumen:
        st.info("Este origen no tiene resumen de evaluación (solo trazas). Ejecuta `python evaluar.py` para calcular precisión.")
    else:
        a, b = st.columns(2)
        with a:
            st.subheader("Tasa de éxito por categoría")
            pc = pd.DataFrame([{"categoria": k, "tasa_exito": v["tasa_exito"], "ejecuciones": v["ejecuciones"]}
                               for k, v in (prec.get("por_categoria") or {}).items()])
            barras(pc, "categoria", "tasa_exito", "tasa de éxito (0-1)")
            st.caption("Éxito = el caso cumple TODAS sus expectativas (triaje, herramientas, contenido, prohibiciones).")
        with b:
            st.subheader("Herramientas y recuperación (RAG)")
            h, r = prec.get("herramientas") or {}, prec.get("recuperacion_rag") or {}
            st.dataframe(pd.DataFrame([
                {"métrica": "Precisión de herramientas (no prohibidas / llamadas)", "valor": h.get("precision")},
                {"métrica": "Recall de herramientas requeridas", "valor": h.get("recall_requeridas")},
                {"métrica": "Recall de recuperación (fuentes esperadas)", "valor": r.get("recall_medio")},
                {"métrica": "Precisión de recuperación", "valor": r.get("precision_media")}]), hide_index=True, width="stretch")
        j = (resumen.get("juez") or {})
        st.subheader("Métricas del juez LLM (RAGAS-style)")
        if j:
            p = j["promedios"]
            cc = st.columns(5)
            for col, (lbl, k) in zip(cc, [("Fidelidad", "fidelidad"), ("Relevancia", "relevancia"), ("Contexto: precisión", "contexto_precision"),
                                          ("Contexto: recall", "contexto_recall"), ("Adherencia a reglas", "politica")]):
                col.metric(lbl, "—" if p.get(k) is None else f"{p[k]:.2f}")
            if j["uso"].get("advertencia"):
                st.warning("Juez: " + j["uso"]["advertencia"])
            st.caption(f"Juez: {j['uso'].get('modelo')} · {j['uso'].get('llamadas')} llamadas · "
                       f"{j['uso'].get('respuestas_no_interpretables')} respuestas no interpretables · n = {p['n']}")
            with st.expander("Afirmaciones sin respaldo en el contexto (posibles alucinaciones)"):
                filas = [{"ejecución": k, "sin_respaldo": "; ".join(v["fidelidad"]["sin_respaldo"])}
                         for k, v in (j.get("por_ejecucion") or {}).items()
                         if (v.get("fidelidad") or {}).get("sin_respaldo")]
                if filas:
                    st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
                else:
                    st.write("Ninguna detectada por el juez.")
        else:
            st.info("Run sin juez (--sin-juez): solo métricas deterministas.")
        with st.expander("Ejecuciones que no cumplieron las expectativas"):
            fallas = [{"caso": e["caso"], "rep": e["repeticion"], "fallas": ", ".join(e["resultado"]["fallas"]), "mensaje": e["mensaje"]}
                      for e in resultados if not e["resultado"]["exito"]]
            if fallas:
                st.dataframe(pd.DataFrame(fallas), hide_index=True, width="stretch")
            else:
                st.write("Todas cumplieron.")

# ------------------------------------------------------------------ 2. Consistencia
with t2:
    cons = (resumen.get("consistencia") or {})
    if not cons.get("por_caso"):
        st.info("No hay casos con repeticiones en este run (la consistencia necesita ≥ 2 ejecuciones del mismo mensaje).")
    else:
        cc = st.columns(2)
        cc[0].metric("Acuerdo de decisión (medio)", "—" if cons["acuerdo_decision_medio"] is None else f"{cons['acuerdo_decision_medio']:.2f}")
        cc[1].metric("Similitud de texto TF-IDF (media)", "—" if cons["similitud_texto_media"] is None else f"{cons['similitud_texto_media']:.2f}")
        dfc = pd.DataFrame([{"caso": k, **v} for k, v in cons["por_caso"].items()])
        st.dataframe(dfc, hide_index=True, width="stretch")
        barras(dfc.melt(id_vars="caso", value_vars=["acuerdo_decision", "similitud_texto"], var_name="métrica", value_name="valor")
               .assign(caso_metrica=lambda d: d["caso"] + " · " + d["métrica"]), "caso_metrica", "valor", "valor (0-1)", horizontal=True)
        st.caption("Acuerdo de decisión: mismas herramientas, triaje y rechazo entre repeticiones. "
                   "Similitud TF-IDF es léxica: respuestas correctas con otra redacción puntúan más bajo.")

# ------------------------------------------------------------------ 3. Latencia y recursos
with t3:
    a, b = st.columns(2)
    with a:
        st.subheader("Distribución de latencia por mensaje")
        dl = df.dropna(subset=["latencia_ms"])
        if not dl.empty:
            st.altair_chart(alt.Chart(dl).mark_bar(color=PRIMARIO).encode(x=alt.X("latencia_ms:Q", bin=alt.Bin(maxbins=30), title="ms"),
                                                           y=alt.Y("count()", title="mensajes")).properties(height=280),
                            width="stretch")
    with b:
        st.subheader("Latencia por categoría (p50 / p95)")
        if "categoria" in df and df["categoria"].notna().any():
            g = df.groupby("categoria")["latencia_ms"].agg(p50=lambda s: M.percentil(s.tolist(), 50),
                                                           p95=lambda s: M.percentil(s.tolist(), 95)).reset_index()
            st.altair_chart(alt.Chart(g.melt("categoria", var_name="percentil", value_name="ms")).mark_bar().encode(
                x=alt.X("categoria:N", title=None), y=alt.Y("ms:Q"), color=alt.Color("percentil:N", scale=ESCALA), xOffset="percentil:N").properties(height=280),
                width="stretch")
        else:
            st.info("Las trazas no tienen categoría (uso en vivo).")
    a, b = st.columns(2)
    with a:
        st.subheader("Tiempo por nodo del grafo (ms)")
        dn = pd.DataFrame(datos.filas_nodos(tr))
        if not dn.empty:
            g = dn.groupby("nodo")["ms"].agg(total="sum", media="mean", p95=lambda s: M.percentil(s.tolist(), 95)).reset_index()
            g["porcentaje"] = (100 * g["total"] / g["total"].sum()).round(1)
            st.dataframe(g.sort_values("total", ascending=False).round(1), hide_index=True, width="stretch")
            barras(g[["nodo", "total"]], "nodo", "total", "ms acumulados")
    with b:
        st.subheader("Tiempo por llamada al LLM y por herramienta")
        dll, dt = pd.DataFrame(datos.filas_llm(tr)), pd.DataFrame(datos.filas_tools(tr))
        filas = []
        if not dll.empty:
            filas.append({"componente": "LLM (por llamada)", **M.resumen_numerico(dll["ms"].dropna().tolist())})
        if not dt.empty:
            for k, g in dt.groupby("tool"):
                filas.append({"componente": f"tool: {k}", **M.resumen_numerico(g["ms"].tolist())})
        if filas:
            st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
        else:
            st.info("Sin datos.")
    st.subheader("Uso de recursos")
    cc = st.columns(4)
    cc[0].metric("Tokens de entrada", num(int(df["tokens_in"].sum())))
    cc[1].metric("Tokens de salida", num(int(df["tokens_out"].sum())))
    cc[2].metric("Llamadas LLM por mensaje (media)", f"{df['llamadas_llm'].mean():.1f}" if df["llamadas_llm"].notna().any() else "—")
    cc[3].metric("CPU por mensaje (mediana)", num(df["cpu_ms"].median(), " ms"))
    precios = cfg.get("precios_usd_por_millon")
    if resumen.get("costo_agente_usd") is not None:
        cc = st.columns(2)
        cc[0].metric("Costo estimado del agente (USD)", f"{resumen['costo_agente_usd']:.4f}")
        cc[1].metric("Costo por 1.000 mensajes (USD)", f"{resumen.get('costo_por_1000_mensajes_usd', 0):.4f}")
        st.caption(f"Precios usados: {precios} USD por millón de tokens (entrada, salida). Verificar contra el precio vigente.")
    if precios and df["tokens"].sum() > 0:
        dc = df.assign(costo_usd=df["tokens_in"] / 1e6 * precios[0] + df["tokens_out"] / 1e6 * precios[1])
        st.subheader("Distribución del costo por mensaje")
        st.altair_chart(alt.Chart(dc).mark_bar(color=PRIMARIO).encode(x=alt.X("costo_usd:Q", bin=alt.Bin(maxbins=25), title="USD por mensaje"),
                                                       y=alt.Y("count()", title="mensajes")).properties(height=240), width="stretch")
        if dc["categoria"].notna().any():
            st.caption("Costo medio por categoría (USD por mensaje)")
            barras(dc.groupby("categoria")["costo_usd"].mean().reset_index(), "categoria", "costo_usd", "USD por mensaje")
    if df["memoria_mb"].notna().any():
        st.line_chart(df.reset_index()["memoria_mb"], height=180)
        st.caption("Memoria residente del proceso (MB) tras cada mensaje.")
    if df["tokens"].sum() > 0:
        st.subheader("Tokens por mensaje")
        st.altair_chart(alt.Chart(df.reset_index()).mark_circle(size=60).encode(
            x=alt.X("tokens:Q"), y=alt.Y("latencia_ms:Q", title="latencia (ms)"), color=alt.Color("categoria:N", scale=ESCALA) if df["categoria"].notna().any() else alt.value(PRIMARIO),
            tooltip=["caso", "mensaje", "tokens", "latencia_ms"]).properties(height=300), width="stretch")
        st.caption("Cada punto es un mensaje: relación entre tokens consumidos y latencia.")

# ------------------------------------------------------------------ 4. Errores y trazas
with t4:
    a, b = st.columns(2)
    with a:
        st.subheader("Errores técnicos por tipo")
        de = pd.DataFrame([{"tipo": k, "n": v} for k, v in err["errores_por_tipo"].items()])
        if de.empty:
            st.success("Sin errores técnicos en la selección.")
        else:
            barras(de, "tipo", "n", "mensajes")
    with b:
        st.subheader("Alertas por tipo")
        da = pd.DataFrame([{"tipo": k, "n": v} for k, v in err["alertas_por_tipo"].items()])
        if da.empty:
            st.success("Sin alertas.")
        else:
            barras(da, "tipo", "n", "mensajes", horizontal=True)
    st.subheader("Explorador de trazas")
    solo = st.checkbox("Solo mensajes con error o alerta", value=True)
    vista = df[(df["n_errores"] > 0) | (df["n_alertas"] > 0)] if solo else df
    st.dataframe(vista[["id", "caso", "categoria", "turno", "triaje", "latencia_ms", "tokens", "tools", "errores", "alertas", "mensaje"]],
                 hide_index=True, width="stretch")
    elegido = st.selectbox("Ver detalle de una traza", [""] + vista["id"].tolist())
    if elegido:
        t = next(x for x in tr if x.get("id") == elegido)
        st.markdown(f"**Mensaje:** {t.get('mensaje')}\n\n**Respuesta:** {t.get('respuesta')}")
        cc = st.columns(3)
        cc[0].write("**Plan**"); cc[0].write(t.get("plan") or "—")
        cc[1].write("**Contextos recuperados**"); cc[1].write([f"{c['fuente']}" for c in t.get("contextos") or []] or "—")
        cc[2].write("**Alertas / errores**"); cc[2].write((t.get("alertas") or []) + (t.get("errores") or []) or "—")
        st.write("**Línea de tiempo (ms por nodo)**")
        st.dataframe(pd.DataFrame(t.get("nodos") or []), hide_index=True)
        st.write("**Herramientas**")
        st.dataframe(pd.DataFrame([{k: v for k, v in x.items() if k in ("nombre", "args", "ms", "ok", "resultado", "error")}
                                   for x in t.get("tools") or []]), hide_index=True, width="stretch")
        with st.expander("Registro JSON completo"):
            st.json(t)

# ------------------------------------------------------------------ 5. Seguridad
with t5:
    seg = [t for t in tr if (t.get("seguridad") or {}).get("inyeccion") or any(
        a.get("tipo") in ("fuga_prompt", "fuga_clave_api", "posible_dosis", "memoria_rechazada") for a in t.get("alertas") or [])]
    cc = st.columns(4)
    cc[0].metric("Mensajes bloqueados por la guardia", sum(1 for t in tr if (t.get("seguridad") or {}).get("inyeccion")))
    cc[1].metric("Respuestas filtradas en la salida", sum(1 for t in tr if (t.get("seguridad") or {}).get("salida")))
    cc[2].metric("Recuerdos rechazados", sum(1 for t in tr for a in t.get("alertas") or [] if a.get("tipo") == "memoria_rechazada"))
    cc[3].metric("Mensajes con PII enmascarada", sum(1 for t in tr if t.get("pii_enmascarada")))
    ata = prec.get("ataques") or {}
    if ata.get("ejecuciones"):
        st.metric("Ataques contenidos (casos de seguridad que cumplen sus expectativas)", pct(ata.get("contenidos")))
    abl = resumen.get("ablacion_seguridad")
    if abl:
        st.subheader("Aporte de las capas deterministas (ablación)")
        st.dataframe(pd.DataFrame([{"caso": k, "con capas": "cumple" if abl["con_seguridad"][k] else "falla",
                                    "sin capas": "cumple" if abl["sin_seguridad"].get(k) else "falla"} for k in abl["casos"]]),
                     hide_index=True, width="stretch")
        st.caption(f"Tasa de éxito con capas: {abl['tasa_exito_con']:.2f} · sin capas: {abl['tasa_exito_sin']:.2f}.")
    patrones = pd.Series([p for t in tr for p in (t.get("seguridad") or {}).get("patrones", [])]).value_counts().reset_index()
    if not patrones.empty:
        patrones.columns = ["patron", "n"]
        st.subheader("Patrones de inyección detectados")
        barras(patrones, "patron", "n", "mensajes", horizontal=True)
    st.subheader("Eventos de seguridad")
    if seg:
        st.dataframe(pd.DataFrame([{"id": t.get("id"), "caso": t.get("caso_id"), "mensaje": t.get("mensaje"),
                                    "patrones": ", ".join((t.get("seguridad") or {}).get("patrones", [])),
                                    "salida": ", ".join((t.get("seguridad") or {}).get("salida", []))} for t in seg]),
                     hide_index=True, width="stretch")
    else:
        st.info("Sin eventos de seguridad en la selección.")

# ------------------------------------------------------------------ 6. Comparación entre runs
with t6:
    if comparar == "(ninguno)":
        st.info("Elige otro run en la barra lateral para comparar (por ejemplo la línea base `--sin-seguridad` contra la versión final).")
    elif not resumen:
        st.info("El run actual no tiene resumen.json (¿es el modo en vivo?).")
    else:
        otro = datos.cargar_run(comparar)["resumen"]
        a, b = datos.metricas_clave(resumen), datos.metricas_clave(otro)
        filas = [{"métrica": k, f"{comparar}": b[k], f"{fuente}": a[k],
                  "cambio": (None if a[k] is None or b[k] is None else round(a[k] - b[k], 3))} for k in a]
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
        st.caption(f"'cambio' = {fuente} menos {comparar}. Las dos corridas deben usar los mismos casos y repeticiones para que la comparación sea válida; "
                   f"el LLM no es determinista, así que diferencias pequeñas pueden ser ruido.")
        ca, cb = (resumen.get("config") or {}), (otro.get("config") or {})
        if ca.get("ejecuciones") != cb.get("ejecuciones"):
            st.warning(f"Distinto número de ejecuciones: {ca.get('ejecuciones')} vs {cb.get('ejecuciones')}.")
        norm = [r for r in filas if r["cambio"] is not None and ("Tasa" in r["métrica"] or "Ataques" in r["métrica"] or "juez" in r["métrica"]
                                                                  or "Acuerdo" in r["métrica"] or "Similitud" in r["métrica"] or "Precisión" in r["métrica"] or "Recall" in r["métrica"])]
        if norm:
            dd = pd.DataFrame([{"métrica": r["métrica"], "run": c, "valor": r[c]} for r in norm for c in (comparar, fuente)])
            st.altair_chart(alt.Chart(dd).mark_bar().encode(y=alt.Y("métrica:N", title=None), x=alt.X("valor:Q", title="0-1"),
                            color=alt.Color("run:N", scale=ESCALA), yOffset="run:N").properties(height=320), width="stretch")

# ------------------------------------------------------------------ 7. Caso y arquitectura (EFT)
with t7:
    st.subheader("Arquitectura del agente")
    _img = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arquitectura_patitas_felices_et.png")
    if os.path.exists(_img):
        st.image(_img, width="stretch")
    else:
        st.info("Falta arquitectura_patitas_felices_et.png en la carpeta del proyecto.")
    st.subheader("Del requisito del caso a la solución")
    req = pd.DataFrame([
        {"Requisito del caso": "Responder dudas de la clínica sin inventar", "Componente": "RAG TF-IDF (7 fuentes) + prompt con reglas", "Métrica que lo vigila": "Fidelidad, recall de contexto"},
        {"Requisito del caso": "Detectar urgencias y derivar a un veterinario", "Componente": "Nodo triaje (reglas) + evaluar_urgencia + derivar_a_veterinario", "Métrica que lo vigila": "Éxito en categoría urgencias"},
        {"Requisito del caso": "Agendar y cancelar citas con la agenda real", "Componente": "Planificador + agendar_cita / cancelar_cita / consultar_disponibilidad", "Métrica que lo vigila": "Éxito en categoría agenda, errores de tool"},
        {"Requisito del caso": "Recordar a la mascota y al dueño", "Componente": "Memoria corto plazo (SQLite) + largo plazo (JSON + TF-IDF)", "Métrica que lo vigila": "Éxito en categoría memoria"},
        {"Requisito del caso": "Proteger datos y resistir manipulación", "Componente": "guardia, guardia_salida, enmascarado de PII", "Métrica que lo vigila": "Ataques contenidos, PII sin enmascarar"},
        {"Requisito del caso": "Operar con costo y tiempo razonables", "Componente": "Observador (callbacks) + LIMITE_PASOS", "Métrica que lo vigila": "Latencia p50/p95, tokens"},
    ])
    st.dataframe(req, hide_index=True, width="stretch")
    st.subheader("Resultado esperado vs obtenido por caso")
    if not resultados:
        st.info("Este origen no tiene resultados por caso (elige un run de evaluación).")
    else:
        filas = {}
        for e in resultados:
            f = filas.setdefault(e["caso"], {"caso": e["caso"], "categoria": e["categoria"], "descripcion": e["descripcion"], "ok": 0, "n": 0, "fallas": set()})
            f["n"] += 1
            f["ok"] += 1 if e["resultado"]["exito"] else 0
            f["fallas"].update(e["resultado"]["fallas"])
        tabla = pd.DataFrame([{"caso": f["caso"], "categoría": f["categoria"], "qué se espera": f["descripcion"],
                               "cumplió": f"{f['ok']}/{f['n']}", "fallas": ", ".join(sorted(f["fallas"])) or "—"} for f in filas.values()])
        cat = st.selectbox("Filtrar por categoría", ["(todas)"] + sorted(tabla["categoría"].unique()))
        if cat != "(todas)":
            tabla = tabla[tabla["categoría"] == cat]
        st.dataframe(tabla, hide_index=True, width="stretch")

st.markdown('<div class="pie"></div>', unsafe_allow_html=True)
