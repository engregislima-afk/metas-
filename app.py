import os
from datetime import datetime, date
from typing import Optional, Dict, Any

import pandas as pd
import streamlit as st

from sqlalchemy import (
    create_engine, Column, Integer, String, Date, DateTime, ForeignKey, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.exc import SQLAlchemyError


# =========================
# Config / UI
# =========================
st.set_page_config(page_title="Habisolute | Metas Diárias", layout="wide")

BRAND_ORANGE = "#f97316"
DARK_GREEN = "#1f4d46"

st.markdown(
    f"""
    <style>
      .block-container {{padding-top: 1.2rem; padding-bottom: 3rem;}}
      .hab-topbar {{
        background: #e9e9e9;
        border-radius: 14px;
        padding: 18px 18px 10px 18px;
        border: 1px solid #ddd;
        margin-bottom: 12px;
      }}
      .hab-title {{
        font-size: 28px;
        font-weight: 800;
        color: {BRAND_ORANGE};
        letter-spacing: 0.5px;
        text-align: center;
        margin-top: 4px;
        margin-bottom: 0px;
      }}
      .hab-subtitle {{
        font-size: 20px;
        font-weight: 800;
        color: {BRAND_ORANGE};
        text-align: center;
        margin-top: 8px;
        margin-bottom: 6px;
      }}
      .pill {{
        display:inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        font-weight: 700;
        font-size: 12px;
        border: 1px solid rgba(0,0,0,0.12);
        margin-right: 6px;
        margin-bottom: 6px;
      }}
      .kpi {{
        border-radius: 14px;
        padding: 14px 16px;
        border: 1px solid #e6e6e6;
        background: white;
      }}
      .kpi h3 {{margin:0; font-size:14px; color:#444; font-weight:700;}}
      .kpi div {{margin-top:4px; font-size:24px; font-weight:900;}}
      .muted {{color:#666; font-size:12px;}}
    </style>
    """,
    unsafe_allow_html=True,
)

# =========================
# DB (SQLite local ou Postgres)
# =========================
Base = declarative_base()

def get_database_url() -> str:
    # Prioridade: st.secrets > env var > sqlite local
    secrets_url = None
    try:
        secrets_url = st.secrets.get("DATABASE_URL", None)
    except Exception:
        secrets_url = None

    env_url = os.getenv("DATABASE_URL")
    if secrets_url:
        return secrets_url
    if env_url:
        return env_url
    return "sqlite:///metas_habisolute.db"


DB_URL = get_database_url()
engine = create_engine(DB_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


# =========================
# Models
# =========================
class Collaborator(Base):
    __tablename__ = "collaborators"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), unique=True, nullable=False)
    is_active = Column(Integer, default=1)

    tasks = relationship("DailyTask", back_populates="collaborator")


class Worksite(Base):
    __tablename__ = "worksites"
    id = Column(Integer, primary_key=True)
    name = Column(String(160), unique=True, nullable=False)
    is_active = Column(Integer, default=1)

    tasks = relationship("DailyTask", back_populates="worksite")


class Motive(Base):
    __tablename__ = "motives"
    id = Column(Integer, primary_key=True)
    name = Column(String(160), unique=True, nullable=False)
    is_active = Column(Integer, default=1)

    tasks = relationship("DailyTask", back_populates="motive")


class Status(Base):
    __tablename__ = "statuses"
    id = Column(Integer, primary_key=True)
    name = Column(String(160), unique=True, nullable=False)
    is_active = Column(Integer, default=1)

    tasks = relationship("DailyTask", back_populates="status")


