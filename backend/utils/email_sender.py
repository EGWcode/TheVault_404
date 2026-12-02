# The Pirate Cove Campus Marketplace
# CSC 405 Sp 26'
# Created by Nicco Hill - 12/2/2026
#
# utils/email_sender.py
# Sends plain-text email through the SMTP server set in .env (Brevo, Gmail, etc.).
# Sidney Cerami wrote this for Forgot Username (10/20/2026); it now lives here so any
# feature can send email without copying the SMTP code.
#
# Settings: SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASSWORD, SMTP_FROM (default SMTP_USER)

import os
import smtplib
from email.message import EmailMessage


def _settings():
    user = os.getenv("SMTP_USER")
    return {
        "host": os.getenv("SMTP_HOST"),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": user,
        "password": os.getenv("SMTP_PASSWORD"),
        "sender": os.getenv("SMTP_FROM", user),
    }


def email_is_configured():
    """True when every SMTP setting needed to send is filled in."""
    s = _settings()
    return all((s["host"], s["user"], s["password"], s["sender"]))


def send_email(to, subject, body):
    """Send one email. Raises an error if it can't be sent, so the caller can decide what to show."""
    s = _settings()

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = s["sender"]
    message["To"] = to
    message.set_content(body)

    with smtplib.SMTP(s["host"], s["port"], timeout=10) as smtp:
        smtp.starttls()   # encrypt the connection before sending the password
        smtp.login(s["user"], s["password"])
        smtp.send_message(message)
