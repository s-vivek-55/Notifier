"""
ServiceNow Notifier Utility Module
Handles fetching overdue change requests, incidents, and tasks from ServiceNow
and sends email notifications to relevant stakeholders.
"""

import requests
import smtplib
import logging
import json
import pickle
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

import getSnAccess
import loadConfig

# ======================== LOGGING CONFIGURATION ========================

LOG_DIR = Path(__file__).parent / 'logs'
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / f'notifier_{datetime.now().strftime("%Y%m%d")}.log'

logging.basicConfig(
    level=logging.DEBUG if getattr(loadConfig, 'DEBUG_MODE', False) else logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# ======================== CACHE CONFIGURATION ========================

CACHE_DIR = Path(__file__).parent / 'cache'
CACHE_DIR.mkdir(exist_ok=True)
CACHE_TTL = int(getattr(loadConfig, 'CACHE_TTL', 14400))  # 4 hours default

def get_cache_path(cache_key: str) -> Path:
    """Get the file path for a cache key"""
    return CACHE_DIR / f"{cache_key}.cache"

def is_cache_valid(cache_path: Path) -> bool:
    """Check if cache file exists and is still valid (not expired)"""
    if not cache_path.exists():
        return False
    
    # Check if cache is older than TTL
    cache_age = datetime.now() - datetime.fromtimestamp(cache_path.stat().st_mtime)
    is_valid = cache_age.total_seconds() < CACHE_TTL
    
    if not is_valid:
        logger.debug(f"Cache expired: {cache_path.name} (age: {cache_age})")
    
    return is_valid

def get_from_cache(cache_key: str) -> Optional[Any]:
    """Retrieve data from cache if valid"""
    cache_path = get_cache_path(cache_key)
    
    if not is_cache_valid(cache_path):
        return None
    
    try:
        with open(cache_path, 'rb') as f:
            data = pickle.load(f)
        logger.debug(f"Cache hit: {cache_key}")
        return data
    except Exception as e:
        logger.error(f"Error reading cache {cache_key}: {e}")
        return None

def save_to_cache(cache_key: str, data: Any) -> None:
    """Save data to cache"""
    cache_path = get_cache_path(cache_key)
    
    try:
        with open(cache_path, 'wb') as f:
            pickle.dump(data, f)
        logger.debug(f"Cache saved: {cache_key}")
    except Exception as e:
        logger.error(f"Error saving cache {cache_key}: {e}")

def clear_cache(cache_key: Optional[str] = None) -> None:
    """Clear cache - specific key or all caches"""
    if cache_key:
        cache_path = get_cache_path(cache_key)
        if cache_path.exists():
            cache_path.unlink()
            logger.info(f"Cache cleared: {cache_key}")
    else:
        for cache_file in CACHE_DIR.glob("*.cache"):
            cache_file.unlink()
        logger.info("All caches cleared")

# ======================== GLOBAL VARIABLES ========================

_sn_client = None  # ServiceNow client singleton for token reuse

# ======================== SERVICENOW CLIENT ========================

def create_sn_client() -> getSnAccess.ServiceNowClient:
    """Create and return a ServiceNow client instance (reuses existing instance for token efficiency)"""
    global _sn_client
    if _sn_client is None:
        logger.info("Creating new ServiceNow client instance")
        _sn_client = getSnAccess.ServiceNowClient(
            tenant_id=loadConfig.TENANT_ID,
            client_id=loadConfig.CLIENT_ID,
            client_secret=loadConfig.CLIENT_SECRET,
            resource_url=loadConfig.BASE_URL
        )
    return _sn_client

# ======================== SERVICENOW USER QUERIES ========================

def get_user_by_cuid(client: getSnAccess.ServiceNowClient, 
                     cuid: str, 
                     fields: str = 'sys_id,email,u_cuid,name,title,manager') -> Optional[Dict]:
    """Fetch a user by CUID from ServiceNow"""
    logger.debug(f"Fetching user by CUID: {cuid}")
    endpoint = "api/now/table/sys_user"
    query_params = {
        'sysparm_query': f"active=true^u_cuid={cuid}",
        'sysparm_limit': '1',
        'sysparm_fields': fields
    }
    
    try:
        response = client.call_api(endpoint, query_params=query_params)
        results = response.get('result', [])
        if results:
            logger.debug(f"Found user: {results[0].get('name')} ({cuid})")
            return results[0]
        logger.warning(f"No user found with CUID: {cuid}")
        return None
    except Exception as e:
        logger.error(f"Error fetching user by CUID {cuid}: {e}")
        return None

def get_user_by_sys_id(client: getSnAccess.ServiceNowClient, 
                       sys_id: str, 
                       fields: str = 'sys_id,email,u_cuid,name,title,manager') -> Optional[Dict]:
    """Fetch a user by sys_id from ServiceNow (with caching)"""
    # Try cache first
    cache_key = f"user_sys_id_{sys_id}"
    cached_data = get_from_cache(cache_key)
    if cached_data:
        return cached_data
    
    logger.debug(f"Fetching user by sys_id: {sys_id}")
    endpoint = "api/now/table/sys_user"
    query_params = {
        'sysparm_query': f"sys_id={sys_id}",
        'sysparm_limit': '1',
        'sysparm_fields': fields
    }
    
    try:
        response = client.call_api(endpoint, query_params=query_params)
        results = response.get('result', [])
        if results:
            logger.debug(f"Found user by sys_id: {results[0].get('name')}")
            user_data = results[0]
            save_to_cache(cache_key, user_data)
            return user_data
        logger.warning(f"No user found with sys_id: {sys_id}")
        return None
    except Exception as e:
        logger.error(f"Error fetching user by sys_id {sys_id}: {e}")
        return None

def get_user_by_name(client: getSnAccess.ServiceNowClient, 
                     name: str, 
                     fields: str = 'sys_id,email,u_cuid,name,title,manager') -> Optional[Dict]:
    """Fetch a user by name from ServiceNow (with caching)"""
    # Try cache first
    cache_key = f"user_name_{name.replace(' ', '_')}"
    cached_data = get_from_cache(cache_key)
    if cached_data:
        return cached_data
    
    logger.debug(f"Fetching user by name: {name}")
    endpoint = "api/now/table/sys_user"
    query_params = {
        'sysparm_query': f"active=true^name={name}",
        'sysparm_limit': '1',
        'sysparm_fields': fields
    }
    
    try:
        response = client.call_api(endpoint, query_params=query_params)
        results = response.get('result', [])
        if results:
            logger.debug(f"Found user: {results[0].get('name')} (CUID: {results[0].get('u_cuid')})")
            user_data = results[0]
            save_to_cache(cache_key, user_data)
            return user_data
        logger.warning(f"No user found with name: {name}")
        return None
    except Exception as e:
        logger.error(f"Error fetching user by name {name}: {e}")
        return None

# ======================== GROUP QUERIES ========================

def get_group_members_by_sys_id(client: getSnAccess.ServiceNowClient, 
                                 group_sys_id: str) -> List[Dict]:
    """Fetch all active members of a group by group sys_id"""
    logger.debug(f"Fetching group members for sys_id: {group_sys_id}")
    endpoint = "api/now/table/sys_user_grmember"
    query_params = {
        'sysparm_query': f'group={group_sys_id}^user.active=true',
        'sysparm_fields': 'user.name,user.email,user.u_cuid,user.sys_id',
        'sysparm_display_value': 'false'
    }
    
    try:
        response = client.call_api(endpoint, query_params=query_params)
        members = response.get('result', [])
        logger.debug(f"Fetched {len(members)} raw members for group {group_sys_id}")
        
        member_list = [
            {
                'email': member.get('user.email'),
                'name': member.get('user.name'),
                'u_cuid': member.get('user.u_cuid'),
                'sys_id': member.get('user.sys_id')
            }
            for member in members
        ]
        
        logger.info(f"Total valid members with emails: {len(member_list)}")
        return member_list
    except Exception as e:
        logger.error(f"Error fetching group members for {group_sys_id}: {e}")
        return []

def get_group_name_by_sys_id(client: getSnAccess.ServiceNowClient, 
                               group_sys_id: str) -> Optional[str]:
    """Get the group name by sys_id"""
    logger.debug(f"Fetching group name for sys_id: {group_sys_id}")
    endpoint = "api/now/table/sys_user_group"
    query_params = {
        'sysparm_query': f'sys_id={group_sys_id}',
        'sysparm_limit': '1',
        'sysparm_fields': 'name,sys_id'
    }
    
    try:
        response = client.call_api(endpoint, query_params=query_params)
        results = response.get('result', [])
        if results:
            group_name = results[0].get('name')
            logger.debug(f"Found group name: {group_name}")
            return group_name
        return None
    except Exception as e:
        logger.error(f"Error fetching group name for {group_sys_id}: {e}")
        return None

# ======================== HELPER FUNCTIONS ========================

def extract_sys_id(reference: Any) -> Optional[str]:
    """Extract sys_id from a manager/user reference"""
    if isinstance(reference, dict):
        return reference.get('value')
    return reference

def extract_value_from_field(field: Any, key: str = 'display_value') -> Any:
    """Extract value from ServiceNow field (handles both dict and string formats)"""
    if isinstance(field, dict):
        return field.get(key) or field.get('value')
    return field

def add_to_email_list(email_list: Dict[str, str], user: Dict, label: str = "Added") -> bool:
    """Add a user's email and cuid to the email list"""
    email = user.get('email')
    cuid = user.get('u_cuid')
    if email and cuid:
        email_list[email] = cuid
        logger.debug(f"{label}: {user.get('name')} ({cuid}) - {email}")
        return True
    return False

def get_cuid_from_link(link: str) -> Optional[str]:
    """Extracts CUID from a direct ServiceNow user link"""
    try:
        client = create_sn_client()
        token = client.get_token()
        r = requests.get(link, headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
        if r.status_code == 200:
            return r.json().get('result', {}).get('u_cuid')
        return None
    except Exception as e:
        logger.error(f"Error extracting CUID from link {link}: {e}")
        return None

# ======================== DATE/TIME UTILITIES ========================

def parse_sn_datetime(date_str: Any) -> Optional[datetime]:
    """Parse ServiceNow datetime string (handles dict and string formats)"""
    try:
        # Handle dict format from sysparm_display_value='all'
        if isinstance(date_str, dict):
            date_str = date_str.get('value') or date_str.get('display_value')
        
        if not date_str:
            return None
        
        # Parse datetime string
        if 'T' in date_str:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        else:
            return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
    except Exception as e:
        logger.error(f"Error parsing date '{date_str}': {e}")
        return None

def is_overdue_by_one_hour(end_date_str: Any) -> bool:
    """Check if the end_date is overdue by at least 1 hour"""
    end_date = parse_sn_datetime(end_date_str)
    if not end_date:
        return False
    
    overdue_threshold = end_date + timedelta(hours=1)
    current_time = datetime.now()
    
    return current_time >= overdue_threshold

def is_overdue_by_hours(opened_date_str: Any, hours: int = 4) -> bool:
    """Check if the opened date is overdue by specified hours"""
    opened_date = parse_sn_datetime(opened_date_str)
    if not opened_date:
        return False
    
    overdue_threshold = opened_date + timedelta(hours=hours)
    current_time = datetime.now()
    
    return current_time >= overdue_threshold

# ======================== MANAGEMENT CHAIN FUNCTIONS ========================

def get_immediate_manager(client: getSnAccess.ServiceNowClient, user: Dict) -> Optional[Dict]:
    """Get only the immediate manager of a user"""
    if not user.get('manager'):
        return None
    
    manager_sys_id = extract_sys_id(user.get('manager'))
    if not manager_sys_id:
        return None
    
    return get_user_by_sys_id(client, manager_sys_id)

def fetch_all_reportees(client: getSnAccess.ServiceNowClient, 
                        manager_sys_id: str, 
                        email_list: Dict[str, str]) -> None:
    """Recursively fetch all reportees under a manager"""
    logger.debug(f"Fetching reportees for manager sys_id: {manager_sys_id}")
    endpoint = "api/now/table/sys_user"
    
    query_params = {
        'sysparm_query': f"active=true^manager={manager_sys_id}",
        'sysparm_limit': '1000',
        'sysparm_fields': 'sys_id,email,u_cuid,name,title,manager'
    }
    
    try:
        response = client.call_api(endpoint, query_params=query_params)
        reportees = response.get('result', [])
        
        for reportee in reportees:
            add_to_email_list(email_list, reportee)
            fetch_all_reportees(client, reportee.get('sys_id'), email_list)
    except Exception as e:
        logger.error(f"Error fetching reportees for manager {manager_sys_id}: {e}")

def email_cc_list(client: getSnAccess.ServiceNowClient, 
                  user: Dict, 
                  email_list: Dict[str, str]) -> None:
    """Traverse up the management chain and add all managers to email_list until reaching DIRECTOR with CUID SRSRIRA"""
    current_user = user
    
    while current_user.get('manager'):
        manager_sys_id = extract_sys_id(current_user.get('manager'))
        manager = get_user_by_sys_id(client, manager_sys_id)
        
        if not manager:
            break
        
        # Add the manager to the list
        add_to_email_list(email_list, manager, "Added Manager")
        
        # Check if manager has title 'DIRECTOR' and CUID is 'SRSRIRA' - if so, stop after adding
        manager_title = manager.get('title', '').upper()
        manager_cuid = manager.get('u_cuid', '').upper()
        
        if 'DIRECTOR' in manager_title and manager_cuid == 'SRSRIRA':
            logger.debug(f"Reached DIRECTOR SRSRIRA: {manager.get('name')} - stopping CC chain")
            break
        
        current_user = manager

# ======================== EMAIL FUNCTIONS ========================

def create_html_table_email(title: str, 
                            warning_message: str, 
                            headers: List[str], 
                            rows: List[List[str]], 
                            action_link: str) -> str:
    """Create HTML email body with table format"""
    header_html = ''.join([f'<th>{h}</th>' for h in headers])
    rows_html = ''.join([
        f"<tr>{''.join([f'<td>{cell}</td>' for cell in row])}</tr>"
        for row in rows
    ])
    
    return f"""<html>
<head>
    <style>
        table {{ border-collapse: collapse; width: 100%; font-family: Arial, sans-serif; }}
        th {{ background-color: #d9534f; color: white; padding: 12px; text-align: left; border: 1px solid #ddd; }}
        td {{ padding: 10px; border: 1px solid #ddd; }}
        a {{ color: #0066cc; text-decoration: none; font-weight: bold; }}
        a:hover {{ text-decoration: underline; }}
        h2 {{ color: #d9534f; }}
        .warning {{ color: #d9534f; font-weight: bold; }}
        .footer {{ margin-top: 30px; padding-top: 20px; border-top: 2px solid #00A3E0; font-family: Arial, sans-serif; }}
        .footer-regards {{ font-size: 14px; color: #333; margin: 0 0 2px 0; }}
        .footer-table {{ width: 100%; border: none; border-collapse: collapse; }}
        .footer-table td {{ border: none; padding: 0; }}
        .footer-app {{ font-size: 16px; font-weight: bold; color: #00A3E0; }}
        .footer-credit {{ font-size: 10px; color: #999; font-style: italic; text-align: right; }}
    </style>
</head>
<body>
    <h2>⚠️ {title}</h2>
    <p class="warning">{warning_message}</p>
    <table>
        <tr>{header_html}</tr>
        {rows_html}
    </table>
    <br>
    <p>Please review and take necessary action as soon as possible.</p>
    <p><a href="{action_link}" target="_blank">Click here to open the item</a></p>
    
    <div class="footer">
        <p class="footer-regards">Regards,</p>
        <table class="footer-table">
            <tr>
                <td class="footer-app">ServiceNow Escalation</td>
                <td class="footer-credit">Created by <span style="font-style: italic;color: #00A3E0;">S Vivek</span></td>
            </tr>
        </table>
    </div>
</body>
</html>"""


def send_email_notification(to_emails: Any, 
                            subject: str, 
                            body: str, 
                            from_email: Optional[str] = None, 
                            smtp_server: Optional[str] = None, 
                            smtp_port: Optional[int] = None, 
                            smtp_user: Optional[str] = None, 
                            smtp_password: Optional[str] = None, 
                            cc_emails: Optional[Any] = None, 
                            high_importance: bool = False) -> bool:
    """Send email notification via SMTP"""
    try:
        # Use config values if not provided
        from_email = from_email or getattr(loadConfig, 'EMAIL_FROM', 'noreply@example.com')
        smtp_server = smtp_server or getattr(loadConfig, 'SMTP_SERVER', 'smtp.gmail.com')
        smtp_port = smtp_port or int(getattr(loadConfig, 'SMTP_PORT', 587))
        smtp_user = smtp_user or getattr(loadConfig, 'SMTP_USER', None)
        smtp_password = smtp_password or getattr(loadConfig, 'SMTP_PASSWORD', None)
        
        # Create message
        msg = MIMEMultipart('related')
        msg['From'] = from_email
        msg['To'] = ', '.join(to_emails) if isinstance(to_emails, list) else to_emails
        msg['Subject'] = subject
        
        # Add high importance flag
        if high_importance:
            msg['X-Priority'] = '1'
            msg['X-MSMail-Priority'] = 'High'
            msg['Importance'] = 'High'
        
        # Add CC if provided
        if cc_emails:
            msg['Cc'] = ', '.join(cc_emails) if isinstance(cc_emails, list) else cc_emails
        
        # Attach HTML body
        msg.attach(MIMEText(body, 'html'))
        
        # Attach logo image
        logo_path = Path(__file__).parent / 'lumen.png'
        if logo_path.exists():
            with open(logo_path, 'rb') as img_file:
                img = MIMEImage(img_file.read())
                img.add_header('Content-ID', '<lumen_logo>')
                img.add_header('Content-Disposition', 'inline', filename='lumen.png')
                msg.attach(img)
        else:
            logger.warning(f"Logo file not found: {logo_path}")
        
        # Combine To and CC for sending
        all_recipients = to_emails if isinstance(to_emails, list) else [to_emails]
        if cc_emails:
            if isinstance(cc_emails, list):
                all_recipients.extend(cc_emails)
            else:
                all_recipients.append(cc_emails)
        
        # Send email
        with smtplib.SMTP(smtp_server, smtp_port, timeout=60) as server:
            # Only use STARTTLS for port 587 (submission port)
            if smtp_port == 587:
                server.starttls()
            if smtp_user and smtp_password:
                server.login(smtp_user, smtp_password)
            server.sendmail(from_email, all_recipients, msg.as_string())
        
        logger.info(f"Email sent successfully via SMTP to: {msg['To']}")
        if cc_emails:
            logger.debug(f"CC: {msg['Cc']}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email via SMTP: {e}")
        return False

def send_email_via_outlook(to_emails: Any, 
                           subject: str, 
                           body: str, 
                           cc_emails: Optional[Any] = None, 
                           attachments: Optional[Any] = None, 
                           high_importance: bool = False) -> bool:
    """Send email notification via Outlook COM interface"""
    try:
        import win32com.client
        
        # Create Outlook application object
        outlook = win32com.client.Dispatch('Outlook.Application')
        mail = outlook.CreateItem(0)  # 0: olMailItem
        
        # Set email properties
        if isinstance(to_emails, list):
            mail.To = '; '.join(to_emails)
        else:
            mail.To = to_emails
        
        if cc_emails:
            if isinstance(cc_emails, list):
                mail.CC = '; '.join(cc_emails)
            else:
                mail.CC = cc_emails
        
        mail.Subject = subject
        mail.HTMLBody = body
        
        # Set high importance if requested
        if high_importance:
            mail.Importance = 2  # 0=Low, 1=Normal, 2=High
        
        # Add attachments if provided
        if attachments:
            if isinstance(attachments, str):
                attachments = [attachments]
            for attachment in attachments:
                mail.Attachments.Add(attachment)
        
        # Display the email for review before sending
        mail.Display()
        
        logger.info(f"Email displayed in Outlook for review - To: {mail.To}")
        if cc_emails:
            logger.debug(f"CC: {mail.CC}")
        return True
    except ImportError:
        logger.error("Failed to send email via Outlook: pywin32 library not installed")
        return False
    except Exception as e:
        logger.error(f"Failed to send email via Outlook: {e}")
        return False

def send_email(to_emails: Any, 
               subject: str, 
               body: str, 
               cc_emails: Optional[Any] = None, 
               high_importance: bool = False) -> bool:
    """Send email using configured method (SMTP or Outlook)"""
    email_method = getattr(loadConfig, 'EMAIL_METHOD', 'smtp').lower()
    
    if email_method == 'outlook':
        return send_email_via_outlook(to_emails, subject, body, cc_emails, high_importance=high_importance)
    else:
        return send_email_notification(to_emails, subject, body, cc_emails=cc_emails, high_importance=high_importance)

# ======================== INCIDENT PROCESSING ========================

def parse_incident_data(incident: Dict) -> Dict:
    """Parse incident data from ServiceNow response"""
    return {
        'number': extract_value_from_field(incident.get('number')),
        'short_description': extract_value_from_field(incident.get('short_description')),
        'priority': extract_value_from_field(incident.get('priority')),
        'opened_at': incident.get('opened_at'),
        'sys_id': extract_value_from_field(incident.get('sys_id'), 'value'),
        'assigned_to_name': extract_value_from_field(incident.get('assigned_to')),
        'assigned_to_cuid': extract_value_from_field(incident.get('assigned_to'), 'u_cuid'),
        'assignment_group_id': extract_value_from_field(incident.get('assignment_group'), 'value')
    }

def process_incident_recipients(client: getSnAccess.ServiceNowClient, 
                                 incident_data: Dict) -> Tuple[List[str], Optional[List[str]]]:
    """Process incident data to get TO and CC email lists"""
    assignment_group_id = incident_data['assignment_group_id']
    assigned_to_cuid = incident_data['assigned_to_cuid']
    inc_number = incident_data['number']
    
    # Get group members
    group_members = get_group_members_by_sys_id(client, assignment_group_id)
    if not group_members:
        logger.warning(f"No group members found for incident {inc_number}")
        return [], None
    
    to_emails = [member['email'] for member in group_members if member.get('email')]
    if not to_emails:
        logger.warning(f"No valid emails found for group members of incident {inc_number}")
        return [], None
    
    logger.info(f"Sending to {len(to_emails)} group members for incident {inc_number}")
    
    # Get CC - immediate manager of assigned_to (if exists and not in group)
    cc_emails = None
    if assigned_to_cuid:
        assigned_user = get_user_by_cuid(client, assigned_to_cuid)
        if assigned_user:
            immediate_manager = get_immediate_manager(client, assigned_user)
            if immediate_manager and immediate_manager.get('email'):
                manager_email = immediate_manager.get('email')
                if manager_email not in to_emails:
                    cc_emails = [manager_email]
                    logger.info(f"Adding immediate manager to CC: {immediate_manager.get('name')}")
                else:
                    logger.debug(f"Manager already in group members, skipping CC")
    
    return to_emails, cc_emails

def create_incident_email_body(incident_data: Dict, assignment_group_name: str, base_url: str) -> str:
    """Create HTML email body for incident notification"""
    inc_number = incident_data['number']
    inc_sys_id = incident_data['sys_id']
    inc_link = f"{base_url}/incident.do?sys_id={inc_sys_id}" if inc_sys_id else "#"
    
    headers = ['Incident', 'Description', 'Priority', 'Opened At', 'Assigned To the group']
    rows = [[
        f'<a href="{inc_link}" target="_blank">{inc_number}</a>',
        incident_data['short_description'],
        incident_data['priority'],
        extract_value_from_field(incident_data['opened_at']),
        assignment_group_name
    ]]
    
    return create_html_table_email(
        title="URGENT: Incident Overdue",
        warning_message="Your assigned incident is overdue by more than 4 hours and requires immediate attention.",
        headers=headers,
        rows=rows,
        action_link=inc_link
    )

# ======================== CHANGE REQUEST PROCESSING ========================

def parse_change_request_data(cr: Dict, client: Optional[getSnAccess.ServiceNowClient] = None) -> Dict:
    """Parse change request data from ServiceNow response"""
    requester_name = extract_value_from_field(cr.get('u_requester'))
    requester_cuid = extract_value_from_field(cr.get('u_requester'), 'u_cuid')
    
    # If requester_cuid is None, fetch it from sys_user table by name
    if not requester_cuid and requester_name and client:
        logger.info(f"requester_cuid is None, fetching CUID for requester: {requester_name}")
        user = get_user_by_name(client, requester_name)
        if user:
            requester_cuid = user.get('u_cuid')
            logger.info(f"Fetched CUID: {requester_cuid} for requester: {requester_name}")
        else:
            logger.warning(f"Could not find CUID for requester: {requester_name}")
    
    return {
        'number': extract_value_from_field(cr.get('number')),
        'short_description': extract_value_from_field(cr.get('short_description')),
        'end_date': cr.get('end_date'),
        'sys_id': extract_value_from_field(cr.get('sys_id'), 'value'),
        'requester_name': requester_name,
        'requester_cuid': requester_cuid,
        'state': extract_value_from_field(cr.get('state'))
    }

def create_change_request_email_body(cr_data: Dict, base_url: str) -> str:
    """Create HTML email body for change request notification"""
    cr_number = cr_data['number']
    cr_sys_id = cr_data['sys_id']
    cr_link = f"{base_url}/change_request.do?sys_id={cr_sys_id}" if cr_sys_id else "#"
    
    headers = ['Change Request', 'Description', 'End Date', 'Requester',' State']
    rows = [[
        f'<a href="{cr_link}" target="_blank">{cr_number}</a>',
        cr_data['short_description'],
        extract_value_from_field(cr_data['end_date']),
        cr_data['requester_name'],
        cr_data['state']
    ]]
    
    return create_html_table_email(
        title="URGENT: Change Request Overdue",
        warning_message="Your change request is overdue by more than 1 hour and requires immediate attention.",
        headers=headers,
        rows=rows,
        action_link=cr_link
    )

# ======================== MAIN QUERY FUNCTIONS ========================

def getEmaillist(target_cuid: str) -> Dict[str, str]:
    """Get email list for all reportees under the target CUID (with caching)"""
    logger.info(f"Getting email list for CUID: {target_cuid}")
    
    # Try cache first
    cache_key = f"hierarchy_{target_cuid}"
    cached_data = get_from_cache(cache_key)
    if cached_data:
        logger.info(f"Using cached hierarchy for CUID: {target_cuid} ({len(cached_data)} emails)")
        return cached_data
    
    email_list = {}
    
    client = create_sn_client()
    target_user = get_user_by_cuid(client, target_cuid)
    
    if not target_user:
        logger.error(f"No user found with CUID: {target_cuid}")
        return email_list

    fetch_all_reportees(client, target_user.get('sys_id'), email_list)
    
    # If no reportees found, add the target user's own email
    if not email_list:
        logger.info(f"No reportees found for {target_user.get('name')}, adding their own email")
        add_to_email_list(email_list, target_user, "Added Target User")
    
    # Save to cache
    save_to_cache(cache_key, email_list)
    logger.info(f"Total emails fetched: {len(email_list)}")
    return email_list

def send_no_change_requests_notification(cuids: str, triggering_cuid: Optional[str] = None) -> None:
    """Send notification email when no overdue change requests are found"""
    logger.info("Sending notification for no overdue change requests")
    
    # Get default CUID and triggering CUID details
    client = create_sn_client()
    default_cuid = getattr(loadConfig, 'DEFAULT_CUID', 'N/A')
    
    # Fetch default CUID user details
    default_user = get_user_by_cuid(client, default_cuid) if default_cuid != 'N/A' else None
    default_name = default_user.get('name', 'Unknown') if default_user else 'Unknown'
    
    # Fetch triggering CUID user details
    triggering_user = get_user_by_cuid(client, triggering_cuid) if triggering_cuid else None
    triggering_name = triggering_user.get('name', 'Unknown') if triggering_user else 'Unknown'
    triggering_cuid_display = f"{triggering_cuid} ({triggering_name})" if triggering_cuid else default_cuid + f" ({default_name})"
    
    subject = "ServiceNow Escalation: No Overdue Change Requests"
    body = f"""<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; }}
        .header {{ color: #00A3E0; font-size: 18px; font-weight: bold; margin-bottom: 10px; }}
        .message {{ font-size: 14px; color: #333; margin-bottom: 20px; }}
        .info-table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
        .info-table th {{ background-color: #00A3E0; color: white; padding: 8px; text-align: left; font-size: 13px; }}
        .info-table td {{ padding: 8px; border-bottom: 1px solid #ddd; font-size: 13px; }}
        .footer {{ margin-top: 30px; padding-top: 20px; border-top: 2px solid #00A3E0; font-family: Arial, sans-serif; }}
        .footer-regards {{ font-size: 14px; color: #333; margin: 0 0 2px 0; }}
        .footer-table {{ width: 100%; border: none; border-collapse: collapse; }}
        .footer-table td {{ border: none; padding: 0; }}
        .footer-app {{ font-size: 16px; font-weight: bold; color: #00A3E0; }}
        .footer-credit {{ font-size: 10px; color: #999; font-style: italic; text-align: right; }}
    </style>
</head>
<body>
    <div class="header">✅ SN-Notifier Status Update</div>
    <div class="message">
        <p>No emails were triggered for GCRs (Global Change Requests) during this run.</p>
        <p>All change requests are either up to date or not overdue by more than 1 hour.</p>
    </div>
    <table class="info-table">
        <tr>
            <th>Parameter</th>
            <th>Value</th>
        </tr>
        <tr>
            <td><strong>Default CUID (Configured)</strong></td>
            <td>{default_cuid} ({default_name})</td>
        </tr>
        <tr>
            <td><strong>Triggering CUID (Executed For)</strong></td>
            <td>{triggering_cuid_display}</td>
        </tr>
    </table>
    <div class="footer">
        <p class="footer-regards">Regards,</p>
        <table class="footer-table">
            <tr>
                <td class="footer-app">ServiceNow Escalation</td>
                <td class="footer-credit">Created by <span style="font-style: italic;color: #00A3E0;">S Vivek</span></td>
            </tr>
        </table>
    </div>
</body>
</html>"""
    
    try:
        # Get email for CUID ad30994, fallback to default if not found
        notification_user = get_user_by_cuid(client, 'ad30994')
        if notification_user and notification_user.get('email'):
            to_email = notification_user.get('email')
            logger.info(f"Sending notification to {notification_user.get('name')} ({to_email})")
        else:
            to_email = 'Sompalli.VivekChowdary@lumen.com'
            logger.warning(f"Could not find email for CUID ad30994, using default: {to_email}")
        
        send_email(
            to_emails=to_email,
            subject=subject,
            body=body
        )
        logger.info("No-overdue-requests notification sent successfully")
    except Exception as e:
        logger.error(f"Failed to send no-overdue-requests notification: {e}")

def getChangeRequests(cuids: str, query_params: Optional[Dict] = None, triggering_cuid: Optional[str] = None) -> Dict:
    """Fetch and process overdue change requests for the given CUIDs"""
    logger.info(f"Fetching change requests for CUIDs: {cuids}")
    
    endpoint = "api/now/table/change_request"
    query = f"active=true^state=2^u_requester.u_cuidIN{cuids}^approvalINrequested,approved"
    # query = f"active=false^state=11^u_requester.u_cuidIN{cuids}^approvalINrequested,approved"
    
    if query_params is None:
        query_params = {}
    
    query_params.update({
        'sysparm_limit': '100',
        'sysparm_query': query,
        'sysparm_display_value': 'true',
        'sysparm_fields': 'number,short_description,state,u_requester,u_requester.u_cuid,sys_id,end_date'
    })
    
    query_string = '&'.join([f"{key}={value}" for key, value in query_params.items()])
    endpoint += f"?{query_string}"
    
    client = create_sn_client()
    response = client.call_api(endpoint)
    change_requests = response.get('result', [])
    
    if not change_requests:
        logger.info(f"No change requests found for CUIDs: {cuids}")
        send_no_change_requests_notification(cuids, triggering_cuid=triggering_cuid)
        return []
    
    logger.info(f"Found {len(change_requests)} change requests and the details are numbered below:")
    
    overdue_requests = []
    not_overdue_requests = []
    
    for cr in change_requests:
        cr_data = parse_change_request_data(cr, client)
        logger.debug(f"Processing CR: {cr_data['number']} - Requester: {cr_data['requester_name']}")
        
        if cr_data['end_date'] and is_overdue_by_one_hour(cr_data['end_date']):
            logger.warning(f"Change Request {cr_data['number']} is overdue by more than 1 hour")
            overdue_requests.append(cr_data)
        else:
            logger.info(f"Change Request {cr_data['number']} is not overdue")
            not_overdue_requests.append(cr_data)
    
    # Send notification if no overdue requests found
    if not overdue_requests:
        logger.info("No overdue change requests found")
        send_no_change_requests_notification(cuids, triggering_cuid=triggering_cuid)
    
    # Send emails for overdue requests
    if overdue_requests:
        base_url = getattr(loadConfig, 'BASE_URL', '').rstrip('/')
        for cr_data in overdue_requests:
            print(f"Preparing email for overdue CR: {cr_data['state']}")
            logger.debug(f"Processing CR for email: {cr_data}")
            requester_user = get_user_by_cuid(client, cr_data['requester_cuid']) if cr_data['requester_cuid'] else None
            logger.debug(f"requester_user: {requester_user}")
            if not requester_user or not requester_user.get('email'):
                logger.warning(f"Skipping email for {cr_data['number']}: No valid email for requester")
                continue
            
            # Get CC emails (managers up to DIRECTOR)
            cc_emails_dict = {}
            email_cc_list(client, requester_user, cc_emails_dict)
            cc_emails = list(cc_emails_dict.keys()) if cc_emails_dict else None
            
            email_body = create_change_request_email_body(cr_data, base_url)
            subject = f"URGENT: Change Request {cr_data['number']} is Overdue"
            
            send_email(
                to_emails=requester_user.get('email'),
                subject=subject,
                body=email_body,
                cc_emails=cc_emails,
                high_importance=True
            )
    
    return response

def getIncidents(query_params: Optional[Dict] = None) -> Dict:
    """Fetch and process overdue incidents for specific assignment groups"""
    logger.info("Fetching incidents for assignment groups")
    
    # Get assignment groups from configuration (can be updated via environment variable)
    assignment_groups = getattr(loadConfig, 'ASSIGNMENT_GROUPS', [])
    if not assignment_groups:
        logger.error("No assignment groups configured. Set ASSIGNMENT_GROUPS in .env file.")
        return []
    
    endpoint = "api/now/table/incident"
    client = create_sn_client()
    
    groups_list = ','.join(assignment_groups)
    query = f"active=true^stateIN1,2,3^priorityIN1,2^assignment_groupIN{groups_list}"
    
    if query_params is None:
        query_params = {}
    
    query_params.update({
        'sysparm_limit': '100',
        'sysparm_query': query,
        'sysparm_display_value': 'all',
        'sysparm_fields': 'number,short_description,priority,assigned_to,assigned_to.u_cuid,assignment_group,sys_id,opened_at,state'
    })
    
    query_string = '&'.join([f"{key}={value}" for key, value in query_params.items()])
    endpoint += f"?{query_string}"
    
    response = client.call_api(endpoint)
    incidents = response.get('result', [])
    
    if not incidents:
        logger.info("No incidents found matching criteria")
        return []
    
    logger.info(f"Found {len(incidents)} incidents matching criteria")
    overdue_incidents = []
    
    for incident in incidents:
        incident_data = parse_incident_data(incident)
        logger.debug(f"Processing incident: {incident_data['number']} - Priority: {incident_data['priority']}")
        
        if incident_data['opened_at'] and is_overdue_by_hours(incident_data['opened_at'], hours=4):
            logger.warning(f"Incident {incident_data['number']} is overdue by more than 4 hours")
            overdue_incidents.append(incident_data)
    
    # Send emails for overdue incidents
    if overdue_incidents:
        base_url = getattr(loadConfig, 'BASE_URL', '').rstrip('/')
        
        for incident_data in overdue_incidents:
            if not incident_data['assignment_group_id']:
                logger.warning(f"Skipping email for {incident_data['number']}: No assignment group found")
                continue
            
            assignment_group_name = get_group_name_by_sys_id(client, incident_data['assignment_group_id'])
            to_emails, cc_emails = process_incident_recipients(client, incident_data)
            
            if not to_emails:
                continue
            
            email_body = create_incident_email_body(incident_data, assignment_group_name, base_url)
            subject = f"URGENT: Incident {incident_data['number']} is Overdue"
            
            send_email(
                to_emails=to_emails,
                subject=subject,
                body=email_body,
                cc_emails=cc_emails,
                high_importance=True
            )
    
    return response

# ======================== TASK PROCESSING ========================

def parse_task_data(task: Dict) -> Dict:
    """Parse task data from ServiceNow response"""
    return {
        'number': extract_value_from_field(task.get('number')),
        'short_description': extract_value_from_field(task.get('short_description')),
        'priority': extract_value_from_field(task.get('priority')),
        'opened_at': task.get('opened_at'),
        'sys_id': extract_value_from_field(task.get('sys_id'), 'value'),
        'assigned_to_name': extract_value_from_field(task.get('assigned_to')),
        'assigned_to_cuid': extract_value_from_field(task.get('assigned_to'), 'u_cuid'),
        'assignment_group_id': extract_value_from_field(task.get('assignment_group'), 'value')
    }

def create_task_email_body(task_data: Dict, assignment_group_name: str, base_url: str) -> str:
    """Create HTML email body for task notification"""
    task_number = task_data['number']
    task_sys_id = task_data['sys_id']
    task_link = f"{base_url}/task.do?sys_id={task_sys_id}" if task_sys_id else "#"
    
    headers = ['Task', 'Description', 'Priority', 'Opened At', 'Assigned To the group']
    rows = [[
        f'<a href="{task_link}" target="_blank">{task_number}</a>',
        task_data['short_description'],
        task_data['priority'],
        extract_value_from_field(task_data['opened_at']),
        assignment_group_name
    ]]
    
    return create_html_table_email(
        title="URGENT: Task Overdue",
        warning_message="Your assigned task is overdue by more than 4 hours and requires immediate attention.",
        headers=headers,
        rows=rows,
        action_link=task_link
    )

def getTasks(query_params: Optional[Dict] = None) -> Dict:
    """Fetch and process overdue tasks for specific assignment groups"""
    logger.info("Fetching tasks for assignment groups")
    
    # Get assignment groups from configuration (can be updated via environment variable)
    assignment_groups = getattr(loadConfig, 'ASSIGNMENT_GROUPS', [])
    if not assignment_groups:
        logger.error("No assignment groups configured. Set ASSIGNMENT_GROUPS in .env file.")
        return []
    
    endpoint = "api/now/table/task"
    client = create_sn_client()
    
    groups_list = ','.join(assignment_groups)
    query = f"active=true^state!=6^state!=7^approval!=cancelled^numberSTARTSWITHTASK^priorityIN7,8,1,2^assignment_groupIN{groups_list}"
    
    if query_params is None:
        query_params = {}
    
    query_params.update({
        'sysparm_limit': '100',
        'sysparm_query': query,
        'sysparm_display_value': 'all',
        'sysparm_fields': 'number,short_description,priority,assigned_to,assigned_to.u_cuid,assignment_group,sys_id,opened_at,state'
    })
    
    query_string = '&'.join([f"{key}={value}" for key, value in query_params.items()])
    endpoint += f"?{query_string}"
    
    response = client.call_api(endpoint)
    tasks = response.get('result', [])
    
    if not tasks:
        logger.info("No tasks found matching criteria")
        return []
    
    logger.info(f"Found {len(tasks)} tasks matching criteria")
    overdue_tasks = []
    
    for task in tasks:
        task_data = parse_task_data(task)
        logger.debug(f"Processing task: {task_data['number']} - Priority: {task_data['priority']}")
        
        if task_data['opened_at'] and is_overdue_by_hours(task_data['opened_at'], hours=4):
            logger.warning(f"Task {task_data['number']} is overdue by more than 4 hours")
            overdue_tasks.append(task_data)
    
    # Send emails for overdue tasks
    if overdue_tasks:
        base_url = getattr(loadConfig, 'BASE_URL', '').rstrip('/')
        
        for task_data in overdue_tasks:
            if not task_data['assignment_group_id']:
                logger.warning(f"Skipping email for {task_data['number']}: No assignment group found")
                continue
            
            assignment_group_name = get_group_name_by_sys_id(client, task_data['assignment_group_id'])
            to_emails, cc_emails = process_incident_recipients(client, task_data)
            
            if not to_emails:
                continue
            
            email_body = create_task_email_body(task_data, assignment_group_name, base_url)
            subject = f"URGENT: Task {task_data['number']} is Overdue"
            
            send_email(
                to_emails=to_emails,
                subject=subject,
                body=email_body,
                cc_emails=cc_emails,
                high_importance=True
            )
    
    return response
