import os
import requests
import smtplib
import traceback
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
# Updated import to include send_from_directory
from flask import Flask, render_template, request, jsonify, send_from_directory

app = Flask(__name__)

# ================= CONFIGURATION =================
SNOW_INSTANCE = os.getenv('SNOW_INSTANCE', 'https://mysupportdesk.service-now.com')
CONFIG_FILE = 'config.txt'
EMAILS_FILE = 'user_emails.json'

# ================= SMTP CONFIGURATION =================
SMTP_SERVER = os.getenv('SMTP_SERVER', 'mailgate.uswc.uswest.com') 
SMTP_PORT = int(os.getenv('SMTP_PORT', 25))
SENDER_EMAIL = os.getenv('SENDER_EMAIL', 'SV-ChangeNotifier@lumen.com')
SENDER_PASSWORD = os.getenv('SENDER_PASSWORD', '') 

# ================= DEFAULT USERS =================
DEFAULT_EMAILS = {
    'AB73969': 'Thirupathiswamy.Vankayalapati@lumen.com',
    'AC92092': 'Amarnath.S@lumen.com',
    'AB18193': 'Sudhakar.G@lumen.com',
    'AC80062': 'Arjun.Prajapati@lumen.com',
    'AD08823': 'Pulgala.SanthoshKumar@lumen.com',
    'AD41986': 'Alane.Venkatesh@lumen.com',
    'AD30994': 'Sompalli.VivekChowdary@lumen.com'
}

# Load Emails from JSON or fallback to Default
if os.path.exists(EMAILS_FILE):
    with open(EMAILS_FILE, 'r') as f:
        USER_EMAILS = json.load(f)
else:
    USER_EMAILS = DEFAULT_EMAILS.copy()
    try:
        with open(EMAILS_FILE, 'w') as f:
            json.dump(USER_EMAILS, f, indent=4)
    except: pass 

TEAM_CUIDS = list(USER_EMAILS.keys())

# ================= HELPERS =================
def save_emails_to_file():
    global TEAM_CUIDS
    try:
        with open(EMAILS_FILE, 'w') as f:
            json.dump(USER_EMAILS, f, indent=4)
        TEAM_CUIDS = list(USER_EMAILS.keys()) 
        return True
    except Exception as e:
        print(f"Error saving emails: {e}")
        return False

def load_secrets():
    # 1. Try Environment Variables first
    cookie = os.getenv('SNOW_COOKIE')
    token = os.getenv('SNOW_TOKEN')
    if cookie and token:
        return cookie, token

    # 2. Fallback to config.txt
    secrets = {}
    try:
        if not os.path.exists(CONFIG_FILE): return None, None
        with open(CONFIG_FILE, 'r') as f:
            for line in f:
                if '=' in line:
                    key, value = line.strip().split('=', 1)
                    secrets[key] = value.strip()
        return secrets.get('COOKIE'), secrets.get('TOKEN')
    except: return None, None

def get_headers(cookie, token):
    return {
        "Cookie": cookie, "X-UserToken": token,
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Mozilla/5.0"
    }

def safe_get_value(ticket_data, key):
    try:
        if not isinstance(ticket_data, dict): return ''
        item = ticket_data.get(key)
        if item is None: return ''
        if isinstance(item, dict): return item.get('value', '')
        return str(item)
    except: return ''

def get_cuid_from_user_link(user_link, cookie, token):
    if not user_link: return None
    try:
        response = requests.get(user_link, headers=get_headers(cookie, token))
        if response.status_code == 200:
            return response.json().get('result', {}).get('u_cuid')
    except: pass
    return None

import os
import requests
import smtplib
import traceback
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
# Updated import to include send_from_directory
from flask import Flask, render_template, request, jsonify, send_from_directory

app = Flask(__name__)

# ================= CONFIGURATION =================
SNOW_INSTANCE = os.getenv('SNOW_INSTANCE', 'https://mysupportdesk.service-now.com')
CONFIG_FILE = 'config.txt'
EMAILS_FILE = 'user_emails.json'

