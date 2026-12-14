import streamlit as st
import pandas as pd
import plotly.graph_objects as go

CUSTOM_CSS = """
<style>
    .block-container { padding-top: 0.6rem; padding-bottom: 2rem; }
    .ticker-bar {
        background-color: #1e293b; color: #f8fafc; padding: 8px 12px;
        border-radius: 8px; font-size: 12px; display: flex;
        justify-content: space-between; overflow-x: auto; gap: 14px; margin-bottom: 12px;
        border: 1px solid #334155;
    }
    .stock-avatar {
        width: 44px; height: 44px; border-radius: 50%; background-color: #fef3c7;
        color: #b45309; font-weight: 800; font-size: 20px; display: flex;
        align-items: center; justify-content: center; flex-shrink: 0;
    }
    .nse-pill {
        background: #334155; color: #f8fafc; font-size: 10px; font-weight: 700;
        padding: 2px 6px; border-radius: 4px; margin-left: 6px;
    }
    .kpi-box {
        background: rgba(148, 163, 184, 0.12); border-radius: 10px; padding: 10px 12px;
        border: 1px solid rgba(148, 163, 184, 0.25); margin-bottom: 8px;
    }
    .kpi-label { font-size: 11px; opacity: 0.75; font-weight: 600; text-transform: uppercase; }
    .kpi-val { font-size: 16px; font-weight: 800; margin-top: 2px; }
    .badge-good { background-color: #dcfce7; color: #166534; padding: 3px 9px; border-radius: 12px; font-weight: 700; font-size: 11px; }
    .badge-avg { background-color: #fef9c3; color: #854d0e; padding: 3px 9px; border-radius: 12px; font-weight: 700; font-size: 11px; }
    .badge-bad { background-color: #fee2e2; color: #991b1b; padding: 3px 9px; border-radius: 12px; font-weight: 700; font-size: 11px; }
    .ratio-card {
        border: 1px solid rgba(148, 163, 184, 0.28); border-radius: 10px; padding: 11px 14px;
        margin-bottom: 8px; background-color: rgba(148, 163, 184, 0.06);
    }
    .timeline-item {
        border-left: 3px solid #f59e0b; padding-left: 12px; margin-bottom: 12px;
        background: rgba(245, 158, 11, 0.1); padding-top: 8px; padding-bottom: 8px; border-radius: 0 8px 8px 0;
    }
</style>
"""

def render_top_ticker(indices):
    if not indices:
        return
    items_html = []
    for name, val, chg in indices:
        clr = "#22c55e" if chg >= 0 else "#ef4444"
        arr = "▲" if chg >= 0 else "▼"
        items_html.append(f"<span><b>{name}</b> {val:,.2f} <span style='color:{clr};'>{arr} {abs(chg)}%</span></span>")
    st.markdown(f"<div class='ticker-bar'>{''.join(items_html)}</div>", unsafe_allow_html=True)

def render_card(name, curr, ideal, status, desc=""):
    cls = "badge-good" if status == "Good" else ("badge-avg" if status == "Average" else "badge-bad")
    ico = "🟢" if status == "Good" else ("🟡" if status == "Average" else "🔴")
    st.markdown(f"""
    <div class="ratio-card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:14px;">{name}</strong>
            <span class="{cls}">{ico} {status.upper()}</span>
        </div>
        <div style="margin-top:4px; font-size:13px;">
            <b>Current:</b> {curr} &nbsp;|&nbsp; <span style="opacity:0.8;"><b>Ideal:</b> {ideal}</span>
        </div>
        <div style="margin-top:2px; font-size:11px; opacity:0.7;">{desc}</div>
    </div>
    """, unsafe_allow_html=True)

