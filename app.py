import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import xml.etree.ElementTree as ET

# --- PAGE CONFIG ---
st.set_page_config(page_title="My Personal Tijori Pro", page_icon="📈", layout="centered")

st.markdown("""
<style>
    .badge-good { background-color: #d4edda; color: #155724; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 12px; }
    .badge-avg { background-color: #fff3cd; color: #856404; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 12px; }
    .badge-bad { background-color: #f8d7da; color: #721c24; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 12px; }
    .ratio-card { border: 1px solid #e0e0e0; border-radius: 10px; padding: 12px; margin-bottom: 10px; background-color: #ffffff; }
</style>
""", unsafe_allow_html=True)

st.title("📈 My Personal Tijori Pro")
st.caption("Techno-Funda Analyzer • Sector-Adjusted • Watchlist Scanner")

# --- MODE SELECTION (SINGLE STOCK vs WATCHLIST) ---
app_mode = st.radio("Mode Chunein:", ["🔍 Single Stock Deep Scan", "📋 Watchlist Scanner"], horizontal=True)

# --- PURE PYTHON TECHNICALS ---
def calc_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def calc_macd(series):
    ema12 = series.ewm(span=12, adjust=False).mean()
    ema26 = series.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    return macd_line, signal_line

def calc_cagr(end_val, start_val, years):
    if start_val and end_val and start_val > 0 and end_val > 0 and years > 0:
        return round(((end_val / start_val) ** (1 / years) - 1) * 100, 2)
    return 0.0

# --- CORE STOCK ANALYZER FUNCTION ---
def analyze_stock_data(ticker_clean):
    symbol = f"{ticker_clean}.NS"
    stock = yf.Ticker(symbol)
    info = stock.info
    hist = stock.history(period="1y")

    if hist.empty or ('currentPrice' not in info and 'regularMarketPrice' not in info):
        return None

    curr_price = round(hist['Close'].iloc[-1], 2)
    prev_close = round(hist['Close'].iloc[-2], 2)
    day_change = round(((curr_price - prev_close) / prev_close) * 100, 2)

    # Technicals
    hist['DMA_50'] = hist['Close'].rolling(window=50).mean()
    hist['DMA_200'] = hist['Close'].rolling(window=200).mean()
    hist['RSI'] = calc_rsi(hist['Close'], 14)
    macd_line, signal_line = calc_macd(hist['Close'])

    dma_50 = round(hist['DMA_50'].iloc[-1], 2)
    dma_200 = round(hist['DMA_200'].iloc[-1], 2)
    rsi = round(hist['RSI'].iloc[-1], 2)
    macd_val = round(macd_line.iloc[-1], 2)
    macd_sig = round(signal_line.iloc[-1], 2)

    avg_vol = hist['Volume'].tail(20).mean()
    curr_vol = hist['Volume'].iloc[-1]
    vol_ratio = round(curr_vol / avg_vol, 2) if avg_vol > 0 else 1.0

    # Deeper Financials (3-Yr Sales & Profit CAGR + Interest Coverage + ROCE)
    sales_cagr, profit_cagr, int_cov, roce = 0.0, 0.0, 0.0, 0.0
    try:
        inc = stock.financials
        bal = stock.balance_sheet
        if not inc.empty and inc.shape[1] >= 3:
            yrs = min(3, inc.shape[1] - 1)
            if 'Total Revenue' in inc.index:
                rev_new = inc.loc['Total Revenue'].iloc[0]
                rev_old = inc.loc['Total Revenue'].iloc[yrs]
                sales_cagr = calc_cagr(rev_new, rev_old, yrs)
            if 'Net Income' in inc.index:
                prof_new = inc.loc['Net Income'].iloc[0]
                prof_old = inc.loc['Net Income'].iloc[yrs]
                profit_cagr = calc_cagr(prof_new, prof_old, yrs)
            if 'EBIT' in inc.index and 'Interest Expense' in inc.index:
                ebit = inc.loc['EBIT'].iloc[0]
                interest = abs(inc.loc['Interest Expense'].iloc[0])
                if interest and interest > 0:
                    int_cov = round(ebit / interest, 2)
                if not bal.empty and 'Total Assets' in bal.index and 'Current Liabilities' in bal.index:
                    cap_emp = bal.loc['Total Assets'].iloc[0] - bal.loc['Current Liabilities'].iloc[0]
                    if cap_emp and cap_emp > 0:
                        roce = round((ebit / cap_emp) * 100, 2)
    except Exception:
        pass

    # Standard Fundamentals
    roe = round((info.get('returnOnEquity') or 0) * 100, 2)
    de_ratio = round((info.get('debtToEquity') or 0) / 100, 2)
    pe_ratio = round(info.get('trailingPE') or 0, 2)
    pb_ratio = round(info.get('priceToBook') or 0, 2)
    opm = round((info.get('operatingMargins') or 0) * 100, 2)
    npm = round((info.get('profitMargins') or 0) * 100, 2)
    curr_ratio = round(info.get('currentRatio') or 0, 2)
    promoter_hold = round((info.get('heldPercentInsiders') or 0) * 100, 2)
    sector = info.get('sector', 'N/A')
    is_financial = 'Financial' in str(sector) or 'Bank' in str(info.get('industry', ''))

    # Scoring Engine (0 to 100)
    score = 0
    if is_financial:
        score += 15 if roe >= 15 else (8 if roe >= 11 else 0)
        score += 15 if 0 < pb_ratio <= 2.5 else (8 if pb_ratio <= 4.0 else 0)
        score += 10 if npm >= 18 else (5 if npm >= 12 else 0)
        score += 10 if profit_cagr >= 15 else (5 if profit_cagr >= 8 else 0)
    else:
        score += 10 if roe >= 18 else (5 if roe >= 12 else 0)
        score += 10 if roce >= 20 else (5 if roce >= 12 else 0)
        score += 10 if de_ratio <= 0.5 else (5 if de_ratio <= 1.2 else 0)
        score += 10 if sales_cagr >= 15 else (5 if sales_cagr >= 8 else 0)
        score += 10 if profit_cagr >= 18 else (5 if profit_cagr >= 10 else 0)

    # Technical Points (Max 30)
    score += 10 if curr_price > dma_200 else 0
    score += 8 if curr_price > dma_50 else 0
    score += 7 if 40 <= rsi <= 65 else (3 if 30 <= rsi < 40 else 0)
    score += 5 if macd_val > macd_sig else 0

    return {
        "info": info, "hist": hist, "curr_price": curr_price, "day_change": day_change,
        "dma_50": dma_50, "dma_200": dma_200, "rsi": rsi, "macd_val": macd_val, "macd_sig": macd_sig,
        "vol_ratio": vol_ratio, "roe": roe, "roce": roce, "de_ratio": de_ratio, "pe_ratio": pe_ratio,
        "pb_ratio": pb_ratio, "opm": opm, "npm": npm, "sales_cagr": sales_cagr, "profit_cagr": profit_cagr,
        "int_cov": int_cov, "curr_ratio": curr_ratio, "promoter_hold": promoter_hold,
        "is_financial": is_financial, "base_score": score
    }