# ================= SMTP CONFIGURATION =================
SMTP_SERVER = os.getenv('SMTP_SERVER', 'mailgate.uswc.uswest.com') 
SMTP_PORT = int(os.getenv('SMTP_PORT', 25))
SENDER_EMAIL = os.getenv('SENDER_EMAIL', 'SV-ChangeNotifier@lumen.com')
SENDER_PASSWORD = os.getenv('SENDER_PASSWORD', '') 

# ================= DEFAULT USERS =================
DEFAULT_EMAILS = {
    'AB73969': 'Thirupathiswamy.Vankayalapati@lumen.com',
    'AC92092': 'Amarnath.S@lumen.com',
    'AB18193': 'Sudhakar.G@lumen.com',
    'AC80062': 'Arjun.Prajapati@lumen.com',
    'AD08823': 'Pulgala.SanthoshKumar@lumen.com',
    'AD41986': 'Alane.Venkatesh@lumen.com',
    'AD30994': 'Sompalli.VivekChowdary@lumen.com'
}

# Load Emails from JSON or fallback to Default
if os.path.exists(EMAILS_FILE):
    with open(EMAILS_FILE, 'r') as f:
        USER_EMAILS = json.load(f)
else:
    USER_EMAILS = DEFAULT_EMAILS.copy()
    try:
        with open(EMAILS_FILE, 'w') as f:
            json.dump(USER_EMAILS, f, indent=4)
    except: pass 

TEAM_CUIDS = list(USER_EMAILS.keys())

# ================= HELPERS =================
def save_emails_to_file():
    global TEAM_CUIDS
    try:
        with open(EMAILS_FILE, 'w') as f:
            json.dump(USER_EMAILS, f, indent=4)
        TEAM_CUIDS = list(USER_EMAILS.keys()) 
        return True
    except Exception as e:
        print(f"Error saving emails: {e}")
        return False

def load_secrets():
    # 1. Try Environment Variables first
    cookie = os.getenv('SNOW_COOKIE')
    token = os.getenv('SNOW_TOKEN')
    if cookie and token:
        return cookie, token

    # 2. Fallback to config.txt
    secrets = {}
    try:
        if not os.path.exists(CONFIG_FILE): return None, None
        with open(CONFIG_FILE, 'r') as f:
            for line in f:
                if '=' in line:
                    key, value = line.strip().split('=', 1)
                    secrets[key] = value.strip()
        return secrets.get('COOKIE'), secrets.get('TOKEN')
    except: return None, None

def get_headers(cookie, token):
    return {
        "Cookie": cookie, "X-UserToken": token,
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Mozilla/5.0"
    }

def safe_get_value(ticket_data, key):
    try:
        if not isinstance(ticket_data, dict): return ''
        item = ticket_data.get(key)
        if item is None: return ''
        if isinstance(item, dict): return item.get('value', '')
        return str(item)
    except: return ''

def get_cuid_from_user_link(user_link, cookie, token):
    if not user_link: return None
    try:
        response = requests.get(user_link, headers=get_headers(cookie, token))
        if response.status_code == 200:
            return response.json().get('result', {}).get('u_cuid')
    except: pass
    return None

