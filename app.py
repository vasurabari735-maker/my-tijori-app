import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from google import genai
from engine import analyze_stock_data, get_news_and_sentiment, fetch_nse_announcements, scrape_company_website
from broker_api import get_angel_live_ltp, fetch_angel_holdings

st.set_page_config(page_title="My Personal Tijori Pro", page_icon="📈", layout="centered")

# --- PASSWORD PROTECTION ---
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not st.session_state.authenticated:
        st.title("🔒 My Personal Tijori Pro")
        st.caption("Private Investment Dashboard")
        pwd = st.text_input("App Password Dalein:", type="password")
        if st.button("Unlock App 🔓", use_container_width=True):
            saved_pwd = st.secrets.get("APP_PASSWORD", "1234")
            if pwd == saved_pwd:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Galat Password! Dobara try karein.")
        st.stop()

check_password()

# --- TIJORI & TICKERTAPE CUSTOM CSS ---
st.markdown("""
<style>
    .block-container { padding-top: 1.2rem; padding-bottom: 2rem; }
    .header-card {
        background: #ffffff; border: 1px solid #eaecef; border-radius: 14px;
        padding: 16px; margin-bottom: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.03);
    }
    .kpi-box {
        background: #f8f9fb; border-radius: 10px; padding: 10px 12px;
        border: 1px solid #eceef2; text-align: left; margin-bottom: 8px;
    }
    .kpi-label { font-size: 11px; color: #6c757d; text-transform: uppercase; font-weight: 600; }
    .kpi-val { font-size: 16px; color: #111827; font-weight: 700; margin-top: 2px; }
    .badge-good { background-color: #dcfce7; color: #166534; padding: 3px 9px; border-radius: 12px; font-weight: 700; font-size: 11px; }
    .badge-avg { background-color: #fef9c3; color: #854d0e; padding: 3px 9px; border-radius: 12px; font-weight: 700; font-size: 11px; }
    .badge-bad { background-color: #fee2e2; color: #991b1b; padding: 3px 9px; border-radius: 12px; font-weight: 700; font-size: 11px; }
    .ratio-card {
        border: 1px solid #eaecef; border-radius: 10px; padding: 11px 14px;
        margin-bottom: 8px; background-color: #ffffff;
    }
    .timeline-item {
        border-left: 3px solid #f59e0b; padding-left: 12px; margin-bottom: 14px;
        background: #fffbeb; padding-top: 8px; padding-bottom: 8px; border-radius: 0 8px 8px 0;
    }
</style>
""", unsafe_allow_html=True)

# --- AUTO-LOAD GEMINI KEY FROM SECRETS ---
default_gemini = st.secrets.get("GEMINI_API_KEY", "").strip()

with st.sidebar:
    st.header("🔑 API & Angel One Setup")
    gemini_key = st.text_input("Gemini API Key:", value=default_gemini, type="password").strip()
    if default_gemini:
        st.caption("✅ Gemini Key auto-loaded hai.")
    
    st.divider()
    st.subheader("⚡ Angel One SmartAPI (Free)")
    angel_key = st.text_input("SmartAPI Key:", type="password")
    angel_id = st.text_input("Client ID:")
    angel_pin = st.text_input("MPIN:", type="password")
    angel_totp = st.text_input("TOTP Secret Key:", type="password")

# Top Brand Header
st.markdown("### 🟡 TIJORI PRO <span style='font-size:12px; color:#6b7280; font-weight:normal;'>by Personal Terminal</span>", unsafe_allow_html=True)

app_mode = st.radio("Navigation:", ["🔍 Stock Terminal", "📋 Watchlist", "💼 Angel Portfolio"], horizontal=True, label_visibility="collapsed")

def render_card(name, curr, ideal, status, desc=""):
    cls = "badge-good" if status == "Good" else ("badge-avg" if status == "Average" else "badge-bad")
    ico = "🟢" if status == "Good" else ("🟡" if status == "Average" else "🔴")
    st.markdown(f"""
    <div class="ratio-card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:14px; color:#111;">{name}</strong>
            <span class="{cls}">{ico} {status.upper()}</span>
        </div>
        <div style="margin-top:4px; font-size:13px; color:#374151;">
            <b>Current:</b> {curr} &nbsp;|&nbsp; <span style="color:#6b7280;"><b>Ideal:</b> {ideal}</span>
        </div>
        <div style="margin-top:2px; font-size:11px; color:#9ca3af;">{desc}</div>
    </div>
    """, unsafe_allow_html=True)