class DailyTask(Base):
    __tablename__ = "daily_tasks"
    id = Column(Integer, primary_key=True)

    task_date = Column(Date, nullable=False)
    service = Column(String(220), nullable=False)

    worksite_id = Column(Integer, ForeignKey("worksites.id"), nullable=True)
    collaborator_id = Column(Integer, ForeignKey("collaborators.id"), nullable=True)
    motive_id = Column(Integer, ForeignKey("motives.id"), nullable=True)
    status_id = Column(Integer, ForeignKey("statuses.id"), nullable=True)

    priority = Column(String(40), nullable=False, default="Alta")  # Alta/Média/Baixa
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

    worksite = relationship("Worksite", back_populates="tasks")
    collaborator = relationship("Collaborator", back_populates="tasks")
    motive = relationship("Motive", back_populates="tasks")
    status = relationship("Status", back_populates="tasks")


def init_db():
    Base.metadata.create_all(bind=engine)
    # Seed básico (se estiver vazio)
    with SessionLocal() as db:
        if db.query(Status).count() == 0:
            for s in ["Serviços em dia :)", "Em Execução", "Aguardando Liberação :()", "Serviço Suspenso", "Concluído"]:
                db.add(Status(name=s, is_active=1))
        if db.query(Motive).count() == 0:
            for m in ["Colaborador ok", "Chuva", "Falta material", "Manutenção", "Aguardando liberação"]:
                db.add(Motive(name=m, is_active=1))
        db.commit()


# =========================
# Helpers
# =========================
def badge_priority(p: str) -> str:
    p = (p or "").strip()
    if p.lower().startswith("alta"):
        return "🔴 Alta"
    if p.lower().startswith("m"):
        return "🟡 Média"
    return "🟢 Baixa"


def require_login():
    # Login simples opcional (recomendado pra nuvem)
    try:
        app_password = st.secrets.get("APP_PASSWORD", None)
    except Exception:
        app_password = None
    if not app_password:
        app_password = os.getenv("APP_PASSWORD")

    if not app_password:
        return  # sem senha definida, segue livre

    if st.session_state.get("auth_ok"):
        return

    st.sidebar.markdown("### 🔒 Acesso")
    pwd = st.sidebar.text_input("Senha", type="password")
    if st.sidebar.button("Entrar"):
        if pwd == app_password:
            st.session_state["auth_ok"] = True
            st.sidebar.success("Acesso liberado ✅")
            st.rerun()
        else:
            st.sidebar.error("Senha incorreta")


def load_active_lists(db) -> Dict[str, Any]:
    collaborators = db.query(Collaborator).filter(Collaborator.is_active == 1).order_by(Collaborator.name).all()
    worksites = db.query(Worksite).filter(Worksite.is_active == 1).order_by(Worksite.name).all()
    motives = db.query(Motive).filter(Motive.is_active == 1).order_by(Motive.name).all()
    statuses = db.query(Status).filter(Status.is_active == 1).order_by(Status.name).all()

    return {
        "collaborators": collaborators,
        "worksites": worksites,
        "motives": motives,
        "statuses": statuses,
    }


def id_name_maps(items):
    id_to_name = {i.id: i.name for i in items}
    name_to_id = {i.name: i.id for i in items}
    return id_to_name, name_to_id


def fetch_tasks_for_date(db, day: date) -> pd.DataFrame:
    q = (
        db.query(DailyTask)
        .filter(DailyTask.task_date == day)
        .order_by(DailyTask.priority.desc(), DailyTask.id.asc())
        .all()
    )

    rows = []
    for t in q:
        rows.append(
            {
                "id": t.id,
                "Serviços": t.service,
                "Obra": (t.worksite.name if t.worksite else ""),
                "Colaborador": (t.collaborator.name if t.collaborator else ""),
                "Motivo": (t.motive.name if t.motive else ""),
                "Status": (t.status.name if t.status else ""),
                "Prioridade": t.priority,
                "Observação": t.notes or "",
                "Excluir?": False,
            }
        )
    return pd.DataFrame(rows)