# ================= SMTP EMAIL FUNCTION (Testing Mode) =================
def send_smtp_email(ticket, cuid, requester_name, status_label, duration_msg):
    try:
        # --- HARDCODED FOR TESTING ---
        recipient_email = "Sompalli.VivekChowdary@lumen.com"
        cc_list = ["Sompalli.VivekChowdary@lumen.com"]
        
        ticket_num = safe_get_value(ticket, 'number')
        sys_id = safe_get_value(ticket, 'sys_id')
        short_desc = ticket.get('short_description', {}).get('display_value', 'No Desc')
        end_date = ticket.get('end_date', {}).get('display_value', 'Unknown')
        ticket_url = f"{SNOW_INSTANCE}/nav_to.do?uri=change_request.do?sys_id={sys_id}"

        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"TEST: {status_label} Change Request {ticket_num}"
        msg['From'] = SENDER_EMAIL
        msg['To'] = recipient_email
        msg['Cc'] = ", ".join(cc_list)
        msg['X-Priority'] = '1' 

        html_body = f"""
        <html><body>
        <h3 style="color:red;">TESTING MODE: {status_label} Change Request</h3>
        <p><b>Hello {requester_name},</b></p>
        <p>This is a test email sent to {recipient_email}.</p>
        <table border="1" cellpadding="5" style="border-collapse:collapse; font-family:Arial;">
            <tr><td><b>Ticket:</b></td><td><a href="{ticket_url}">{ticket_num}</a></td></tr>
            <tr><td><b>Requester:</b></td><td>{requester_name} (CUID: {cuid})</td></tr>
            <tr><td><b>Planned End:</b></td><td>{end_date}</td></tr>
            <tr><td><b>Summary:</b></td><td>{short_desc}</td></tr>
        </table>
        </body></html>
        """
        msg.attach(MIMEText(html_body, 'html'))

        all_recipients = [recipient_email] + cc_list

        print(f"DEBUG: Connecting to {SMTP_SERVER}:{SMTP_PORT}...")
        
        # --- DEBUG MODE ACTIVE ---
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.set_debuglevel(1) # This prints the server conversation to your terminal
        
        if SENDER_PASSWORD and SENDER_PASSWORD.strip() != "":
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
        
        server.send_message(msg, to_addrs=all_recipients)
        server.quit()
        return True

    except Exception as e:
        print(f"!!! SMTP FAILURE DETAILED !!!")
        print(f"Error Type: {type(e)}")
        print(f"Error Message: {e}")
        traceback.print_exc() 
        return False
# ================= ROUTES =================
# --- NEW ROUTE FOR FAVICON ---
@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get_emails', methods=['GET'])
def get_emails():
    return jsonify(USER_EMAILS)

@app.route('/add_email', methods=['POST'])
def add_email():
    data = request.json
    cuid = data.get('cuid', '').strip().upper()
    email = data.get('email', '').strip()
    if not cuid or not email:
        return jsonify({'status': 'error', 'message': 'CUID and Email are required.'})
    USER_EMAILS[cuid] = email
    if save_emails_to_file():
        return jsonify({'status': 'success', 'message': f'Added {cuid}.'})
    return jsonify({'status': 'error', 'message': 'Failed to save to file.'})

@app.route('/delete_email', methods=['POST'])
def delete_email():
    data = request.json
    cuid = data.get('cuid', '').strip().upper()
    if cuid in USER_EMAILS:
        del USER_EMAILS[cuid]
        if save_emails_to_file():
            return jsonify({'status': 'success', 'message': f'Deleted {cuid}.'})
    return jsonify({'status': 'error', 'message': 'CUID not found or save failed.'})

@app.route('/upload_config', methods=['POST'])
def upload_config():
    if 'file' not in request.files: return jsonify({'status': 'error', 'message': 'No file'})
    file = request.files['file']
    file.save(CONFIG_FILE)
    return jsonify({'status': 'success', 'message': 'Config file uploaded successfully.'})

@app.route('/save_manual_config', methods=['POST'])
def save_manual_config():
    data = request.json
    token = data.get('token')
    cookie = data.get('cookie')
    if not token or not cookie: return jsonify({'status': 'error', 'message': 'Both fields required.'})
    try:
        with open(CONFIG_FILE, 'w') as f:
            f.write(f"COOKIE={cookie}\nTOKEN={token}\n")
        return jsonify({'status': 'success', 'message': 'Saved.'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})

