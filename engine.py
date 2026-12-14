import yfinance as yf
import pandas as pd
import numpy as np
import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET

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

def format_cr_table(df):
    if df is None or df.empty:
        return pd.DataFrame()
    clean_df = df.copy()
    clean_df.columns = [c.strftime("%b '%y") if hasattr(c, "strftime") else str(c) for c in clean_df.columns]
    clean_df = clean_df.apply(pd.to_numeric, errors='coerce') / 1e7
    return clean_df.round(2)

def get_market_indices():
    """Top Tickertape dark bar ke liye NIFTY, SENSEX, BANKNIFTY data lata hai."""
    indices = {"NIFTY 50": "^NSEI", "SENSEX": "^BSESN", "BANKNIFTY": "^NSEBANK"}
    out = []
    for name, sym in indices.items():
        try:
            h = yf.Ticker(sym).history(period="2d")
            if len(h) >= 2:
                curr = round(h['Close'].iloc[-1], 2)
                prev = round(h['Close'].iloc[-2], 2)
                chg = round(((curr - prev) / prev) * 100, 2)
                out.append((name, curr, chg))
        except Exception:
            pass
    return out

def fetch_nse_announcements(symbol_clean):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-announcements"
    }
    session = requests.Session()
    announcements = []
    try:
        session.get("https://www.nseindia.com", headers=headers, timeout=6)
        url = f"https://www.nseindia.com/api/corporate-announcements?index=equities&symbol={symbol_clean}"
        resp = session.get(url, headers=headers, timeout=8)
        if resp.status_code == 200:
            for item in resp.json()[:10]:
                announcements.append({
                    "date": item.get("an_dt", ""),
                    "subject": item.get("desc", ""),
                    "details": item.get("attchmntText", ""),
                    "pdf_url": item.get("attchmntFile", "")
                })
    except Exception:
        pass
    return announcements

def scrape_company_website(website_url):
    if not website_url:
        return ""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        resp = requests.get(website_url, headers=headers, timeout=7)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer"]):
                tag.decompose()
            text = " ".join(soup.stripped_strings)
            return f"Website ({website_url}): {text[:6000]}"
    except Exception:
        pass
    return ""

def get_news_and_sentiment(company_name):
    url = f"https://news.google.com/rss/search?q={company_name}+stock+NSE&hl=en-IN&gl=IN&ceid=IN:en"
    pos_w = ['profit', 'growth', 'surge', 'win', 'order', 'expansion', 'buy', 'upgrade', 'high', 'dividend', 'record', 'approval']
    neg_w = ['loss', 'fall', 'drop', 'crash', 'fraud', 'resign', 'penalty', 'downgrade', 'low', 'debt', 'miss', 'weak']
    news_items, pos_score, neg_score = [], 0, 0
    try:
        resp = requests.get(url, timeout=5)
        root = ET.fromstring(resp.content)
        for item in root.findall('.//item')[:8]:
            title = item.find('title').text
            link = item.find('link').text
            pub_date = item.find('pubDate').text[:16]
            t_lower = title.lower()
            if any(w in t_lower for w in pos_w):
                sentiment = "🟢 Bullish"; pos_score += 1
            elif any(w in t_lower for w in neg_w):
                sentiment = "🔴 Bearish"; neg_score += 1
            else:
                sentiment = "🟡 Neutral"
            news_items.append({"title": title, "link": link, "date": pub_date, "sentiment": sentiment})
    except Exception:
        pass
    return news_items, pos_score, neg_score

def build_forecasts(info, inc_annual, curr_price, sales_cagr, profit_cagr):
    """Price, Revenue aur Earnings ke 2027 High/Median/Low forecasts nikalta hai."""
    # 1. Price Targets (Analyst Consensus or Technical/CAGR projection)
    t_high = info.get('targetHighPrice')
    t_mean = info.get('targetMeanPrice')
    t_low = info.get('targetLowPrice')
    rec_key = str(info.get('recommendationKey', 'hold')).upper()
    num_analysts = info.get('numberOfAnalystOpinions') or 0

    if not t_mean or t_mean <= 0:
        g_rate = max(0.08, min(0.30, (profit_cagr or 12) / 100))
        t_mean = round(curr_price * (1 + g_rate), 2)
        t_high = round(curr_price * (1 + g_rate * 1.45), 2)
        t_low = round(curr_price * (1 + g_rate * 0.45), 2)

    # 2. Historical & Forecast Revenue (Rs. Cr)
    rev_years, rev_vals = [], []
    earn_years, earn_vals = [], []
    if not inc_annual.empty:
        cols = list(inc_annual.columns)[::-1]
        if 'Total Revenue' in inc_annual.index:
            for c in cols:
                v = inc_annual.loc['Total Revenue', c]
                if pd.notna(v):
                    rev_years.append(c)
                    rev_vals.append(round(float(v), 2))
        if 'Net Income' in inc_annual.index:
            for c in cols:
                v = inc_annual.loc['Net Income', c]
                if pd.notna(v):
                    earn_years.append(c)
                    earn_vals.append(round(float(v), 2))

    # Next Year Projection (High / Median / Low)
    rev_growth = (info.get('revenueGrowth') or (sales_cagr / 100 if sales_cagr else 0.12))
    rev_growth = max(0.03, min(0.35, rev_growth))
    last_rev = rev_vals[-1] if rev_vals else 0
    rev_med = round(last_rev * (1 + rev_growth), 2)
    rev_high = round(last_rev * (1 + rev_growth * 1.35), 2)
    rev_low = round(last_rev * (1 + rev_growth * 0.65), 2)

    earn_growth = (info.get('earningsGrowth') or (profit_cagr / 100 if profit_cagr else 0.14))
    earn_growth = max(0.03, min(0.40, earn_growth))
    last_earn = earn_vals[-1] if earn_vals else 0
    earn_med = round(last_earn * (1 + earn_growth), 2)
    earn_high = round(last_earn * (1 + earn_growth * 1.40), 2)
    earn_low = round(last_earn * (1 + earn_growth * 0.60), 2)

    return {
        "price": {"high": t_high, "median": t_mean, "low": t_low, "rec": rec_key, "analysts": num_analysts},
        "rev": {"years": rev_years, "vals": rev_vals, "high": rev_high, "median": rev_med, "low": rev_low},
        "earn": {"years": earn_years, "vals": earn_vals, "high": earn_high, "median": earn_med, "low": earn_low}
    }

