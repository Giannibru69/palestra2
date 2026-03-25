"""
Brevo Email Service for PilatesFlow
Handles sending transactional emails:
- Welcome email with PIN
- Subscription expiry reminder (3 days before)
- Waitlist notification
"""
import os
from pathlib import Path
from dotenv import load_dotenv
import sib_api_v3_sdk
from sib_api_v3_sdk.rest import ApiException
import logging

# Load environment variables
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

logger = logging.getLogger(__name__)

# Configuration
SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'asdpowerhousepilates@gmail.com')
SENDER_NAME = "PowerHouse Pilates"

def get_api_instance():
    """Get configured Brevo API instance"""
    brevo_api_key = os.environ.get('BREVO_API_KEY')
    if not brevo_api_key:
        logger.error("BREVO_API_KEY not configured")
        return None
    
    configuration = sib_api_v3_sdk.Configuration()
    configuration.api_key['api-key'] = brevo_api_key
    return sib_api_v3_sdk.TransactionalEmailsApi(sib_api_v3_sdk.ApiClient(configuration))

def send_email(to_email: str, to_name: str, subject: str, html_content: str) -> dict:
    """
    Send a transactional email via Brevo
    Returns: {"success": bool, "message_id": str or None, "error": str or None}
    """
    api_instance = get_api_instance()
    if not api_instance:
        return {"success": False, "message_id": None, "error": "API not configured"}
    
    send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
        to=[{"email": to_email, "name": to_name}],
        sender={"email": SENDER_EMAIL, "name": SENDER_NAME},
        subject=subject,
        html_content=html_content
    )
    
    try:
        api_response = api_instance.send_transac_email(send_smtp_email)
        logger.info(f"Email sent to {to_email}: {api_response.message_id}")
        return {"success": True, "message_id": api_response.message_id, "error": None}
    except ApiException as e:
        logger.error(f"Error sending email to {to_email}: {e}")
        return {"success": False, "message_id": None, "error": str(e)}

