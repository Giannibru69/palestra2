"""
Scheduled Tasks for PilatesFlow
- Medical certificate expiry reminder (7 days before, 12 months validity)
- Bi-weekly Excel backup to administration
"""
import os
import logging
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from motor.motor_asyncio import AsyncIOMotorClient
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from email_service import send_certificato_medico_reminder, send_backup_email, send_abbonamento_scadenza_reminder

logger = logging.getLogger(__name__)

# Database connection
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")
client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

# Administration email for backups
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'asdpowerhousepilates@gmail.com')

# Scheduler instance
scheduler = AsyncIOScheduler()


async def check_certificati_in_scadenza():
    """
    Check for medical certificates expiring in 7 days and send reminder emails.
    Certificate validity is 12 months from the date provided.
    """
    logger.info("Checking for expiring medical certificates...")
    
    today = datetime.now(timezone.utc).date()
    target_date = today + timedelta(days=7)  # Certificates expiring in 7 days
    
    # Find clients with certificates expiring in 7 days
    # Certificate expires 12 months after data_certificato_medico
    clienti = await db.clienti.find(
        {"data_certificato_medico": {"$ne": None}, "abbonamento_attivo": True},
        {"_id": 0}
    ).to_list(1000)
    
    sent_count = 0
    
    for cliente in clienti:
        try:
            data_certificato = datetime.strptime(cliente['data_certificato_medico'], "%Y-%m-%d").date()
            data_scadenza = data_certificato + timedelta(days=365)  # 12 months
            
            # Check if certificate expires in exactly 7 days
            if data_scadenza == target_date:
                result = send_certificato_medico_reminder(
                    cliente,
                    data_scadenza.strftime("%d/%m/%Y")
                )
                if result['success']:
                    sent_count += 1
                    logger.info(f"Sent certificate reminder to {cliente['email']}")
                else:
                    logger.error(f"Failed to send reminder to {cliente['email']}: {result['error']}")
        except Exception as e:
            logger.error(f"Error processing client {cliente.get('id')}: {e}")
    
    logger.info(f"Certificate reminder check complete. Sent {sent_count} reminders.")
    return sent_count


async def check_abbonamenti_in_scadenza():
    """
    Check for monthly subscriptions expiring in 3 days and send reminder emails.
    """
    logger.info("Checking for expiring subscriptions...")
    
    today = datetime.now(timezone.utc).date()
    target_date = today + timedelta(days=3)  # Subscriptions expiring in 3 days
    target_date_str = target_date.strftime("%Y-%m-%d")
    
    # Find clients with subscriptions expiring in exactly 3 days
    clienti = await db.clienti.find(
        {
            "prossima_scadenza_mensile": target_date_str,
            "abbonamento_attivo": True
        },
        {"_id": 0}
    ).to_list(1000)
    
    sent_count = 0
    
    for cliente in clienti:
        try:
            data_scadenza_formatted = target_date.strftime("%d/%m/%Y")
            result = send_abbonamento_scadenza_reminder(cliente, data_scadenza_formatted)
            
            if result['success']:
                sent_count += 1
                logger.info(f"Sent subscription reminder to {cliente['email']}")
            else:
                logger.error(f"Failed to send subscription reminder to {cliente['email']}: {result['error']}")
        except Exception as e:
            logger.error(f"Error processing client {cliente.get('id')}: {e}")
    
    logger.info(f"Subscription reminder check complete. Sent {sent_count} reminders.")
    return sent_count


