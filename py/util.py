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
import os
import platform
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

import getSnAccess
import loadConfig

# Try to import win10toast for desktop notifications (Windows only)
try:
    if platform.system() == 'Windows' and not os.getenv('KUBERNETES_SERVICE_HOST'):
        from win10toast import ToastNotifier
        _toast_notifier = ToastNotifier()
        NOTIFICATIONS_ENABLED = True
    else:
        NOTIFICATIONS_ENABLED = False
except ImportError:
    NOTIFICATIONS_ENABLED = False
    _toast_notifier = None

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

# ======================== NOTIFICATION FUNCTIONS ========================

def show_notification(title: str, message: str, duration: int = 10) -> None:
    """Show desktop notification (Windows only, local environment) - DISABLED"""
    # COMMENTED OUT: Desktop notifications disabled for production
    return
    # if not NOTIFICATIONS_ENABLED or not _toast_notifier:
    #     return
    # 
    # try:
    #     # Truncate message if too long
    #     max_length = 200
    #     if len(message) > max_length:
    #         message = message[:max_length] + "..."
    #     
    #     # Show notification in a non-blocking way
    #     import threading
    #     thread = threading.Thread(
    #         target=_toast_notifier.show_toast,
    #         kwargs={
    #             'title': title,
    #             'msg': message,
    #             'duration': duration,
    #             'threaded': True,
    #             'icon_path': None
    #         }
    #     )
    #     thread.daemon = True
    #     thread.start()
    #     logger.debug(f"Desktop notification shown: {title}")
    # except Exception as e:
    #     logger.debug(f"Failed to show desktop notification: {e}")

def send_teams_notification(title: str, message: str, item_link: str = None, color: str = "FF6B35") -> bool:
    """Send notification to Microsoft Teams via webhook - DISABLED"""
    # COMMENTED OUT: Teams notifications disabled for production
    logger.debug("Teams notifications are disabled")
    return False
    # if not getattr(loadConfig, 'TEAMS_NOTIFICATIONS_ENABLED', False):
    #     logger.debug("Teams notifications are disabled")
    #     return False
    # 
    # webhook_url = getattr(loadConfig, 'TEAMS_WEBHOOK_URL', '')
    # if not webhook_url:
    #     logger.warning("Teams webhook URL not configured")
    #     return False
    # 
    # try:
    #     # Build adaptive card for Teams
    #     card = {
    #         "@type": "MessageCard",
    #         "@context": "https://schema.org/extensions",
    #         "themeColor": color,
    #         "summary": title,
    #         "sections": [
    #             {
    #                 "activityTitle": title,
    #                 "activitySubtitle": "ServiceNow Escalation Alert",
    #                 "activityImage": "https://www.servicenow.com/content/dam/servicenow-assets/public/en-us/doc-type/resource-center/analyst-report/servicenow-logo.png",
    #                 "facts": [
    #                     {
    #                         "name": "Status",
    #                         "value": "Overdue - Action Required"
    #                     },
    #                     {
    #                         "name": "Time",
    #                         "value": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    #                     }
    #                 ],
    #                 "text": message
    #             }
    #         ]
    #     }
    #     
    #     # Add action button if link provided
    #     if item_link:
    #         card["potentialAction"] = [
    #             {
    #                 "@type": "OpenUri",
    #                 "name": "View in ServiceNow",
    #                 "targets": [
    #                     {
    #                         "os": "default",
    #                         "uri": item_link
    #                     }
    #                 ]
    #             }
    #         ]
    #     
    #     # Send to Teams
    #     response = requests.post(webhook_url, json=card, timeout=10)
    #     
    #     if response.status_code == 200:
    #         logger.info(f"Teams notification sent successfully: {title}")
    #         return True
    #     else:
    #         logger.error(f"Failed to send Teams notification: {response.status_code} - {response.text}")
    #         return False
    # 
    # except Exception as e:
    #     logger.error(f"Error sending Teams notification: {e}")
    #     return False

# ======================== CACHE CONFIGURATION ========================