def send_welcome_email(cliente: dict, app_url: str) -> dict:
    """Send welcome email with PIN to new client"""
    subject = f"Benvenuto in {SENDER_NAME}! Ecco il tuo PIN"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #5F7161; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .pin-box {{ background-color: #5F7161; color: white; font-size: 32px; font-weight: bold; text-align: center; padding: 20px; border-radius: 10px; margin: 20px 0; letter-spacing: 8px; }}
            .button {{ display: inline-block; background-color: #5F7161; color: white; padding: 15px 30px; text-decoration: none; border-radius: 25px; margin-top: 20px; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>{SENDER_NAME}</h1>
            </div>
            <div class="content">
                <h2>Ciao {cliente['nome']}!</h2>
                <p>Benvenuto nella nostra palestra! Il tuo abbonamento è ora attivo.</p>
                <p>Ecco il tuo <strong>PIN personale</strong> per accedere al sistema di prenotazioni:</p>
                
                <div class="pin-box">{cliente['pin']}</div>
                
                <p>Con questo PIN potrai:</p>
                <ul>
                    <li>Prenotare le tue lezioni settimanali</li>
                    <li>Visualizzare il calendario delle disponibilità</li>
                    <li>Gestire le tue prenotazioni</li>
                </ul>
                
                <p style="text-align: center;">
                    <a href="{app_url}" class="button">Accedi alle Prenotazioni</a>
                </p>
                
                <p><strong>Prossima scadenza abbonamento:</strong> {cliente.get('prossima_scadenza_mensile', 'N/A')}</p>
            </div>
            <div class="footer">
                <p>Questa email è stata inviata automaticamente da {SENDER_NAME}</p>
                <p>Per assistenza contattaci: {SENDER_EMAIL}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return send_email(
        to_email=cliente['email'],
        to_name=f"{cliente['nome']} {cliente['cognome']}",
        subject=subject,
        html_content=html_content
    )

def send_expiry_reminder(cliente: dict, giorni_rimasti: int, app_url: str) -> dict:
    """Send subscription expiry reminder email"""
    subject = f"⚠️ Il tuo abbonamento scade tra {giorni_rimasti} giorni"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #E57373; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .warning-box {{ background-color: #FFF3E0; border-left: 4px solid #FF9800; padding: 15px; margin: 20px 0; border-radius: 5px; }}
            .date-box {{ background-color: #E57373; color: white; font-size: 24px; font-weight: bold; text-align: center; padding: 15px; border-radius: 10px; margin: 20px 0; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Promemoria Scadenza</h1>
            </div>
            <div class="content">
                <h2>Ciao {cliente['nome']}!</h2>
                
                <div class="warning-box">
                    <strong>⚠️ Attenzione:</strong> Il tuo abbonamento mensile sta per scadere!
                </div>
                
                <p>Ti ricordiamo che il tuo abbonamento presso <strong>{SENDER_NAME}</strong> scadrà il:</p>
                
                <div class="date-box">{cliente.get('prossima_scadenza_mensile', 'N/A')}</div>
                
                <p>Per continuare ad accedere alle prenotazioni e alle lezioni, ti invitiamo a <strong>rinnovare il tuo abbonamento</strong> presso la nostra sede.</p>
                
                <h3>Come rinnovare:</h3>
                <ul>
                    <li>Passa in palestra prima della scadenza</li>
                    <li>Effettua il pagamento della rata mensile</li>
                    <li>Il tuo abbonamento sarà rinnovato automaticamente</li>
                </ul>
                
                <p>Se hai domande o necessiti di assistenza, non esitare a contattarci!</p>
            </div>
            <div class="footer">
                <p>{SENDER_NAME}</p>
                <p>Email: {SENDER_EMAIL}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return send_email(
        to_email=cliente['email'],
        to_name=f"{cliente['nome']} {cliente['cognome']}",
        subject=subject,
        html_content=html_content
    )

def send_waitlist_notification(cliente: dict, slot_info: dict, app_url: str) -> dict:
    """Send notification when a spot becomes available"""
    subject = f"🎉 Si è liberato un posto per {slot_info['tipo_lezione_nome']}!"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #4CAF50; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .slot-box {{ background-color: #E8F5E9; border: 2px solid #4CAF50; padding: 20px; border-radius: 10px; margin: 20px 0; text-align: center; }}
            .button {{ display: inline-block; background-color: #4CAF50; color: white; padding: 15px 30px; text-decoration: none; border-radius: 25px; margin-top: 20px; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🎉 Posto Disponibile!</h1>
            </div>
            <div class="content">
                <h2>Ciao {cliente['nome']}!</h2>
                
                <p>Ottime notizie! Si è liberato un posto per la lezione che stavi aspettando:</p>
                
                <div class="slot-box">
                    <h3 style="margin: 0; color: #4CAF50;">{slot_info['tipo_lezione_nome']}</h3>
                    <p style="font-size: 18px; margin: 10px 0;">
                        <strong>{slot_info['data']}</strong><br>
                        Ore {slot_info['ora_inizio']} - {slot_info['ora_fine']}
                    </p>
                </div>
                
                <p><strong>Affrettati!</strong> Accedi subito per prenotare il tuo posto prima che qualcun altro lo prenda.</p>
                
                <p style="text-align: center;">
                    <a href="{app_url}" class="button">Prenota Ora</a>
                </p>
                
                <p style="color: #666; font-size: 12px;">
                    <em>Ricorda: il tuo PIN è <strong>{cliente['pin']}</strong></em>
                </p>
            </div>
            <div class="footer">
                <p>{SENDER_NAME}</p>
                <p>Email: {SENDER_EMAIL}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return send_email(
        to_email=cliente['email'],
        to_name=f"{cliente['nome']} {cliente['cognome']}",
        subject=subject,
        html_content=html_content
    )

def send_new_pin_email(cliente: dict, new_pin: str, app_url: str) -> dict:
    """Send email with regenerated PIN"""
    subject = f"Il tuo nuovo PIN per {SENDER_NAME}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #5F7161; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .pin-box {{ background-color: #5F7161; color: white; font-size: 32px; font-weight: bold; text-align: center; padding: 20px; border-radius: 10px; margin: 20px 0; letter-spacing: 8px; }}
            .button {{ display: inline-block; background-color: #5F7161; color: white; padding: 15px 30px; text-decoration: none; border-radius: 25px; margin-top: 20px; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>{SENDER_NAME}</h1>
            </div>
            <div class="content">
                <h2>Ciao {cliente['nome']}!</h2>
                <p>Ecco il tuo <strong>nuovo PIN</strong> per accedere al sistema di prenotazioni:</p>
                
                <div class="pin-box">{new_pin}</div>
                
                <p>Il PIN precedente non è più valido.</p>
                
                <p style="text-align: center;">
                    <a href="{app_url}" class="button">Accedi alle Prenotazioni</a>
                </p>
            </div>
            <div class="footer">
                <p>Questa email è stata inviata automaticamente da {SENDER_NAME}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return send_email(
        to_email=cliente['email'],
        to_name=f"{cliente['nome']} {cliente['cognome']}",
        subject=subject,
        html_content=html_content
    )


def send_recovery_ticket_email(cliente: dict, prenotazione: dict, motivo_blocco: str, ticket_id: str, app_url: str) -> dict:
    """
    Send email with recovery ticket when a booking is cancelled due to a calendar block.
    The ticket allows the client to book a recovery lesson.
    """
    subject = f"⚠️ Prenotazione cancellata - Ticket di recupero #{ticket_id[:8]}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #E57373; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .warning-box {{ background-color: #FFF3E0; border-left: 4px solid #FF9800; padding: 15px; margin: 20px 0; border-radius: 5px; }}
            .ticket-box {{ background-color: #E3F2FD; border: 2px solid #2196F3; padding: 20px; border-radius: 10px; margin: 20px 0; text-align: center; }}
            .ticket-code {{ font-size: 24px; font-weight: bold; color: #1565C0; letter-spacing: 2px; }}
            .booking-details {{ background-color: #FFEBEE; padding: 15px; border-radius: 10px; margin: 15px 0; }}
            .button {{ display: inline-block; background-color: #5F7161; color: white; padding: 15px 30px; text-decoration: none; border-radius: 25px; margin-top: 20px; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>⚠️ Prenotazione Cancellata</h1>
            </div>
            <div class="content">
                <h2>Ciao {cliente['nome']}!</h2>
                
                <div class="warning-box">
                    <strong>Ci scusiamo!</strong> La tua prenotazione è stata cancellata a causa di: <strong>{motivo_blocco}</strong>
                </div>
                
                <p>La seguente lezione è stata cancellata:</p>
                
                <div class="booking-details">
                    <p><strong>Lezione:</strong> {prenotazione.get('tipo_lezione_nome', prenotazione.get('tipo_lezione', 'N/A'))}</p>
                    <p><strong>Data:</strong> {prenotazione.get('data', 'N/A')}</p>
                    <p><strong>Orario:</strong> {prenotazione.get('ora_inizio', 'N/A')} - {prenotazione.get('ora_fine', 'N/A')}</p>
                </div>
                
                <p>Ti abbiamo assegnato un <strong>ticket di recupero</strong> per prenotare una lezione gratuita:</p>
                
                <div class="ticket-box">
                    <p style="margin: 0 0 10px 0; color: #666;">Il tuo Ticket di Recupero</p>
                    <p class="ticket-code">{ticket_id[:8].upper()}</p>
                    <p style="margin: 10px 0 0 0; font-size: 12px; color: #666;">Valido per 30 giorni</p>
                </div>
                
                <p>Per utilizzare il ticket, accedi al sistema di prenotazioni e prenota la tua lezione di recupero.</p>
                
                <p style="text-align: center;">
                    <a href="{app_url}" class="button">Prenota il Recupero</a>
                </p>
                
                <p style="color: #666; font-size: 12px; margin-top: 20px;">
                    <em>Ricorda: il tuo PIN per accedere è <strong>{cliente.get('pin', 'N/A')}</strong></em>
                </p>
            </div>
            <div class="footer">
                <p>{SENDER_NAME}</p>
                <p>Email: {SENDER_EMAIL}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return send_email(
        to_email=cliente['email'],
        to_name=f"{cliente['nome']} {cliente['cognome']}",
        subject=subject,
        html_content=html_content
    )



def send_certificato_medico_reminder(cliente: dict, data_scadenza: str) -> dict:
    """
    Send email reminder for medical certificate expiration (7 days before).
    Certificate expires 12 months after the date provided.
    """
    subject = "Scadenza certificato medico"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #FF9800; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .warning-box {{ background-color: #FFF3E0; border-left: 4px solid #FF9800; padding: 15px; margin: 20px 0; border-radius: 5px; }}
            .date-box {{ background-color: #FF9800; color: white; font-size: 18px; font-weight: bold; text-align: center; padding: 15px; border-radius: 10px; margin: 20px 0; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>⚠️ Promemoria Certificato Medico</h1>
            </div>
            <div class="content">
                <h2>Gentile {cliente['nome']} {cliente['cognome']},</h2>
                
                <div class="warning-box">
                    <p>Avvisiamo il gentile cliente di provvedere a fornire una nuova certificazione medica al fine di rinnovare l'accesso agli esercizi forniti dalla struttura sportiva.</p>
                </div>
                
                <p>Il Suo certificato medico scadrà il:</p>
                
                <div class="date-box">{data_scadenza}</div>
                
                <p>La preghiamo di consegnare la nuova certificazione medica in copia originale presso la nostra struttura sportiva prima della data di scadenza.</p>
                
                <p>Per qualsiasi informazione, non esiti a contattarci.</p>
                
                <p>Cordiali saluti,<br><strong>{SENDER_NAME}</strong></p>
            </div>
            <div class="footer">
                <p>{SENDER_NAME}</p>
                <p>Email: {SENDER_EMAIL}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return send_email(
        to_email=cliente['email'],
        to_name=f"{cliente['nome']} {cliente['cognome']}",
        subject=subject,
        html_content=html_content
    )


def send_abbonamento_scadenza_reminder(cliente: dict, data_scadenza: str) -> dict:
    """
    Send email reminder for monthly subscription expiration (3 days before).
    """
    subject = "Promemoria scadenza abbonamento mensile"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #5F7161; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .reminder-box {{ background-color: #E8F5E9; border-left: 4px solid #4CAF50; padding: 15px; margin: 20px 0; border-radius: 5px; }}
            .date-box {{ background-color: #5F7161; color: white; font-size: 18px; font-weight: bold; text-align: center; padding: 15px; border-radius: 10px; margin: 20px 0; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>📅 Promemoria Abbonamento</h1>
            </div>
            <div class="content">
                <h2>Gentile {cliente['nome']} {cliente['cognome']},</h2>
                
                <div class="reminder-box">
                    <p>Le ricordiamo che la Sua rata mensile dell'abbonamento è in scadenza.</p>
                </div>
                
                <p>Data di scadenza:</p>
                
                <div class="date-box">{data_scadenza}</div>
                
                <p>La invitiamo a provvedere al rinnovo della rata mensile entro la data indicata per continuare ad usufruire dei servizi della nostra struttura sportiva.</p>
                
                <p>Per qualsiasi informazione o per effettuare il pagamento, non esiti a contattarci o a recarsi presso la nostra sede.</p>
                
                <p>Cordiali saluti,<br><strong>{SENDER_NAME}</strong></p>
            </div>
            <div class="footer">
                <p>{SENDER_NAME}</p>
                <p>Email: {SENDER_EMAIL}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return send_email(
        to_email=cliente['email'],
        to_name=f"{cliente['nome']} {cliente['cognome']}",
        subject=subject,
        html_content=html_content
    )


def send_backup_email(to_email: str, excel_content: bytes, report_date: str) -> dict:
    """
    Send backup email with Excel attachment to administration.
    Uses Brevo's attachment feature.
    """
    import base64
    
    api_instance = get_api_instance()
    if not api_instance:
        return {"success": False, "message_id": None, "error": "API not configured"}
    
    subject = f"Backup Prenotazioni - {report_date}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background-color: #5F7161; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background-color: #f9f8f6; padding: 30px; border-radius: 0 0 10px 10px; }}
            .info-box {{ background-color: #E8F5E9; border-left: 4px solid #4CAF50; padding: 15px; margin: 20px 0; border-radius: 5px; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>📊 Backup Prenotazioni</h1>
            </div>
            <div class="content">
                <h2>Report Automatico</h2>
                
                <div class="info-box">
                    <p><strong>Data generazione:</strong> {report_date}</p>
                    <p>In allegato troverai il file Excel contenente:</p>
                    <ul>
                        <li>Lista completa dei clienti</li>
                        <li>Calendario lezioni e disponibilità</li>
                        <li>Tutte le prenotazioni</li>
                    </ul>
                </div>
                
                <p>Questo backup viene generato automaticamente ogni 15 giorni.</p>
                
                <p>Cordiali saluti,<br><strong>Sistema Automatico {SENDER_NAME}</strong></p>
            </div>
            <div class="footer">
                <p>{SENDER_NAME}</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    # Encode Excel file as base64 for attachment
    excel_base64 = base64.b64encode(excel_content).decode('utf-8')
    
    send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
        to=[{"email": to_email, "name": "Direzione PowerHouse Pilates"}],
        sender={"email": SENDER_EMAIL, "name": SENDER_NAME},
        subject=subject,
        html_content=html_content,
        attachment=[{
            "content": excel_base64,
            "name": f"backup_prenotazioni_{report_date.replace('/', '-')}.xlsx"
        }]
    )
    
    try:
        api_response = api_instance.send_transac_email(send_smtp_email)
        logger.info(f"Backup email sent to {to_email}: {api_response.message_id}")
        return {"success": True, "message_id": api_response.message_id, "error": None}
    except ApiException as e:
        logger.error(f"Error sending backup email: {e}")
        return {"success": False, "message_id": None, "error": str(e)}
