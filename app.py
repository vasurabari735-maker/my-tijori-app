import streamlit as st
import yfinance as yf
import pandas as pd
import pandas_ta as ta
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

# --- PAGE CONFIG (MOBILE FRIENDLY) ---
st.set_page_config(page_title="My Personal Tijori", page_icon="📈", layout="centered")

# Custom CSS for clean mobile badges
st.markdown("""
<style>
    .badge-good { background-color: #d4edda; color: #155724; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 13px; }
    .badge-avg { background-color: #fff3cd; color: #856404; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 13px; }
    .badge-bad { background-color: #f8d7da; color: #721c24; padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 13px; }
    .ratio-card { border: 1px solid #e0e0e0; border-radius: 10px; padding: 12px; margin-bottom: 10px; background-color: #ffffff; }
</style>
""", unsafe_allow_html=True)

st.title("📈 My Personal Tijori")
st.caption("Techno-Funda Stock Analyzer & Sentiment Tracker")

# --- SIDEBAR FOR BROKER API (OPTIONAL LIVE OVERRIDE) ---
with st.sidebar:
    st.header("⚙️ Angel One Live API (Optional)")
    st.caption("Live tick price ke liye apni Angel One details dalein (Blank chhodne par NSE delayed data chalega)")
    angel_api_key = st.text_input("SmartAPI Key", type="password")
    angel_client_id = st.text_input("Client ID")
    angel_pin = st.text_input("MPIN", type="password")
    angel_totp = st.text_input("TOTP Secret Key", type="password")

# --- STOCK SEARCH INPUT ---
col_in, col_btn = st.columns([3, 1])
with col_in:
    ticker_raw = st.text_input("NSE Symbol Dalein:", value="TCS", label_visibility="collapsed", placeholder="e.g. RELIANCE, TCS, INFOSYS")
with col_btn:
    analyze_btn = st.button("Scan 🚀", use_container_width=True)

symbol = f"{ticker_raw.upper().strip()}.NS"

