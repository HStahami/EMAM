import asyncio
import base64
from contextvars import ContextVar
from datetime import datetime, timezone
import os
import re
import smtplib
import time
from email.message import EmailMessage
from typing import Any, Callable, Dict, List, Optional, Tuple
import anyio
import httpx
from app.config import resolve_portal_url, settings

_EMAIL_LOG_SINK: ContextVar[Optional[List[Dict[str, Any]]]] = ContextVar("_EMAIL_LOG_SINK", default=None)

EMOJI_PATTERN = re.compile(
    "["
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F300-\U0001F5FF"  # symbols & pictographs
    "\U0001F680-\U0001F6FF"  # transport & map symbols
    "\U0001F1E0-\U0001F1FF"  # flags (iOS)
    "\U00002702-\U000027B0"
    "\U000024C2-\U0001F251"
    "\U0001F900-\U0001F9FF"  # Supplemental Symbols and Pictographs
    "\U0001FA70-\U0001FAFF"  # Symbols and Pictographs Extended-A
    "\U00002600-\U000026FF"  # Misc symbols
    "]+",
    flags=re.UNICODE
)

HTML_TAG_PATTERN = re.compile(r"<[^>]*?>")


def contains_emoji(text: str) -> bool:
    """Checks if the given string contains any emoji character."""
    if not text:
        return False
    return bool(EMOJI_PATTERN.search(str(text)))


def sanitize_text(text: str) -> str:
    """Strips HTML tags, emojis, control characters, and trims whitespace."""
    if not text:
        return ""
    cleaned = HTML_TAG_PATTERN.sub("", str(text))
    cleaned = EMOJI_PATTERN.sub("", cleaned)
    cleaned = cleaned.replace("\x00", "").replace("\r", "").strip()
    return cleaned


def build_base_email_html(
    title: str,
    recipient_name: str,
    body_html: str,
    highlight_box_html: str = "",
    button_label: str = "",
    button_url: str = "",
    sub_note_html: str = "",
    badge_label: str = ""
) -> str:
    """
    Renders the unified, professional email template for Emam.
    Fully compatible with Gmail, Outlook, Apple Mail, mobile & desktop clients,
    including dark-mode resilience for Emam burgundy and gold branding.
    """
    badge_html = (
        f'''<div style="display: inline-block; background-color: #faf5f0; border: 1px solid #f0ceb3; color: #690e1f; font-size: 11px; font-weight: 700; padding: 4px 10px; border-radius: 4px; letter-spacing: 0.5px; text-transform: uppercase; margin-bottom: 12px;">{badge_label}</div>'''
        if badge_label else ""
    )

    resolved_button_url = resolve_portal_url(button_url, settings) if button_url else ""
    button_markup = ""
    if button_label and resolved_button_url:
        button_markup = f'''
        <div style="text-align: center; margin: 26px 0 14px 0;">
          <a href="{resolved_button_url}" style="background-color: #690e1f; background-image: linear-gradient(135deg, #690e1f 0%, #8b152b 100%); color: #fdfdfd !important; text-decoration: none; padding: 13px 32px; border-radius: 8px; border: 1px solid #f1a32a; font-weight: bold; font-size: 14px; display: inline-block; letter-spacing: 0.5px; box-shadow: 0 2px 6px rgba(105, 14, 31, 0.25);">{button_label}</a>
        </div>
        <div style="text-align: center; font-size: 11.5px; color: #6b4e54; margin-bottom: 16px;">
          Direct Link: <a href="{resolved_button_url}" style="color: #690e1f; word-break: break-all;">{resolved_button_url}</a>
        </div>
        '''

    sub_note_markup = f'''<div style="margin-top: 20px; font-size: 12.5px; color: #6b4e54; line-height: 1.55; border-top: 1px dashed #e8d8cd; padding-top: 14px;">{sub_note_html}</div>''' if sub_note_html else ""

    official_email = "info.emam.uk@gmail.com"
    official_phone = "+92 317 3141721"

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="color-scheme" content="light only">
  <meta name="supported-color-schemes" content="light only">
  <title>{title}</title>
  <style>
    :root {{
      color-scheme: light only;
      supported-color-schemes: light only;
    }}
  </style>
