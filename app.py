import os
import requests
import smtplib
import json
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory

app = Flask(__name__)

# ================= LOGGING =================
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ================= SHARED CONFIGURATION =================
SNOW_INSTANCE = os.getenv('SNOW_INSTANCE', 'https://mysupportdesk.service-now.com')
CONFIG_FILE = 'config.json'  
EMAILS_FILE = 'user_emails.json'

# ================= SMTP CONFIGURATION =================
SMTP_SERVER = os.getenv('SMTP_SERVER', 'mailgate.uswc.uswest.com') 
SMTP_PORT = int(os.getenv('SMTP_PORT', 587)) 
SENDER_EMAIL = os.getenv('SENDER_EMAIL', 'SV-ChangeNotifier@lumen.com')
SENDER_PASSWORD = os.getenv('SENDER_PASSWORD', '') 

# ================= INCIDENT CONFIG =================
INCIDENT_GROUP_MAP = {
    "NA - EFLOW DEV (IBM) - Tier 4": "526567a11bdb67c0e13b7510cd4bcb1c",
    "NA - OSCARWEB (IBM) - Tier 4": "98d5bd3b1b2e23444dddda83cd4bcb5e",
    "NA - FTS (IBM) - Tier 4":      "4be64233db70abc4c03cf7951d9619f6",
    "NA - TAG / TNSVCS (IBM) - Tier 4": "cc847f96db146b0051dcfb731d9619e6"
}
DEFAULT_INCIDENT_EMAIL = "THIRUPATHI_ALL@lumen.com"

# ================= CHANGE DEFAULT USERS =================
DEFAULT_CHANGE_USERS = {
    'AB73969': 'Thirupathiswamy.Vankayalapati@lumen.com',
    'AC92092': 'Amarnath.S@lumen.com',
    'AD30994': 'Sompalli.VivekChowdary@lumen.com'
}

if not os.path.exists(EMAILS_FILE):
    with open(EMAILS_FILE, 'w') as f: json.dump(DEFAULT_CHANGE_USERS, f, indent=4)

# ================= SHARED HELPERS =================
def load_secrets():
    # 1. Environment Variables
    c = os.getenv('SNOW_COOKIE')
    t = os.getenv('SNOW_TOKEN')
    if c and t: return c, t

    # 2. Config File (Shared)
    try:
        if not os.path.exists(CONFIG_FILE): return None, None
        with open(CONFIG_FILE, 'r') as f:
            data = json.load(f)
        return data.get('COOKIE'), data.get('TOKEN')
    except: return None, None

def get_headers(cookie, token):
    return {
        "Cookie": cookie, "X-UserToken": token,
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Mozilla/5.0"
    }

def safe_get(data, key, default=''):
    try:
        if not isinstance(data, dict): return default
        item = data.get(key)
        if isinstance(item, dict): return item.get('value', default)
        return str(item) if item else default
    except: return default

def send_smtp_email(to_email, subject, html_body, cc_list=None):
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg['To'] = to_email
        if cc_list: msg['Cc'] = ", ".join(cc_list)
        msg['X-Priority'] = '1'
        msg.attach(MIMEText(html_body, 'html'))

        all_recipients = [to_email] + (cc_list if cc_list else [])

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        if SENDER_PASSWORD:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg, to_addrs=all_recipients)
        server.quit()
        return True
    except Exception as e:
        logger.error(f"SMTP Error: {e}")
        return False

# ================= SPECIFIC LOGIC =================
def get_incident_recipient(group_name):
    g = str(group_name).upper().strip()
    if "FTS" in g: return "ftsdev@lumen.com"
    elif "TAG" in g or "OSCARWEB" in g: return "TAG_LUMEN_DEV@lumen.com"
    elif "EFLOW" in g: return "EFLOW_LUMEN_DEV@lumen.com"
    return DEFAULT_INCIDENT_EMAIL

