import streamlit as st
import pandas as pd
from google import genai
from engine import analyze_stock_data, get_news_and_sentiment, fetch_nse_announcements, scrape_company_website, get_market_indices
from broker_api import get_angel_live_ltp, fetch_angel_holdings
from ui_components import CUSTOM_CSS, render_top_ticker, render_card, render_tickertape_chart_and_sip, render_forecast_tab

st.set_page_config(page_title="My Personal Tijori Pro", page_icon="📈", layout="centered")

def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if not st.session_state.authenticated:
        st.title("🔒 My Personal Tijori Pro")
        pwd = st.text_input("App Password Dalein:", type="password")
        if st.button("Unlock App 🔓", use_container_width=True):
            if pwd == st.secrets.get("APP_PASSWORD", "1234"):
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Galat Password!")
        st.stop()

check_password()
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

default_gemini = st.secrets.get("GEMINI_API_KEY", "").strip()

with st.sidebar:
    st.header("🔑 API & Angel One Setup")
    gemini_key = st.text_input("Gemini API Key:", value=default_gemini, type="password").strip()
    if default_gemini:
        st.caption("✅ Gemini Key auto-loaded hai.")
    st.divider()
    st.subheader("⚡ Angel One SmartAPI")
    angel_key = st.text_input("SmartAPI Key:", type="password")
    angel_id = st.text_input("Client ID:")
    angel_pin = st.text_input("MPIN:", type="password")
    angel_totp = st.text_input("TOTP Secret Key:", type="password")

# Top Live Indices Dark Ticker Bar (Tickertape Style)
render_top_ticker(get_market_indices())

app_mode = st.radio("Nav:", ["🔍 Stock Terminal", "📋 Watchlist", "💼 Angel Portfolio"], horizontal=True, label_visibility="collapsed")

