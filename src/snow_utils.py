import requests
from .config import SNOW_INSTANCE

def get_headers(cookie, token):
    return {
        "Cookie": cookie,
        "X-UserToken": token,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0"
    }

def safe_get(data, key, default=''):
    """Helper to safely extract values from ServiceNow JSON objects"""
    try:
        if not isinstance(data, dict): return default
        item = data.get(key)
        if isinstance(item, dict): return item.get('value', default)
        return str(item) if item else default
    except: return default

def get_cuid_from_link(link, cookie, token):
    """Extracts CUID from a direct ServiceNow user link"""
    try:
        r = requests.get(link, headers=get_headers(cookie, token))
        if r.status_code == 200:
            return r.json().get('result', {}).get('u_cuid')
        return None
    except: return None