from __future__ import annotations

import streamlit as st


def render_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1440px;}
        h1, h2, h3 {color: #0F172A; letter-spacing: -0.025em;}
        [data-testid="stMetric"] {
            background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 12px;
            padding: 16px 18px;
        }
        [data-testid="stMetricLabel"] {color: #64748B; font-size: .86rem;}
        [data-testid="stMetricValue"] {color: #0F172A; font-weight: 650;}
        div[data-testid="stDataFrame"] {border: 1px solid #E2E8F0; border-radius: 10px;}
        .section-caption {color: #64748B; font-size: .9rem; margin-top: -.5rem;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, description: str) -> None:
    st.title(title)
    st.markdown(f'<p class="section-caption">{description}</p>', unsafe_allow_html=True)