def generate_ai_report_safe(api_key, prompt_text):
    client = genai.Client(api_key=api_key.strip())
    last_err = ""
    for m in ["gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]:
        try:
            resp = client.models.generate_content(model=m, contents=prompt_text)
            return resp.text, None
        except Exception as e:
            last_err = str(e)
    return None, last_err

if app_mode == "🔍 Stock Terminal":
    c1, c2 = st.columns([3, 1])
    with c1:
        ticker_raw = st.text_input("Symbol:", value="PPLPHARMA", label_visibility="collapsed", placeholder="Enter NSE Symbol")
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
            chg_color = "#16a34a" if d['day_change'] >= 0 else "#dc2626"
            arrow = "▲" if d['day_change'] >= 0 else "▼"
            score = d["base_score"] + (18 if pos_s > neg_s else (10 if pos_s == neg_s else 3))

            # Tickertape Header with Circular Avatar & Big Price
            st.markdown(f"""
            <div style="display:flex; align-items:center; gap:12px; margin-top:4px; margin-bottom:8px;">
                <div class="stock-avatar">{t_clean[0]}</div>
                <div>
                    <div style="font-size:19px; font-weight:800; color:#111827; line-height:1.2;">{comp_name}</div>
                    <div style="font-size:12px; color:#6b7280; margin-top:2px;">
                        {t_clean} Share Price <span class="nse-pill">NSE</span> &nbsp;•&nbsp; {'⚡ Live' if live_ltp else '🕒 EOD'}
                    </div>
                </div>
            </div>
            <div style="margin-bottom:10px;">
                <span style="font-size:28px; font-weight:800; color:#111827;">₹{display_price}</span>
                <span style="font-size:14px; font-weight:700; color:{chg_color}; margin-left:8px;">
                    {arrow} {abs(d['day_change'])}% ({'+' if d['day_diff']>=0 else ''}{d['day_diff']})
                </span>
            </div>
            """, unsafe_allow_html=True)

            # Tickertape Navigation Tabs
            t_ov, t_sent, t_fc, t_fin, t_ai = st.tabs([
                "Overview", "Sentiment", "Forecasts", "Financials", "AI & Timeline"
            ])

            # 1. OVERVIEW (Chart + SIP Simulator + KPIs)
            with t_ov:
                tf = st.radio("Timeframe:", ["1D", "1W", "1M", "1Y", "5Y", "Max", "SIP"], index=3, horizontal=True, label_visibility="collapsed")
                render_tickertape_chart_and_sip(d['hist'], tf)

                mcap_cr = round((info.get('marketCap') or 0) / 1e7, 2)
                k1, k2, k3 = st.columns(3)
                k1.markdown(f"<div class='kpi-box'><div class='kpi-label'>Market Cap</div><div class='kpi-val'>₹{mcap_cr:,.0f} Cr</div></div>", unsafe_allow_html=True)
                k2.markdown(f"<div class='kpi-box'><div class='kpi-label'>P/E Ratio</div><div class='kpi-val'>{d['pe_ratio']}</div></div>", unsafe_allow_html=True)
                k3.markdown(f"<div class='kpi-box'><div class='kpi-label'>Health Score</div><div class='kpi-val'>{score} / 100</div></div>", unsafe_allow_html=True)

                k4, k5, k6 = st.columns(3)
                k4.markdown(f"<div class='kpi-box'><div class='kpi-label'>ROCE / ROE</div><div class='kpi-val'>{d['roce']}% / {d['roe']}%</div></div>", unsafe_allow_html=True)
                k5.markdown(f"<div class='kpi-box'><div class='kpi-label'>Debt / Equity</div><div class='kpi-val'>{d['de_ratio']}</div></div>", unsafe_allow_html=True)
                k6.markdown(f"<div class='kpi-box'><div class='kpi-label'>52W Range</div><div class='kpi-val'>₹{info.get('fiftyTwoWeekLow',0)} - {info.get('fiftyTwoWeekHigh',0)}</div></div>", unsafe_allow_html=True)

            # 2. SENTIMENT & TECHNICALS
            with t_sent:
                sent_label = "🟢 Bullish Mood" if pos_s > neg_s else ("🟡 Neutral Mood" if pos_s == neg_s else "🔴 Bearish Mood")
                st.info(f"**Market & News Sentiment:** {sent_label} (Positive: {pos_s} | Negative: {neg_s})")
                render_card("200 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_200']}", "Good" if display_price > d['dma_200'] else "Bad", "Long-term institutional trend")
                render_card("50 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_50']}", "Good" if display_price > d['dma_50'] else "Bad", "Medium-term swing trend")
                render_card("RSI (14-Day)", f"{d['rsi']}", "40 – 65", "Good" if 40 <= d['rsi'] <= 65 else ("Average" if (30 <= d['rsi'] < 40 or 65 < d['rsi'] <= 75) else "Bad"), "Momentum indicator")
                render_card("MACD Crossover", f"{d['macd_val']}", f"> {d['macd_sig']}", "Good" if d['macd_val'] > d['macd_sig'] else "Bad", "Trend signal")
                
                st.markdown("#### Latest Headlines")
                for n in news_list[:5]:
                    st.markdown(f"**{n['sentiment']}** — [{n['title']}]({n['link']})")

            # 3. UNLOCKED FORECASTS (Price, Revenue, Earnings)
            with t_fc:
                render_forecast_tab(d["forecasts"], display_price)

            # 4. FINANCIALS & RATIOS
            with t_fin:
                fin_sub = st.radio("View:", ["Quarterly Results", "Annual P&L", "Balance Sheet", "Ratios"], horizontal=True, label_visibility="collapsed")
                if fin_sub == "Ratios":
                    rat_df = pd.DataFrame([
                        {"Ratio": "ROE (%)", "Current": f"{d['roe']}%", "Ideal": "> 18.0%"},
                        {"Ratio": "ROCE (%)", "Current": f"{d['roce']}%", "Ideal": "> 20.0%"},
                        {"Ratio": "Operating Margin", "Current": f"{d['opm']}%", "Ideal": "> 18.0%"},
                        {"Ratio": "3-Yr Sales CAGR", "Current": f"{d['sales_cagr']}%", "Ideal": "> 15.0%"},
                        {"Ratio": "3-Yr Profit CAGR", "Current": f"{d['profit_cagr']}%", "Ideal": "> 18.0%"},
                        {"Ratio": "Debt to Equity", "Current": f"{d['de_ratio']}", "Ideal": "< 0.50"},
                        {"Ratio": "Interest Coverage", "Current": f"{d['int_cov']}x", "Ideal": "> 5.0x"},
                        {"Ratio": "P/E Ratio", "Current": f"{d['pe_ratio']}", "Ideal": "< 25.0"},
                        {"Ratio": "Price to Book", "Current": f"{d['pb_ratio']}", "Ideal": "< 3.0"},
                    ])
                    st.dataframe(rat_df, use_container_width=True, hide_index=True)
                else:
                    stmt_map = {"Quarterly Results": d["inc_quarterly"], "Annual P&L": d["inc_annual"], "Balance Sheet": d["bal_sheet"]}
                    df_show = stmt_map[fin_sub]
                    if not df_show.empty:
                        st.caption("All values in ₹ Crores (Cr.)")
                        st.dataframe(df_show.head(14), use_container_width=True)
                    else:
                        st.info("Data uplabdh nahi hai.")

            # 5. AI INSIGHTS & NSE TIMELINE
            with t_ai:
                if st.button("⚡ Generate AI Tijori Snapshot & What to Watch", use_container_width=True):
                    if not gemini_key:
                        st.warning("👈 Left sidebar (`>>`) mein Gemini API Key dalein.")
                    else:
                        with st.spinner("NSE filings aur website scan ho rahi hai..."):
                            nse_data = fetch_nse_announcements(t_clean)
                            web_text = scrape_company_website(web_url)
                            nse_str = "\n".join([f"- {a['date']}: {a['subject']}" for a in nse_data])
                            news_str = "\n".join([f"- {n['title']}" for n in news_list])
                            prompt = f"Act like Tijori Finance Analyst. Analyze {comp_name} ({t_clean}) in crisp Hinglish bullets:\n1. Business Snapshot & Revenue Mix\n2. What to Watch (Capex, Expansion, Triggers & Risks)\n3. Final Investment Verdict\nData:\n{info.get('longBusinessSummary', '')}\n{web_text}\n{nse_str}\n{news_str}"
                            rep, err = generate_ai_report_safe(gemini_key, prompt)
                            if rep:
                                st.markdown(rep)
                            else:
                                st.error(f"❌ AI Error: {err}")

                st.markdown("#### 🏛️ Latest NSE Filings")
                for ann in fetch_nse_announcements(t_clean)[:5]:
                    pdf_html = f" — <a href='{ann['pdf_url']}' target='_blank'>📄 PDF</a>" if ann['pdf_url'] else ""
                    st.markdown(f"<div class='timeline-item'><div style='font-size:11px; color:#b45309; font-weight:700;'>{ann['date']}</div><div style='font-size:13px; font-weight:700;'>{ann['subject']}{pdf_html}</div></div>", unsafe_allow_html=True)

            # Bottom Tickertape Style Sell / Buy Action Buttons
            st.divider()
            b1, b2 = st.columns(2)
            with b1:
                st.link_button("🔴 Sell on Angel One", f"https://www.angelone.in/stocks/{t_clean.lower()}", use_container_width=True)
            with b2:
                st.link_button("🟢 Buy on Angel One", f"https://www.angelone.in/stocks/{t_clean.lower()}", use_container_width=True)

elif app_mode == "📋 Watchlist":
    wl = st.text_area("Stocks List:", value="PPLPHARMA, TCS, RELIANCE, HDFCBANK, TATAMOTORS, JKTYRE")
    if st.button("Scan All 🚀", use_container_width=True):
        tickers = [t.strip().upper() for t in wl.split(",") if t.strip()]
        rows = []
        for t in tickers:
            d = analyze_stock_data(t)
            if d:
                sc = round((d['base_score'] / 80) * 100)
                rows.append({"Stock": t, "Price": f"₹{d['curr_price']}", "Score": f"{sc}/100", "Target (Med)": f"₹{d['forecasts']['price']['median']}", "Verdict": "🟢 Strong" if sc >= 70 else ("🟡 Avg" if sc >= 45 else "🔴 Weak")})
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

else:
    if not all([angel_key, angel_id, angel_pin, angel_totp]):
        st.info("👈 Left sidebar (`>>`) mein Angel One credentials dalein.")
    elif st.button("Sync & Scan My Holdings 🚀", use_container_width=True):
        holdings, err = fetch_angel_holdings(angel_key, angel_id, angel_pin, angel_totp)
        if err:
            st.error(f"❌ {err}")
        elif holdings:
            p_rows = []
            for h in holdings:
                sym = h.get("tradingsymbol", "").replace("-EQ", "").strip()
                qty, avg_p, ltp = int(h.get("quantity", 0)), round(float(h.get("averageprice", 0)), 2), round(float(h.get("ltp", 0)), 2)
                d = analyze_stock_data(sym)
                sc = round((d['base_score'] / 80) * 100) if d else 0
                p_rows.append({"Stock": sym, "Qty": qty, "Avg": f"₹{avg_p}", "LTP": f"₹{ltp}", "P&L": f"₹{round((ltp-avg_p)*qty, 2)}", "Score": f"{sc}/100"})
            st.dataframe(pd.DataFrame(p_rows), use_container_width=True, hide_index=True)
