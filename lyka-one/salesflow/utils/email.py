import html
import json
import logging
import smtplib
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from salesflow.config import Config

logger = logging.getLogger(__name__)


def check_preferences(preferences_json, event_category):
    try:
        prefs = json.loads(preferences_json) if preferences_json else {}
        if not prefs.get('email_notifications', True):
            return False
        return prefs.get(event_category, True)
    except (ValueError, TypeError):
        return True


def generate_html_template(title, body, action_url=None, action_text=None):
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    safe_title = html.escape(str(title))
    safe_body = html.escape(str(body))
    button_html = ""
    if action_url and action_text:
        safe_url = html.escape(str(action_url), quote=True)
        safe_btn = html.escape(str(action_text))
        button_html = f'''
        <div style="margin-top: 20px;">
            <a href="{safe_url}" style="display: inline-block; padding: 10px 20px; background-color: #7C3AED; color: #FFFFFF; text-decoration: none; border-radius: 6px; font-weight: bold;">
                {safe_btn}
            </a>
        </div>
        '''

    return f"""
    <div style="font-family: 'Inter', Arial, sans-serif; max-width: 600px; margin: 0 auto; border: 1px solid #E5E7EB; border-radius: 8px; overflow: hidden;">
        <div style="background-color: #7C3AED; color: white; padding: 20px; text-align: center;">
            <h1 style="margin: 0; font-size: 24px; font-weight: bold; letter-spacing: 1px;">LYKA</h1>
        </div>
        <div style="padding: 30px; background-color: #FFFFFF; color: #111827;">
            <h2 style="margin-top: 0; color: #111827; font-size: 20px;">{safe_title}</h2>
            <p style="color: #4B5563; line-height: 1.6;">{safe_body}</p>
            {button_html}
        </div>
        <div style="background-color: #F3F4F6; padding: 15px; text-align: center; color: #6B7280; font-size: 12px;">
            <p style="margin: 0;">This is an automated message from LYKA.</p>
            <p style="margin: 5px 0 0 0;">Generated at {timestamp}</p>
            <p style="margin: 5px 0 0 0;">Please do not reply unless instructed.</p>
        </div>
    </div>
    """


def send_email(to_email, subject, body_html):
    """
    Development-safe email sender.
    If SMTP credentials are not fully provided, it simulates sending via structured logging.
    """
    server = Config.MAIL_SERVER
    port = int(Config.MAIL_PORT) if Config.MAIL_PORT else 587
    username = Config.MAIL_USERNAME
    password = Config.MAIL_PASSWORD
    use_tls = Config.MAIL_USE_TLS
    sender = Config.MAIL_DEFAULT_SENDER

    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body_html, 'html'))

    if not server or not username or not password:
        logger.info("Simulated email dispatch to=%s subject=%s", to_email, subject)
        return True, "Simulated successfully"

    try:
        with smtplib.SMTP(server, port, timeout=10) as smtp:
            if use_tls:
                smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(msg)
        return True, "Sent successfully"
    except Exception as e:
        logger.error("Failed to send email to=%s error=%s", to_email, e)
        return False, str(e)
