"""Tronçon sélectionné, conservé entre les pages."""
import streamlit as st

LEGS = [f"L{i}" for i in range(1, 7)]


def _save():
    st.session_state["leg_id"] = st.session_state["_leg_widget"]


def leg_selector(labels):
    st.session_state.setdefault("leg_id", LEGS[0])
    st.session_state["_leg_widget"] = st.session_state["leg_id"]
    st.sidebar.selectbox("Tronçon", LEGS, key="_leg_widget", on_change=_save,
                         format_func=lambda x: f"{x} · {labels[x]}")
    return st.session_state["leg_id"]
