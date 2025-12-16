import os
import requests
import json
import threading
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory

# IMPORT MODULES
import src.config as config
from src.config import SNOW_INSTANCE, CONFIG_FILE, logger
import src.snow_utils as snow_utils
import src.email_service as email_service
import src.hierarchy_logic as hierarchy_logic

app = Flask(__name__, static_folder='static', static_url_path='/static')

# ================= BACKGROUND LOADING =================
USER_EMAILS = {}
hierarchy_loaded = False
hierarchy_error = None

def load_user_hierarchy_task():
    """Background task wrapper"""
    global USER_EMAILS, hierarchy_loaded, hierarchy_error
    try:
        logger.info("Starting user hierarchy check...")
        USER_EMAILS = hierarchy_logic.run_downward_hierarchy_check()
        
        if len(USER_EMAILS) == 0:
            hierarchy_error = "No users loaded. Please check credentials."
            logger.warning("No users found - possible authentication issue")
            
        hierarchy_loaded = True
    except Exception as e:
        hierarchy_error = str(e)
        hierarchy_loaded = True
        logger.error(f"Error loading user hierarchy: {e}")

# Start background loading
if os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
    loading_thread = threading.Thread(target=load_user_hierarchy_task, daemon=True)
    loading_thread.start()

# ================= ROUTES =================

@app.route('/')
def landing_page(): 
    # Check if config exists, if not redirect to config check
    cookie, token = config.load_secrets()
    if not cookie:
        return render_template('config_check.html')
    return render_template('index.html')

@app.route('/change_notifier')
def change_notifier(): return render_template('change_notifier.html')

@app.route('/incident_notifier')
def incident_notifier(): return render_template('incident_notifier.html')

@app.route('/favicon.ico')
def favicon(): 
    # Use logo.png as favicon since it's more reliable
    static_dir = os.path.join(app.root_path, 'static', 'assets')
    return send_from_directory(static_dir, 'logo.png', mimetype='image/png')

@app.route('/check_loading_status')
def check_loading_status():
    return jsonify({
        'loaded': hierarchy_loaded,
        'error': hierarchy_error,
        'user_count': len(USER_EMAILS) if hierarchy_loaded and not hierarchy_error else 0
    })

# --- CONFIG MANAGEMENT ---
@app.route('/verify_config_on_startup')
def verify_config_on_startup():
    """Verify config exists and is valid on app startup"""
    try:
        cookie, token = config.load_secrets()
        if not cookie:
            return jsonify({'status': 'missing_config', 'message': 'No configuration found. Please setup your credentials.'})
        
        # Test the config with a simple API call
        res = requests.get(f"{SNOW_INSTANCE}/api/now/table/sys_user?sysparm_limit=1", 
                           headers=snow_utils.get_headers(cookie, token), timeout=5)
        
        if res.status_code == 200:
            return jsonify({'status': 'success', 'message': 'Configuration verified successfully.'})
        elif res.status_code == 401:
            return jsonify({'status': 'error', 'message': 'Token expired or invalid. Please update your credentials.'})
        else:
            return jsonify({'status': 'error', 'message': f'Connection failed with status code: {res.status_code}'})
    except requests.exceptions.Timeout:
        return jsonify({'status': 'error', 'message': 'Connection timeout. Please check your network or SNOW instance.'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'Error: {str(e)}'})

@app.route('/verify_login', methods=['POST'])
def verify_login():
    try:
        cookie, token = config.load_secrets()
        if not cookie: return jsonify({'status': 'error', 'message': 'No config found.'})
        # Simple check
        res = requests.get(f"{SNOW_INSTANCE}/api/now/table/sys_user?sysparm_limit=1", 
                           headers=snow_utils.get_headers(cookie, token))
        if res.status_code == 200: return jsonify({'status': 'success', 'message': '✅ Connection Successful!'})
        return jsonify({'status': 'error', 'message': f'❌ Failed: {res.status_code} (Check Token)'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})

@app.route('/save_manual_config', methods=['POST'])
def save_config():
    global hierarchy_loaded, hierarchy_error, USER_EMAILS
    data = request.json
    try:
        with open(CONFIG_FILE, 'w') as f: 
            json.dump({"COOKIE": data['cookie'], "TOKEN": data['token']}, f)
        
        # Reset and reload
        hierarchy_loaded = False
        hierarchy_error = None
        USER_EMAILS = {}
        threading.Thread(target=load_user_hierarchy_task, daemon=True).start()
        
        return jsonify({'status': 'success', 'message': 'Config saved and hierarchy reloading...'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})

@app.route('/upload_config', methods=['POST'])
def upload_config():
    if 'file' not in request.files: return jsonify({'status': 'error'})
    request.files['file'].save(CONFIG_FILE)
    return jsonify({'status': 'success'})

@app.route('/reset_config', methods=['POST'])
def reset_config():
    if os.path.exists(CONFIG_FILE): os.remove(CONFIG_FILE)
    return jsonify({'status': 'success'})