def render_tickertape_chart_and_sip(hist_df, timeframe):
    """Mobile touch-friendly chart (No accidental zoom, only smooth price hover)."""
    no_zoom_config = {'displayModeBar': False, 'scrollZoom': False}

    if timeframe == "SIP":
        sip_amt = st.slider("Monthly SIP Amount (₹):", min_value=500, max_value=50000, value=2000, step=500)
        monthly_df = hist_df['Close'].resample('ME').last().dropna()
        if len(monthly_df) < 2:
            st.info("SIP calculation ke liye data kam hai.")
            return

        invested, val_curve, units = [], [], 0.0
        for i, p in enumerate(monthly_df):
            units += sip_amt / p
            invested.append((i + 1) * sip_amt)
            val_curve.append(round(units * p, 2))

        tot_inv, tot_val = invested[-1], val_curve[-1]
        ret_pct = round(((tot_val - tot_inv) / tot_inv) * 100, 2)
        clr = "#22c55e" if ret_pct >= 0 else "#ef4444"

        c1, c2, c3 = st.columns(3)
        c1.metric("Investment", f"₹{tot_inv:,.0f}")
        c2.metric("Value", f"₹{tot_val:,.0f}")
        c3.metric("Returns", f"{ret_pct}%")

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=monthly_df.index, y=val_curve, mode='lines', name='Value', line=dict(color='#22c55e', width=2.5)))
        fig.add_trace(go.Scatter(x=monthly_df.index, y=invested, mode='lines', name='Invested', line=dict(color='#f59e0b', width=2)))
        fig.update_layout(
            height=250, margin=dict(l=0, r=10, t=10, b=10),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(showgrid=False, fixedrange=True),
            yaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.2)", side="right", fixedrange=True),
            dragmode=False, hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0)
        )
        st.plotly_chart(fig, use_container_width=True, config=no_zoom_config)
        return

    days_map = {"1D": 2, "1W": 5, "1M": 22, "1Y": 252, "5Y": len(hist_df), "Max": len(hist_df)}
    df_sub = hist_df.tail(days_map.get(timeframe, 252))
    start_p, end_p = df_sub['Close'].iloc[0], df_sub['Close'].iloc[-1]
    ret_pct = round(((end_p - start_p) / start_p) * 100, 2)
    is_pos = ret_pct >= 0
    line_color = "#22c55e" if is_pos else "#ef4444"
    fill_color = "rgba(34, 197, 94, 0.16)" if is_pos else "rgba(239, 68, 68, 0.16)"

    st.markdown(f"<div style='font-size:13px; font-weight:700;'>{timeframe} RETURNS: <span style='color:{line_color};'>{'▲' if is_pos else '▼'} {ret_pct}%</span></div>", unsafe_allow_html=True)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_sub.index, y=df_sub['Close'], mode='lines', name='Price (₹)',
        line=dict(color=line_color, width=2.4), fill='tozeroy', fillcolor=fill_color,
        hovertemplate="₹%{y:.2f}<extra></extra>"
    ))
    if timeframe in ["1Y", "5Y", "Max"]:
        fig.add_trace(go.Scatter(
            x=df_sub.index, y=df_sub['DMA_200'], mode='lines', name='200 DMA',
            line=dict(color='#38bdf8', width=1.4, dash='dot'),
            hovertemplate="200 DMA: ₹%{y:.2f}<extra></extra>"
        ))

    fig.update_layout(
        height=250, margin=dict(l=0, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, fixedrange=True),
        yaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.2)", side="right", fixedrange=True),
        dragmode=False, hovermode="x unified",
        showlegend=(timeframe in ["1Y", "5Y", "Max"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0)
    )
    st.plotly_chart(fig, use_container_width=True, config=no_zoom_config)

def render_forecast_tab(forecasts, curr_price):
    no_zoom_config = {'displayModeBar': False, 'scrollZoom': False}
    f_sub = st.radio("Forecast Metric:", ["Price", "Revenue", "Earnings"], horizontal=True, label_visibility="collapsed")

    if f_sub == "Price":
        p = forecasts["price"]
        up_med = round(((p["median"] - curr_price) / curr_price) * 100, 2)
        up_high = round(((p["high"] - curr_price) / curr_price) * 100, 2)
        up_low = round(((p["low"] - curr_price) / curr_price) * 100, 2)

        st.markdown(f"**Analyst Consensus:** `{p['rec']}` ({p['analysts']} Analysts) • **1-Year Target**")
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=["Current", "Low", "Median", "High"],
            y=[curr_price, p["low"], p["median"], p["high"]],
            marker_color=["#38bdf8", "#f87171", "#22c55e", "#16a34a"],
            text=[f"₹{curr_price}", f"₹{p['low']}", f"₹{p['median']}", f"₹{p['high']}"],
            textposition="outside"
        ))
        fig.update_layout(
            height=250, margin=dict(l=10, r=10, t=25, b=10),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(fixedrange=True),
            yaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.2)", fixedrange=True),
            dragmode=False
        )
        st.plotly_chart(fig, use_container_width=True, config=no_zoom_config)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Current", f"₹{curr_price}")
        c2.metric("High", f"₹{p['high']}", f"{up_high}%")
        c3.metric("Median", f"₹{p['median']}", f"{up_med}%")
        c4.metric("Low", f"₹{p['low']}", f"{up_low}%")

    else:
        item = forecasts["rev"] if f_sub == "Revenue" else forecasts["earn"]
        yrs, vals = item["years"], item["vals"]
        if not yrs:
            st.info("Historical financial data uplabdh nahi hai.")
            return

        x_labels = yrs + ["Next Yr (Est)"]
        y_base = vals + [item["median"]]
        colors = ["#94a3b8"] * (len(vals) - 1) + ["#38bdf8", "#22c55e"]

        fig = go.Figure()
        fig.add_trace(go.Bar(x=x_labels, y=y_base, marker_color=colors, text=[f"{v:,.0f}" for v in y_base], textposition="outside"))
        fig.update_layout(
            height=250, margin=dict(l=10, r=10, t=25, b=10),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(fixedrange=True),
            yaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.2)", fixedrange=True),
            dragmode=False
        )
        st.plotly_chart(fig, use_container_width=True, config=no_zoom_config)

        curr_val = vals[-1]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"{yrs[-1]}", f"₹{curr_val:,.0f} Cr", "Baseline", delta_color="off")
        c2.metric("High (Est)", f"₹{item['high']:,.0f} Cr", f"{round(((item['high']-curr_val)/abs(curr_val))*100, 1)}%" if curr_val else "")
        c3.metric("Median (Est)", f"₹{item['median']:,.0f} Cr", f"{round(((item['median']-curr_val)/abs(curr_val))*100, 1)}%" if curr_val else "")
        c4.metric("Low (Est)", f"₹{item['low']:,.0f} Cr", f"{round(((item['low']-curr_val)/abs(curr_val))*100, 1)}%" if curr_val else "")
