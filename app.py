import streamlit as st
import pandas as pd
from google import genai
from engine import analyze_stock_data, get_news_and_sentiment, fetch_nse_announcements, scrape_company_website
from broker_api import get_angel_live_ltp, get_zerodha_login_url, fetch_zerodha_holdings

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

st.markdown("""
<style>
    .badge-good { background-color: #d4edda; color: #155724; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 12px; }
    .badge-avg { background-color: #fff3cd; color: #856404; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 12px; }
    .badge-bad { background-color: #f8d7da; color: #721c24; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 12px; }
    .ratio-card { border: 1px solid #e0e0e0; border-radius: 10px; padding: 12px; margin-bottom: 10px; background-color: #ffffff; }
</style>
""", unsafe_allow_html=True)

st.title("📈 My Personal Tijori Pro")
st.caption("Angel One Live • Zerodha Portfolio • Auto NSE & AI")

# --- AUTO-LOAD GEMINI KEY FROM SECRETS ---
default_gemini = st.secrets.get("GEMINI_API_KEY", "")

with st.sidebar:
    st.header("🔑 API & Broker Setup")
    gemini_key = st.text_input("Gemini API Key:", value=default_gemini, type="password")
    if default_gemini:
        st.caption("✅ Gemini Key Secrets se auto-loaded hai.")
    
    st.divider()
    st.subheader("⚡ Angel One (Live Price)")
    angel_key = st.text_input("SmartAPI Key:", type="password")
    angel_id = st.text_input("Client ID:")
    angel_pin = st.text_input("MPIN:", type="password")
    angel_totp = st.text_input("TOTP Secret Key:", type="password")

    st.divider()
    st.subheader("💼 Zerodha (Portfolio Sync)")
    kite_key = st.text_input("Kite API Key:", type="password")
    kite_secret = st.text_input("Kite API Secret:", type="password")

app_mode = st.radio("Mode:", ["🔍 Deep Scan", "📋 Watchlist", "💼 My Portfolio"], horizontal=True)

def render_card(name, curr, ideal, status, desc=""):
    cls = "badge-good" if status == "Good" else ("badge-avg" if status == "Average" else "badge-bad")
    ico = "🟢" if status == "Good" else ("🟡" if status == "Average" else "🔴")
    st.markdown(f"""
    <div class="ratio-card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:15px; color:#111;">{name}</strong>
            <span class="{cls}">{ico} {status.upper()}</span>
        </div>
        <div style="margin-top:6px; font-size:14px; color:#333;">
            <b>Current:</b> {curr} &nbsp;|&nbsp; <span style="color:#666;"><b>Ideal:</b> {ideal}</span>
        </div>
        <div style="margin-top:4px; font-size:12px; color:#777;">{desc}</div>
    </div>
    """, unsafe_allow_html=True)

