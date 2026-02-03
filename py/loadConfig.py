import os
from dotenv import load_dotenv

# Load variables from .env file (if it exists)
load_dotenv()
#Default cuid
DEFAULT_CUID = os.getenv('DEFAULT_CUID', 'ab73969').upper()

# Access variables
TENANT_ID = os.getenv('SN_TENANT_ID')
CLIENT_ID = os.getenv('SN_CLIENT_ID')
CLIENT_SECRET = os.getenv('SN_CLIENT_SECRET')
BASE_URL = os.getenv('SN_BASE_URL')

# Email configuration
EMAIL_FROM = os.getenv('EMAIL_FROM', 'ServiceNow-Escalation@Lumen.com')
EMAIL_METHOD = os.getenv('EMAIL_METHOD', 'smtp')  # Options: 'smtp' or 'outlook'
SMTP_SERVER = os.getenv('SMTP_SERVER', '')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USER = os.getenv('SMTP_USER', '')
SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')
NOTIFICATION_EMAILS = os.getenv('NOTIFICATION_EMAILS', 'admin@example.com').split(',')

# Assignment Groups - comma-separated list of sys_ids
ASSIGNMENT_GROUPS = os.getenv(
    'ASSIGNMENT_GROUPS',
    '1b2ef6261bb1509047e87449cc4bcbd6,4be64233db70abc4c03cf7951d9619f6,526567a11bdb67c0e13b7510cd4bcb1c,5a40da91db595c58bf9e182813961982,686e7fe34fc916c4cac0495d0210c704,687011100f18fe80b93d5d78a1050e11,98d5bd3b1b2e23444dddda83cd4bcb5e,a17be2a2db19a70c16795887dc961902,be94dfae4fba4600cac0495d0210c763,cc847f96db146b0051dcfb731d9619e6,dcf7fbdedb1d6f0ce9d3f3261d961978'
).split(',')

# Microsoft Teams Webhook
# TEAMS_WEBHOOK_URL = os.getenv('TEAMS_WEBHOOK_URL', '')
# TEAMS_NOTIFICATIONS_ENABLED = os.getenv('TEAMS_NOTIFICATIONS_ENABLED', 'false').lower() == 'true'

# Debug mode
DEBUG_MODE = os.getenv('DEBUG_MODE', 'False').lower() == 'true'
