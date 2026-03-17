"""
Email alert sender.
Sends an HTML email with:
  - Person details fetched from MongoDB
  - Profile image from DB (if available) as inline attachment
  - Live frame capture as attachment
"""

import smtplib
import base64
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from datetime import datetime

from config import EMAIL_SENDER, EMAIL_PASSWORD, SMTP_HOST, SMTP_PORT


def _b64_to_bytes(b64_str: str) -> bytes | None:
    try:
        return base64.b64decode(b64_str)
    except Exception:
        return None


def send_alert_email(
    recipient: str,
    reference_id: str,
    person_data: dict | None,
    live_frame_bytes: bytes,
    match_distance: float,
):
    # ── Extract fields safely ────────────────────────────────────────────────
    name         = (person_data or {}).get("name") or "Unknown"

    metadata     = (person_data or {}).get("metadata", {})
    db_image_b64 = (person_data or {}).get("image_base64", "")
    detected_at  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if name == "Unknown":
        print(f"[Email] Warning: name is Unknown for {reference_id} — person_data: {person_data}")

    # ── Build HTML ───────────────────────────────────────────────────────────
    meta_rows = "".join(
        f"<tr><td style='padding:4px 8px;font-weight:bold;color:#555'>{k}</td>"
        f"<td style='padding:4px 8px'>{v}</td></tr>"
        for k, v in metadata.items()
    )

    html = f"""
    <html><body style="font-family:Arial,sans-serif;color:#222;max-width:600px;margin:auto">

      <div style="background:#c0392b;padding:16px 20px;border-radius:8px 8px 0 0">
        <h2 style="color:#fff;margin:0">🚨 CCTV Face Match Alert</h2>
        <p style="color:rgba(255,255,255,0.85);margin:4px 0 0;font-size:13px">
          Detected at {detected_at}
        </p>
      </div>

      <div style="background:#fdf3f3;border:1px solid #f0c0c0;border-top:none;
                  padding:20px;border-radius:0 0 8px 8px">

        <h3 style="margin:0 0 12px;color:#c0392b;font-size:20px">{name}</h3>

        <table style="border-collapse:collapse;width:100%">
          <tr style="background:#fff">
            <td style="padding:6px 10px;font-weight:bold;color:#555;width:140px">Name</td>
            <td style="padding:6px 10px;font-weight:600;color:#222">{name}</td>
          </tr>
          <tr style="background:#f9f9f9">
            <td style="padding:6px 10px;font-weight:bold;color:#555">Reference ID</td>
            <td style="padding:6px 10px"><code style="background:#eee;padding:2px 6px;border-radius:4px">{reference_id}</code></td>
          </tr>
          <tr style="background:#f9f9f9">
            <td style="padding:6px 10px;font-weight:bold;color:#555">Match Distance</td>
            <td style="padding:6px 10px">{match_distance:.4f}</td>
          </tr>
          {meta_rows}
        </table>

        <h3 style="margin:20px 0 8px;color:#333">📷 Live Capture</h3>
        <img src="cid:live_frame"
             style="max-width:100%;border:2px solid #c0392b;border-radius:6px"/>
    """

    if db_image_b64:
        html += """
        <h3 style="margin:20px 0 8px;color:#333">🪪 Profile Image (Database)</h3>
        <img src="cid:db_image"
             style="max-width:240px;border:2px solid #2c3e50;border-radius:6px"/>
        """

    html += """
      </div>
    </body></html>
    """

    # ── Assemble MIME ────────────────────────────────────────────────────────
    msg = MIMEMultipart("related")
    msg["Subject"] = f"[ALERT] Face Match: {name} — {reference_id}"
    msg["From"]    = EMAIL_SENDER
    msg["To"]      = recipient

    alternative = MIMEMultipart("alternative")
    alternative.attach(MIMEText(html, "html"))
    msg.attach(alternative)

    live_img = MIMEImage(live_frame_bytes, _subtype="jpeg")
    live_img.add_header("Content-ID", "<live_frame>")
    live_img.add_header("Content-Disposition", "inline", filename="live_capture.jpg")
    msg.attach(live_img)

    if db_image_b64:
        db_bytes = _b64_to_bytes(db_image_b64)
        if db_bytes:
            db_img = MIMEImage(db_bytes)
            db_img.add_header("Content-ID", "<db_image>")
            db_img.add_header("Content-Disposition", "inline", filename="profile.jpg")
            msg.attach(db_img)

    # ── Send ─────────────────────────────────────────────────────────────────
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.sendmail(EMAIL_SENDER, recipient, msg.as_string())
        print(f"[Email] Alert sent to {recipient} — {name} ({reference_id})")
        return True
    except Exception as e:
        print(f"[Email] Failed: {e}")
        return False