# ==========================================
# MODE 1: SINGLE STOCK DEEP SCAN
# ==========================================
if app_mode == "🔍 Deep Scan":
    c1, c2 = st.columns([3, 1])
    with c1:
        ticker_raw = st.text_input("Symbol:", value="TCS", label_visibility="collapsed")
    with c2:
        st.button("Scan 🚀", use_container_width=True)

    if ticker_raw:
        t_clean = ticker_raw.upper().strip()
        with st.spinner(f"{t_clean} scan ho raha hai..."):
            d = analyze_stock_data(t_clean)
            live_ltp = get_angel_live_ltp(angel_key, angel_id, angel_pin, angel_totp, t_clean)

        if not d:
            st.error("❌ Stock nahi mila! Sahi NSE symbol dalein.")
        else:
            info = d["info"]
            comp_name = info.get('shortName', t_clean)
            web_url = info.get('website', '')
            news_list, pos_s, neg_s = get_news_and_sentiment(comp_name)

            display_price = live_ltp if live_ltp else d['curr_price']
            price_source = "⚡ Angel One Live" if live_ltp else "🕒 NSE Delayed"

            sent_pts = 18 if pos_s > neg_s else (10 if pos_s == neg_s else 3)
            sent_txt = "🟢 Bullish" if pos_s > neg_s else ("🟡 Neutral" if pos_s == neg_s else "🔴 Bearish")
            score = d["base_score"] + sent_pts

            st.subheader(info.get('longName', t_clean))
            st.caption(f"{'🏦 Finance Mode' if d['is_financial'] else '🏭 Sector: ' + str(info.get('sector', 'N/A'))} | {price_source}")

            m1, m2 = st.columns(2)
            m1.metric("Market Price", f"₹{display_price}", f"{d['day_change']}%")
            tag = "🟢 STRONG BUY" if score >= 75 else ("🟡 WATCH" if score >= 50 else "🔴 WEAK")
            m2.metric("Health Score", f"{score}/100", tag, delta_color="off")

            t1, t2, t3, t4 = st.tabs(["📊 Fundamentals", "📈 Technicals", "📰 News", "🏢 Auto NSE & AI"])

            with t1:
                if d["is_financial"]:
                    render_card("ROE", f"{d['roe']}%", "> 15.0%", "Good" if d['roe'] >= 15 else ("Average" if d['roe'] >= 11 else "Bad"), "Return on Equity")
                    render_card("P/B Ratio", f"{d['pb_ratio']}", "< 2.50", "Good" if 0 < d['pb_ratio'] <= 2.5 else ("Average" if d['pb_ratio'] <= 4 else "Bad"), "Price to Book Value")
                    render_card("Net Margin", f"{d['npm']}%", "> 18.0%", "Good" if d['npm'] >= 18 else ("Average" if d['npm'] >= 12 else "Bad"), "Net Profit Margin")
                    render_card("3-Yr Profit CAGR", f"{d['profit_cagr']}%", "> 15.0%", "Good" if d['profit_cagr'] >= 15 else ("Average" if d['profit_cagr'] >= 8 else "Bad"), "3-Year Profit Growth")
                else:
                    if d['de_ratio'] > 1.5 or d['roe'] < 8 or d['profit_cagr'] < 0:
                        st.warning("⚠️ Red Flag: High Debt, Low ROE, ya Negative Profit Growth.")
                    render_card("ROE", f"{d['roe']}%", "> 18.0%", "Good" if d['roe'] >= 18 else ("Average" if d['roe'] >= 12 else "Bad"), "Return on Equity")
                    render_card("ROCE", f"{d['roce']}%", "> 20.0%", "Good" if d['roce'] >= 20 else ("Average" if d['roce'] >= 12 else "Bad"), "Return on Capital Employed")
                    render_card("Debt-to-Equity", f"{d['de_ratio']}", "< 0.50", "Good" if d['de_ratio'] <= 0.5 else ("Average" if d['de_ratio'] <= 1.2 else "Bad"), "Karz ka ratio")
                    render_card("3-Yr Sales CAGR", f"{d['sales_cagr']}%", "> 15.0%", "Good" if d['sales_cagr'] >= 15 else ("Average" if d['sales_cagr'] >= 8 else "Bad"), "Bikri badhne ki raftar")
                    render_card("3-Yr Profit CAGR", f"{d['profit_cagr']}%", "> 18.0%", "Good" if d['profit_cagr'] >= 18 else ("Average" if d['profit_cagr'] >= 10 else "Bad"), "Munafa badhne ki raftar")
                    render_card("Interest Coverage", f"{d['int_cov']}x", "> 5.0x", "Good" if d['int_cov'] >= 5 else ("Average" if d['int_cov'] >= 2 else "Bad"), "Byaj chukane ki shamta")
                    render_card("Operating Margin", f"{d['opm']}%", "> 18.0%", "Good" if d['opm'] >= 18 else ("Average" if d['opm'] >= 10 else "Bad"), "Core business margin")
                    render_card("P/E Ratio", f"{d['pe_ratio']}", "< 25.0", "Good" if 0 < d['pe_ratio'] <= 25 else ("Average" if d['pe_ratio'] <= 40 else "Bad"), "Valuation ratio")
                    render_card("Current Ratio", f"{d['curr_ratio']}", "> 1.50", "Good" if d['curr_ratio'] >= 1.5 else ("Average" if d['curr_ratio'] >= 1 else "Bad"), "Short-term liquidity")
                    render_card("Promoter Holding", f"{d['promoter_hold']}%", "> 50.0%", "Good" if d['promoter_hold'] >= 50 else ("Average" if d['promoter_hold'] >= 35 else "Bad"), "Promoters ki hissedari")

            with t2:
                render_card("200 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_200']}", "Good" if display_price > d['dma_200'] else "Bad", "Long-term trend")
                render_card("50 DMA Trend", f"₹{display_price}", f"> ₹{d['dma_50']}", "Good" if display_price > d['dma_50'] else "Bad", "Medium-term trend")
                render_card("RSI (14-Day)", f"{d['rsi']}", "40 – 65", "Good" if 40 <= d['rsi'] <= 65 else ("Average" if (30 <= d['rsi'] < 40 or 65 < d['rsi'] <= 75) else "Bad"), "Momentum strength")
                render_card("MACD Crossover", f"{d['macd_val']}", f"> {d['macd_sig']}", "Good" if d['macd_val'] > d['macd_sig'] else "Bad", "Trend crossover")
                render_card("Volume Spike", f"{d['vol_ratio']}x", "> 1.2x", "Good" if (d['vol_ratio'] >= 1.2 and d['day_change'] > 0) else ("Bad" if (d['vol_ratio'] >= 1.5 and d['day_change'] < 0) else "Average"), "20-Day avg volume ratio")
                st.line_chart(d['hist'][['Close', 'DMA_50', 'DMA_200']])

            with t3:
                st.info(f"News Sentiment: {sent_txt} (Pos: {pos_s} | Neg: {neg_s})")
                for n in news_list:
                    st.markdown(f"**{n['sentiment']}** — [{n['title']}]({n['link']})  \n<small style='color:gray;'>{n['date']}</small>", unsafe_allow_html=True)
                    st.divider()

            with t4:
                st.markdown("### 🌐 Auto NSE & Website AI Report")
                if st.button("⚡ Fetch NSE, Website & Generate AI Report", use_container_width=True):
                    with st.spinner("NSE filings aur company website scan ho rahi hai..."):
                        nse_data = fetch_nse_announcements(t_clean)
                        web_text = scrape_company_website(web_url)

                    if nse_data:
                        st.markdown("#### 🏛️ Latest NSE Filings")
                        for ann in nse_data[:5]:
                            pdf_md = f" — [📄 PDF]({ann['pdf_url']})" if ann['pdf_url'] else ""
                            st.markdown(f"- **{ann['date']}**: {ann['subject']}{pdf_md}")
                    else:
                        st.info("NSE direct feed busy hai; Website aur News se report banayi ja rahi hai.")

                    if not gemini_key:
                        st.warning("👈 AI report ke liye left sidebar (`>`) mein Gemini API Key dalein.")
                    else:
                        with st.spinner("AI Tijori Report bana raha hai..."):
                            nse_str = "\n".join([f"- {a['date']}: {a['subject']} ({a['details']})" for a in nse_data])
                            news_str = "\n".join([f"- {n['title']}" for n in news_list])
                            prompt = f"""Analyze Indian NSE stock {comp_name} ({t_clean}) in simple Hinglish like Tijori Finance:
1. Products & Revenue Segments
2. Latest Expansion, Orders & Capex (from NSE filings & news)
3. Key Raw Materials, Clients & NSE Competitors
4. Short & Long Term AI Verdict

Data:
Summary: {info.get('longBusinessSummary', '')}
Website: {web_text}
NSE Filings: {nse_str}
News: {news_str}"""
                            client = genai.Client(api_key=gemini_key)
                            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
                            st.markdown(resp.text)

                st.divider()
                st.write(info.get('longBusinessSummary', ''))

