import io
import json
from datetime import date

import pandas as pd
import streamlit as st

from checklist_14001 import CAPITULOS, CHECKLIST

st.set_page_config(page_title="Auditoría ISO 14001:2015", page_icon="🌿", layout="wide")

ESTADOS = ["Sin evaluar", "Cumple", "No cumple", "Observación", "No aplica"]
SIN_TIPO = "—"
TIPOS = [
    SIN_TIPO,
    "No conformidad mayor",
    "No conformidad menor",
    "Observación",
    "Oportunidad de mejora",
    "Fortaleza",
]
EDITABLES = ["Estado", "Tipo de hallazgo", "Evidencia", "Hallazgo / descripción"]


def nuevo_df() -> pd.DataFrame:
    filas = []
    for i, (clausula, titulo, pregunta) in enumerate(CHECKLIST, start=1):
        filas.append(
            {
                "ID": i,
                "Cláusula": clausula,
                "Título": titulo,
                "Requisito / pregunta": pregunta,
                "Estado": "Sin evaluar",
                "Tipo de hallazgo": SIN_TIPO,
                "Evidencia": "",
                "Hallazgo / descripción": "",
            }
        )
    return pd.DataFrame(filas).set_index("ID", drop=False)


if "df" not in st.session_state:
    st.session_state.df = nuevo_df()
if "info" not in st.session_state:
    st.session_state.info = {
        "organizacion": "", "alcance": "", "auditor": "",
        "fecha": date.today().isoformat(), "tipo": "Interna",
    }

df: pd.DataFrame = st.session_state.df
info = st.session_state.info

# ---------------------------------------------------------------- Sidebar
with st.sidebar:
    st.header("📋 Datos de la auditoría")
    info["organizacion"] = st.text_input("Organización", info["organizacion"])
    info["alcance"] = st.text_area("Alcance del SGA", info["alcance"], height=80)
    info["auditor"] = st.text_input("Auditor / equipo auditor", info["auditor"])
    try:
        fecha_val = date.fromisoformat(info["fecha"])
    except ValueError:
        fecha_val = date.today()
    info["fecha"] = st.date_input("Fecha", fecha_val).isoformat()
    tipos_aud = ["Interna", "Externa", "Seguimiento", "Certificación"]
    info["tipo"] = st.selectbox(
        "Tipo de auditoría", tipos_aud,
        index=tipos_aud.index(info["tipo"]) if info["tipo"] in tipos_aud else 0,
    )

    st.divider()
    st.subheader("💾 Guardar / cargar avance")
    payload = json.dumps(
        {"info": info, "items": df[["ID"] + EDITABLES].to_dict("records")},
        ensure_ascii=False, indent=2,
    )
    st.download_button("Descargar avance (JSON)", payload,
                       file_name="auditoria_14001_avance.json", mime="application/json")
    up = st.file_uploader("Cargar avance (JSON)", type="json")
    if up is not None and st.session_state.get("ultimo_json") != up.file_id:
        try:
            data = json.load(up)
            base = nuevo_df()
            for it in data["items"]:
                if it["ID"] in base.index:
                    for c in EDITABLES:
                        base.at[it["ID"], c] = it.get(c) or ("Sin evaluar" if c == "Estado" else SIN_TIPO if c == "Tipo de hallazgo" else "")
            st.session_state.df = base
            st.session_state.info = data["info"]
            st.session_state.ultimo_json = up.file_id
            st.rerun()
        except Exception as e:  # noqa: BLE001
            st.error(f"Archivo inválido: {e}")

    if st.button("🗑️ Reiniciar auditoría", type="secondary"):
        st.session_state.df = nuevo_df()
        for k in [k for k in st.session_state if k.startswith("ed_")]:
            del st.session_state[k]
        st.rerun()

# ---------------------------------------------------------------- Cuerpo
st.title("🌿 Auditoría ISO 14001:2015")
st.caption("Sistemas de gestión ambiental – Requisitos con orientación para su uso")

tab_check, tab_hall, tab_res, tab_exp = st.tabs(
    ["✅ Lista de verificación", "🔎 Hallazgos", "📊 Resumen", "📤 Exportar"]
)