CACHE_DIR = Path(__file__).parent / 'cache'
CACHE_DIR.mkdir(exist_ok=True)
CACHE_TTL = int(getattr(loadConfig, 'CACHE_TTL', 86400))  # 24 hours default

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
    """Fetch all reportees under a manager using optimized batch query"""
    logger.debug(f"Fetching all reportees for manager sys_id: {manager_sys_id}")
    
    # Step 1: Get the manager's details to find their CUID
    manager = get_user_by_sys_id(client, manager_sys_id)
    if not manager:
        logger.error(f"Manager not found with sys_id: {manager_sys_id}")
        return
    
    manager_cuid = manager.get('u_cuid', '').upper()
    logger.info(f"Fetching all reportees under {manager.get('name')} (CUID: {manager_cuid})")
    
    # Step 2: Build a query to get ALL active users in paginated API calls
    # This gets all users who might be in the reporting chain
    endpoint = "api/now/table/sys_user"
    
    # Use pagination to get ALL active users with their manager info
    all_users = []
    offset = 0
    page_size = 10000
    
    logger.info("Fetching all active users with managers (paginated API calls)...")
    start_time = datetime.now()
    
    while True:
        query_params = {
            'sysparm_query': 'active=true^managerISNOTEMPTY',
            'sysparm_limit': str(page_size),
            'sysparm_offset': str(offset),
            'sysparm_fields': 'sys_id,email,u_cuid,name,title,manager'
        }
        
        try:
            response = client.call_api(endpoint, query_params=query_params)
            page_users = response.get('result', [])
            
            if not page_users:
                break  # No more users to fetch
            
            all_users.extend(page_users)
            logger.info(f"  Fetched page {offset//page_size + 1}: {len(page_users)} users (total so far: {len(all_users)})")
            
            if len(page_users) < page_size:
                break  # Last page
            
            offset += page_size
            
        except Exception as e:
            logger.error(f"Error fetching page at offset {offset}: {e}")
            break
    
    elapsed = (datetime.now() - start_time).total_seconds()
    logger.info(f"Fetched {len(all_users)} total users in {elapsed:.2f} seconds")
    
    # DEBUG: Check if specific known direct reports are in the fetched data
    known_reportees = ['AB90389', 'AC31968', 'SRSRIRA', 'AB75550', 'AA15511', 'AD62961', 'AD48227']
    found_cuids = {user.get('u_cuid'): user.get('name') for user in all_users if user.get('u_cuid') in known_reportees}
    logger.debug(f"DEBUG: Found {len(found_cuids)} of {len(known_reportees)} known RUDUPA reportees in fetched data:")
    for cuid, name in found_cuids.items():
        logger.info(f"  - {cuid}: {name}")
    
    try:
        
        # Step 3: Build an in-memory hierarchy map
        # Create a dict: manager_sys_id -> [list of direct reportees]
        hierarchy_map = {}
        user_map = {}  # sys_id -> user object for quick lookup
        
        # Track how many users have RUDUPA as manager
        rudupa_count = 0
        
        for user in all_users:
            sys_id = user.get('sys_id')
            user_map[sys_id] = user
            
            manager_ref = user.get('manager')
            if manager_ref:
                # Handle both string and dict formats for manager field
                if isinstance(manager_ref, dict):
                    mgr_sys_id = manager_ref.get('value')
                elif isinstance(manager_ref, str):
                    mgr_sys_id = manager_ref
                else:
                    mgr_sys_id = extract_sys_id(manager_ref)
                
                if mgr_sys_id:
                    if mgr_sys_id not in hierarchy_map:
                        hierarchy_map[mgr_sys_id] = []
                    hierarchy_map[mgr_sys_id].append(user)
                    
                    # DEBUG: Track RUDUPA reportees
                    if mgr_sys_id == manager_sys_id:
                        rudupa_count += 1
                        if rudupa_count <= 12:  # Show first 12
                            logger.debug(f"  Found reportee for target manager: {user.get('name')} (CUID: {user.get('u_cuid')})")
                else:
                    logger.debug(f"Could not extract manager sys_id for user {user.get('name')}: {manager_ref}")
        
        logger.debug(f"DEBUG: Total users with target manager sys_id {manager_sys_id}: {rudupa_count}")
        
        logger.info(f"Built hierarchy map with {len(hierarchy_map)} managers")
        
        # DEBUG: Check direct reports for the target manager
        direct_reports = hierarchy_map.get(manager_sys_id, [])
        logger.debug(f"DEBUG: Direct reports for {manager.get('name')} (sys_id: {manager_sys_id}): {len(direct_reports)}")
        if direct_reports:
            for dr in direct_reports[:5]:  # Show first 5
                logger.debug(f"  - {dr.get('name')} (CUID: {dr.get('u_cuid')}, sys_id: {dr.get('sys_id')})")
        
        # DEBUG: Sample the hierarchy map to see structure
        logger.debug(f"Sample hierarchy_map entries (first 3 managers):")
        for idx, (mgr_id, reports) in enumerate(list(hierarchy_map.items())[:3]):
            logger.debug(f"  Manager sys_id: {mgr_id} -> {len(reports)} direct reports")
        
        # Step 4: Recursively traverse the hierarchy starting from manager_sys_id
        def traverse_reportees(current_manager_sys_id: str, level: int = 0):
            """Recursively add all reportees under a manager"""
            direct_reportees = hierarchy_map.get(current_manager_sys_id, [])
            
            if level == 0:
                logger.info(f"Starting traversal from sys_id: {current_manager_sys_id}, found {len(direct_reportees)} direct reports")
            
            for reportee in direct_reportees:
                add_to_email_list(email_list, reportee)
                reportee_sys_id = reportee.get('sys_id')
                # Recurse for this reportee's own reportees
                traverse_reportees(reportee_sys_id, level + 1)
        
        # Start traversal
        traverse_start = datetime.now()
        traverse_reportees(manager_sys_id)
        traverse_elapsed = (datetime.now() - traverse_start).total_seconds()
        logger.info(f"Hierarchy traversal completed in {traverse_elapsed:.2f} seconds")
        
        # Log detailed results
        logger.info(f"="*80)
        logger.info(f"HIERARCHY RESULTS FOR {manager.get('name')} (CUID: {manager_cuid})")
        logger.info(f"="*80)
        logger.info(f"Total users found in hierarchy: {len(email_list)}")
        logger.debug(f"\nList of all CUIDs found:")
        
        # Sort CUIDs for better readability
        sorted_cuids = sorted(email_list.values())
        for idx, cuid in enumerate(sorted_cuids, 1):
            # Find the email for this CUID
            email = [email for email, c in email_list.items() if c == cuid][0]
            # Find the user name from the user_map
            user_obj = next((u for u in all_users if u.get('u_cuid') == cuid), None)
            user_name = user_obj.get('name', 'Unknown') if user_obj else 'Unknown'
            logger.info(f"  {idx:3d}. {cuid:10s} - {user_name:30s} - {email}")
        
        logger.info(f"\n" + "="*80)
        logger.info(f"SUMMARY: {len(email_list)} unique users under {manager.get('name')} (CUID: {manager_cuid})")
        logger.info(f"="*80)
        
    except Exception as e:
        logger.error(f"Error fetching reportees for manager {manager_sys_id}: {e}")
        # Fallback to old recursive method if batch query fails
        logger.warning("Falling back to recursive API calls...")
        fetch_all_reportees_recursive(client, manager_sys_id, email_list)

