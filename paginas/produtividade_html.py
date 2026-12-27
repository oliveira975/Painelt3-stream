# -*- coding: utf-8 -*-
"""Cartaz da produtividade no Streamlit: o HTML vem de painel/produtividade_html.py (o mesmo da web)."""
import streamlit as st

from painel import produtividade_html as H


def cartaz(*args, **kw):
    st.html(H.cartaz(*args, **kw))