def upsert_from_df(db, day: date, df: pd.DataFrame,
                   coll_name_to_id, work_name_to_id, motive_name_to_id, status_name_to_id):
    # Atualiza/inclui linhas; apaga as marcadas para excluir
    df = df.copy()

    # Normaliza colunas esperadas
    for col in ["Serviços", "Obra", "Colaborador", "Motivo", "Status", "Prioridade", "Observação", "Excluir?"]:
        if col not in df.columns:
            df[col] = ""

    # Deletar
    to_delete = df[(df.get("Excluir?") == True) & (df.get("id").notna())]
    for _, r in to_delete.iterrows():
        tid = int(r["id"])
        db.query(DailyTask).filter(DailyTask.id == tid).delete()

    # Upsert
    for _, r in df.iterrows():
        if r.get("Excluir?") is True:
            continue

        service = str(r.get("Serviços", "")).strip()
        if not service:
            continue

        work_id = work_name_to_id.get(str(r.get("Obra", "")).strip()) or None
        coll_id = coll_name_to_id.get(str(r.get("Colaborador", "")).strip()) or None
        motive_id = motive_name_to_id.get(str(r.get("Motivo", "")).strip()) or None
        status_id = status_name_to_id.get(str(r.get("Status", "")).strip()) or None

        priority = str(r.get("Prioridade", "Alta")).strip() or "Alta"
        notes = str(r.get("Observação", "")).strip()

        if pd.isna(r.get("id")) or r.get("id") == "" or r.get("id") is None:
            t = DailyTask(
                task_date=day,
                service=service,
                worksite_id=work_id,
                collaborator_id=coll_id,
                motive_id=motive_id,
                status_id=status_id,
                priority=priority,
                notes=notes,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(t)
        else:
            tid = int(r["id"])
            t = db.query(DailyTask).filter(DailyTask.id == tid).first()
            if not t:
                continue
            t.service = service
            t.worksite_id = work_id
            t.collaborator_id = coll_id
            t.motive_id = motive_id
            t.status_id = status_id
            t.priority = priority
            t.notes = notes
            t.updated_at = datetime.utcnow()

    db.commit()


# =========================
# Start
# =========================
init_db()
require_login()

# Header com logo opcional
logo_path = os.path.join("assets", "logo.png")
st.markdown('<div class="hab-topbar">', unsafe_allow_html=True)
cols = st.columns([1, 4, 1])
with cols[0]:
    if os.path.exists(logo_path):
        st.image(logo_path, use_column_width=True)
with cols[1]:
    st.markdown('<div class="hab-title">HABISOLUTE</div>', unsafe_allow_html=True)
    st.markdown('<div class="hab-subtitle">CRONOGRAMA DE METAS DIÁRIAS</div>', unsafe_allow_html=True)
with cols[2]:
    st.markdown(f"<div class='muted' style='text-align:right;'>Banco: <b>{'Postgres' if 'postgres' in DB_URL else 'SQLite'}</b></div>", unsafe_allow_html=True)
st.markdown("</div>", unsafe_allow_html=True)

# Sidebar
st.sidebar.markdown("## 📅 Dia de trabalho")
selected_day = st.sidebar.date_input("Selecione a data", value=date.today(), format="DD/MM/YYYY")

st.sidebar.markdown("---")
page = st.sidebar.radio("Menu", ["Metas do Dia", "Dashboard", "Cadastros", "Exportar"])

priorities = ["Alta", "Média", "Baixa"]

# =========================
# Page: Cadastros
# =========================
def cadastro_section(db, title: str, Model, field_name: str = "name"):
    st.subheader(title)

    # Lista atual
    items = db.query(Model).order_by(getattr(Model, field_name)).all()
    df = pd.DataFrame(
        [{"id": i.id, "Nome": getattr(i, field_name), "Ativo": bool(getattr(i, "is_active", 1)), "Excluir?": False} for i in items]
    )

    edited = st.data_editor(
        df,
        hide_index=True,
        use_container_width=True,
        column_config={
            "id": st.column_config.NumberColumn("id", disabled=True),
            "Nome": st.column_config.TextColumn("Nome"),
            "Ativo": st.column_config.CheckboxColumn("Ativo"),
            "Excluir?": st.column_config.CheckboxColumn("Excluir?"),
        },
        num_rows="dynamic",
    )

    colA, colB = st.columns([1, 3])
    with colA:
        if st.button(f"💾 Salvar {title}", use_container_width=True):
            try:
                # deletar marcados
                for _, r in edited.iterrows():
                    if r.get("Excluir?") is True and pd.notna(r.get("id")):
                        db.query(Model).filter(Model.id == int(r["id"])).delete()
                db.commit()

                # upsert
                for _, r in edited.iterrows():
                    nome = str(r.get("Nome", "")).strip()
                    if not nome:
                        continue
                    ativo = 1 if bool(r.get("Ativo", True)) else 0

                    if pd.isna(r.get("id")) or r.get("id") in ("", None):
                        db.add(Model(**{field_name: nome, "is_active": ativo}))
                    else:
                        obj = db.query(Model).filter(Model.id == int(r["id"])).first()
                        if obj:
                            setattr(obj, field_name, nome)
                            if hasattr(obj, "is_active"):
                                obj.is_active = ativo
                db.commit()
                st.success("Salvo com sucesso ✅")
                st.rerun()
            except SQLAlchemyError as e:
                db.rollback()
                st.error(f"Erro ao salvar: {e}")

    with colB:
        st.caption("Dica: você pode adicionar novas linhas no final (tabela dinâmica). Marque **Excluir?** para remover.")


# =========================
# Page: Metas do Dia
# =========================
def page_metas_do_dia():
    with SessionLocal() as db:
        lists = load_active_lists(db)
        collabs = lists["collaborators"]
        works = lists["worksites"]
        motives = lists["motives"]
        statuses = lists["statuses"]

        coll_id_to_name, coll_name_to_id = id_name_maps(collabs)
        work_id_to_name, work_name_to_id = id_name_maps(works)
        motive_id_to_name, motive_name_to_id = id_name_maps(motives)
        status_id_to_name, status_name_to_id = id_name_maps(statuses)

        st.markdown(
            f"<div style='text-align:center; font-size:26px; font-weight:900; color:#111; margin-top:-6px;'>"
            f"{selected_day.strftime('%d/%m/%Y')}</div>",
            unsafe_allow_html=True,
        )

        # KPI rápidos
        df_tasks = fetch_tasks_for_date(db, selected_day)
        total = len(df_tasks)
        em_exec = int((df_tasks.get("Status", "") == "Em Execução").sum()) if total else 0
        aguard = int(df_tasks.get("Status", "").astype(str).str.contains("Aguardando", na=False).sum()) if total else 0
        susp = int((df_tasks.get("Status", "") == "Serviço Suspenso").sum()) if total else 0
        concl = int((df_tasks.get("Status", "") == "Concluído").sum()) if total else 0

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.markdown(f"<div class='kpi'><h3>Total</h3><div>{total}</div></div>", unsafe_allow_html=True)
        k2.markdown(f"<div class='kpi'><h3>Em execução</h3><div>{em_exec}</div></div>", unsafe_allow_html=True)
        k3.markdown(f"<div class='kpi'><h3>Aguardando</h3><div>{aguard}</div></div>", unsafe_allow_html=True)
        k4.markdown(f"<div class='kpi'><h3>Suspenso</h3><div>{susp}</div></div>", unsafe_allow_html=True)
        k5.markdown(f"<div class='kpi'><h3>Concluído</h3><div>{concl}</div></div>", unsafe_allow_html=True)

        st.markdown("---")

        # Inserção rápida (1 meta)
        with st.expander("➕ Lançar nova meta (rápido)", expanded=True):
            c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.2, 1.2])
            service = c1.text_input("Serviços (meta)", value="", placeholder="Ex.: Rupturas dia 04 e 05/02")
            obra = c2.selectbox("Obra", options=[""] + [w.name for w in works], index=0)
            colab = c3.selectbox("Colaborador", options=[""] + [c.name for c in collabs], index=0)
            prioridade = c4.selectbox("Prioridade", options=priorities, index=0)

            c5, c6, c7 = st.columns([1.2, 1.2, 2.2])
            motivo = c5.selectbox("Motivo", options=[""] + [m.name for m in motives], index=0)
            status = c6.selectbox("Status", options=[""] + [s.name for s in statuses], index=0)
            obs = c7.text_input("Observação", value="", placeholder="Ex.: Após parar de chover / Após as 15h")

            if st.button("✅ Adicionar meta", use_container_width=True):
                if not service.strip():
                    st.warning("Preencha o campo **Serviços**.")
                else:
                    try:
                        t = DailyTask(
                            task_date=selected_day,
                            service=service.strip(),
                            worksite_id=work_name_to_id.get(obra) if obra else None,
                            collaborator_id=coll_name_to_id.get(colab) if colab else None,
                            motive_id=motive_name_to_id.get(motivo) if motivo else None,
                            status_id=status_name_to_id.get(status) if status else None,
                            priority=prioridade,
                            notes=obs.strip() if obs else "",
                            created_at=datetime.utcnow(),
                            updated_at=datetime.utcnow(),
                        )
                        db.add(t)
                        db.commit()
                        st.success("Meta adicionada ✅")
                        st.rerun()
                    except SQLAlchemyError as e:
                        db.rollback()
                        st.error(f"Erro ao salvar: {e}")

        st.subheader("📋 Metas do dia (edição em tabela)")

        # Tabela editável
        df = fetch_tasks_for_date(db, selected_day)
        if df.empty:
            df = pd.DataFrame(
                columns=["id", "Serviços", "Obra", "Colaborador", "Motivo", "Status", "Prioridade", "Observação", "Excluir?"]
            )

        edited = st.data_editor(
            df,
            hide_index=True,
            use_container_width=True,
            num_rows="dynamic",
            column_config={
                "id": st.column_config.NumberColumn("id", disabled=True),
                "Serviços": st.column_config.TextColumn("Serviços", width="large"),
                "Obra": st.column_config.SelectboxColumn("Obra", options=[""] + [w.name for w in works]),
                "Colaborador": st.column_config.SelectboxColumn("Colaborador", options=[""] + [c.name for c in collabs]),
                "Motivo": st.column_config.SelectboxColumn("Motivo", options=[""] + [m.name for m in motives]),
                "Status": st.column_config.SelectboxColumn("Status", options=[""] + [s.name for s in statuses]),
                "Prioridade": st.column_config.SelectboxColumn("Prioridade", options=priorities),
                "Observação": st.column_config.TextColumn("Observação", width="large"),
                "Excluir?": st.column_config.CheckboxColumn("Excluir?"),
            },
        )

        cA, cB, cC = st.columns([1, 1, 3])
        with cA:
            if st.button("💾 Salvar alterações", use_container_width=True):
                try:
                    upsert_from_df(
                        db, selected_day, edited,
                        coll_name_to_id, work_name_to_id, motive_name_to_id, status_name_to_id
                    )
                    st.success("Alterações salvas ✅")
                    st.rerun()
                except SQLAlchemyError as e:
                    db.rollback()
                    st.error(f"Erro ao salvar: {e}")

        with cB:
            if st.button("🧹 Limpar filtros (recarregar)", use_container_width=True):
                st.rerun()

        with cC:
            # Contagem por colaborador (resumo)
            if not edited.empty:
                used = edited["Colaborador"].astype(str).str.strip()
                used = used[used != ""]
                unique_collabs = used.nunique()
                st.markdown(f"<div class='muted'>Colaboradores usados hoje: <b>{unique_collabs}</b></div>", unsafe_allow_html=True)


