# -*- coding: utf-8 -*-
"""Pick cart e Resource batch no Streamlit: o HTML vem de painel/cartoes_html.py (o mesmo da web)."""
import streamlit as st

from painel import cartoes_html as H


def pick_cart(*args, **kw):
    st.html(H.pick_cart(*args, **kw))


def resource_batch(*args, **kw):
    st.html(H.resource_batch(*args, **kw))