def fetch_all_reportees_recursive(client: getSnAccess.ServiceNowClient, 
                                   manager_sys_id: str, 
                                   email_list: Dict[str, str]) -> None:
    """LEGACY: Recursively fetch all reportees under a manager (one API call per level)"""
    logger.debug(f"[RECURSIVE] Fetching reportees for manager sys_id: {manager_sys_id}")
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
            fetch_all_reportees_recursive(client, reportee.get('sys_id'), email_list)
    except Exception as e:
        logger.error(f"Error fetching reportees for manager {manager_sys_id}: {e}")

def email_cc_list(client: getSnAccess.ServiceNowClient, 
                  user: Dict, 
                  email_list: Dict[str, str]) -> None:
    """Traverse up the management chain and add all managers to email_list until reaching RUDUPA (excluded from CC)"""
    current_user = user
    
    while current_user.get('manager'):
        manager_sys_id = extract_sys_id(current_user.get('manager'))
        manager = get_user_by_sys_id(client, manager_sys_id)
        
        if not manager:
            break
        
        # Check if manager is RUDUPA - if so, stop WITHOUT adding them to CC list
        manager_cuid = manager.get('u_cuid', '').upper()
        
        if manager_cuid == 'RUDUPA':
            logger.debug(f"Reached RUDUPA: {manager.get('name')} - stopping CC chain (not including RUDUPA)")
            break
        
        # Add the manager to the list
        add_to_email_list(email_list, manager, "Added Manager")
        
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
        
        logger.debug(f"Email sent successfully via SMTP to: {msg['To']}")
        if cc_emails:
            logger.debug(f"CC: {msg['Cc']}")
        
        # COMMENTED OUT: Desktop notification disabled
        # show_notification(
        #     title="📧 Email Sent - SN Escalation",
        #     message=f"To: {msg['To'][:50]}...\nSubject: {subject[:80]}"
        # )
        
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
        
        # COMMENTED OUT: Desktop notification disabled
        # show_notification(
        #     title="📧 Email Ready - SN Escalation",
        #     message=f"To: {mail.To[:50]}...\nSubject: {subject[:80]}"
        # )
        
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
    """
    Get email list for all reportees under the target CUID (with caching)
    
    PERFORMANCE OPTIMIZATION:
    - Uses batch API call to fetch ALL users in one request (~2-5 seconds)
    - Builds hierarchy in-memory instead of recursive API calls
    - Previous method: ~10 minutes for 247 users (one API call per user level)
    - Optimized method: ~5-10 seconds for 247 users (single batch API call)
    - Results are cached for 24 hours (configurable via CACHE_TTL)
    
    Args:
        target_cuid: The CUID of the manager whose reportees to fetch
    
    Returns:
        Dictionary mapping CUIDs to email addresses for all reportees
    """
    logger.info(f"Getting email list for CUID: {target_cuid}")
    
    # Try cache first
    cache_key = f"hierarchy_{target_cuid}"
    cached_data = get_from_cache(cache_key)
    if cached_data:
        logger.info(f"Using cached hierarchy for CUID: {target_cuid} ({len(cached_data)} emails)")
        return cached_data
    
    email_list = {}
    start_time = datetime.now()
    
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
    
    elapsed_time = (datetime.now() - start_time).total_seconds()
    logger.info(f"\n" + "#"*80)
    logger.info(f"GETEMAILLIST SUMMARY")
    logger.info(f"#"*80)
    logger.info(f"Target CUID: {target_cuid}")
    logger.info(f"Total emails fetched: {len(email_list)}")
    logger.info(f"Total time taken: {elapsed_time:.2f} seconds")
    logger.info(f"Performance: {len(email_list)/elapsed_time:.1f} users/second")
    logger.info(f"Cache saved with key: {cache_key}")
    logger.info(f"#"*80 + "\n")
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
        # Get email for CUID ad30994
        notification_user = get_user_by_cuid(client, 'ad30994')
        if notification_user and notification_user.get('email'):
            to_email = notification_user.get('email')
            logger.info(f"*****Sending no-overdue-requests notification *****")
            send_email(
                to_emails=to_email,
                subject=subject,
                body=body
            )
            logger.info("*****No-overdue-requests notification sent successfully*****")
        else:
            logger.info(f"No overdue change requests found. Notification email skipped (CUID ad30994 not found).")
    except Exception as e:
        logger.error(f"Failed to send no-overdue-requests notification: {e}")