# =========================
# Page: Dashboard
# =========================
def page_dashboard():
    with SessionLocal() as db:
        st.subheader("📊 Dashboard")
        st.caption("Resumo do dia selecionado (e visão rápida por status / prioridade).")

        df = fetch_tasks_for_date(db, selected_day)
        if df.empty:
            st.info("Sem metas cadastradas para este dia.")
            return

        # Prioridade formatada
        df_show = df.copy()
        df_show["Prioridade"] = df_show["Prioridade"].apply(badge_priority)

        # Pills
        total = len(df_show)
        altas = int(df["Prioridade"].astype(str).str.lower().str.startswith("alta").sum())
        medias = int(df["Prioridade"].astype(str).str.lower().str.startswith("m").sum())
        baixas = total - altas - medias

        st.markdown(
            f"""
            <span class="pill">Total: {total}</span>
            <span class="pill">🔴 Altas: {altas}</span>
            <span class="pill">🟡 Médias: {medias}</span>
            <span class="pill">🟢 Baixas: {baixas}</span>
            """,
            unsafe_allow_html=True,
        )

        c1, c2 = st.columns([1.3, 1.7])

        with c1:
            st.markdown("#### Por Status")
            by_status = df.groupby("Status")["id"].count().reset_index().rename(columns={"id": "Qtd"})
            by_status = by_status.sort_values("Qtd", ascending=False)
            st.dataframe(by_status, use_container_width=True, hide_index=True)

            st.markdown("#### Por Colaborador")
            by_col = df.groupby("Colaborador")["id"].count().reset_index().rename(columns={"id": "Qtd"})
            by_col = by_col.sort_values("Qtd", ascending=False)
            st.dataframe(by_col, use_container_width=True, hide_index=True)

        with c2:
            st.markdown("#### Lista (com prioridade)")
            st.dataframe(
                df_show[["Serviços", "Obra", "Colaborador", "Status", "Prioridade", "Observação"]],
                use_container_width=True,
                hide_index=True,
            )


