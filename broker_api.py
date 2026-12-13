import requests
import pyotp

def angel_login(api_key, client_id, pin, totp_secret):
    """Angel One SmartAPI mein login karke JWT token deta hai."""
    if not all([api_key, client_id, pin, totp_secret]):
        return None, None
    try:
        totp = pyotp.TOTP(totp_secret.strip()).now()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-UserType": "USER",
            "X-SourceID": "WEB",
            "X-ClientLocalIP": "127.0.0.1",
            "X-ClientPublicIP": "127.0.0.1",
            "X-MACAddress": "00:00:00:00:00:00",
            "X-PrivateKey": api_key.strip()
        }
        login_url = "https://apiconnect.angelone.in/rest/auth/angelbroking/user/v1/loginByPassword"
        payload = {"clientcode": client_id.strip(), "password": pin.strip(), "totp": totp}
        res = requests.post(login_url, json=payload, headers=headers, timeout=6).json()
        if not res.get("status"):
            return None, None
        headers["Authorization"] = f"Bearer {res['data']['jwtToken']}"
        return headers, True
    except Exception:
        return None, None

def get_angel_live_ltp(api_key, client_id, pin, totp_secret, symbol_clean):
    """NSE stock ka exact live LTP nikalta hai."""
    headers, ok = angel_login(api_key, client_id, pin, totp_secret)
    if not ok:
        return None
    try:
        search_url = "https://apiconnect.angelone.in/rest/secure/angelbroking/order/v1/searchScrip"
        s_res = requests.post(search_url, json={"exchange": "NSE", "searchscrip": f"{symbol_clean}-EQ"}, headers=headers, timeout=6).json()
        if not s_res.get("status") or not s_res.get("data"):
            return None

        symbol_token = s_res["data"][0]["symboltoken"]
        trading_symbol = s_res["data"][0]["tradingsymbol"]

        ltp_url = "https://apiconnect.angelone.in/rest/secure/angelbroking/order/v1/getLtpData"
        ltp_payload = {"exchange": "NSE", "tradingsymbol": trading_symbol, "symboltoken": symbol_token}
        ltp_res = requests.post(ltp_url, json=ltp_payload, headers=headers, timeout=6).json()
        if ltp_res.get("status") and ltp_res.get("data"):
            return float(ltp_res["data"]["ltp"])
    except Exception:
        return None
    return None

def fetch_angel_holdings(api_key, client_id, pin, totp_secret):
    """Angel One Demat account ke saare holdings (stocks) fetch karta hai."""
    headers, ok = angel_login(api_key, client_id, pin, totp_secret)
    if not ok:
        return None, "Login failed! API Key, Client ID, MPIN ya TOTP Secret check karein."
    try:
        hold_url = "https://apiconnect.angelone.in/rest/secure/angelbroking/portfolio/v1/getAllHolding"
        res = requests.get(hold_url, headers=headers, timeout=8).json()
        if res.get("status") and res.get("data"):
            holdings = res["data"].get("holdings", [])
            return holdings, None
        return [], "Koi holding nahi mili."
    except Exception as e:
        return None, str(e)