def render_ratio_card(name, current_val, ideal_val, status, explanation=""):
    badge_class = "badge-good" if status == "Good" else ("badge-avg" if status == "Average" else "badge-bad")
    icon = "🟢" if status == "Good" else ("🟡" if status == "Average" else "🔴")
    st.markdown(f"""
    <div class="ratio-card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:15px; color:#111;">{name}</strong>
            <span class="{badge_class}">{icon} {status.upper()}</span>
        </div>
        <div style="margin-top:6px; font-size:14px; color:#333;">
            <b>Current:</b> {current_val} &nbsp;|&nbsp; <span style="color:#666;"><b>Ideal:</b> {ideal_val}</span>
        </div>
        <div style="margin-top:4px; font-size:12px; color:#777;">{explanation}</div>
    </div>
    """, unsafe_allow_html=True)

def get_news_and_sentiment(company_name):
    url = f"https://news.google.com/rss/search?q={company_name}+stock+NSE&hl=en-IN&gl=IN&ceid=IN:en"
    positive_words = ['profit', 'growth', 'surge', 'win', 'order', 'expansion', 'buy', 'upgrade', 'high', 'dividend', 'record', 'approval']
    negative_words = ['loss', 'fall', 'drop', 'crash', 'fraud', 'resign', 'penalty', 'downgrade', 'low', 'debt', 'miss', 'weak']
    news_items, pos_score, neg_score = [], 0, 0
    try:
        resp = requests.get(url, timeout=5)
        root = ET.fromstring(resp.content)
        for item in root.findall('.//item')[:8]:
            title = item.find('title').text
            link = item.find('link').text
            pub_date = item.find('pubDate').text[:16]
            t_lower = title.lower()
            if any(w in t_lower for w in positive_words):
                sentiment = "🟢 Bullish"; pos_score += 1
            elif any(w in t_lower for w in negative_words):
                sentiment = "🔴 Bearish"; neg_score += 1
            else:
                sentiment = "🟡 Neutral"
            news_items.append({"title": title, "link": link, "date": pub_date, "sentiment": sentiment})
    except Exception:
        pass
    return news_items, pos_score, neg_score