</head>
<body style="margin: 0; padding: 0; background-color: #faf5f0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #220d12; -webkit-font-smoothing: antialiased;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color: #faf5f0; padding: 32px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width: 600px; background-color: #fdfdfd; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 16px rgba(44, 5, 13, 0.08); border: 1px solid #e8d8cd;">
          
          <!-- BRAND HEADER (linear-gradient prevents Gmail iOS Dark Mode inversion) -->
          <tr>
            <td style="background-color: #690e1f; background-image: linear-gradient(135deg, #2c050d 0%, #690e1f 65%, #8b152b 100%); padding: 24px 24px 20px 24px; text-align: center; border-bottom: 3px solid #f1a32a;">
              <table role="presentation" cellpadding="0" cellspacing="0" style="margin: 0 auto; text-align: center;">
                <tr>
                  <td align="center">
                    <img src="cid:emam_brand_logo" alt="Emam Logo" width="54" height="54" style="display: block; border-radius: 12px; margin: 0 auto 8px auto; border: 1.5px solid #f1a32a;" />
                    <div style="font-size: 24px; font-weight: 800; color: #f1a32a; letter-spacing: 2px; text-transform: uppercase; line-height: 1.2;">Emam</div>
                    <div style="font-size: 11px; color: #f0ceb3; text-transform: uppercase; letter-spacing: 1.5px; margin-top: 4px;">Language and Technology Training Platform</div>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- MAIN CONTENT BODY -->
          <tr>
            <td style="padding: 32px 28px; background-color: #fdfdfd;">
              {badge_html}
              <h1 style="color: #690e1f; font-size: 20px; font-weight: 700; margin: 0 0 16px 0; line-height: 1.4;">{title}</h1>
              <p style="font-size: 15px; color: #220d12; margin: 0 0 14px 0;">Dear <strong>{recipient_name}</strong>,</p>
              
              <div style="font-size: 14.5px; line-height: 1.65; color: #3d2429;">
                {body_html}
              </div>

              {highlight_box_html}
              {button_markup}
              {sub_note_markup}
            </td>
          </tr>

          <!-- FOOTER -->
          <tr>
            <td style="background-color: #faf5f0; border-top: 1px solid #e8d8cd; padding: 22px 24px; text-align: center; font-size: 12px; color: #6b4e54; line-height: 1.6;">
              <div style="font-weight: 600; color: #690e1f; margin-bottom: 4px;">Emam &bull; Admissions &amp; Academic Office</div>
              <div>Official Email: <a href="mailto:{official_email}" style="color: #690e1f; text-decoration: none;">{official_email}</a> | WhatsApp: <strong>{official_phone}</strong></div>
              <div style="margin-top: 8px; font-size: 11px; color: #8c7075;">This is an official administrative email. Please keep your account credentials secure.</div>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>'''
    return html


def create_table_box(rows: List[Tuple[str, str, bool]], border_color: str = "#690e1f", bg_color: str = "#faf5f0") -> str:
    """
    Renders a styled key-value highlight box.
    rows: list of tuples (Label, Value, is_monospace)
    """
    rows_html = ""
    for label, val, is_code in rows:
        val_display = (
            f'<span style="font-family: Consolas, Monaco, monospace; font-weight: bold; background-color: #f3e8e2; color: #220d12; border: 1px solid #e2cbbd; padding: 2px 7px; border-radius: 4px; font-size: 13.5px;">{val}</span>'
            if is_code else
            f'<span style="font-weight: 600; color: #220d12;">{val}</span>'
        )
        rows_html += f'''
        <tr>
          <td style="padding: 7px 0; color: #6b4e54; font-size: 13.5px; width: 38%; vertical-align: top;">{label}:</td>
          <td style="padding: 7px 0; font-size: 13.5px; vertical-align: top;">{val_display}</td>
        </tr>
        '''
    return f'''
    <div style="background-color: {bg_color}; border: 1px solid #e8d8cd; border-left: 4px solid {border_color}; border-radius: 8px; padding: 18px 20px; margin: 20px 0;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse: collapse;">
        {rows_html}
      </table>
    </div>
    '''


def _find_brand_logo_bytes() -> Optional[bytes]:
    """Loads the official Emam logo bytes if available on disk."""
    candidates = [
        os.path.join(os.path.dirname(__file__), "..", "emam-brand-logo.jpg"),
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "frontend", "public", "emam-brand-logo.jpg"),
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    return f.read()
            except Exception as img_err:
                print(f"[EMAIL LOGO WARNING] Could not read brand logo: {img_err}")
    return None


def _is_sensitive_email(subject: str, body: str) -> bool:
    """Detects credential/password emails so secrets are never persisted in email logs."""
    combined = f"{subject} {body}".lower()
    markers = ("temporary password", "login credentials", "portal login credentials", "password:")
    return any(m in combined for m in markers)


async def _insert_email_logs(docs: List[Dict[str, Any]]) -> None:
    if not docs:
        return
    try:
        from app.database import get_db
        db = get_db()
        if db is None:
            return
        if len(docs) == 1:
            await db.email_logs.insert_one(docs[0])
        else:
            await db.email_logs.insert_many(docs)
    except Exception as log_err:
        print(f"[EMAIL LOG WARNING] Could not persist email log: {log_err}")


def _record_email_log(
    to_email: str,
    subject: str,
    body: str,
    html_body: Optional[str],
    provider: str,
    status: str,
    attempts: int,
    error: Optional[str] = None,
    provider_message_id: Optional[str] = None,
) -> None:
    is_sensitive = _is_sensitive_email(subject, body)
    doc: Dict[str, Any] = {
        "to_email": to_email,
        "subject": subject,
        "provider": provider,
        "status": status,
        "attempts": attempts,
        "error": error,
        "provider_message_id": provider_message_id,
        "is_sensitive": is_sensitive,
        "can_retry": (status == "failed") and (not is_sensitive),
        "created_at": datetime.now(timezone.utc),
    }
    if not is_sensitive:
        doc["retry_payload"] = {
            "to_email": to_email,
            "subject": subject,
            "body": body,
            "html_body": html_body,
        }

    sink = _EMAIL_LOG_SINK.get(None)
    if sink is not None:
        sink.append(doc)
        return

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_insert_email_logs([doc]))
    except RuntimeError:
        pass


def get_active_email_provider() -> str:
    mode = (getattr(settings, "EMAIL_PROVIDER", "auto") or "auto").strip().lower()
    has_resend = bool(getattr(settings, "RESEND_API_KEY", "").strip())
    has_smtp = bool(settings.SMTP_USERNAME and settings.SMTP_PASSWORD)

    if mode == "resend" and has_resend:
        return "resend"
    if mode == "smtp" and has_smtp:
        return "smtp"
    if has_resend:
        return "resend"
    if has_smtp:
        return "smtp"
    return "mock"


def _send_via_resend(
    to_email: str,
    subject: str,
    body: str,
    html_body: Optional[str],
    sender_addr: str,
) -> Tuple[bool, Optional[str], Optional[str]]:
    api_key = getattr(settings, "RESEND_API_KEY", "").strip()
    if not api_key:
        return False, None, "RESEND_API_KEY not configured"

    payload: Dict[str, Any] = {
        "from": f"Emam <{sender_addr}>",
        "to": [to_email],
        "reply_to": "info.emam.uk@gmail.com",
        "subject": subject,
        "text": body,
    }
    if html_body:
        payload["html"] = html_body
        if "cid:emam_brand_logo" in html_body:
            logo_bytes = _find_brand_logo_bytes()
            if logo_bytes:
                payload["attachments"] = [
                    {
                        "filename": "emam-brand-logo.jpg",
                        "content": base64.b64encode(logo_bytes).decode("ascii"),
                        "content_id": "emam_brand_logo",
                    }
                ]

    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            if 200 <= resp.status_code < 300:
                data = resp.json() if resp.content else {}
                return True, data.get("id"), None
            return False, None, f"Resend HTTP {resp.status_code}: {resp.text[:250]}"
    except Exception as exc:
        return False, None, str(exc)


def _send_via_smtp(
    to_email: str,
    subject: str,
    body: str,
    html_body: Optional[str],
    sender_addr: str,
) -> Tuple[bool, Optional[str]]:
    if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
        return False, "SMTP credentials not configured"

    msg = EmailMessage()
    msg.set_content(body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
        img_data = _find_brand_logo_bytes()
        if img_data:
            try:
                msg.get_payload()[1].add_related(
                    img_data,
                    maintype="image",
                    subtype="jpeg",
                    cid="<emam_brand_logo>",
                )
            except Exception as img_err:
                print(f"[EMAIL LOGO WARNING] Could not attach inline logo: {img_err}")

    msg["Subject"] = subject
    msg["From"] = f"Emam <{sender_addr}>"
    msg["Reply-To"] = "info.emam.uk@gmail.com"
    msg["To"] = to_email

    server = None
    try:
        server = smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT, timeout=8.0)
        server.starttls()
        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(msg)
        return True, None
    except Exception as exc:
        return False, str(exc)
    finally:
        if server is not None:
            try:
                server.quit()
            except Exception:
                pass


def send_email(to_email: str, subject: str, body: str, html_body: Optional[str] = None) -> bool:
    """
    Enterprise email dispatcher:
    1. Prefers Resend transactional API if RESEND_API_KEY is configured.
    2. Falls back to SMTP with automatic retry and exponential backoff.
    3. Safely falls back to mock mode in local development when no transport is configured.
    4. Persists delivery telemetry into `email_logs` (sensitive password emails redacted).
    """
    sender_addr = settings.EMAIL_FROM or settings.SMTP_USERNAME or "info.emam.uk@gmail.com"
    has_resend = bool(getattr(settings, "RESEND_API_KEY", "").strip())
    has_smtp = bool(settings.SMTP_USERNAME and settings.SMTP_PASSWORD)
    max_retries = max(1, int(getattr(settings, "EMAIL_MAX_RETRIES", 2)))
    preferred = (getattr(settings, "EMAIL_PROVIDER", "auto") or "auto").strip().lower()

    if not has_resend and not has_smtp:
        print(f"\n[MOCK EMAIL] To: {to_email} | Subject: {subject}\n{body}\n")
        _record_email_log(to_email, subject, body, html_body, provider="mock", status="mocked", attempts=1)
        return True

    providers: List[str] = []
    if preferred == "smtp":
        if has_smtp:
            providers.append("smtp")
        if has_resend:
            providers.append("resend")
    else:
        if has_resend:
            providers.append("resend")
        if has_smtp:
            providers.append("smtp")

    total_attempts = 0
    last_error: Optional[str] = None
    used_provider = providers[0]

    for provider in providers:
        used_provider = provider
        for attempt in range(max_retries):
            total_attempts += 1
            if provider == "resend":
                ok, msg_id, err = _send_via_resend(to_email, subject, body, html_body, sender_addr)
            else:
                ok, err = _send_via_smtp(to_email, subject, body, html_body, sender_addr)
                msg_id = None

            if ok:
                print(f"Email sent successfully to {to_email} via {provider}")
                _record_email_log(
                    to_email, subject, body, html_body,
                    provider=provider, status="sent", attempts=total_attempts,
                    provider_message_id=msg_id,
                )
                return True

            last_error = err
            if attempt + 1 < max_retries:
                time.sleep(0.5 * (attempt + 1))

    print(f"ERROR: Failed to send email to {to_email}. Error: {last_error}")
    _record_email_log(
        to_email, subject, body, html_body,
        provider=used_provider, status="failed", attempts=total_attempts,
        error=last_error,
    )
    return False


async def dispatch_emails_concurrently(*calls: Tuple[Callable[..., Any], tuple, dict]) -> List[Any]:
    """
    Executes multiple synchronous email functions concurrently in worker threads
    and persists collected `email_logs` in a single batch on the main event loop.
    """
    if not calls:
        return []

    sink: List[Dict[str, Any]] = []
    token = _EMAIL_LOG_SINK.set(sink)

    async def _run_one(fn: Callable[..., Any], args: tuple, kwargs: dict) -> Any:
        try:
            return await anyio.to_thread.run_sync(lambda: fn(*args, **kwargs))
        except Exception as exc:
            print(f"[CONCURRENT EMAIL ERROR] {getattr(fn, '__name__', 'email')}: {exc}")
            return False

    try:
        results = await asyncio.gather(*[_run_one(fn, args, kwargs) for fn, args, kwargs in calls])
    finally:
        _EMAIL_LOG_SINK.reset(token)

    if sink:
        await _insert_email_logs(sink)

    return list(results)


def send_admission_alert(student_name: str, student_email: str, student_phone: str, form_id: str, course_name: str = "Modern Standard Arabic") -> bool:
    """Alert sent to Institute Admin when a new admission is submitted."""
    subject = f"New Admission Alert — Form #{form_id[:8]} — Emam"
    body = f"""New Admission Alert - Emam

An applicant has submitted an admission application.

Application Details:
- Form ID: {form_id}
- Applicant Name: {student_name}
- Email: {student_email}
- Contact / WhatsApp: {student_phone}
- Course: {course_name}

Please review the application and verify payment in the Admin Portal.
"""
    table = create_table_box([
        ("Form ID", form_id, True),
        ("Applicant Name", student_name, False),
        ("Email Address", student_email, False),
        ("Contact / WhatsApp", student_phone, False),
        ("Course", course_name, False)
    ], border_color="#690e1f")

    html_body = build_base_email_html(
        title="New Admission Application Received",
        recipient_name="Admissions Administrator",
        badge_label="New Admission Alert",
        body_html=f"<p>A prospective student has submitted an admission application for <strong>{course_name}</strong>. Details are recorded below:</p>",
        highlight_box_html=table,
        sub_note_html="Please verify fee payment proof upon receipt and proceed with admission approval in the Admin Portal."
    )
    return send_email(settings.INSTITUTE_NOTIFICATION_EMAIL or settings.EMAIL_FROM, subject, body, html_body)


def send_fee_instructions_email(
    student_name: str,
    student_email: str,
    form_id: str,
    course_name: str = "Modern Standard Arabic"
) -> bool:
    """Sends fee payment instructions to the applicant immediately after admission submission."""
    subject = f"Admission Application Received & Fee Instructions — Form #{form_id[:8]}"

    bank_name = settings.FEE_BANK_NAME
    account_title = settings.FEE_ACCOUNT_TITLE
    account_number = settings.FEE_ACCOUNT_NUMBER
    iban = settings.FEE_IBAN
    raast_id = settings.FEE_RAAST_ID
    easypaisa_jazzcash = settings.FEE_EASYPAISA_JAZZCASH
    whatsapp = settings.FEE_VERIFICATION_WHATSAPP
    verification_email = settings.FEE_VERIFICATION_EMAIL

    body = f"""Dear {student_name},

Assalamu Alaikum wa Rahmatullah,

Thank you for applying for admission to Emam for {course_name}.

Your application reference ID is: {form_id}

==================================================
FEE PAYMENT INSTRUCTIONS
==================================================
Please proceed with your fee payment using any of the following accounts:

1. Bank Transfer:
   - Bank Name: {bank_name}
   - Account Title: {account_title}
   - Account Number: {account_number}
   - IBAN: {iban}

2. Raast Instant Pay:
   - Raast ID: {raast_id}

3. Mobile Wallets (EasyPaisa / JazzCash):
   - Account: {easypaisa_jazzcash}

==================================================
PAYMENT VERIFICATION STEPS:
==================================================
Once your payment is transferred:
1. Take a clear screenshot or receipt of the transaction.
2. Send the receipt along with your Form ID ({form_id}) and Full Name via WhatsApp to: {whatsapp} or Email to: {verification_email}.

NEXT STEPS:
As soon as our finance department confirms your fee receipt:
- The Administration will approve your admission.
- You will receive an official email containing your unique Student ID, temporary portal password, and direct portal login link.
- You will then log in to the Student Portal to begin your learning journey.

JazakAllah Khair,
Admissions Office
Emam
"""
    table_bank = create_table_box([
        ("Application Form ID", form_id, True),
        ("Bank Name", bank_name, False),
        ("Account Title", account_title, False),
        ("Account Number", account_number, True),
        ("IBAN", iban, True),
        ("Raast Instant Pay", raast_id, True),
        ("EasyPaisa / JazzCash", easypaisa_jazzcash, False)
    ], border_color="#d4af37", bg_color="#fffdf7")

    clean_wa = re.sub(r'[^0-9]', '', whatsapp)
    wa_link = f"https://wa.me/{clean_wa}?text=Assalamu%20Alaikum,%20here%20is%20my%20fee%20payment%20receipt%20for%20Form%20ID:%20{form_id}"

    html_body = build_base_email_html(
        title="Admission Application Received & Fee Instructions",
        recipient_name=student_name,
        badge_label="Application Registered",
        body_html=f'''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>Thank you for applying for admission to <strong>{course_name}</strong> at Emam. Your application has been registered successfully.</p>
        <p>To confirm your seat, please complete your fee transfer using any of the official institute accounts below:</p>
        ''',
        highlight_box_html=table_bank,
        button_label="Submit Payment Receipt via WhatsApp",
        button_url=wa_link,
        sub_note_html=f'''
        <strong>Payment Verification Steps:</strong><br/>
        1. Transfer the fee through Bank, Raast, or Mobile Wallet.<br/>
        2. Take a screenshot or receipt of the completed payment.<br/>
        3. Send your receipt along with your Form ID (<code>{form_id}</code>) via WhatsApp (<strong>{whatsapp}</strong>) or email (<strong>{verification_email}</strong>).<br/><br/>
        Upon fee verification, your admission will be approved and your <strong>Student Portal login ID and temporary password</strong> will be emailed to you immediately.
        '''
    )

    return send_email(student_email, subject, body, html_body)


def send_class_assignment_email(
    student_name: str,
    student_email: str,
    student_code: str,
    slot: str,
    instructor: str,
    login_url: Optional[str] = None
) -> bool:
    """Notifies student when class slot and instructor are assigned."""
    target_login_url = resolve_portal_url(
        login_url or getattr(settings, "STUDENT_PORTAL_URL", "") or "/student/login",
        settings,
    )
    subject = "Class Schedule & Instructor Assigned — Emam"

    body = f"""Dear {student_name},

Assalamu Alaikum wa Rahmatullah,

Great news! Your class schedule and instructor have been officially finalized.

Class Assignment Details:
------------------------------------------
Student ID: {student_code}
Assigned Slot: {slot}
Assigned Instructor: {instructor}
Student Portal: {target_login_url}
------------------------------------------

Important Instructions:
1. Please ensure you are available on your scheduled class timings.
2. Your assigned instructor will connect with you via the Student Portal and provide further guidance.
3. Log in to your Student Portal to view your timetable, course materials, and the Touch-Typing Lab.

JazakAllah Khair,
Emam Team
"""

    table = create_table_box([
        ("Student ID", student_code, True),
        ("Assigned Slot", slot, False),
        ("Assigned Instructor", instructor, False)
    ], border_color="#690e1f")

    html_body = build_base_email_html(
        title="Class Schedule & Instructor Assigned",
        recipient_name=student_name,
        badge_label="Class Scheduled",
        body_html='''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>Great news! Your class schedule and instructor assignment have been finalized by the Academic Office.</p>
        ''',
        highlight_box_html=table,
        button_label="Access Student Portal",
        button_url=target_login_url,
        sub_note_html='''
        <strong>Important Instructions:</strong><br/>
        • Please ensure you are online at your scheduled class timings.<br/>
        • Your instructor will reach out to you through the portal with class materials.<br/>
        • Keep practicing on the <strong>Arabic Touch-Typing Lab</strong> in your portal to build keyboard fluency.
        '''
    )

    return send_email(student_email, subject, body, html_body)


def send_contact_inquiry_alert(
    sender_name: str,
    sender_email: str,
    sender_phone: str,
    inquiry_subject: str,
    message_text: str
) -> bool:
    """Alerts Institute Admin when a public visitor submits a contact/inquiry message."""
    subject = f"New Website Inquiry from {sender_name} — Emam"

    body = f"""New Contact Form Submission - Emam

Sender Details:
- Name: {sender_name}
- Email: {sender_email}
- Phone: {sender_phone or 'Not Provided'}
- Subject: {inquiry_subject}

Message:
{message_text}
"""
    table = create_table_box([
        ("Sender Name", sender_name, False),
        ("Email Address", sender_email, False),
        ("Phone / WhatsApp", sender_phone or "Not Provided", False),
        ("Subject", inquiry_subject, False),
        ("Message Content", message_text, False)
    ], border_color="#690e1f")

    html_body = build_base_email_html(
        title="New Website Inquiry Received",
        recipient_name="Support Administrator",
        badge_label="Contact Us Inquiry",
        body_html="<p>A website visitor has submitted an inquiry through the Contact Us form:</p>",
        highlight_box_html=table,
        sub_note_html="Please respond to the inquirer directly at their email address or phone number."
    )

    return send_email(settings.INSTITUTE_NOTIFICATION_EMAIL or settings.EMAIL_FROM, subject, body, html_body)


def send_contact_acknowledgment_email(
    sender_name: str,
    sender_email: str,
    inquiry_subject: str
) -> bool:
    """Automated courtesy auto-reply to visitor acknowledging receipt of their message."""
    subject = "Thank you for contacting Emam"

    body = f"""Dear {sender_name},

Assalamu Alaikum wa Rahmatullah,

Thank you for reaching out to Emam.

We have received your inquiry regarding: "{inquiry_subject}".

Our admissions and support team is reviewing your message and will get back to you shortly via this email address.

If your query is urgent, you can also contact us directly via WhatsApp at {settings.INSTITUTE_WHATSAPP_NUMBER}.

JazakAllah Khair,
Support & Admissions Team
Emam
"""

    html_body = build_base_email_html(
        title="We Have Received Your Message",
        recipient_name=sender_name,
        badge_label="Inquiry Acknowledgment",
        body_html=f'''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>Thank you for reaching out to <strong>Emam</strong>. We have received your inquiry regarding:</p>
        <div style="background: #f8fafc; border-left: 3px solid #690e1f; padding: 12px 16px; margin: 16px 0; font-style: italic; color: #1e293b;">
          "{inquiry_subject}"
        </div>
        <p>Our team is reviewing your message and will respond to you shortly via this email address.</p>
        <p>In the meantime, feel free to explore our courses and educational programs on our website.</p>
        ''',
        button_label="Visit Institute Website",
        button_url=resolve_portal_url("/", settings),
        sub_note_html=f"For urgent matters, you may also message our official WhatsApp support desk at <strong>{settings.INSTITUTE_WHATSAPP_NUMBER}</strong>."
    )

    return send_email(sender_email, subject, body, html_body)


def send_admission_cancellation_email(
    student_name: str,
    student_email: str,
    form_id: str,
    course_name: str = "Modern Standard Arabic",
    reason: Optional[str] = None
) -> bool:
    """Notifies applicant when their admission application is canceled or closed."""
    subject = f"Update regarding your Admission Application — Form #{form_id[:8]}"

    effective_reason = (reason.strip() if reason and reason.strip() else "Administrative review / Fee verification pending")

    body = f"""Dear {student_name},

Assalamu Alaikum wa Rahmatullah,

We are writing to provide you with an update regarding your admission application for {course_name} (Form ID: {form_id}).

Your application has been marked as Canceled by the Admissions Office.

Reason for Cancellation:
{effective_reason}

If you believe this status was updated in error, or if you have already submitted your payment proof, please reach out immediately to our Admissions Office with your Form ID ({form_id}) via WhatsApp at {settings.FEE_VERIFICATION_WHATSAPP} or email at {settings.FEE_VERIFICATION_EMAIL}.

JazakAllah Khair,
Admissions Office
Emam
"""

    table = create_table_box([
        ("Application Form ID", form_id, True),
        ("Course Name", course_name, False),
        ("Application Status", "Canceled / Inactive", False),
        ("Reason for Cancellation", effective_reason, False)
    ], border_color="#ef4444", bg_color="#fef2f2")

    html_body = build_base_email_html(
        title="Admission Application Status Update",
        recipient_name=student_name,
        badge_label="Status Update",
        body_html=f'''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>We are writing to update you on your application for <strong>{course_name}</strong> at Emam.</p>
        <p>Your application status has been updated to <strong>Canceled</strong> by the Admissions Office.</p>
        ''',
        highlight_box_html=table,
        sub_note_html=f'''
        <strong>Need Assistance or Have Questions?</strong><br/>
        If you have already transferred your fee, or believe this was marked in error, please contact our Admissions Helpdesk with your Form ID (<code>{form_id}</code>) via WhatsApp at <strong>{settings.FEE_VERIFICATION_WHATSAPP}</strong> or email at <strong>{settings.FEE_VERIFICATION_EMAIL}</strong> so we can resolve this promptly for you.
        '''
    )

    return send_email(student_email, subject, body, html_body)


def send_instructor_application_alert(
    instructor_name: str,
    instructor_email: str,
    instructor_phone: str,
    form_id: str,
    specialization: str = "Classical Arabic & Syntax"
) -> bool:
    """Alerts Super Admin when a new faculty teaching application is submitted."""
    subject = f"New Faculty Application: {instructor_name} ({specialization})"
    admin_email = getattr(settings, "ADMIN_ALERT_EMAIL", None) or getattr(settings, "INSTITUTE_NOTIFICATION_EMAIL", None) or "tahami@emam.uk"

    body = f"""New Faculty Application Received!

Applicant Name: {instructor_name}
Email Address: {instructor_email}
Contact Number: {instructor_phone}
Specialization: {specialization}
Application ID: {form_id}

Please log in to the Emam Admin Portal to review credentials, resume, and approve/cancel this faculty member.
"""

    table = create_table_box([
        ("Application ID", form_id, True),
        ("Applicant Name", instructor_name, False),
        ("Email Address", instructor_email, False),
        ("Contact Phone", instructor_phone, False),
        ("Specialization", specialization, True),
        ("Status", "Pending Super Admin Review", False)
    ], border_color="#690e1f")

    html_body = build_base_email_html(
        title="New Certified Faculty Application",
        recipient_name="Administrator",
        badge_label="Faculty Application",
        body_html=f'''
        <p>A new instructor application has been submitted through the Emam landing page faculty portal.</p>
        <p>Applicant <strong>{instructor_name}</strong> is applying to join the Emam teaching faculty.</p>
        ''',
        highlight_box_html=table,
        button_label="Open Admin Dashboard",
        button_url=resolve_portal_url("/admin", settings),
        sub_note_html="Review qualifications, teaching experience, and finalize instructor onboarding in the Admin Portal."
    )

    return send_email(admin_email, subject, body, html_body)


def send_instructor_application_ack(
    instructor_name: str,
    instructor_email: str,
    form_id: str,
    specialization: str = "Classical Arabic & Syntax"
) -> bool:
    """Sends confirmation to the instructor applicant that their application is under review."""
    subject = f"Emam Faculty Application Received — ID #{form_id[:8]}"

    body = f"""Dear {instructor_name},

Assalamu Alaikum wa Rahmatullah,

Thank you for applying to join the Certified Teaching Faculty at Emam.

We have received your application for the {specialization} teaching track (Application ID: {form_id}).
Our Academic Board reviews credentials, pedagogical experience, and schedule compatibility.

Next Steps:
1. Academic Credentials Review (typically 24-48 business hours).
2. If shortlisted, you will receive onboarding instructions and verification details.
3. Upon final approval, your official Instructor Portal account will be generated, and your profile will be published on the Emam Public Certified Faculty Directory.

JazakAllah Khair,
Academic Dean's Office
Emam
"""

    table = create_table_box([
        ("Application ID", form_id, True),
        ("Applicant Name", instructor_name, False),
        ("Teaching Track", specialization, True),
        ("Current Status", "Under Academic Review", False)
    ], border_color="#690e1f")

    html_body = build_base_email_html(
        title="Faculty Application Received",
        recipient_name=instructor_name,
        badge_label="Application Received",
        body_html=f'''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>Thank you for your interest in joining the certified teaching faculty at <strong>Emam</strong>.</p>
        <p>Your application for the <strong>{specialization}</strong> track has been logged into our academic evaluation queue.</p>
        ''',
        highlight_box_html=table,
        sub_note_html='''
        <strong>Next Steps:</strong><br/>
        Our Academic Review Board evaluates credentials, qualifications, and curriculum fit. Once approved, your Instructor Portal login credentials will be emailed to you, and your profile will be published in our Certified Faculty Directory.
        '''
    )

    return send_email(instructor_email, subject, body, html_body)


def send_instructor_cancellation_email(
    instructor_name: str,
    instructor_email: str,
    form_id: str,
    reason: Optional[str] = None
) -> bool:
    """Notifies instructor applicant if their application is rejected/canceled."""
    subject = f"Update regarding your Emam Faculty Application — #{form_id[:8]}"
    effective_reason = (reason.strip() if reason and reason.strip() else "Academic prerequisites or current faculty intake quota fulfilled")

    body = f"""Dear {instructor_name},

Assalamu Alaikum wa Rahmatullah,

Thank you for your interest in teaching at Emam and for submitting your credentials (Application ID: {form_id}).

After careful evaluation by the Academic Board, we regret to inform you that we are unable to proceed with your faculty appointment at this time.

Reason / Decision Notes:
{effective_reason}

We appreciate the time you took to apply and wish you the very best in your academic and teaching endeavors.

JazakAllah Khair,
Academic Dean's Office
Emam
"""

    table = create_table_box([
        ("Application ID", form_id, True),
        ("Status", "Canceled / Not Selected", False),
        ("Reason / Notes", effective_reason, False)
    ], border_color="#ef4444", bg_color="#fef2f2")

    html_body = build_base_email_html(
        title="Faculty Application Status Update",
        recipient_name=instructor_name,
        badge_label="Status Update",
        body_html=f'''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>Thank you for submitting your application to join the certified teaching faculty at Emam.</p>
        <p>After careful evaluation, we are unable to approve your application for the current academic session.</p>
        ''',
        highlight_box_html=table,
        sub_note_html="You may re-apply in future intake cycles when new faculty slots open across our curriculum tracks."
    )

    return send_email(instructor_email, subject, body, html_body)


def send_instructor_deactivation_email(
    instructor_name: str,
    instructor_email: str,
    reason: Optional[str] = None
) -> bool:
    """Notifies instructor when their account is deactivated by Admin."""
    subject = "Notice regarding your Emam Faculty Account Status"
    effective_reason = (reason.strip() if reason and reason.strip() else "Administrative restructuring or schedule adjustment")

    body = f"""Dear {instructor_name},

Assalamu Alaikum wa Rahmatullah,

This email is to notify you that your Instructor Portal account at Emam has been deactivated.

Reason / Administrative Notes:
{effective_reason}

Your profile has been unlisted from the public faculty directory, and active class schedules have been paused. If you believe this action was taken in error or require further clarification, please contact our Academic Office.

Official Contact: info.emam.uk@gmail.com | WhatsApp: +92 317 3141721

JazakAllah Khair,
Academic Dean's Office
Emam
"""

    table = create_table_box([
        ("Account Holder", instructor_name, False),
        ("Registered Email", instructor_email, False),
        ("Account Status", "Deactivated / Inactive", False),
        ("Reason / Notes", effective_reason, False)
    ], border_color="#ef4444", bg_color="#fef2f2")

    html_body = build_base_email_html(
        title="Faculty Account Status Update",
        recipient_name=instructor_name,
        badge_label="Account Deactivated",
        body_html=f'''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>This is to inform you that your official instructor profile at <strong>Emam</strong> has been transitioned to <strong>Deactivated (Inactive)</strong> status.</p>
        <p>During this period, active cohort sessions and faculty directory listings are paused.</p>
        ''',
        highlight_box_html=table,
        sub_note_html="For inquiries regarding this status change or account reinstatement, please contact our Academic Office directly."
    )

    return send_email(instructor_email, subject, body, html_body)


def send_instructor_reactivation_email(
    instructor_name: str,
    instructor_email: str
) -> bool:
    """Notifies instructor when their account is reactivated by Admin."""
    subject = "Your Emam Faculty Account has been Reactivated"
    target_login_url = resolve_portal_url(
        getattr(settings, "INSTRUCTOR_PORTAL_URL", "") or "/instructor/login",
        settings,
    )

    body = f"""Dear {instructor_name},

Assalamu Alaikum wa Rahmatullah,

We are pleased to inform you that your Instructor Portal account at Emam has been successfully reactivated.

You may now log in to the Instructor Portal with your existing credentials to access your teaching dashboard and assigned student cohorts.

Portal Link: {target_login_url}

JazakAllah Khair,
Academic Dean's Office
Emam
"""

    table = create_table_box([
        ("Account Holder", instructor_name, False),
        ("Registered Email", instructor_email, False),
        ("Account Status", "Active / Restored", False)
    ], border_color="#10b981", bg_color="#f0fdf4")

    html_body = build_base_email_html(
        title="Faculty Account Reactivated",
        recipient_name=instructor_name,
        badge_label="Account Restored",
        body_html=f'''
        <p>Assalamu Alaikum wa Rahmatullah,</p>
        <p>We are pleased to inform you that your certified faculty account at <strong>Emam</strong> has been officially <strong>reactivated</strong>.</p>
        <p>Your access to the Instructor Portal has been restored.</p>
        ''',
        highlight_box_html=table,
        button_label="Log In to Instructor Portal",
        button_url=target_login_url,
        sub_note_html="You may resume accessing your teaching dashboard, assigned classes, and student records."
    )

    return send_email(instructor_email, subject, body, html_body)