# --- CHANGE CHECK LOGIC ---
@app.route('/run_change_check', methods=['POST'])
def run_change_check():
    logs, results = [], []
    cookie, token = config.load_secrets()
    if not cookie: return jsonify({'status': 'missing_config', 'message': 'Config missing.'})

    try:
        cuid_list = ','.join(USER_EMAILS.keys())
        logs.append(f"Checking {len(USER_EMAILS)} users for overdue changes...")
        # logs.append(f"CUIds: {cuid_list}")
        query = f"active=true^u_requester.u_cuidIN{cuid_list}^state=2^active=true"
        params = {
            'sysparm_query': query, 'sysparm_limit': '100', 'sysparm_display_value': 'true',
            'sysparm_fields': 'number,short_description,end_date,sys_id,state,u_requester'
        }
        res = requests.get(f"{SNOW_INSTANCE}/api/now/table/change_request", 
                           headers=snow_utils.get_headers(cookie, token), params=params)
        
        tickets = res.json().get('result', [])
        logs.append(f"Found {len(tickets)} active tickets.")

        for t in tickets:
            num = t.get('number')
            end_str = t.get('end_date')
            short_desc = t.get('short_description', 'No Description')
            
            logs.append(f"ℹ️ Checking {num}: {short_desc}")

            if not end_str: continue
            
            try:
                diff = (datetime.utcnow() - datetime.strptime(end_str, '%Y-%m-%d %H:%M:%S')).total_seconds() / 3600.0
            except ValueError: continue

            if diff > 1:
                duration = f"{diff:.1f} Hours" if diff < 24 else f"{diff/24:.1f} Days"
                
                # Determine CUID
                req_raw = t.get('u_requester')
                requester_name = "Unknown"
                cuid = None
                
                if isinstance(req_raw, dict):
                    requester_name = req_raw.get('display_value')
                    cuid = snow_utils.get_cuid_from_link(req_raw.get('link'), cookie, token)
                else:
                    requester_name = str(req_raw)

                status = "❌ Not Sent"
                if cuid:
                    logs.append(f"   🔍 Fetching hierarchy for {cuid}...")
                    u_email, cc, h_logs = hierarchy_logic.fetch_upward_hierarchy(cuid, cookie, token)
                    logs.extend(h_logs)
                    
                    if not u_email: u_email = USER_EMAILS.get(cuid)
                    
                    if u_email:
                        ticket_url = f"{SNOW_INSTANCE}/nav_to.do?uri=change_request.do?sys_id={t.get('sys_id')}"
                        body = f"""
                        <h3 style="color:red;">Overdue Change Request by {duration}</h3>
                        <p><b>Requester:</b> {requester_name} ({cuid})</p>
                        <p><b>Ticket:</b> <a href="{ticket_url}">{num}</a></p>
                        """
                        if email_service.send_smtp_email(u_email, f"ACTION REQUIRED: {num}", body, cc):
                            status = "✅ Sent"
                            logs.append(f"   ✅ Email sent to {u_email}")
                        else:
                            logs.append(f"   ❌ SMTP Failed")
                
                results.append({'ticket': num, 'status': snow_utils.safe_get(t, 'state'), 
                                'requester': requester_name, 'duration': duration, 'email_result': status})
            else:
                logs.append(f"   ------ Not overdue yet (Diff: {diff:.2f} hrs)")

    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    return jsonify({'status': 'success', 'message': 'Check Complete', 'logs': logs, 'generated_emails': results})

# --- INCIDENT CHECK LOGIC ---
@app.route('/run_incident_check', methods=['POST'])
def run_incident_check():
    logs, results = [], []
    cookie, token = config.load_secrets()
    if not cookie: return jsonify({'status': 'missing_config', 'message': 'Config missing.'})

    try:
        group_query = '^OR'.join([f"assignment_group={gid}" for gid in config.INCIDENT_GROUP_MAP.values()])
        full_query = f"{group_query}^active=true^stateNOT IN6,7"
        
        res = requests.get(f"{SNOW_INSTANCE}/api/now/table/incident", 
                           headers=snow_utils.get_headers(cookie, token), 
                           params={'sysparm_query': full_query, 
                                   'sysparm_fields': 'number,short_description,opened_at,assignment_group,sys_id', 
                                   'sysparm_display_value': 'true'})
        
        tickets = res.json().get('result', [])
        logs.append(f"Found {len(tickets)} active incidents.")
        
        for t in tickets:
            num = t.get('number')
            opened_str = t.get('opened_at')
            short_desc = t.get('short_description', 'No Description')

            logs.append(f"ℹ️ Checking {num}: {short_desc}")
            if not opened_str: continue
            
            diff = (datetime.utcnow() - datetime.strptime(opened_str, '%Y-%m-%d %H:%M:%S')).total_seconds() / 3600.0
            
            if diff > 4.0: 
                grp_name = t.get('assignment_group', {}).get('display_value', 'Unknown')
                recipient = email_service.get_incident_recipient(grp_name, config.DEFAULT_INCIDENT_EMAIL)
                
                body = f"""
                <h3 style="color:red;">Stale Incident Alert (> {int(diff)} Hours)</h3>
                <p><b>Incident:</b> {num}<br><b>Group:</b> {grp_name}</p>
                <p><a href="{SNOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={t.get('sys_id')}">Open Ticket</a></p>
                """
                
                status = "❌ Failed"
                if email_service.send_smtp_email(recipient, f"URGENT: Stale Incident {num}", body):
                    status = "✅ Sent"
                    logs.append(f"   ✅ Alert sent to {recipient}")
                else:
                    logs.append(f"   ❌ SMTP Failed")

                results.append({'ticket': num, 'group': grp_name, 'age': f"{diff:.1f} Hrs", 'email_result': status})
            else:
                logs.append(f"   ------ Not stale yet")
    
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    return jsonify({'status': 'success', 'message': 'Check Complete', 'logs': logs, 'generated_emails': results})

if __name__ == '__main__':
    app.run(host='0.0.0.0', debug=False, port=5000)