def build_tijori_chart(hist_df, timeframe, chart_type="Price Chart"):
    """Tijori Finance style interactive area chart with returns badge."""
    days_map = {"1M": 22, "6M": 126, "1Y": 252, "3Y": 756, "5Y": len(hist_df)}
    if timeframe == "YTD":
        curr_year = hist_df.index[-1].year
        df_sub = hist_df[hist_df.index.year == curr_year]
    else:
        n_days = days_map.get(timeframe, 252)
        df_sub = hist_df.tail(n_days)

    if df_sub.empty:
        df_sub = hist_df.tail(252)

    start_p = df_sub['Close'].iloc[0]
    end_p = df_sub['Close'].iloc[-1]
    ret_pct = round(((end_p - start_p) / start_p) * 100, 2)
    is_pos = ret_pct >= 0
    line_color = "#16a34a" if is_pos else "#dc2626"
    fill_color = "rgba(22, 163, 74, 0.14)" if is_pos else "rgba(220, 38, 38, 0.14)"

    st.markdown(
        f"<div style='font-size:13px; font-weight:700; color:#4b5563; margin-bottom:4px;'>"
        f"{timeframe} RETURNS: <span style='color:{line_color}; font-size:15px;'>{'+' if is_pos else ''}{ret_pct}%</span></div>",
        unsafe_allow_html=True
    )

    fig = go.Figure()
    if chart_type == "Price + 50/200 DMA":
        fig.add_trace(go.Scatter(x=df_sub.index, y=df_sub['Close'], mode='lines', name='Price', line=dict(color=line_color, width=2.2)))
        fig.add_trace(go.Scatter(x=df_sub.index, y=df_sub['DMA_50'], mode='lines', name='50 DMA', line=dict(color='#f59e0b', width=1.4, dash='dot')))
        fig.add_trace(go.Scatter(x=df_sub.index, y=df_sub['DMA_200'], mode='lines', name='200 DMA', line=dict(color='#2563eb', width=1.6)))
    elif chart_type == "Volume Activity":
        fig.add_trace(go.Bar(x=df_sub.index, y=df_sub['Volume'], name='Volume', marker_color='#94a3b8'))
    else:
        fig.add_trace(go.Scatter(
            x=df_sub.index, y=df_sub['Close'], mode='lines', name='Price',
            line=dict(color=line_color, width=2.2), fill='tozeroy', fillcolor=fill_color
        ))

    fig.update_layout(
        height=290, margin=dict(l=0, r=10, t=10, b=10),
        paper_bgcolor="white", plot_bgcolor="white",
        xaxis=dict(showgrid=False, tickformat="%d %b '%y"),
        yaxis=dict(showgrid=True, gridcolor="#f1f5f9", side="right"),
        showlegend=(chart_type == "Price + 50/200 DMA"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified"
    )
    st.plotly_chart(fig, use_container_width=True, config={'displayModeBar': False})

def generate_ai_report_safe(api_key, prompt_text):
    client = genai.Client(api_key=api_key.strip())
    models_to_try = ["gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    last_err = ""
    for m in models_to_try:
        try:
            resp = client.models.generate_content(model=m, contents=prompt_text)
            return resp.text, None
        except Exception as e:
            last_err = str(e)
            continue
    return None, last_err

# ==========================================
# MODE 1: TIJORI & TICKERTAPE STOCK TERMINAL
# ==========================================
if app_mode == "🔍 Stock Terminal":
    c1, c2 = st.columns([3, 1])
    with c1:
        ticker_raw = st.text_input("Search NSE Stock:", value="TCS", label_visibility="collapsed", placeholder="Enter NSE Symbol (e.g. SWANCORP, JKTYRE, TCS)")
    with c2:
        st.button("Search 🔍", use_container_width=True)

    if ticker_raw:
        t_clean = ticker_raw.upper().strip()
        with st.spinner(f"{t_clean} load ho raha hai..."):
            d = analyze_stock_data(t_clean)
            live_ltp = get_angel_live_ltp(angel_key, angel_id, angel_pin, angel_totp, t_clean)

        if not d:
            st.error("❌ Stock nahi mila! Sahi NSE symbol dalein.")
        else:
            info = d["info"]
            comp_name = info.get('longName', t_clean)
            short_name = info.get('shortName', t_clean)
            web_url = info.get('website', '')
            news_list, pos_s, neg_s = get_news_and_sentiment(short_name)

            display_price = live_ltp if live_ltp else d['curr_price']
            price_source = "⚡ Angel One Live" if live_ltp else "🕒 NSE EOD/Delayed"
            sent_pts = 18 if pos_s > neg_s else (10 if pos_s == neg_s else 3)
            score = d["base_score"] + sent_pts
            chg_color = "#16a34a" if d['day_change'] >= 0 else "#dc2626"

            # --- TIJORI TOP HEADER CARD ---
            st.markdown(f"""
            <div class="header-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                    <div>
                        <div style="font-size:20px; font-weight:800; color:#111827;">{comp_name}</div>
                        <div style="font-size:12px; color:#6b7280; margin-top:2px;">
                            NSE: <b>{t_clean}</b> • {info.get('sector', 'N/A')} • {price_source}
                        </div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:22px; font-weight:800; color:#111827;">₹{display_price}</div>
                        <div style="font-size:13px; font-weight:700; color:{chg_color};">
                            {'▲' if d['day_change'] >= 0 else '▼'} {d['day_change']}%
                        </div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # --- TIJORI MAIN TABS ---
            tab_ov, tab_fin, tab_rat, tab_tl, tab_ai = st.tabs([
                "📌 Overview", "📑 Financials", "📊 Ratios", "⏳ Timeline", "🤖 AI Insights"
            ])

            # 1. OVERVIEW TAB (Price Chart + Key KPIs + Snapshot)
            with tab_ov:
                ch_col1, ch_col2 = st.columns([2, 3])
                with ch_col1:
                    chart_mode = st.selectbox("Chart View:", ["Price Chart", "Price + 50/200 DMA", "Volume Activity"], label_visibility="collapsed")
                with ch_col2:
                    tf = st.radio("Period:", ["1M", "6M", "YTD", "1Y", "3Y", "5Y"], index=3, horizontal=True, label_visibility="collapsed")

                build_tijori_chart(d['hist'], tf, chart_mode)

                # Tickertape Key Metrics Grid
                st.markdown("#### Key Valuation & Return Metrics")
                mcap_cr = round((info.get('marketCap') or 0) / 1e7, 2)
                k1, k2, k3 = st.columns(3)
                k1.markdown(f"<div class='kpi-box'><div class='kpi-label'>Market Cap</div><div class='kpi-val'>₹{mcap_cr:,.0f} Cr</div></div>", unsafe_allow_html=True)
                k2.markdown(f"<div class='kpi-box'><div class='kpi-label'>Stock P/E</div><div class='kpi-val'>{d['pe_ratio']}</div></div>", unsafe_allow_html=True)
                k3.markdown(f"<div class='kpi-box'><div class='kpi-label'>Price to Book</div><div class='kpi-val'>{d['pb_ratio']}</div></div>", unsafe_allow_html=True)

                k4, k5, k6 = st.columns(3)
                k4.markdown(f"<div class='kpi-box'><div class='kpi-label'>ROCE / ROE</div><div class='kpi-val'>{d['roce']}% / {d['roe']}%</div></div>", unsafe_allow_html=True)
                k5.markdown(f"<div class='kpi-box'><div class='kpi-label'>Debt / Equity</div><div class='kpi-val'>{d['de_ratio']}</div></div>", unsafe_allow_html=True)
                k6.markdown(f"<div class='kpi-box'><div class='kpi-label'>Health Score</div><div class='kpi-val'>{score} / 100</div></div>", unsafe_allow_html=True)

                # Snapshot & What to Watch Sub-tabs (Like Tijori Screenshot)
                sub_snap, sub_watch = st.tabs(["📋 Business Snapshot", "👀 What to Watch & Technicals"])
                with sub_snap:
                    st.write(info.get('longBusinessSummary', 'Business summary uplabdh nahi hai.'))
                    st.caption(f"52W High: ₹{info.get('fiftyTwoWeekHigh', 'N/A')} | 52W Low: ₹{info.get('fiftyTwoWeekLow', 'N/A')} | Div Yield: {d['div_yield']}% | Promoter Holding: {d['promoter_hold']}%")
                with sub_watch:
                    render_card("200 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_200']}", "Good" if display_price > d['dma_200'] else "Bad", "Long-term institutional trend")
                    render_card("50 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_50']}", "Good" if display_price > d['dma_50'] else "Bad", "Medium-term swing momentum")
                    render_card("RSI (14-Day)", f"{d['rsi']}", "40 – 65", "Good" if 40 <= d['rsi'] <= 65 else ("Average" if (30 <= d['rsi'] < 40 or 65 < d['rsi'] <= 75) else "Bad"), "Overbought / Oversold indicator")
                    render_card("MACD Signal", f"{d['macd_val']}", f"> {d['macd_sig']}", "Good" if d['macd_val'] > d['macd_sig'] else "Bad", "Momentum crossover")

            # 2. FINANCIALS TAB (Quarterly Results, Annual P&L, Balance Sheet, Cash Flow)
            with tab_fin:
                st.caption("All figures in **₹ Crores (Cr.)** — Horizontal scroll karke sabhi saal/quarters dekhein.")
                fin_sub = st.radio("Statement Chunein:", ["Quarterly Results", "Annual P&L", "Balance Sheet", "Cash Flow"], horizontal=True)

                if fin_sub == "Quarterly Results":
                    if not d["inc_quarterly"].empty:
                        key_rows = [r for r in ['Total Revenue', 'Operating Income', 'EBITDA', 'Interest Expense', 'Pretax Income', 'Tax Provision', 'Net Income', 'Basic EPS'] if r in d["inc_quarterly"].index]
                        st.dataframe(d["inc_quarterly"].loc[key_rows] if key_rows else d["inc_quarterly"].head(12), use_container_width=True)
                    else:
                        st.info("Quarterly data uplabdh nahi hai.")

                elif fin_sub == "Annual P&L":
                    if not d["inc_annual"].empty:
                        key_rows = [r for r in ['Total Revenue', 'Gross Profit', 'Operating Income', 'EBITDA', 'Interest Expense', 'Pretax Income', 'Net Income'] if r in d["inc_annual"].index]
                        st.dataframe(d["inc_annual"].loc[key_rows] if key_rows else d["inc_annual"].head(12), use_container_width=True)
                    else:
                        st.info("Annual P&L data uplabdh nahi hai.")

                elif fin_sub == "Balance Sheet":
                    if not d["bal_sheet"].empty:
                        key_rows = [r for r in ['Total Assets', 'Total Liabilities Net Minority Interest', 'Total Equity Gross Minority Interest', 'Total Debt', 'Cash And Cash Equivalents', 'Net Tangible Assets', 'Working Capital'] if r in d["bal_sheet"].index]
                        st.dataframe(d["bal_sheet"].loc[key_rows] if key_rows else d["bal_sheet"].head(14), use_container_width=True)
                    else:
                        st.info("Balance Sheet data uplabdh nahi hai.")

                else:
                    if not d["cash_flow"].empty:
                        key_rows = [r for r in ['Operating Cash Flow', 'Investing Cash Flow', 'Financing Cash Flow', 'Capital Expenditure', 'Free Cash Flow'] if r in d["cash_flow"].index]
                        st.dataframe(d["cash_flow"].loc[key_rows] if key_rows else d["cash_flow"].head(10), use_container_width=True)
                    else:
                        st.info("Cash Flow data uplabdh nahi hai.")

            # 3. RATIOS TAB (Tijori Categorized Ratios + Health Ratings)
            with tab_rat:
                st.markdown("#### Categorized Financial Ratios")
                rat_df = pd.DataFrame([
                    {"Category": "Profitability", "Ratio": "ROE (%)", "Current": f"{d['roe']}%", "Ideal": "> 18.0%"},
                    {"Category": "Profitability", "Ratio": "ROCE (%)", "Current": f"{d['roce']}%", "Ideal": "> 20.0%"},
                    {"Category": "Profitability", "Ratio": "Operating Margin (%)", "Current": f"{d['opm']}%", "Ideal": "> 18.0%"},
                    {"Category": "Profitability", "Ratio": "Net Profit Margin (%)", "Current": f"{d['npm']}%", "Ideal": "> 12.0%"},
                    {"Category": "Growth", "Ratio": "3-Yr Sales CAGR (%)", "Current": f"{d['sales_cagr']}%", "Ideal": "> 15.0%"},
                    {"Category": "Growth", "Ratio": "3-Yr Profit CAGR (%)", "Current": f"{d['profit_cagr']}%", "Ideal": "> 18.0%"},
                    {"Category": "Solvency", "Ratio": "Debt to Equity", "Current": f"{d['de_ratio']}", "Ideal": "< 0.50"},
                    {"Category": "Solvency", "Ratio": "Interest Coverage", "Current": f"{d['int_cov']}x", "Ideal": "> 5.0x"},
                    {"Category": "Liquidity", "Ratio": "Current Ratio", "Current": f"{d['curr_ratio']}", "Ideal": "> 1.50"},
                    {"Category": "Liquidity", "Ratio": "Quick Ratio", "Current": f"{d['quick_ratio']}", "Ideal": "> 1.00"},
                    {"Category": "Valuation", "Ratio": "P/E Ratio", "Current": f"{d['pe_ratio']}", "Ideal": "< 25.0"},
                    {"Category": "Valuation", "Ratio": "Price to Book (P/B)", "Current": f"{d['pb_ratio']}", "Ideal": "< 3.0"},
                    {"Category": "Valuation", "Ratio": "EV / EBITDA", "Current": f"{d['ev_ebitda']}", "Ideal": "< 15.0"},
                ])
                st.dataframe(rat_df, use_container_width=True, hide_index=True)

                st.markdown("#### Quick Health Check Cards")
                render_card("ROE", f"{d['roe']}%", "> 18.0%", "Good" if d['roe'] >= 18 else ("Average" if d['roe'] >= 12 else "Bad"), "Return on Shareholders Equity")
                render_card("ROCE", f"{d['roce']}%", "> 20.0%", "Good" if d['roce'] >= 20 else ("Average" if d['roce'] >= 12 else "Bad"), "Return on Capital Employed")
                render_card("Debt-to-Equity", f"{d['de_ratio']}", "< 0.50", "Good" if d['de_ratio'] <= 0.5 else ("Average" if d['de_ratio'] <= 1.2 else "Bad"), "Leverage & Debt Risk")
                render_card("3-Yr Sales & Profit CAGR", f"{d['sales_cagr']}% / {d['profit_cagr']}%", "> 15% / 18%", "Good" if (d['sales_cagr'] >= 15 and d['profit_cagr'] >= 18) else ("Average" if d['profit_cagr'] >= 8 else "Bad"), "Consistent compounding")

            # 4. TIMELINE TAB (Tijori Style Chronological Feed: NSE Filings + News)
            with tab_tl:
                st.markdown("#### ⏳ Company Event & Filing Timeline")
                with st.spinner("NSE filings aur news timeline load ho rahi hai..."):
                    nse_data = fetch_nse_announcements(t_clean)

                if nse_data:
                    for ann in nse_data[:8]:
                        pdf_html = f" &nbsp;|&nbsp; <a href='{ann['pdf_url']}' target='_blank'>📄 View PDF</a>" if ann['pdf_url'] else ""
                        st.markdown(f"""
                        <div class="timeline-item">
                            <div style="font-size:11px; color:#b45309; font-weight:700;">🏛️ NSE CORPORATE FILING • {ann['date']}</div>
                            <div style="font-size:14px; font-weight:700; color:#111827; margin-top:2px;">{ann['subject']}{pdf_html}</div>
                            <div style="font-size:12px; color:#4b5563; margin-top:3px;">{ann['details'][:180]}</div>
                        </div>
                        """, unsafe_allow_html=True)

                st.markdown("#### 📰 Recent Market News")
                for n in news_list:
                    st.markdown(f"**{n['sentiment']}** — [{n['title']}]({n['link']})  \n<small style='color:gray;'>{n['date']}</small>", unsafe_allow_html=True)
                    st.divider()

            # 5. AI INSIGHTS TAB (Tijori Snapshot + What to Watch Generator)
            with tab_ai:
                st.markdown("### 🤖 Tijori-Style AI Research Note")
                st.ca