async def generate_excel_backup() -> bytes:
    """
    Generate Excel backup with all clients, schedules, and bookings.
    Returns the Excel file as bytes.
    """
    wb = Workbook()
    
    # Styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="5F7161", end_color="5F7161", fill_type="solid")
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # ===== SHEET 1: CLIENTI =====
    ws_clienti = wb.active
    ws_clienti.title = "Clienti"
    
    clienti_headers = ["ID", "Nome", "Cognome", "Email", "Telefono", "PIN", 
                       "Abbonamento Attivo", "Data Inizio Abb.", "Scadenza Mensile",
                       "Data Certificato", "Scadenza Certificato"]
    
    for col, header in enumerate(clienti_headers, 1):
        cell = ws_clienti.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = Alignment(horizontal='center')
    
    clienti = await db.clienti.find({}, {"_id": 0}).to_list(10000)
    
    for row, cliente in enumerate(clienti, 2):
        data_cert = cliente.get('data_certificato_medico', '')
        scadenza_cert = ''
        if data_cert:
            try:
                cert_date = datetime.strptime(data_cert, "%Y-%m-%d")
                scadenza_cert = (cert_date + timedelta(days=365)).strftime("%Y-%m-%d")
            except:
                pass
        
        ws_clienti.cell(row=row, column=1, value=cliente.get('id', '')).border = thin_border
        ws_clienti.cell(row=row, column=2, value=cliente.get('nome', '')).border = thin_border
        ws_clienti.cell(row=row, column=3, value=cliente.get('cognome', '')).border = thin_border
        ws_clienti.cell(row=row, column=4, value=cliente.get('email', '')).border = thin_border
        ws_clienti.cell(row=row, column=5, value=cliente.get('telefono', '')).border = thin_border
        ws_clienti.cell(row=row, column=6, value=cliente.get('pin', '')).border = thin_border
        ws_clienti.cell(row=row, column=7, value="Sì" if cliente.get('abbonamento_attivo') else "No").border = thin_border
        ws_clienti.cell(row=row, column=8, value=cliente.get('data_inizio_abbonamento', '')).border = thin_border
        ws_clienti.cell(row=row, column=9, value=cliente.get('prossima_scadenza_mensile', '')).border = thin_border
        ws_clienti.cell(row=row, column=10, value=data_cert).border = thin_border
        ws_clienti.cell(row=row, column=11, value=scadenza_cert).border = thin_border
    
    # Adjust column widths
    for col in ws_clienti.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        ws_clienti.column_dimensions[col[0].column_letter].width = min(max_length + 2, 30)
    
    # ===== SHEET 2: PRENOTAZIONI =====
    ws_prenotazioni = wb.create_sheet("Prenotazioni")
    
    pren_headers = ["ID", "Cliente", "Data", "Ora Inizio", "Ora Fine", 
                    "Tipo Lezione", "Stato", "Creata il"]
    
    for col, header in enumerate(pren_headers, 1):
        cell = ws_prenotazioni.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = Alignment(horizontal='center')
    
    # Get all bookings with client info
    prenotazioni = await db.prenotazioni.find({}, {"_id": 0}).to_list(50000)
    
    # Create client lookup
    clienti_lookup = {c['id']: f"{c['nome']} {c['cognome']}" for c in clienti}
    
    # Lesson type names
    LESSON_NAMES = {
        "pilates_macchinari": "Pilates Macchinari",
        "pilates_tappetino": "Pilates Tappetino",
        "fitness": "Fitness",
        "yoga": "Yoga"
    }
    
    for row, pren in enumerate(prenotazioni, 2):
        cliente_nome = clienti_lookup.get(pren.get('cliente_id', ''), 'N/A')
        ws_prenotazioni.cell(row=row, column=1, value=pren.get('id', '')).border = thin_border
        ws_prenotazioni.cell(row=row, column=2, value=cliente_nome).border = thin_border
        ws_prenotazioni.cell(row=row, column=3, value=pren.get('data', '')).border = thin_border
        ws_prenotazioni.cell(row=row, column=4, value=pren.get('ora_inizio', '')).border = thin_border
        ws_prenotazioni.cell(row=row, column=5, value=pren.get('ora_fine', '')).border = thin_border
        ws_prenotazioni.cell(row=row, column=6, value=LESSON_NAMES.get(pren.get('tipo_lezione', ''), pren.get('tipo_lezione', ''))).border = thin_border
        ws_prenotazioni.cell(row=row, column=7, value=pren.get('stato', 'confermata')).border = thin_border
        ws_prenotazioni.cell(row=row, column=8, value=str(pren.get('created_at', ''))[:19]).border = thin_border
    
    # Adjust column widths
    for col in ws_prenotazioni.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        ws_prenotazioni.column_dimensions[col[0].column_letter].width = min(max_length + 2, 30)
    
    # ===== SHEET 3: CALENDARIO LEZIONI =====
    ws_calendario = wb.create_sheet("Calendario Lezioni")
    
    # Get lesson schedule configuration
    schedule_config = await db.lesson_schedule.find_one({}, {"_id": 0}) or {
        "pilates_macchinari": [0, 1, 2, 3, 4],
        "pilates_tappetino": [0, 2],
        "fitness": [1, 3],
        "yoga": [2, 4]
    }
    
    timeslot_config = await db.lesson_timeslots.find_one({}, {"_id": 0}) or {}
    
    cal_headers = ["Tipo Lezione", "Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì"]
    
    for col, header in enumerate(cal_headers, 1):
        cell = ws_calendario.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = Alignment(horizontal='center')
    
    day_names = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì"]
    
    for row, (lesson_id, lesson_name) in enumerate([
        ("pilates_macchinari", "Pilates Macchinari"),
        ("pilates_tappetino", "Pilates Tappetino"),
        ("fitness", "Fitness"),
        ("yoga", "Yoga")
    ], 2):
        ws_calendario.cell(row=row, column=1, value=lesson_name).border = thin_border
        
        for day in range(5):
            if day in schedule_config.get(lesson_id, []):
                custom_times = timeslot_config.get(lesson_id, {}).get(str(day), [])
                if custom_times:
                    value = ", ".join(custom_times)
                else:
                    value = "08:00-20:00 (predefinito)"
            else:
                value = "Non attivo"
            
            ws_calendario.cell(row=row, column=day+2, value=value).border = thin_border
    
    # Adjust column widths
    for col in ws_calendario.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        ws_calendario.column_dimensions[col[0].column_letter].width = min(max_length + 2, 40)
    
    # Save to bytes
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    return output.getvalue()


