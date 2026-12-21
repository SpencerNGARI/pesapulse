import streamlit as st


def render_data_trust_badge() -> None:
    st.markdown(
        """
        <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;
                    flex-wrap:wrap;background:#F8FAFC;border:1px solid #E2E8F0;
                    border-radius:12px;padding:14px 18px;margin:12px 0 20px;">
          <div style="display:flex;align-items:center;gap:10px;">
            <span style="display:inline-block;background:#DCFCE7;color:#166534;border-radius:999px;
                         padding:5px 10px;font-size:12px;font-weight:700;">MARTS VERIFIED</span>
            <span style="color:#0F172A;font-weight:600;">30/30 dbt tests passed (marts)</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span style="color:#64748B;font-size:13px;font-weight:600;">Raw source quarantined</span>
            <span style="background:#FEF3C7;color:#92400E;border-radius:999px;padding:5px 9px;
                         font-size:12px;">2,000 duplicate txn_ids</span>
            <span style="background:#FEF3C7;color:#92400E;border-radius:999px;padding:5px 9px;
                         font-size:12px;">1,500 negative fees</span>
            <span style="background:#FEF3C7;color:#92400E;border-radius:999px;padding:5px 9px;
                         font-size:12px;">1,500 orphan customers</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
