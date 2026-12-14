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
        ticker_raw = st.text_input("Symbol:", value="TCS", label_visibility="collapsed", placeholder="Enter NSE Symbol")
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
            chg_color = "#22c55e" if d['day_change'] >= 0 else "#ef4444"
            arrow = "▲" if d['day_change'] >= 0 else "▼"
            score = d["base_score"] + (18 if pos_s > neg_s else (10 if pos_s == neg_s else 3))

            # Dark/Light Adaptive Header (No hardcoded dark text)
            st.markdown(f"""
            <div style="display:flex; align-items:center; gap:12px; margin-top:4px; margin-bottom:8px;">
                <div class="stock-avatar">{t_clean[0]}</div>
                <div>
                    <div style="font-size:19px; font-weight:800; line-height:1.2;">{comp_name}</div>
                    <div style="font-size:12px; opacity:0.75; margin-top:2px;">
                        {t_clean} Share Price <span class="nse-pill">NSE</span> &nbsp;•&nbsp; {'⚡ Live' if live_ltp else '🕒 EOD'}
                    </div>
                </div>
            </div>
            <div style="margin-bottom:10px;">
                <span style="font-size:28px; font-weight:800;">₹{display_price}</span>
                <span style="font-size:14px; font-weight:700; color:{chg_color}; margin-left:8px;">
                    {arrow} {abs(d['day_change'])}% ({'+' if d['day_diff']>=0 else ''}{d['day_diff']})
                </span>
            </div>
            """, unsafe_allow_html=True)

            t_ov, t_funda, t_sent, t_fc, t_fin, t_ai = st.tabs([
                "Overview", "Core Health", "Sentiment", "Forecasts", "Financials", "AI & Filings"
            ])

            # 1. OVERVIEW (No-Zoom Chart + SIP + KPIs)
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

            # 2. CORE HEALTH (Aapka Original Idea: Ideal vs Current Good/Avg/Bad Cards)
            with t_funda:
                verdict_banner = "🟢 STRONG BUY ZONE" if score >= 75 else ("🟡 HOLD / WATCH" if score >= 50 else "🔴 WEAK / AVOID")
                st.subheader(f"Overall Rating: {score}/100 ({verdict_banner})")
                if d["is_financial"]:
                    render_card("ROE (Return on Equity)", f"{d['roe']}%", "> 15.0%", "Good" if d['roe'] >= 15 else ("Average" if d['roe'] >= 11 else "Bad"), "Banks ke liye 15%+ strong hai.")
                    render_card("Price-to-Book (P/B)", f"{d['pb_ratio']}", "< 2.50", "Good" if 0 < d['pb_ratio'] <= 2.5 else ("Average" if d['pb_ratio'] <= 4 else "Bad"), "Banking valuation ratio.")
                    render_card("Net Profit Margin", f"{d['npm']}%", "> 18.0%", "Good" if d['npm'] >= 18 else ("Average" if d['npm'] >= 12 else "Bad"), "Shuddh munafa %.")
                    render_card("3-Yr Profit CAGR", f"{d['profit_cagr']}%", "> 15.0%", "Good" if d['profit_cagr'] >= 15 else ("Average" if d['profit_cagr'] >= 8 else "Bad"), "3-saal profit growth.")
                else:
                    if d['de_ratio'] > 1.5 or d['roe'] < 8 or d['profit_cagr'] < 0:
                        st.warning("⚠️ Red Flag: High Debt, Low ROE, ya Negative Profit Growth.")
                    render_card("ROE (Return on Equity)", f"{d['roe']}%", "> 18.0%", "Good" if d['roe'] >= 18 else ("Average" if d['roe'] >= 12 else "Bad"), "Shareholders ke paise par munafa.")
                    render_card("ROCE (Return on Capital)", f"{d['roce']}%", "> 20.0%", "Good" if d['roce'] >= 20 else ("Average" if d['roce'] >= 12 else "Bad"), "Total capital par return.")
                    render_card("Debt-to-Equity (Karz)", f"{d['de_ratio']}", "< 0.50", "Good" if d['de_ratio'] <= 0.5 else ("Average" if d['de_ratio'] <= 1.2 else "Bad"), "Kam karz behtar hota hai.")
                    render_card("3-Yr Sales Growth (CAGR)", f"{d['sales_cagr']}%", "> 15.0%", "Good" if d['sales_cagr'] >= 15 else ("Average" if d['sales_cagr'] >= 8 else "Bad"), "Bikri badhne ki salana raftar.")
                    render_card("3-Yr Profit Growth (CAGR)", f"{d['profit_cagr']}%", "> 18.0%", "Good" if d['profit_cagr'] >= 18 else ("Average" if d['profit_cagr'] >= 10 else "Bad"), "Munafa badhne ki salana raftar.")
                    render_card("Interest Coverage", f"{d['int_cov']}x", "> 5.0x", "Good" if d['int_cov'] >= 5 else ("Average" if d['int_cov'] >= 2 else "Bad"), "Byaj chukane ki shamta.")
                    render_card("Operating Profit Margin", f"{d['opm']}%", "> 18.0%", "Good" if d['opm'] >= 18 else ("Average" if d['opm'] >= 10 else "Bad"), "Core business margin.")
                    render_card("P/E Ratio (Valuation)", f"{d['pe_ratio']}", "< 25.0", "Good" if 0 < d['pe_ratio'] <= 25 else ("Average" if d['pe_ratio'] <= 40 else "Bad"), "Stock valuation check.")
                    render_card("Current Ratio (Liquidity)", f"{d['curr_ratio']}", "> 1.50", "Good" if d['curr_ratio'] >= 1.5 else ("Average" if d['curr_ratio'] >= 1 else "Bad"), "Short-term liquidity.")
                    render_card("Promoter Holding", f"{d['promoter_hold']}%", "> 50.0%", "Good" if d['promoter_hold'] >= 50 else ("Average" if d['promoter_hold'] >= 35 else "Bad"), "Promoters ka bharosa.")

            # 3. SENTIMENT & TECHNICALS
            with t_sent:
                sent_label = "🟢 Bullish Mood" if pos_s > neg_s else ("🟡 Neutral Mood" if pos_s == neg_s else "🔴 Bearish Mood")
                st.info(f"**Market & News Sentiment:** {sent_label} (Positive: {pos_s} | Negative: {neg_s})")
                render_card("200 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_200']}", "Good" if display_price > d['dma_200'] else "Bad", "Long-term institutional trend")
                render_card("50 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_50']}", "Good" if display_price > d['dma_50'] else "Bad", "Medium-term swing trend")
                render_card("RSI (14-Day)", f"{d['rsi']}", "40 – 65", "Good" if 40 <= d['rsi'] <= 65 else ("Average" if (30 <= d['rsi'] < 40 or 65 < d['rsi'] <= 75) else "Bad"), "Momentum indicator")
                render_card("MACD Crossover", f"{d['macd_val']}", f"> {d['macd_sig']}", "Good" if d['macd_val'] > d['macd_sig'] else "Bad", "Trend signal")
                for n in news_list[:5]:
                    st.markdown(f"**{n['sentiment']}** — [{n['title']}]({n['link']})")

            # 4. UNLOCKED FORECASTS
            with t_fc:
                render_forecast_tab(d["forecasts"], display_price)

            # 5. FINANCIALS
            with t_fin:
                fin_sub = st.radio("View:", ["Quarterly Results", "Annual P&L", "Balance Sheet"], horizontal=True, label_visibility="collapsed")
                stmt_map = {"Quarterly Results": d["inc_quarterly"], "Annual P&L": d["inc_annual"], "Balance Sheet": d["bal_sheet"]}
                df_show = stmt_map[fin_sub]
                if not df_show.empty:
                    st.caption("All values in ₹ Crores (Cr.)")
                    st.dataframe(df_show.head(14), use_container_width=True)
                else:
                    st.info("Data uplabdh nahi hai.")

            # 6. AI INSIGHTS & NSE FILINGS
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
                    st.markdown(f"<div class='timeline-item'><div style='font-size:11px; color:#f59e0b; font-weight:700;'>{ann['date']}</div><div style='font-size:13px; font-weight:700;'>{ann['subject']}{pdf_html}</div></div>", unsafe_allow_html=True)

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