def fetch_user_hierarchy(cuid, cookie, token):
    TARGET_EMAIL = "Sunitharani.R.Sriramulu@lumen.com"
    hierarchy_logs, cc_list, user_email = [], [], None
    
    try:
        url = f"{SNOW_INSTANCE}/api/now/table/sys_user"
        res = requests.get(url, headers=get_headers(cookie, token), 
                           params={'sysparm_query': f"user_name={cuid}", 'sysparm_fields': "email,manager,name,sys_id", 'sysparm_limit': 1})
        
        if res.status_code == 200 and res.json().get('result'):
            data = res.json()['result'][0]
            user_email = data.get('email')
            hierarchy_logs.append(f"✅ Level 1: {data.get('name')} ({user_email})")
            
            mgr_link = data.get('manager', {}).get('link')
            level = 2
            while mgr_link and level <= 10:
                m_res = requests.get(mgr_link, headers=get_headers(cookie, token))
                if m_res.status_code != 200: break
                m_data = m_res.json().get('result', {})
                m_email = m_data.get('email')
                
                if m_email:
                    cc_list.append(m_email)
                    hierarchy_logs.append(f"   ↳ Level {level}: {m_data.get('name')} ({m_email}) - Added to CC")
                    if m_email == TARGET_EMAIL: break
                
                mgr_link = m_data.get('manager', {}).get('link')
                level += 1
        else:
            hierarchy_logs.append(f"❌ User {cuid} not found.")
            
    except Exception as e: hierarchy_logs.append(f"❌ Hierarchy Error: {e}")
    return user_email, cc_list, hierarchy_logs

def get_cuid_from_link(link, cookie, token):
    try:
        r = requests.get(link, headers=get_headers(cookie, token))
        return r.json().get('result', {}).get('u_cuid') if r.status_code == 200 else None
    except: return None

# ================= ROUTES =================

# --- PAGE ROUTING ---
@app.route('/')
def landing_page(): return render_template('index.html')

@app.route('/change_notifier')
def change_notifier(): return render_template('change_notifier.html')

@app.route('/incident_notifier')
def incident_notifier(): return render_template('incident_notifier.html')

@app.route('/favicon.ico')
def favicon(): return send_from_directory(os.path.join(app.root_path, 'static'), 'favicon.ico')

# --- SHARED CONFIG API (COOKIE/TOKEN) ---
@app.route('/verify_login', methods=['POST'])
def verify_login():
    try:
        cookie, token = load_secrets()
        if not cookie: return jsonify({'status': 'error', 'message': 'No config found.'})
        res = requests.get(f"{SNOW_INSTANCE}/api/now/table/sys_user?sysparm_limit=1", headers=get_headers(cookie, token))
        if res.status_code == 200: return jsonify({'status': 'success', 'message': '✅ Connection Successful!'})
        return jsonify({'status': 'error', 'message': f'❌ Failed: {res.status_code} (Check Token)'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})

@app.route('/save_manual_config', methods=['POST'])
def save_config():
    data = request.json
    try:
        with open(CONFIG_FILE, 'w') as f: 
            json.dump({"COOKIE": data['cookie'], "TOKEN": data['token']}, f)
        return jsonify({'status': 'success'})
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

# --- CHANGE NOTIFIER API ---
@app.route('/get_emails', methods=['GET'])
def get_emails():
    with open(EMAILS_FILE, 'r') as f: return jsonify(json.load(f))

@app.route('/add_email', methods=['POST'])
def add_email():
    d = request.json
    with open(EMAILS_FILE, 'r+') as f:
        data = json.load(f)
        data[d['cuid'].upper()] = d['email']
        f.seek(0); json.dump(data, f, indent=4); f.truncate()
    return jsonify({'status': 'success'})

@app.route('/delete_email', methods=['POST'])
def delete_email():
    d = request.json
    with open(EMAILS_FILE, 'r+') as f:
        data = json.load(f)
        if d['cuid'] in data: del data[d['cuid']]
        f.seek(0); json.dump(data, f, indent=4); f.truncate()
    return jsonify({'status': 'success'})