# ==========================================
# MODE 1: SINGLE STOCK DEEP SCAN
# ==========================================
if app_mode == "🔍 Single Stock Deep Scan":
    col_in, col_btn = st.columns([3, 1])
    with col_in:
        ticker_raw = st.text_input("NSE Symbol:", value="TCS", label_visibility="collapsed", placeholder="e.g. HDFCBANK, TATAMOTORS, ITC")
    with col_btn:
        st.button("Scan 🚀", use_container_width=True)

    if ticker_raw:
        with st.spinner(f"{ticker_raw.upper()} ka deep analysis chal raha hai..."):
            data = analyze_stock_data(ticker_raw.upper().strip())

            if not data:
                st.error("❌ Stock nahi mila! Sahi NSE symbol dalein (jaise RELIANCE, SBIN, INFOSYS).")
            else:
                info = data["info"]
                company_name = info.get('shortName', ticker_raw)
                news_list, pos_s, neg_s = get_news_and_sentiment(company_name)

                # Add News Sentiment (Max 20) to Base Score (Max 80)
                sent_pts = 18 if pos_s > neg_s else (10 if pos_s == neg_s else 3)
                sent_verdict = "🟢 Bullish" if pos_s > neg_s else ("🟡 Neutral" if pos_s == neg_s else "🔴 Bearish")
                total_score = data["base_score"] + sent_pts

                st.subheader(f"{info.get('longName', ticker_raw.upper())}")
                mode_badge = "🏦 Banking/Finance Benchmarks Active" if data["is_financial"] else f"🏭 Sector: {info.get('sector', 'N/A')}"
                st.caption(f"{mode_badge} | Industry: {info.get('industry', 'N/A')}")

                m1, m2 = st.columns(2)
                m1.metric("Current Price", f"₹{data['curr_price']}", f"{data['day_change']}%")
                overall_tag = "🟢 STRONG BUY ZONE" if total_score >= 75 else ("🟡 HOLD / WATCH" if total_score >= 50 else "🔴 WEAK / AVOID")
                m2.metric("Overall Health Score", f"{total_score} / 100", overall_tag, delta_color="off")

                tab1, tab2, tab3, tab4 = st.tabs(["📊 Fundamentals", "📈 Technicals", "📰 News & AI", "🏢 Business"])

                with tab1:
                    st.markdown("### Fundamental Ratio Ratings")
                    if data["is_financial"]:
                        st.info("ℹ️ Banking/Finance stock hone ke karan Debt-to-Equity ki jagah **P/B Ratio aur Net Margin** dikhaye ja rahe hain.")
                        render_ratio_card("ROE (Return on Equity)", f"{data['roe']}%", "> 15.0%",
                                          "Good" if data['roe'] >= 15 else ("Average" if data['roe'] >= 11 else "Bad"),
                                          "Banks ke liye 15%+ ROE strong mana jata hai.")
                        render_ratio_card("Price-to-Book (P/B Ratio)", f"{data['pb_ratio']}", "< 2.50",
                                          "Good" if 0 < data['pb_ratio'] <= 2.5 else ("Average" if data['pb_ratio'] <= 4.0 else "Bad"),
                                          "Banks ki valuation check karne ka sabse sahi ratio.")
                        render_ratio_card("Net Profit Margin", f"{data['npm']}%", "> 18.0%",
                                          "Good" if data['npm'] >= 18 else ("Average" if data['npm'] >= 12 else "Bad"),
                                          "Interest aur kharche nikalne ke baad bacha shuddh munafa.")
                        render_ratio_card("3-Yr Profit Growth (CAGR)", f"{data['profit_cagr']}%", "> 15.0%",
                                          "Good" if data['profit_cagr'] >= 15 else ("Average" if data['profit_cagr'] >= 8 else "Bad"),
                                          "Pichle 3 saal mein net profit badhne ki salana raftar.")
                        render_ratio_card("P/E Ratio", f"{data['pe_ratio']}", "< 20.0",
                                          "Good" if 0 < data['pe_ratio'] <= 20 else ("Average" if data['pe_ratio'] <= 30 else "Bad"),
                                          "Current earnings ke mukable share ka bhav.")
                    else:
                        if data['de_ratio'] > 1.5 or data['roe'] < 8 or data['profit_cagr'] < 0:
                            st.warning("⚠️ **Red Flag Alert:** High debt, low ROE, ya 3-saal mein profit girawat dikh rahi hai.")

                        render_ratio_card("ROE (Return on Equity)", f"{data['roe']}%", "> 18.0%",
                                          "Good" if data['roe'] >= 18 else ("Average" if data['roe'] >= 12 else "Bad"),
                                          "Shareholders ke paise par company kitna munafa kama rahi hai.")
                        render_ratio_card("ROCE (Return on Capital)", f"{data['roce']}%", "> 20.0%",
                                          "Good" if data['roce'] >= 20 else ("Average" if data['roce'] >= 12 else "Bad"),
                                          "Company apne total capital (Equity + Debt) par kitna return bana rahi hai.")
                        render_ratio_card("Debt-to-Equity (Karz)", f"{data['de_ratio']}", "< 0.50",
                                          "Good" if data['de_ratio'] <= 0.5 else ("Average" if data['de_ratio'] <= 1.2 else "Bad"),
                                          "Company par equity ke mukable kitna karz hai (Kam behtar hai).")
                        render_ratio_card("3-Yr Sales Growth (CAGR)", f"{data['sales_cagr']}%", "> 15.0%",
                                          "Good" if data['sales_cagr'] >= 15 else ("Average" if data['sales_cagr'] >= 8 else "Bad"),
                                          "Pichle 3 saal mein company ki bikri badhne ki salana raftar.")
                        render_ratio_card("3-Yr Profit Growth (CAGR)", f"{data['profit_cagr']}%", "> 18.0%",
                                          "Good" if data['profit_cagr'] >= 18 else ("Average" if data['profit_cagr'] >= 10 else "Bad"),
                                          "Pichle 3 saal mein net profit badhne ki salana raftar.")
                        render_ratio_card("Interest Coverage Ratio", f"{data['int_cov']}x", "> 5.0x",
                                          "Good" if data['int_cov'] >= 5 else ("Average" if data['int_cov'] >= 2 else "Bad"),
                                          "Munafe se karz ka byaj chukane ki shamta (0x matlab company debt-free hai).")
                        render_ratio_card("Operating Profit Margin", f"{data['opm']}%", "> 18.0%",
                                          "Good" if data['opm'] >= 18 else ("Average" if data['opm'] >= 10 else "Bad"),
                                          "Core business se hone wala munafa %.")
                        render_ratio_card("P/E Ratio (Valuation)", f"{data['pe_ratio']}", "< 25.0",
                                          "Good" if 0 < data['pe_ratio'] <= 25 else ("Average" if data['pe_ratio'] <= 40 else "Bad"),
                                          "Stock sasta hai ya mehnga (Sector P/E se compare karein).")
                        render_ratio_card("Current Ratio (Liquidity)", f"{data['curr_ratio']}", "> 1.50",
                                          "Good" if data['curr_ratio'] >= 1.5 else ("Average" if data['curr_ratio'] >= 1.0 else "Bad"),
                                          "Short-term kharche chukane ki shamta.")
                        render_ratio_card("Promoter Holding", f"{data['promoter_hold']}%", "> 50.0%",
                                          "Good" if data['promoter_hold'] >= 50 else ("Average" if data['promoter_hold'] >= 35 else "Bad"),
                                          "Malikon ka company mein bharosa.")

                with tab2:
                    st.markdown("### Technical Indicator Ratings")
                    render_ratio_card("200 DMA (Long-Term Trend)", f"₹{data['curr_price']}", f"> ₹{data['dma_200']}",
                                      "Good" if data['curr_price'] > data['dma_200'] else "Bad",
                                      "Price 200-day average ke upar hai toh long-term uptrend hai.")
                    render_ratio_card("50 DMA (Medium-Term Trend)", f"₹{data['curr_price']}", f"> ₹{data['dma_50']}",
                                      "Good" if data['curr_price'] > data['dma_50'] else "Bad",
                                      "Swing aur medium-term momentum indicator.")
                    render_ratio_card("RSI (14-Day Momentum)", f"{data['rsi']}", "40 – 65",
                                      "Good" if 40 <= data['rsi'] <= 65 else ("Average" if (30 <= data['rsi'] < 40 or 65 < data['rsi'] <= 75) else "Bad"),
                                      "70+ Overbought (Mehnga) aur 30- Oversold hota hai.")
                    render_ratio_card("MACD Crossover", f"{data['macd_val']}", f"> Signal ({data['macd_sig']})",
                                      "Good" if data['macd_val'] > data['macd_sig'] else "Bad",
                                      "MACD line signal line ke upar ho toh bullish momentum hota hai.")
                    render_ratio_card("Volume Spike (vs 20D Avg)", f"{data['vol_ratio']}x", "> 1.2x (With Price Up)",
                                      "Good" if (data['vol_ratio'] >= 1.2 and data['day_change'] > 0) else ("Bad" if (data['vol_ratio'] >= 1.5 and data['day_change'] < 0) else "Average"),
                                      "Bade institutional buyers ki activity dikhata hai.")

                    st.markdown("#### 1-Year Price & Moving Averages")
                    st.line_chart(data['hist'][['Close', 'DMA_50', 'DMA_200']])

                with tab3:
                    st.markdown("### Market Sentiment Prediction")
                    st.info(f"**Current News Sentiment:** {sent_verdict} (Positive: {pos_s} | Negative: {neg_s})")
                    if news_list:
                        for n in news_list:
                            st.markdown(f"**{n['sentiment']}** — [{n['title']}]({n['link']})  \n<small style='color:gray;'>{n['date']}</small>", unsafe_allow_html=True)
                            st.divider()
                    else:
                        st.write("Abhi koi badi news nahi mili.")

                with tab4:
                    st.markdown("### Company Profile & Operations")
                    st.write(info.get('longBusinessSummary', 'Business summary uplabdh nahi hai.'))
                    fin_df = pd.DataFrame({
                        "Metric": ["Market Cap (Cr)", "52-Week High", "52-Week Low", "Dividend Yield"],
                        "Value": [
                            f"₹{round((info.get('marketCap') or 0)/10000000, 2)} Cr",
                            f"₹{info.get('fiftyTwoWeekHigh', 'N/A')}",
                            f"₹{info.get('fiftyTwoWeekLow', 'N/A')}",
                            f"{round((info.get('dividendYield') or 0)*100, 2)}%"
                        ]
                    })
                    st.table(fin_df)

