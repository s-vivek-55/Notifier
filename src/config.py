import os
import json
import logging

# ================= LOGGING SETUP =================
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ================= CONSTANTS =================
SNOW_INSTANCE = os.getenv('SNOW_INSTANCE', 'https://mysupportdesk.service-now.com')
CONFIG_FILE = 'config.json'

# SMTP CONFIG
SMTP_SERVER = os.getenv('SMTP_SERVER', 'mailgate.uswc.uswest.com')
SMTP_PORT = int(os.getenv('SMTP_PORT', 587))
SENDER_EMAIL = os.getenv('SENDER_EMAIL', 'SV-Notifier@lumen.com')
SENDER_PASSWORD = os.getenv('SENDER_PASSWORD', '')

# INCIDENT GROUPS
INCIDENT_GROUP_MAP = {
    "NA - EFLOW DEV (IBM) - Tier 4": "526567a11bdb67c0e13b7510cd4bcb1c",
    "NA - OSCARWEB (IBM) - Tier 4": "98d5bd3b1b2e23444dddda83cd4bcb5e",
    "NA - FTS (IBM) - Tier 4":      "4be64233db70abc4c03cf7951d9619f6",
    "NA - TAG / TNSVCS (IBM) - Tier 4": "cc847f96db146b0051dcfb731d9619e6"
}
DEFAULT_INCIDENT_EMAIL = "THIRUPATHI_ALL@lumen.com"

# ================= AUTH LOADER =================
def load_secrets():
    """Reads cookie and token from env or config.json"""
    # 1. Environment Variables
    c = os.getenv('SNOW_COOKIE')
    t = os.getenv('SNOW_TOKEN')
    if c and t: 
        return c, t

    # 2. Config File
    try:
        if not os.path.exists(CONFIG_FILE): 
            return None, None
        with open(CONFIG_FILE, 'r') as f:
            data = json.load(f)
        return data.get('COOKIE'), data.get('TOKEN')
    except Exception as e:
        logger.error(f"Error reading {CONFIG_FILE}: {e}")
        return None, None