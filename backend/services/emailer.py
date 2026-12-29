import smtplib
from email.message import EmailMessage
from backend.config import settings

def send_reset_email(to_email: str, token: str):
    if not (settings.smtp_host and settings.smtp_username and settings.smtp_password and settings.smtp_from):
        # Local development fallback: token is returned by the API only when SMTP is not configured.
        return False
    link=f"{settings.frontend_url}/reset-password.html?token={token}"
    msg=EmailMessage(); msg["Subject"]="Smart Canteen password reset"; msg["From"]=settings.smtp_from; msg["To"]=to_email
    msg.set_content(f"Use this one-time link to reset your password (expires in 20 minutes):\n{link}\nIf you did not request this, ignore this email.")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
        server.starttls(); server.login(settings.smtp_username, settings.smtp_password); server.send_message(msg)
    return True