# ==========================================
# MODE 2: WATCHLIST QUICK SCANNER
# ==========================================
else:
    st.markdown("### 📋 My Watchlist Scanner")
    st.caption("Comma (,) lagakar apne pasandida NSE stocks dalein aur ek saath sabka score dekhein.")
    watchlist_input = st.text_area("Stocks List:", value="TCS, RELIANCE, HDFCBANK, TATAMOTORS, ITC, INFY")
    
    if st.button("Scan All Watchlist Stocks 🚀", use_container_width=True):
        tickers = [t.strip().upper() for t in watchlist_input.split(",") if t.strip()]
        results = []
        progress = st.progress(0)
        
        for idx, t in enumerate(tickers):
            d = analyze_stock_data(t)
            if d:
                # Base score is out of 80 (excluding news to keep bulk scan super fast)
                scaled_score = round((d['base_score'] / 80) * 100)
                verdict = "🟢 Strong" if scaled_score >= 70 else ("🟡 Average" if scaled_score >= 45 else "🔴 Weak")
                trend = "📈 Above 200DMA" if d['curr_price'] > d['dma_200'] else "📉 Below 200DMA"
                results.append({
                    "Stock": t,
                    "Price": f"₹{d['curr_price']}",
                    "Score": f"{scaled_score}/100",
                    "Verdict": verdict,
                    "Trend": trend,
                    "RSI": d['rsi'],
                    "ROE": f"{d['roe']}%"
                })
            progress.progress((idx + 1) / len(tickers))
            
        if results:
            df_res = pd.DataFrame(results)
            st.dataframe(df_res, use_container_width=True, hide_index=True)
        else:
            st.error("Koi valid stock nahi mila.")