@app.route('/reset_config', methods=['POST'])
def reset_config():
    try:
        if os.path.exists(CONFIG_FILE):
            os.remove(CONFIG_FILE)
        return jsonify({'status': 'success', 'message': 'Config deleted. Reset complete.'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/run_check', methods=['POST'])
def run_check():
    logs = []
    generated_emails = []
    print("--- STARTING CHECK ---")
    
    try:
        cookie, token = load_secrets()
        if not cookie or not token: return jsonify({'status': 'missing_config', 'message': 'Config missing.'})

        cuid_list = ','.join(TEAM_CUIDS)
        query = f"active=false^u_requester.u_cuidIN{cuid_list}^state=11"
        fields = "number,short_description,end_date,sys_id,state,u_requester,u_requester.u_cuid,u_requester.link"
        url = f"{SNOW_INSTANCE}/api/now/table/change_request"
        params = {'sysparm_query': query, 'sysparm_display_value': 'all', 'sysparm_limit': '2', 'sysparm_fields': fields}

        response = requests.get(url, headers=get_headers(cookie, token), params=params)
        
        if response.status_code == 401: return jsonify({'status': 'expired', 'message': 'Token Expired.'})
        if response.status_code != 200: return jsonify({'status': 'error', 'message': f"API Error {response.status_code}"})

        tickets = response.json().get('result', [])
        logs.append(f"Found {len(tickets)} active tickets.")
        current_time_utc = datetime.utcnow()

        for ticket in tickets:
            try:
                ticket_num = safe_get_value(ticket, 'number')
                req_name = ticket.get('u_requester', {}).get('display_value', 'Unknown')
                req_link = ticket.get('u_requester', {}).get('link', '')
                cuid = safe_get_value(ticket, 'u_requester.u_cuid')
                end_date_str = safe_get_value(ticket, 'end_date')
                ticket_status = ticket.get('state', {}).get('display_value', 'Unknown')
                
                if not end_date_str: continue
                end_date = datetime.strptime(end_date_str, '%Y-%m-%d %H:%M:%S')
                time_diff = current_time_utc - end_date
                total_seconds = time_diff.total_seconds()
                
                if total_seconds > 3600: # Overdue > 1 hr
                    hours_abs = abs(total_seconds) / 3600.0
                    status_label = "Overdue by"
                    days = hours_abs / 24.0
                    if hours_abs < 24: duration_msg = f"{hours_abs:.1f} Hours"
                    elif days < 30: duration_msg = f"{days:.1f} Days"
                    else: duration_msg = f"{days/30.0:.1f} Months"

                    if not cuid: cuid = get_cuid_from_user_link(req_link, cookie, token)

                    if cuid:
                        success = send_smtp_email(ticket, cuid, req_name, status_label, duration_msg)
                        
                        if success:
                            generated_emails.append({
                                'ticket': ticket_num, 
                                'status': ticket_status,
                                'requester': req_name, 
                                'due_date': end_date_str, 
                                'duration': duration_msg
                            })
                            logs.append(f"{ticket_num}: Email sent to {cuid}.")
                        else:
                            logs.append(f"{ticket_num}: Email FAILED (Check SMTP Logs).")
                    else: logs.append(f"{ticket_num}: Overdue but CUID missing.")
                else: logs.append(f"{ticket_num}: Not overdue.")
            except: traceback.print_exc()

        return jsonify({'status': 'success', 'message': 'Done.', 'logs': logs, 'generated_emails': generated_emails})

    except Exception as e:
        return jsonify({'status': 'error', 'message': f"FATAL: {traceback.format_exc()}"})

if __name__ == '__main__':
    # 6. Bind to 0.0.0.0 for Rancher
    app.run(host='0.0.0.0', debug=False, port=5000)
# ================= ROUTES =================
# --- NEW ROUTE FOR FAVICON ---
@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get_emails', methods=['GET'])
def get_emails():
    return jsonify(USER_EMAILS)

@app.route('/add_email', methods=['POST'])
def add_email():
    data = request.json
    cuid = data.get('cuid', '').strip().upper()
    email = data.get('email', '').strip()
    if not cuid or not email:
        return jsonify({'status': 'error', 'message': 'CUID and Email are required.'})
    USER_EMAILS[cuid] = email
    if save_emails_to_file():
        return jsonify({'status': 'success', 'message': f'Added {cuid}.'})
    return jsonify({'status': 'error', 'message': 'Failed to save to file.'})

@app.route('/delete_email', methods=['POST'])
def delete_email():
    data = request.json
    cuid = data.get('cuid', '').strip().upper()
    if cuid in USER_EMAILS:
        del USER_EMAILS[cuid]
        if save_emails_to_file():
            return jsonify({'status': 'success', 'message': f'Deleted {cuid}.'})
    return jsonify({'status': 'error', 'message': 'CUID not found or save failed.'})

@app.route('/upload_config', methods=['POST'])
def upload_config():
    if 'file' not in request.files: return jsonify({'status': 'error', 'message': 'No file'})
    file = request.files['file']
    file.save(CONFIG_FILE)
    return jsonify({'status': 'success', 'message': 'Config file uploaded successfully.'})

@app.route('/save_manual_config', methods=['POST'])
def save_manual_config():
    data = request.json
    token = data.get('token')
    cookie = data.get('cookie')
    if not token or not cookie: return jsonify({'status': 'error', 'message': 'Both fields required.'})
    try:
        with open(CONFIG_FILE, 'w') as f:
            f.write(f"COOKIE={cookie}\nTOKEN={token}\n")
        return jsonify({'status': 'success', 'message': 'Saved.'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})

@app.route('/reset_config', methods=['POST'])
def reset_config():
    try:
        if os.path.exists(CONFIG_FILE):
            os.remove(CONFIG_FILE)
        return jsonify({'status': 'success', 'message': 'Config deleted. Reset complete.'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/run_check', methods=['POST'])
def run_check():
    logs = []
    generated_emails = []
    print("--- STARTING CHECK ---")
    
    try:
        cookie, token = load_secrets()
        if not cookie or not token: return jsonify({'status': 'missing_config', 'message': 'Config missing.'})

        cuid_list = ','.join(TEAM_CUIDS)
        query = f"active=true^u_requester.u_cuidIN{cuid_list}^state=2"
        fields = "number,short_description,end_date,sys_id,state,u_requester,u_requester.u_cuid,u_requester.link"
        url = f"{SNOW_INSTANCE}/api/now/table/change_request"
        params = {'sysparm_query': query, 'sysparm_display_value': 'all', 'sysparm_limit': '50', 'sysparm_fields': fields}

        response = requests.get(url, headers=get_headers(cookie, token), params=params)
        
        if response.status_code == 401: return jsonify({'status': 'expired', 'message': 'Token Expired.'})
        if response.status_code != 200: return jsonify({'status': 'error', 'message': f"API Error {response.status_code}"})

        tickets = response.json().get('result', [])
        logs.append(f"Found {len(tickets)} active tickets.")
        current_time_utc = datetime.utcnow()

        for ticket in tickets:
            try:
                ticket_num = safe_get_value(ticket, 'number')
                req_name = ticket.get('u_requester', {}).get('display_value', 'Unknown')
                req_link = ticket.get('u_requester', {}).get('link', '')
                cuid = safe_get_value(ticket, 'u_requester.u_cuid')
                end_date_str = safe_get_value(ticket, 'end_date')
                ticket_status = ticket.get('state', {}).get('display_value', 'Unknown')
                
                if not end_date_str: continue
                end_date = datetime.strptime(end_date_str, '%Y-%m-%d %H:%M:%S')
                time_diff = current_time_utc - end_date
                total_seconds = time_diff.total_seconds()
                
                if total_seconds > 3600: # Overdue > 1 hr
                    hours_abs = abs(total_seconds) / 3600.0
                    status_label = "Overdue by"
                    days = hours_abs / 24.0
                    if hours_abs < 24: duration_msg = f"{hours_abs:.1f} Hours"
                    elif days < 30: duration_msg = f"{days:.1f} Days"
                    else: duration_msg = f"{days/30.0:.1f} Months"

                    if not cuid: cuid = get_cuid_from_user_link(req_link, cookie, token)

                    if cuid:
                        success = send_smtp_email(ticket, cuid, req_name, status_label, duration_msg)
                        
                        if success:
                            generated_emails.append({
                                'ticket': ticket_num, 
                                'status': ticket_status,
                                'requester': req_name, 
                                'due_date': end_date_str, 
                                'duration': duration_msg
                            })
                            logs.append(f"{ticket_num}: Email sent to {cuid}.")
                        else:
                            logs.append(f"{ticket_num}: Email FAILED (Check SMTP Logs).")
                    else: logs.append(f"{ticket_num}: Overdue but CUID missing.")
                else: logs.append(f"{ticket_num}: Not overdue.")
            except: traceback.print_exc()

        return jsonify({'status': 'success', 'message': 'Done.', 'logs': logs, 'generated_emails': generated_emails})

    except Exception as e:
        return jsonify({'status': 'error', 'message': f"FATAL: {traceback.format_exc()}"})

if __name__ == '__main__':
    # 6. Bind to 0.0.0.0 for Rancher
    app.run(host='0.0.0.0', debug=False, port=5000)