@app.route('/run_change_check', methods=['POST'])
def run_change_check():
    logs, results = [], []
    cookie, token = load_secrets()
    if not cookie: return jsonify({'status': 'missing_config', 'message': 'Config missing.'})

    try:
        with open(EMAILS_FILE, 'r') as f: local_emails = json.load(f)
        cuid_list = ','.join(local_emails.keys())
        query = f"active=true^u_requester.u_cuidIN{cuid_list}^state=2"
        res = requests.get(f"{SNOW_INSTANCE}/api/now/table/change_request", 
                           headers=get_headers(cookie, token), 
                           params={'sysparm_query': query, 'sysparm_fields': 'number,short_description,end_date,sys_id,state,u_requester,u_requester.link,u_requester.u_cuid'})
        
        tickets = res.json().get('result', [])
        logs.append(f"Found {len(tickets)} active tickets.")
        
        for t in tickets:
            num = t.get('number')
            end_str = t.get('end_date')
            short_desc = t.get('short_description', 'No Description')
            
            # --- NEW: LOG TICKET DETAILS IMMEDIATELY ---
            logs.append(f"ℹ️ Checking {num}: {short_desc}")

            if not end_str: 
                logs.append(f"   ⚠️ Skipping {num}: No End Date.")
                continue
            
            diff = (datetime.utcnow() - datetime.strptime(end_str, '%Y-%m-%d %H:%M:%S')).total_seconds() / 3600.0
            
            if diff > 1:
                duration = f"{diff:.1f} Hours" if diff < 24 else f"{diff/24:.1f} Days"
                cuid = t.get('u_requester.u_cuid') or get_cuid_from_link(t.get('u_requester', {}).get('link'), cookie, token)
                
                status = "❌ Not Sent"
                if cuid:
                    logs.append(f"   🔍 Fetching hierarchy for {cuid}...")
                    u_email, cc, h_logs = fetch_user_hierarchy(cuid, cookie, token)
                    logs.extend(h_logs)
                    
                    if not u_email: u_email = local_emails.get(cuid)
                    
                    if u_email:
                        body = f"<h3>Overdue by {duration}</h3>Ticket: {num}<br>Summary: {short_desc}"
                        if send_smtp_email(u_email, f"ACTION REQUIRED: {num}", body, cc):
                            status = "✅ Sent"
                            logs.append(f"   ✅ Email sent to {u_email}")
                        else:
                            status = "❌ Failed"
                            logs.append(f"   ❌ SMTP Failed")
                    else:
                        logs.append(f"   ❌ No email found for CUID")
                else:
                    logs.append(f"   ❌ CUID missing")
                
                results.append({
                    'ticket': num, 'status': safe_get(t, 'state'), 
                    'requester': safe_get(t, 'u_requester'), 'duration': duration, 'email_result': status
                })
            else:
                # --- NEW: LOG IF NOT OVERDUE ---
                logs.append(f"   ------ Not overdue yet (Diff: {diff:.2f} hrs)")

    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    return jsonify({'status': 'success', 'message': 'Check Complete', 'logs': logs, 'generated_emails': results})

# --- INCIDENT NOTIFIER API ---
@app.route('/run_incident_check', methods=['POST'])
def run_incident_check():
    logs, results = [], []
    cookie, token = load_secrets()
    if not cookie: return jsonify({'status': 'missing_config', 'message': 'Config missing.'})

    try:
        group_query = '^OR'.join([f"assignment_group={gid}" for gid in INCIDENT_GROUP_MAP.values()])
        full_query = f"{group_query}^active=true^stateNOT IN6,7"
        
        res = requests.get(f"{SNOW_INSTANCE}/api/now/table/incident", 
                           headers=get_headers(cookie, token), 
                           params={'sysparm_query': full_query, 'sysparm_fields': 'number,short_description,opened_at,assignment_group,sys_id', 'sysparm_display_value': 'true'})
        
        tickets = res.json().get('result', [])
        logs.append(f"Found {len(tickets)} active incidents.")
        
        for t in tickets:
            num = t.get('number')
            opened_str = t.get('opened_at')
            short_desc = t.get('short_description', 'No Description')

            # --- NEW: LOG INCIDENT DETAILS IMMEDIATELY ---
            logs.append(f"ℹ️ Checking {num}: {short_desc}")

            if not opened_str: continue
            
            diff = (datetime.utcnow() - datetime.strptime(opened_str, '%Y-%m-%d %H:%M:%S')).total_seconds() / 3600.0
            
            if diff > 4.0: 
                grp_name = t.get('assignment_group', {}).get('display_value', 'Unknown')
                recipient = get_incident_recipient(grp_name)
                
                body = f"""
                <h3 style="color:red;">Stale Incident Alert (> {int(diff)} Hours)</h3>
                <p><b>Incident:</b> {num}<br><b>Group:</b> {grp_name}<br><b>Summary:</b> {short_desc}</p>
                <p><a href="{SNOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={t.get('sys_id')}">Open Ticket</a></p>
                """
                
                status = "❌ Failed"
                if send_smtp_email(recipient, f"URGENT: Stale Incident {num}", body):
                    status = "✅ Sent"
                    logs.append(f"   ✅ Alert sent to {recipient}")
                else:
                    logs.append(f"   ❌ SMTP Failed")

                results.append({
                    'ticket': num, 
                    'group': grp_name,
                    'age': f"{diff:.1f} Hrs", 
                    'email_result': status
                })
            else:
                logs.append(f"   ------ Not stale yet (Age: {diff:.2f} hrs)")
    
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    return jsonify({'status': 'success', 'message': 'Check Complete', 'logs': logs, 'generated_emails': results})

if __name__ == '__main__':
    app.run(host='0.0.0.0', debug=False, port=5000)