# --- HELPER FUNCTIONS ---
def render_ratio_card(name, current_val, ideal_val, status, explanation=""):
    badge_class = "badge-good" if status == "Good" else ("badge-avg" if status == "Average" else "badge-bad")
    icon = "🟢" if status == "Good" else ("🟡" if status == "Average" else "🔴")
    st.markdown(f"""
    <div class="ratio-card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:16px; color:#111;">{name}</strong>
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
    
    news_items = []
    pos_score, neg_score = 0, 0
    try:
        resp = requests.get(url, timeout=5)
        root = ET.fromstring(resp.content)
        for item in root.findall('.//item')[:8]:
            title = item.find('title').text
            link = item.find('link').text
            pub_date = item.find('pubDate').text[:16]
            
            t_lower = title.lower()
            if any(w in t_lower for w in positive_words):
                sentiment = "🟢 Bullish"
                pos_score += 1
            elif any(w in t_lower for w in negative_words):
                sentiment = "🔴 Bearish"
                neg_score += 1
            else:
                sentiment = "🟡 Neutral"
                
            news_items.append({"title": title, "link": link, "date": pub_date, "sentiment": sentiment})
    except Exception:
        pass
    return news_items, pos_score, neg_score

# --- MAIN EXECUTION ---
if ticker_raw:
    with st.spinner(f"{ticker_raw.upper()} ka poora data scan ho raha hai..."):
        stock = yf.Ticker(symbol)
        info = stock.info
        hist = stock.history(period="1y")

        if hist.empty or 'currentPrice' not in info and 'regularMarketPrice' not in info:
            st.error("❌ Stock nahi mila! Kripya sahi NSE symbol check karein (jaise TATAMOTORS, HDFCBANK, ITC).")
        else:
            # --- CALCULATE METRICS ---
            curr_price = round(hist['Close'].iloc[-1], 2)
            prev_close = round(hist['Close'].iloc[-2], 2)
            day_change = round(((curr_price - prev_close) / prev_close) * 100, 2)

            # Technicals
            hist['DMA_50'] = ta.sma(hist['Close'], length=50)
            hist['DMA_200'] = ta.sma(hist['Close'], length=200)
            hist['RSI'] = ta.rsi(hist['Close'], length=14)
            macd = ta.macd(hist['Close'])
            
            dma_50 = round(hist['DMA_50'].iloc[-1], 2)
            dma_200 = round(hist['DMA_200'].iloc[-1], 2)
            rsi = round(hist['RSI'].iloc[-1], 2)
            macd_val = round(macd['MACD_12_26_9'].iloc[-1], 2)
            macd_sig = round(macd['MACDs_12_26_9'].iloc[-1], 2)
            
            avg_vol = hist['Volume'].tail(20).mean()
            curr_vol = hist['Volume'].iloc[-1]
            vol_ratio = round(curr_vol / avg_vol, 2) if avg_vol > 0 else 1.0

            # Fundamentals
            roe = round((info.get('returnOnEquity') or 0) * 100, 2)
            de_ratio = round((info.get('debtToEquity') or 0) / 100, 2)
            pe_ratio = round(info.get('trailingPE') or 0, 2)
            pb_ratio = round(info.get('priceToBook') or 0, 2)
            opm = round((info.get('operatingMargins') or 0) * 100, 2)
            rev_growth = round((info.get('revenueGrowth') or 0) * 100, 2)
            curr_ratio = round(info.get('currentRatio') or 0, 2)
            promoter_hold = round((info.get('heldPercentInsiders') or 0) * 100, 2)

            # --- SCORING ENGINE (0 to 100) ---
            score = 0
            # Fundamental points (Max 50)
            score += 12 if roe >= 18 else (6 if roe >= 12 else 0)
            score += 10 if de_ratio <= 0.5 else (5 if de_ratio <= 1.2 else 0)
            score += 10 if opm >= 18 else (5 if opm >= 10 else 0)
            score += 10 if rev_growth >= 15 else (5 if rev_growth >= 8 else 0)
            score += 8 if 0 < pe_ratio <= 25 else (4 if pe_ratio <= 40 else 0)

            # Technical points (Max 30)
            score += 10 if curr_price > dma_200 else 0
            score += 8 if curr_price > dma_50 else 0
            score += 7 if 40 <= rsi <= 65 else (3 if 30 <= rsi < 40 else 0)
            score += 5 if macd_val > macd_sig else 0

            # News & Sentiment points (Max 20)
            company_name = info.get('shortName', ticker_raw)
            news_list, pos_s, neg_s = get_news_and_sentiment(company_name)
            if pos_s > neg_s:
                score += 18
                sent_verdict = "🟢 Bullish (Positive News Flow)"
            elif pos_s == neg_s:
                score += 10
                sent_verdict = "🟡 Neutral Sentiment"
            else:
                score += 3
                sent_verdict = "🔴 Bearish (Negative News Flow)"

            # --- HEADER SUMMARY CARD ---
            st.subheader(f"{info.get('longName', ticker_raw.upper())}")
            st.caption(f"Sector: {info.get('sector', 'N/A')} | Industry: {info.get('industry', 'N/A')}")
            
            m1, m2 = st.columns(2)
            m1.metric("Current Price", f"₹{curr_price}", f"{day_change}%")
            overall_tag = "🟢 STRONG BUY ZONE" if score >= 75 else ("🟡 HOLD / WATCH" if score >= 50 else "🔴 WEAK / AVOID")
            m2.metric("Overall Health Score", f"{score} / 100", overall_tag, delta_color="off")

            # --- MOBILE TABS ---
            tab1, tab2, tab3, tab4 = st.tabs(["📊 Fundamentals", "📈 Technicals", "📰 News & AI", "🏢 Business"])

            # TAB 1: FUNDAMENTAL RATIOS
            with tab1:
                st.markdown("### Fundamental Ratio Ratings")
                
                # Red Flag Check
                if de_ratio > 1.5 or roe < 8 or rev_growth < 0:
                    st.warning("⚠️ **Red Flag Alert:** High debt, low ROE, ya negative sales growth dikh rahi hai.")

                render_ratio_card("ROE (Return on Equity)", f"{roe}%", "> 18.0%",
                                  "Good" if roe >= 18 else ("Average" if roe >= 12 else "Bad"),
                                  "Shareholders ke paise par company kitna munafa kama rahi hai.")
                
                render_ratio_card("Debt-to-Equity (Karz)", f"{de_ratio}", "< 0.50",
                                  "Good" if de_ratio <= 0.5 else ("Average" if de_ratio <= 1.2 else "Bad"),
                                  "Company par equity ke mukable kitna karz hai (Kam behtar hai).")

                render_ratio_card("Operating Profit Margin", f"{opm}%", "> 18.0%",
                                  "Good" if opm >= 18 else ("Average" if opm >= 10 else "Bad"),
                                  "Core business se hone wala munafa %.")

                render_ratio_card("Quarterly Sales Growth", f"{rev_growth}%", "> 15.0%",
                                  "Good" if rev_growth >= 15 else ("Average" if rev_growth >= 8 else "Bad"),
                                  "Company ki bikri (Revenue) badhne ki raftar.")

                render_ratio_card("P/E Ratio (Valuation)", f"{pe_ratio}", "< 25.0 (Sector Dep.)",
                                  "Good" if 0 < pe_ratio <= 25 else ("Average" if pe_ratio <= 40 else "Bad"),
                                  "Stock sasta hai ya mehnga (Sector P/E se compare karein).")

                render_ratio_card("Current Ratio (Liquidity)", f"{curr_ratio}", "> 1.50",
                                  "Good" if curr_ratio >= 1.5 else ("Average" if curr_ratio >= 1.0 else "Bad"),
                                  "Short-term kharche chukane ki shamta.")

                render_ratio_card("Promoter Holding", f"{promoter_hold}%", "> 50.0%",
                                  "Good" if promoter_hold >= 50 else ("Average" if promoter_hold >= 35 else "Bad"),
                                  "Malikon ka company mein bharosa.")

            # TAB 2: TECHNICAL INDICATORS
            with tab2:
                st.markdown("### Technical Indicator Ratings")
                
                render_ratio_card("200 DMA (Long-Term Trend)", f"₹{curr_price}", f"> ₹{dma_200}",
                                  "Good" if curr_price > dma_200 else "Bad",
                                  "Price 200-day average ke upar hai toh long-term uptrend hai.")

                render_ratio_card("50 DMA (Medium-Term Trend)", f"₹{curr_price}", f"> ₹{dma_50}",
                                  "Good" if curr_price > dma_50 else "Bad",
                                  "Swing aur medium-term momentum indicator.")

                render_ratio_card("RSI (14-Day Momentum)", f"{rsi}", "40 – 65",
                                  "Good" if 40 <= rsi <= 65 else ("Average" if (30 <= rsi < 40 or 65 < rsi <= 75) else "Bad"),
                                  "70+ Overbought (Mehnga) aur 30- Oversold hota hai.")

                render_ratio_card("MACD Crossover", f"{macd_val}", f"> Signal ({macd_sig})",
                                  "Good" if macd_val > macd_sig else "Bad",
                                  "MACD line signal line ke upar ho toh bullish momentum hota hai.")

                render_ratio_card("Volume Spike (vs 20D Avg)", f"{vol_ratio}x", "> 1.2x (With Price Up)",
                                  "Good" if (vol_ratio >= 1.2 and day_change > 0) else ("Bad" if (vol_ratio >= 1.5 and day_change < 0) else "Average"),
                                  "Bade institutional buyers ki activity dikhata hai.")

                st.markdown("#### 1-Year Price & Moving Averages")
                st.line_chart(hist[['Close', 'DMA_50', 'DMA_200']])

            # TAB 3: NEWS & SENTIMENT
            with tab3:
                st.markdown("### Market Sentiment Prediction")
                st.info(f"**Current News Sentiment:** {sent_verdict} (Positive: {pos_s} | Negative: {neg_s})")
                
                st.markdown("#### Latest Headlines")
                if news_list:
                    for n in news_list:
                        st.markdown(f"**{n['sentiment']}** — [{n['title']}]({n['link']})  \n<small style='color:gray;'>{n['date']}</small>", unsafe_allow_html=True)
                        st.divider()
                else:
                    st.write("Abhi koi badi news nahi mili.")

            # TAB 4: BUSINESS & PRODUCTS (TIJORI STYLE)
            with tab4:
                st.markdown("### Company Profile & Operations")
                st.write(info.get('longBusinessSummary', 'Business summary uplabdh nahi hai.'))
                
                st.markdown("#### Key Financials Snapshot")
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