def getChangeRequests(cuids: str, query_params: Optional[Dict] = None, triggering_cuid: Optional[str] = None) -> Dict:
    """Fetch and process overdue change requests for the given CUIDs"""
    logger.info(f"Fetching change requests for CUIDs: {cuids}")
    
    endpoint = "api/now/table/change_request"
    
    # Query for active scheduled change requests (normal operation):
    query = f"active=true^state=2^u_requester.u_cuidIN{cuids}^approvalINrequested,approved"
    
    # For testing with completed change requests, use:
    # query = f"u_requester.u_cuidIN{cuids}^active=false^state=11"
    
    if query_params is None:
        query_params = {}
    
    query_params.update({
        'sysparm_limit': '10',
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
        
        # Get ab73969's hierarchy for Teams notifications
        # ab73969_hierarchy = getEmaillist('ab73969') if getattr(loadConfig, 'TEAMS_NOTIFICATIONS_ENABLED', False) else {}
        # ab73969_cuids = {cuid.upper() for cuid in ab73969_hierarchy.values()} if ab73969_hierarchy else set()
        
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
            
            # Send Teams notification only if requester is in ab73969's hierarchy
            # requester_cuid = cr_data.get('requester_cuid', '').upper()
            # if requester_cuid and requester_cuid in ab73969_cuids:
            #     cr_link = f"{base_url}/change_request.do?sys_id={cr_data['sys_id']}" if cr_data['sys_id'] else None
            #     send_teams_notification(
            #         title=f"🚨 Change Request {cr_data['number']} Overdue",
            #         message=f"Requester: {cr_data['requester_name']} ({requester_cuid})\nDescription: {cr_data['short_description'][:100]}...",
            #         item_link=cr_link,
            #         color="FF6B35"
            #     )
            #     logger.info(f"Teams notification sent for CR {cr_data['number']} (requester in ab73969 hierarchy)")
            # else:
            #     logger.debug(f"Skipping Teams notification for CR {cr_data['number']} (requester not in ab73969 hierarchy)")
            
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