async def send_biweekly_backup():
    """
    Generate and send the bi-weekly Excel backup to administration.
    """
    logger.info("Generating bi-weekly backup...")
    
    try:
        excel_content = await generate_excel_backup()
        report_date = datetime.now(timezone.utc).strftime("%d/%m/%Y")
        
        result = send_backup_email(ADMIN_EMAIL, excel_content, report_date)
        
        if result['success']:
            logger.info(f"Backup sent successfully to {ADMIN_EMAIL}")
        else:
            logger.error(f"Failed to send backup: {result['error']}")
        
        return result
    except Exception as e:
        logger.error(f"Error generating/sending backup: {e}")
        return {"success": False, "error": str(e)}


def start_scheduler():
    """
    Start the APScheduler with configured jobs.
    """
    # Check medical certificates daily at 9:00 AM
    scheduler.add_job(
        check_certificati_in_scadenza,
        CronTrigger(hour=9, minute=0),
        id='check_certificati',
        replace_existing=True
    )
    
    # Check monthly subscription expiry daily at 9:30 AM
    scheduler.add_job(
        check_abbonamenti_in_scadenza,
        CronTrigger(hour=9, minute=30),
        id='check_abbonamenti',
        replace_existing=True
    )
    
    # Send backup every 15 days at 8:00 AM
    scheduler.add_job(
        send_biweekly_backup,
        IntervalTrigger(days=15),
        id='biweekly_backup',
        replace_existing=True
    )
    
    scheduler.start()
    logger.info("Scheduler started with jobs: check_certificati (daily 9:00), check_abbonamenti (daily 9:30), biweekly_backup (every 15 days)")


def stop_scheduler():
    """Stop the scheduler gracefully."""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler stopped")