def analyze_stock_data(ticker_clean):
    stock = yf.Ticker(f"{ticker_clean}.NS")
    info = stock.info
    hist_5y = stock.history(period="5y")

    if hist_5y.empty or ('currentPrice' not in info and 'regularMarketPrice' not in info):
        return None

    hist_5y['DMA_50'] = hist_5y['Close'].rolling(window=50).mean()
    hist_5y['DMA_200'] = hist_5y['Close'].rolling(window=200).mean()
    hist_5y['RSI'] = calc_rsi(hist_5y['Close'], 14)
    macd_line, signal_line = calc_macd(hist_5y['Close'])

    curr_price = round(hist_5y['Close'].iloc[-1], 2)
    prev_close = round(hist_5y['Close'].iloc[-2], 2)
    day_diff = round(curr_price - prev_close, 2)
    day_change = round((day_diff / prev_close) * 100, 2)

    dma_50 = round(hist_5y['DMA_50'].iloc[-1], 2)
    dma_200 = round(hist_5y['DMA_200'].iloc[-1], 2)
    rsi = round(hist_5y['RSI'].iloc[-1], 2)
    macd_val = round(macd_line.iloc[-1], 2)
    macd_sig = round(signal_line.iloc[-1], 2)

    avg_vol = hist_5y['Volume'].tail(20).mean()
    curr_vol = hist_5y['Volume'].iloc[-1]
    vol_ratio = round(curr_vol / avg_vol, 2) if avg_vol > 0 else 1.0

    inc_annual = format_cr_table(stock.financials)
    inc_quarterly = format_cr_table(stock.quarterly_financials)
    bal_sheet = format_cr_table(stock.balance_sheet)
    cash_flow = format_cr_table(stock.cashflow)

    sales_cagr, profit_cagr, int_cov, roce = 0.0, 0.0, 0.0, 0.0
    try:
        inc = stock.financials
        bal = stock.balance_sheet
        if not inc.empty and inc.shape[1] >= 3:
            yrs = min(3, inc.shape[1] - 1)
            if 'Total Revenue' in inc.index:
                sales_cagr = calc_cagr(inc.loc['Total Revenue'].iloc[0], inc.loc['Total Revenue'].iloc[yrs], yrs)
            if 'Net Income' in inc.index:
                profit_cagr = calc_cagr(inc.loc['Net Income'].iloc[0], inc.loc['Net Income'].iloc[yrs], yrs)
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

    score += 10 if curr_price > dma_200 else 0
    score += 8 if curr_price > dma_50 else 0
    score += 7 if 40 <= rsi <= 65 else (3 if 30 <= rsi < 40 else 0)
    score += 5 if macd_val > macd_sig else 0

    forecasts = build_forecasts(info, inc_annual, curr_price, sales_cagr, profit_cagr)

    return {
        "info": info, "hist": hist_5y, "curr_price": curr_price, "day_diff": day_diff, "day_change": day_change,
        "dma_50": dma_50, "dma_200": dma_200, "rsi": rsi, "macd_val": macd_val, "macd_sig": macd_sig,
        "vol_ratio": vol_ratio, "roe": roe, "roce": roce, "de_ratio": de_ratio, "pe_ratio": pe_ratio,
        "pb_ratio": pb_ratio, "opm": opm, "npm": npm, "sales_cagr": sales_cagr, "profit_cagr": profit_cagr,
        "int_cov": int_cov, "curr_ratio": curr_ratio, "promoter_hold": promoter_hold,
        "is_financial": is_financial, "base_score": score,
        "inc_annual": inc_annual, "inc_quarterly": inc_quarterly,
        "bal_sheet": bal_sheet, "cash_flow": cash_flow, "forecasts": forecasts
    }