# ==========================================
# MODE 2: WATCHLIST SCANNER
# ==========================================
elif app_mode == "📋 Watchlist":
    st.markdown("### 📋 Watchlist Scanner")
    wl = st.text_area("Stocks List:", value="TCS, RELIANCE, HDFCBANK, TATAMOTORS, ITC, INFY")
    if st.button("Scan All 🚀", use_container_width=True):
        tickers = [t.strip().upper() for t in wl.split(",") if t.strip()]
        rows = []
        bar = st.progress(0)
        for i, t in enumerate(tickers):
            d = analyze_stock_data(t)
            if d:
                sc = round((d['base_score'] / 80) * 100)
                rows.append({
                    "Stock": t, "Price": f"₹{d['curr_price']}", "Score": f"{sc}/100",
                    "Verdict": "🟢 Strong" if sc >= 70 else ("🟡 Avg" if sc >= 45 else "🔴 Weak"),
                    "200DMA": "Above" if d['curr_price'] > d['dma_200'] else "Below",
                    "RSI": d['rsi'], "ROE": f"{d['roe']}%"
                })
            bar.progress((i + 1) / len(tickers))
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ==========================================
# MODE 3: ZERODHA PORTFOLIO HEALTH CHECK
# ==========================================
else:
    st.markdown("### 💼 Zerodha Portfolio Health Check")
    if not kite_key or not kite_secret:
        st.info("👈 Left sidebar (`>`) mein apni **Zerodha Kite API Key aur Secret** dalein.")
    else:
        login_url = get_zerodha_login_url(kite_key)
        st.markdown(f"**Step 1:** [🔗 Zerodha Kite Login Karein]({login_url}) aur login ke baad browser URL se `request_token=` ke baad wala code copy karein.")
        req_token = st.text_input("Step 2: Request Token yahan paste karein:")
        
        if req_token and st.button("Sync & Scan My Holdings 🚀", use_container_width=True):
            try:
                with st.spinner("Zerodha se aapke stocks fetch ho rahe hain..."):
                    holdings = fetch_zerodha_holdings(kite_key, kite_secret, req_token)
                
                if not holdings:
                    st.warning("Aapke Zerodha account mein abhi koi holding nahi mili.")
                else:
                    p_rows = []
                    bar = st.progress(0)
                    for idx, h in enumerate(holdings):
                        sym = h["tradingsymbol"]
                        qty = h["quantity"]
                        avg_p = round(h["average_price"], 2)
                        ltp = round(h["last_price"], 2)
                        pnl = round((ltp - avg_p) * qty, 2)
                        
                        d = analyze_stock_data(sym)
                        sc = round((d['base_score'] / 80) * 100) if d else 0
                        verdict = "🟢 Hold/Add" if sc >= 70 else ("🟡 Watch" if sc >= 45 else "🔴 Review/Exit")
                        
                        p_rows.append({
                            "Stock": sym, "Qty": qty, "Avg": f"₹{avg_p}", "LTP": f"₹{ltp}",
                            "P&L": f"₹{pnl}", "Score": f"{sc}/100", "Action": verdict
                        })
                        bar.progress((idx + 1) / len(holdings))
                    st.dataframe(pd.DataFrame(p_rows), use_container_width=True, hide_index=True)
            except Exception as e:
                st.error(f"Zerodha Sync Error: {e}")
