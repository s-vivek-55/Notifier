import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from .config import SMTP_SERVER, SMTP_PORT, SENDER_EMAIL, SENDER_PASSWORD, logger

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
        print(f"Sending email cc to: {cc_list}")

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

def get_incident_recipient(group_name, default_email):
    """Determines recipient based on incident group name"""
    g = str(group_name).upper().strip()
    if "FTS" in g: return "ftsdev@lumen.com"
    elif "TAG" in g or "OSCARWEB" in g: return "TAG_LUMEN_DEV@lumen.com"
    elif "EFLOW" in g: return "EFLOW_LUMEN_DEV@lumen.com"
    return default_email