# ---- Checklist
with tab_check:
    st.write("Selecciona el **Estado** de cada requisito y registra evidencia y hallazgos.")
    for cap, nombre in CAPITULOS.items():
        sub_all = df[df["Cláusula"].str.startswith(cap + ".")]
        pend = (sub_all["Estado"] == "Sin evaluar").sum()
        with st.expander(f"Capítulo {cap} – {nombre}  ({len(sub_all) - pend}/{len(sub_all)} evaluados)",
                         expanded=(cap == "4")):
            sub = sub_all[["Cláusula", "Requisito / pregunta"] + EDITABLES]
            edit = st.data_editor(
                sub,
                key=f"ed_{cap}",
                use_container_width=True,
                hide_index=True,
                num_rows="fixed",
                disabled=["Cláusula", "Requisito / pregunta"],
                column_config={
                    "Cláusula": st.column_config.TextColumn(width="small"),
                    "Requisito / pregunta": st.column_config.TextColumn(width="large"),
                    "Estado": st.column_config.SelectboxColumn(options=ESTADOS, required=True, width="small"),
                    "Tipo de hallazgo": st.column_config.SelectboxColumn(options=TIPOS, width="medium"),
                    "Evidencia": st.column_config.TextColumn(width="medium"),
                    "Hallazgo / descripción": st.column_config.TextColumn(width="large"),
                },
            )
            datos = edit[EDITABLES].fillna("")
            datos["Tipo de hallazgo"] = datos["Tipo de hallazgo"].replace("", SIN_TIPO)
            datos["Estado"] = datos["Estado"].replace("", "Sin evaluar")
            st.session_state.df.loc[edit.index, EDITABLES] = datos

df = st.session_state.df

# ---- Hallazgos
with tab_hall:
    hall = df[
        (df["Estado"].isin(["No cumple", "Observación"]))
        | (df["Tipo de hallazgo"] != SIN_TIPO)
        | (df["Hallazgo / descripción"].str.strip() != "")
    ]
    st.subheader(f"Hallazgos registrados: {len(hall)}")
    incompletos = hall[
        (hall["Estado"] == "No cumple")
        & ((hall["Hallazgo / descripción"].str.strip() == "") | (hall["Tipo de hallazgo"] == SIN_TIPO))
    ]
    if len(incompletos):
        st.warning(
            f"{len(incompletos)} requisito(s) marcados «No cumple» sin tipo de hallazgo o descripción: "
            + ", ".join(incompletos["Cláusula"].unique())
        )
    if hall.empty:
        st.info("Aún no hay hallazgos. Marca «No cumple» u «Observación» en la lista de verificación.")
    else:
        st.dataframe(
            hall[["Cláusula", "Título", "Requisito / pregunta", "Estado",
                  "Tipo de hallazgo", "Evidencia", "Hallazgo / descripción"]],
            use_container_width=True, hide_index=True,
        )
        st.markdown("**Por tipo de hallazgo**")
        st.bar_chart(hall[hall["Tipo de hallazgo"] != SIN_TIPO]["Tipo de hallazgo"].value_counts())

# ---- Resumen
with tab_res:
    total = len(df)
    ev = df[~df["Estado"].isin(["Sin evaluar", "No aplica"])]
    cumple = (df["Estado"] == "Cumple").sum()
    nocumple = (df["Estado"] == "No cumple").sum()
    obs = (df["Estado"] == "Observación").sum()
    pct = (cumple / len(ev) * 100) if len(ev) else 0
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Requisitos", total)
    c2.metric("Evaluados", total - (df["Estado"] == "Sin evaluar").sum())
    c3.metric("Cumple", int(cumple))
    c4.metric("No cumple", int(nocumple))
    c5.metric("% cumplimiento", f"{pct:.1f}%")
    st.progress(min(pct / 100, 1.0))

    resumen = (
        df.groupby("Cláusula", sort=False)["Estado"]
        .value_counts().unstack(fill_value=0)
        .reindex(columns=ESTADOS, fill_value=0)
    )
    evaluados = (resumen["Cumple"] + resumen["No cumple"] + resumen["Observación"]).astype(float)
    resumen["% cumplimiento"] = (resumen["Cumple"] / evaluados.where(evaluados > 0) * 100).round(1)
    st.dataframe(resumen, use_container_width=True)
    st.bar_chart(resumen[["Cumple", "No cumple", "Observación", "Sin evaluar"]])

# ---- Exportar
with tab_exp:
    st.subheader("Exportar informe")
    hall_exp = df[(df["Estado"].isin(["No cumple", "Observación"])) | (df["Tipo de hallazgo"] != SIN_TIPO)]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(
            {"Campo": ["Organización", "Alcance", "Auditor", "Fecha", "Tipo de auditoría", "% cumplimiento"],
             "Valor": [info["organizacion"], info["alcance"], info["auditor"],
                       info["fecha"], info["tipo"], f"{pct:.1f}%"]}
        ).to_excel(xw, sheet_name="Datos", index=False)
        df.drop(columns="ID").to_excel(xw, sheet_name="Lista de verificación", index=False)
        hall_exp.drop(columns="ID").to_excel(xw, sheet_name="Hallazgos", index=False)
        resumen.reset_index().to_excel(xw, sheet_name="Resumen", index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                ancho = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(ancho + 2, 12), 70)
    st.download_button("📥 Descargar Excel", buf.getvalue(),
                       file_name=f"auditoria_ISO14001_{info['fecha']}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.download_button("📥 Descargar CSV (hallazgos)",
                       hall_exp.drop(columns="ID").to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"hallazgos_ISO14001_{info['fecha']}.csv", mime="text/csv")