# =========================
# Page: Cadastros
# =========================
def page_cadastros():
    with SessionLocal() as db:
        st.subheader("⚙️ Cadastros")
        tabs = st.tabs(["Colaboradores", "Obras/Locais", "Motivos", "Status"])

        with tabs[0]:
            cadastro_section(db, "Colaboradores", Collaborator)

        with tabs[1]:
            cadastro_section(db, "Obras/Locais", Worksite)

        with tabs[2]:
            cadastro_section(db, "Motivos", Motive)

        with tabs[3]:
            cadastro_section(db, "Status", Status)


# =========================
# Page: Exportar
# =========================
def page_exportar():
    with SessionLocal() as db:
        st.subheader("📤 Exportar")
        df = fetch_tasks_for_date(db, selected_day)

        if df.empty:
            st.info("Sem metas para exportar nesse dia.")
            return

        df_export = df[["Serviços", "Obra", "Colaborador", "Motivo", "Status", "Prioridade", "Observação"]].copy()
        df_export.insert(0, "Data", selected_day.strftime("%d/%m/%Y"))

        c1, c2 = st.columns([1, 1])
        with c1:
            csv = df_export.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Baixar CSV",
                data=csv,
                file_name=f"metas_{selected_day.strftime('%Y-%m-%d')}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with c2:
            # Excel
            from io import BytesIO
            output = BytesIO()
            with pd.ExcelWriter(output, engine="openpyxl") as writer:
                df_export.to_excel(writer, index=False, sheet_name="Metas")
            st.download_button(
                "⬇️ Baixar Excel",
                data=output.getvalue(),
                file_name=f"metas_{selected_day.strftime('%Y-%m-%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        st.markdown("#### Pré-visualização")
        st.dataframe(df_export, use_container_width=True, hide_index=True)


# =========================
# Router
# =========================
if page == "Metas do Dia":
    page_metas_do_dia()
elif page == "Dashboard":
    page_dashboard()
elif page == "Cadastros":
    page_cadastros()
elif page == "Exportar":
    page_exportar()

st.sidebar.markdown("---")
st.sidebar.caption("Habisolute • Metas diárias • Streamlit")
