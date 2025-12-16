import requests
import re
from .config import SNOW_INSTANCE, load_secrets, logger
from .snow_utils import get_headers

# ================= DOWNWARD (Run Hierarchy Check) =================
def _fetch_direct_reports_recursive(manager_name, cookie, token, all_distribution_lists, total_users_found):
    """Helper function for recursion"""
    query = f"manager.name={manager_name}^u_division!=NULL^active=true"
    url = f"{SNOW_INSTANCE}/api/now/table/sys_user"
    params = {
        'sysparm_query': query, 
        'sysparm_display_value': 'true', 
        'sysparm_fields': 'name,email,manager,u_cuid,title'
    }

    try:
        response = requests.get(url, headers=get_headers(cookie, token), params=params)

        if response.status_code == 200:
            reports = response.json().get('result', [])
            if not reports: return

            safe_manager_key = re.sub(r'[^a-zA-Z0-9]', '_', manager_name) + "_dl"
            if safe_manager_key not in all_distribution_lists:
                all_distribution_lists[safe_manager_key] = []

            for user in reports:
                user_entry = {
                    'name': user.get('name'),
                    'cuid': user.get('u_cuid'),
                    'email': user.get('email'),
                    'designation': user.get('title', 'N/A')
                }
                all_distribution_lists[safe_manager_key].append(user_entry)
                total_users_found.append(user_entry)

                # Recursion
                _fetch_direct_reports_recursive(user.get('name'), cookie, token, all_distribution_lists, total_users_found)
        elif response.status_code == 401:
            raise Exception("Authentication failed: Cookie or Token expired")

    except Exception as e:
        logger.error(f"Hierarchy Recursive Error: {e}")

def run_downward_hierarchy_check():
    """Main function to fetch all reports under the top manager"""
    cookie, token = load_secrets()
    if not cookie or not token:
        logger.error("Configuration missing for hierarchy check")
        return {}

    all_dls = {}
    total_users = []
    top_manager = "Sunitharani R Sriramulu"
    
    logger.info(f"🔄 Starting hierarchy check for: {top_manager}")
    _fetch_direct_reports_recursive(top_manager, cookie, token, all_dls, total_users)
    
    # Process into simple Email List {CUID: Email}
    email_list = {}
    for user in total_users:
        if user['cuid'] and user['email']:
            email_list[user['cuid']] = user['email']
            
    logger.info(f"✅ Total Users Found: {len(email_list)}")
    logger.info(f"email_list: {email_list}")
    return email_list

# ================= UPWARD (Fetch Manager Chain) =================
def fetch_upward_hierarchy(cuid, cookie, token):
    """Finds a user and walks up the management chain"""
    TARGET_EMAIL = "Sunitharani.R.Sriramulu@lumen.com"
    hierarchy_logs, cc_list, user_email = [], [], None
    
    try:
        url = f"{SNOW_INSTANCE}/api/now/table/sys_user"
        # Find the specific user first
        res = requests.get(url, headers=get_headers(cookie, token), 
                           params={'sysparm_query': f"user_name={cuid}", 'sysparm_fields': "email,manager,name,sys_id", 'sysparm_limit': 1})
        
        if res.status_code == 200 and res.json().get('result'):
            data = res.json()['result'][0]
            user_email = data.get('email')
            hierarchy_logs.append(f"✅ Level 1: {data.get('name')} ({user_email})")
            
            # Walk up the chain
            mgr_link = data.get('manager', {}).get('link')
            level = 2
            while mgr_link and level <= 10:
                m_res = requests.get(mgr_link, headers=get_headers(cookie, token))
                if m_res.status_code != 200: break
                
                m_data = m_res.json().get('result', {})
                m_email = m_data.get('email')
                
                if m_email:
                    cc_list.append(m_email)
                    if m_email == TARGET_EMAIL: break
                
                mgr_link = m_data.get('manager', {}).get('link')
                level += 1
        else:
            hierarchy_logs.append(f"❌ User {cuid} not found.")
            
    except Exception as e: 
        hierarchy_logs.append(f"❌ Hierarchy Error: {e}")
        
    return user_email, cc_list, hierarchy_logs