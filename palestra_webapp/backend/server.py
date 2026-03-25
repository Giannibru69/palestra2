from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, BackgroundTasks, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import secrets
import random
import string
import base64
import shutil
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Import services AFTER loading .env
from email_service import (
    send_welcome_email,
    send_expiry_reminder,
    send_waitlist_notification,
    send_new_pin_email,
    send_recovery_ticket_email
)

# Import calendar service - REPLACED with internal blocchi_service
from blocchi_service import (
    get_blocked_events,
    is_day_blocked,
    is_slot_blocked,
    create_blocco,
    delete_blocco,
    get_blocchi_range,
    get_all_blocchi
)

# Import scheduled tasks
from scheduled_tasks import (
    start_scheduler,
    stop_scheduler,
    check_certificati_in_scadenza,
    check_abbonamenti_in_scadenza,
    send_biweekly_backup,
    generate_excel_backup
)

# Import payment service
from payment_service import (
    create_paypal_order,
    capture_paypal_order,
    get_paypal_order_status
)

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI(title="PilatesFlow - Gestionale Palestra")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

security = HTTPBasic()

# ==================== MODELS ====================

class GymSettings(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    gym_name: str = "PilatesFlow Studio"
    logo_url: Optional[str] = None
    logo_base64: Optional[str] = None  # For uploaded logos
    address: str = ""
    phone: str = ""
    email: str = ""
    opening_hour: int = 8
    closing_hour: int = 20
    slot_duration: int = 60  # Changed from 50 to 60 minutes
    working_days: List[int] = [0, 1, 2, 3, 4]  # 0=Monday, 4=Friday
    extra_lesson_price: Optional[float] = None  # Prezzo lezione extra (da configurare)

class GymSettingsUpdate(BaseModel):
    gym_name: Optional[str] = None
    logo_url: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    extra_lesson_price: Optional[float] = None
    slot_duration: Optional[int] = None
    opening_hour: Optional[int] = None
    closing_hour: Optional[int] = None

class Admin(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    password_hash: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AdminCreate(BaseModel):
    username: str
    password: str

class AdminLogin(BaseModel):
    username: str
    password: str

class Cliente(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    nome: str
    cognome: str
    email: EmailStr
    telefono: str
    pin: str = Field(default_factory=lambda: ''.join(random.choices(string.digits, k=6)))
    abbonamento_attivo: bool = True
    # Abbonamento annuale con rata mensile
    data_inizio_abbonamento: Optional[str] = None  # YYYY-MM-DD
    prossima_scadenza_mensile: Optional[str] = None  # YYYY-MM-DD
    # Certificato medico (scade dopo 12 mesi)
    data_certificato_medico: Optional[str] = None  # YYYY-MM-DD
    # Tracciamento cancellazioni tardive (< 12h)
    cancellazioni_tardive: int = 0
    ultima_cancellazione_tardiva: Optional[str] = None  # YYYY-MM-DD
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ClienteCreate(BaseModel):
    nome: str
    cognome: str
    email: EmailStr
    telefono: str
    data_inizio_abbonamento: str  # YYYY-MM-DD - obbligatorio
    data_certificato_medico: Optional[str] = None  # YYYY-MM-DD - data consegna certificato

class ClienteUpdate(BaseModel):
    nome: Optional[str] = None
    cognome: Optional[str] = None
    email: Optional[EmailStr] = None
    telefono: Optional[str] = None
    abbonamento_attivo: Optional[bool] = None
    data_inizio_abbonamento: Optional[str] = None
    prossima_scadenza_mensile: Optional[str] = None
    data_certificato_medico: Optional[str] = None

class ClienteResponse(BaseModel):
    id: str
    nome: str
    cognome: str
    email: str
    telefono: str
    pin: str
    abbonamento_attivo: bool
    data_inizio_abbonamento: Optional[str] = None
    prossima_scadenza_mensile: Optional[str] = None
    data_certificato_medico: Optional[str] = None
    cancellazioni_tardive: int = 0
    giorni_alla_scadenza: Optional[int] = None
    created_at: datetime

# Lesson types with their constraints
LESSON_TYPES = {
    "pilates_macchinari": {
        "nome": "Pilates Macchinari",
        "capacita": 4,
        "max_settimanale": 2,  # Max 2 lezioni Pilates Macchinari a settimana
        "descrizione": "Lezione individuale con macchinari Pilates",
        "giorni_default": [0, 1, 2, 3, 4]  # Lun-Ven (default tutti i giorni)
    },
    "pilates_tappetino": {
        "nome": "Pilates Tappetino",
        "capacita": 8,
        "max_settimanale": 3,  # Nessun limite specifico, solo limite globale
        "descrizione": "Lezione di gruppo su tappetino",
        "giorni_default": [0, 2]  # Lunedì e Mercoledì
    },
    "fitness": {
        "nome": "Fitness",
        "capacita": 13,
        "max_settimanale": 3,  # Nessun limite specifico, solo limite globale
        "descrizione": "Lezione di fitness di gruppo",
        "giorni_default": [1, 3]  # Martedì e Giovedì
    },
    "yoga": {
        "nome": "Yoga",
        "capacita": 15,
        "max_settimanale": 3,  # Nessun limite specifico, solo limite globale
        "descrizione": "Lezione di yoga di gruppo",
        "giorni_default": [2, 4]  # Mercoledì e Venerdì
    }
}

MAX_WEEKLY_BOOKINGS = 3  # Total weekly limit across all lesson types

# Configurazione giorni disponibili per tipo lezione (salvata in DB)
# 0=Lunedì, 1=Martedì, 2=Mercoledì, 3=Giovedì, 4=Venerdì
class LessonScheduleConfig(BaseModel):
    pilates_macchinari: List[int] = [0, 1, 2, 3, 4]
    pilates_tappetino: List[int] = [0, 2]
    fitness: List[int] = [1, 3]
    yoga: List[int] = [2, 4]

# Configurazione avanzata con fasce orarie per ogni giorno
# Struttura: { "tipo_lezione": { "giorno": ["08:00", "09:15", "10:30", ...] } }
class LessonTimeSlotConfig(BaseModel):
    pilates_macchinari: dict = {}  # {"0": ["08:00", "09:00"], "1": ["08:00"], ...}
    pilates_tappetino: dict = {}
    fitness: dict = {}
    yoga: dict = {}

class Prenotazione(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    cliente_id: str
    tipo_lezione: str
    data: str  # YYYY-MM-DD
    ora_inizio: str  # HH:MM
    ora_fine: str  # HH:MM
    stato: str = "confermata"  # confermata, cancellata, completata
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    cancelled_at: Optional[datetime] = None

class PrenotazioneCreate(BaseModel):
    cliente_id: str
    tipo_lezione: str
    data: str
    ora_inizio: str

class PrenotazioneResponse(BaseModel):
    id: str
    cliente_id: str
    cliente_nome: Optional[str] = None
    tipo_lezione: str
    tipo_lezione_nome: str
    data: str
    ora_inizio: str
    ora_fine: str
    stato: str
    created_at: datetime

class ListaAttesa(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    cliente_id: str
    tipo_lezione: str
    data: str
    ora_inizio: str
    notificato: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ListaAttesaCreate(BaseModel):
    cliente_id: str
    tipo_lezione: str
    data: str
    ora_inizio: str

# Richiesta lezione extra (4a lezione a pagamento)
class RichiestaExtra(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    cliente_id: str
    tipo_lezione: str
    data: str
    ora_inizio: str
    ora_fine: str
    stato: str = "in_attesa"  # in_attesa, approvata, rifiutata
    note: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    processed_at: Optional[datetime] = None

class RichiestaExtraCreate(BaseModel):
    cliente_id: str
    tipo_lezione: str
    data: str
    ora_inizio: str

# Ticket di recupero (per prenotazioni cancellate da blocchi calendario)
class TicketRecupero(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    cliente_id: str
    prenotazione_originale_id: str
    tipo_lezione: str
    motivo: str  # Motivo della cancellazione (es. "Chiusura straordinaria")
    utilizzato: bool = False
    data_scadenza: str  # YYYY-MM-DD - 30 giorni dalla creazione
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    used_at: Optional[datetime] = None


# Payment transaction for extra lessons
class PaymentTransaction(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    richiesta_extra_id: str
    cliente_id: str
    amount: float
    currency: str = "EUR"
    payment_method: str  # "stripe" or "paypal"
    session_id: Optional[str] = None  # Stripe session ID
    order_id: Optional[str] = None  # PayPal order ID
    status: str = "pending"  # pending, completed, failed, cancelled
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None


class PaymentRequest(BaseModel):
    richiesta_extra_id: str
    payment_method: str  # "stripe" or "paypal"
    origin_url: str  # Frontend origin for redirect URLs

class SlotDisponibile(BaseModel):
    ora_inizio: str
    ora_fine: str
    tipo_lezione: str
    tipo_lezione_nome: str
    posti_disponibili: int
    capacita_totale: int

# ==================== HELPER FUNCTIONS ====================

def hash_password(password: str) -> str:
    import hashlib
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash

def get_week_start(date_str: str) -> str:
    """Get Monday of the week for a given date"""
    date = datetime.strptime(date_str, "%Y-%m-%d")
    monday = date - timedelta(days=date.weekday())
    return monday.strftime("%Y-%m-%d")

def get_week_end(date_str: str) -> str:
    """Get Sunday of the week for a given date"""
    date = datetime.strptime(date_str, "%Y-%m-%d")
    sunday = date + timedelta(days=(6 - date.weekday()))
    return sunday.strftime("%Y-%m-%d")

async def get_lesson_schedule_config() -> dict:
    """Get lesson schedule configuration from database or return defaults"""
    config = await db.lesson_schedule.find_one({}, {"_id": 0})
    if config:
        return config
    # Return defaults
    return {
        "pilates_macchinari": [0, 1, 2, 3, 4],
        "pilates_tappetino": [0, 2],
        "fitness": [1, 3],
        "yoga": [2, 4]
    }

async def get_lesson_timeslot_config() -> dict:
    """Get detailed time slot configuration for each lesson type per day"""
    config = await db.lesson_timeslots.find_one({}, {"_id": 0})
    if config:
        return config
    # Return empty - will use default slots
    return {
        "pilates_macchinari": {},
        "pilates_tappetino": {},
        "fitness": {},
        "yoga": {}
    }

def is_lesson_available_on_day(lesson_type: str, weekday: int, schedule_config: dict) -> bool:
    """Check if a lesson type is available on a specific weekday (0=Monday, 4=Friday)"""
    available_days = schedule_config.get(lesson_type, [0, 1, 2, 3, 4])
    return weekday in available_days

def get_lesson_timeslots_for_day(lesson_type: str, weekday: int, timeslot_config: dict) -> list:
    """Get specific time slots for a lesson type on a specific day, or None for default slots"""
    lesson_config = timeslot_config.get(lesson_type, {})
    day_slots = lesson_config.get(str(weekday), None)
    return day_slots  # Returns list of start times like ["08:00", "09:15"] or None for defaults

def calculate_end_time(start_time: str, duration_minutes: int = 60) -> str:
    """Calculate end time given start time and duration (default 60 minutes)"""
    start = datetime.strptime(start_time, "%H:%M")
    end = start + timedelta(minutes=duration_minutes)
    return end.strftime("%H:%M")

def calculate_prossima_scadenza(data_inizio: str) -> str:
    """Calculate next monthly expiration date from start date"""
    start = datetime.strptime(data_inizio, "%Y-%m-%d")
    today = datetime.now(timezone.utc).replace(tzinfo=None)
    
    # Find the next occurrence of the start day
    next_expiry = start
    while next_expiry <= today:
        # Add one month
        month = next_expiry.month + 1
        year = next_expiry.year
        if month > 12:
            month = 1
            year += 1
        # Handle edge cases for day (e.g., Jan 31 -> Feb 28)
        day = min(start.day, [31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month-1])
        next_expiry = datetime(year, month, day)
    
    return next_expiry.strftime("%Y-%m-%d")

def get_giorni_alla_scadenza(prossima_scadenza: str) -> int:
    """Calculate days until next expiration"""
    if not prossima_scadenza:
        return None
    scadenza = datetime.strptime(prossima_scadenza, "%Y-%m-%d")
    today = datetime.now(timezone.utc).replace(tzinfo=None).replace(hour=0, minute=0, second=0, microsecond=0)
    return (scadenza - today).days

def is_slot_in_past(data: str, ora_inizio: str) -> bool:
    """Check if a time slot is in the past"""
    slot_datetime = datetime.strptime(f"{data} {ora_inizio}", "%Y-%m-%d %H:%M")
    # Use UTC and convert to local time (assuming Italy timezone +1/+2)
    now = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    return slot_datetime <= now

def generate_time_slots(opening_hour: int = 8, closing_hour: int = 20, duration: int = 60) -> List[dict]:
    """Generate time slots for a day (default 60 minutes each)"""
    slots = []
    current = datetime.strptime(f"{opening_hour:02d}:00", "%H:%M")
    end_of_day = datetime.strptime(f"{closing_hour:02d}:00", "%H:%M")
    
    while current + timedelta(minutes=duration) <= end_of_day:
        slot_end = current + timedelta(minutes=duration)
        slots.append({
            "ora_inizio": current.strftime("%H:%M"),
            "ora_fine": slot_end.strftime("%H:%M")
        })
        current = slot_end
    
    return slots

# ==================== AUTH ENDPOINTS ====================

@api_router.post("/admin/login")
async def admin_login(credentials: AdminLogin):
    admin = await db.admins.find_one({"username": credentials.username}, {"_id": 0})
    if not admin or not verify_password(credentials.password, admin["password_hash"]):
        raise HTTPException(status_code=401, detail="Credenziali non valide")
    
    # Generate simple token
    token = secrets.token_urlsafe(32)
    await db.admin_sessions.update_one(
        {"admin_id": admin["id"]},
        {"$set": {"token": token, "created_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True
    )
    
    return {"token": token, "admin_id": admin["id"], "username": admin["username"]}

@api_router.post("/admin/verify")
async def verify_admin_token(token: str):
    session = await db.admin_sessions.find_one({"token": token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Token non valido")
    return {"valid": True, "admin_id": session["admin_id"]}

@api_router.post("/cliente/login")
async def cliente_login(pin: str):
    cliente = await db.clienti.find_one({"pin": pin, "abbonamento_attivo": True}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=401, detail="PIN non valido o abbonamento non attivo")
    
    return {
        "id": cliente["id"],
        "nome": cliente["nome"],
        "cognome": cliente["cognome"],
        "email": cliente["email"]
    }

# ==================== GYM SETTINGS ENDPOINTS ====================

@api_router.get("/settings", response_model=GymSettings)
async def get_settings():
    settings = await db.settings.find_one({}, {"_id": 0})
    if not settings:
        # Create default settings
        default_settings = GymSettings()
        await db.settings.insert_one(default_settings.model_dump())
        return default_settings
    return GymSettings(**settings)

@api_router.put("/settings")
async def update_settings(update: GymSettingsUpdate):
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    if update_data:
        await db.settings.update_one({}, {"$set": update_data})
    settings = await db.settings.find_one({}, {"_id": 0})
    return settings

@api_router.post("/settings/upload-logo")
async def upload_logo(file: UploadFile = File(...)):
    """Upload logo image and save as base64"""
    # Validate file type
    allowed_types = ["image/jpeg", "image/png", "image/gif", "image/webp", "image/svg+xml"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Tipo file non supportato. Usa JPG, PNG, GIF, WEBP o SVG")
    
    # Read and encode as base64
    contents = await file.read()
    if len(contents) > 5 * 1024 * 1024:  # 5MB limit
        raise HTTPException(status_code=400, detail="File troppo grande. Max 5MB")
    
    base64_data = base64.b64encode(contents).decode('utf-8')
    logo_data_url = f"data:{file.content_type};base64,{base64_data}"
    
    # Save to settings
    await db.settings.update_one({}, {"$set": {"logo_base64": logo_data_url}}, upsert=True)
    
    return {"message": "Logo caricato con successo", "logo_url": logo_data_url}

@api_router.delete("/settings/logo")
async def delete_logo():
    """Remove uploaded logo"""
    await db.settings.update_one({}, {"$set": {"logo_base64": None, "logo_url": None}})
    return {"message": "Logo rimosso"}

# ==================== ADMIN ENDPOINTS ====================

@api_router.post("/admin/create")
async def create_admin(admin_data: AdminCreate):
    # Check if admin exists
    existing = await db.admins.find_one({"username": admin_data.username})
    if existing:
        raise HTTPException(status_code=400, detail="Username già esistente")
    
    admin = Admin(
        username=admin_data.username,
        password_hash=hash_password(admin_data.password)
    )
    doc = admin.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.admins.insert_one(doc)
    
    return {"id": admin.id, "username": admin.username}

@api_router.post("/admin/setup")
async def setup_admin():
    """Create default admin if none exists"""
    existing = await db.admins.find_one({})
    if existing:
        return {"message": "Admin già esistente", "setup": False}
    
    admin = Admin(
        username="admin",
        password_hash=hash_password("admin123")
    )
    doc = admin.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.admins.insert_one(doc)
    
    return {"message": "Admin creato: username=admin, password=admin123", "setup": True}

# ==================== CLIENTI ENDPOINTS ====================

@api_router.get("/clienti", response_model=List[ClienteResponse])
async def get_clienti():
    clienti = await db.clienti.find({}, {"_id": 0}).to_list(1000)
    for c in clienti:
        if isinstance(c.get('created_at'), str):
            c['created_at'] = datetime.fromisoformat(c['created_at'])
        # Calculate days until expiration
        if c.get('prossima_scadenza_mensile'):
            c['giorni_alla_scadenza'] = get_giorni_alla_scadenza(c['prossima_scadenza_mensile'])
    return clienti

@api_router.get("/clienti/certificati-in-scadenza")
async def get_clienti_certificati_in_scadenza(giorni: int = 7):
    """Get clients with medical certificates expiring in the next N days"""
    today = datetime.now(timezone.utc).date()
    target_date = today + timedelta(days=giorni)
    
    clienti = await db.clienti.find(
        {"data_certificato_medico": {"$ne": None}, "abbonamento_attivo": True},
        {"_id": 0}
    ).to_list(1000)
    
    clienti_in_scadenza = []
    
    for cliente in clienti:
        try:
            data_certificato = datetime.strptime(cliente['data_certificato_medico'], "%Y-%m-%d").date()
            data_scadenza = data_certificato + timedelta(days=365)  # 12 months
            
            if data_scadenza <= target_date:
                cliente['data_scadenza_certificato'] = data_scadenza.strftime("%Y-%m-%d")
                cliente['giorni_alla_scadenza_certificato'] = (data_scadenza - today).days
                clienti_in_scadenza.append(cliente)
        except Exception:
            continue
    
    # Sort by expiry date
    clienti_in_scadenza.sort(key=lambda x: x['data_scadenza_certificato'])
    
    return {"clienti": clienti_in_scadenza, "count": len(clienti_in_scadenza)}

@api_router.get("/clienti/{cliente_id}", response_model=ClienteResponse)
async def get_cliente(cliente_id: str):
    cliente = await db.clienti.find_one({"id": cliente_id}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    if isinstance(cliente.get('created_at'), str):
        cliente['created_at'] = datetime.fromisoformat(cliente['created_at'])
    # Calculate days until expiration
    if cliente.get('prossima_scadenza_mensile'):
        cliente['giorni_alla_scadenza'] = get_giorni_alla_scadenza(cliente['prossima_scadenza_mensile'])
    return cliente

@api_router.post("/clienti", response_model=ClienteResponse)
async def create_cliente(cliente_data: ClienteCreate):
    # Check if email already exists
    existing = await db.clienti.find_one({"email": cliente_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email già registrata")
    
    # Calculate first monthly expiration from start date
    prossima_scadenza = calculate_prossima_scadenza(cliente_data.data_inizio_abbonamento)
    
    cliente = Cliente(
        **cliente_data.model_dump(),
        prossima_scadenza_mensile=prossima_scadenza
    )
    doc = cliente.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.clienti.insert_one(doc)
    
    response = cliente.model_dump()
    response['giorni_alla_scadenza'] = get_giorni_alla_scadenza(prossima_scadenza)
    return ClienteResponse(**response)

@api_router.put("/clienti/{cliente_id}", response_model=ClienteResponse)
async def update_cliente(cliente_id: str, update: ClienteUpdate):
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    
    # If data_inizio_abbonamento is updated, recalculate prossima_scadenza
    if 'data_inizio_abbonamento' in update_data:
        update_data['prossima_scadenza_mensile'] = calculate_prossima_scadenza(update_data['data_inizio_abbonamento'])
    
    if update_data:
        await db.clienti.update_one({"id": cliente_id}, {"$set": update_data})
    
    cliente = await db.clienti.find_one({"id": cliente_id}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    if isinstance(cliente.get('created_at'), str):
        cliente['created_at'] = datetime.fromisoformat(cliente['created_at'])
    if cliente.get('prossima_scadenza_mensile'):
        cliente['giorni_alla_scadenza'] = get_giorni_alla_scadenza(cliente['prossima_scadenza_mensile'])
    return cliente

@api_router.delete("/clienti/{cliente_id}")
async def delete_cliente(cliente_id: str):
    result = await db.clienti.delete_one({"id": cliente_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    
    # Elimina anche tutti i dati associati al cliente
    await db.prenotazioni.delete_many({"cliente_id": cliente_id})
    await db.richieste_extra.delete_many({"cliente_id": cliente_id})
    await db.lista_attesa.delete_many({"cliente_id": cliente_id})
    await db.ticket_recupero.delete_many({"cliente_id": cliente_id})
    await db.payment_transactions.delete_many({"cliente_id": cliente_id})
    
    return {"message": "Cliente e tutti i dati associati eliminati"}

@api_router.post("/clienti/{cliente_id}/regenerate-pin")
async def regenerate_pin(cliente_id: str):
    new_pin = ''.join(random.choices(string.digits, k=6))
    result = await db.clienti.update_one(
        {"id": cliente_id},
        {"$set": {"pin": new_pin}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    return {"pin": new_pin}

@api_router.post("/certificati/send-reminders")
async def send_certificati_reminders(background_tasks: BackgroundTasks):
    """Manually trigger sending of medical certificate reminders"""
    background_tasks.add_task(check_certificati_in_scadenza)
    return {"message": "Invio promemoria certificati avviato in background"}

# ==================== BACKUP ====================

@api_router.post("/backup/send-now")
async def send_backup_now(background_tasks: BackgroundTasks):
    """Manually trigger sending of Excel backup"""
    background_tasks.add_task(send_biweekly_backup)
    return {"message": "Generazione e invio backup avviato in background"}

@api_router.get("/backup/download")
async def download_backup():
    """Download Excel backup file directly"""
    from fastapi.responses import StreamingResponse
    from io import BytesIO
    
    excel_content = await generate_excel_backup()
    
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    filename = f"backup_prenotazioni_{today}.xlsx"
    
    return StreamingResponse(
        BytesIO(excel_content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# ==================== LESSON SCHEDULE CONFIGURATION ====================

@api_router.get("/lesson-schedule")
async def get_lesson_schedule():
    """Get the lesson schedule configuration (which days each lesson type is available)"""
    config = await get_lesson_schedule_config()
    return config

@api_router.put("/lesson-schedule")
async def update_lesson_schedule(schedule: LessonScheduleConfig):
    """Update the lesson schedule configuration"""
    schedule_dict = schedule.model_dump()
    
    # Validate days are in valid range (0-4 for Mon-Fri)
    for lesson_type, days in schedule_dict.items():
        invalid_days = [d for d in days if d < 0 or d > 4]
        if invalid_days:
            raise HTTPException(
                status_code=400, 
                detail=f"Giorni non validi per {lesson_type}: {invalid_days}. Usa 0-4 (Lun-Ven)"
            )
    
    # Upsert the configuration
    await db.lesson_schedule.update_one(
        {},
        {"$set": schedule_dict},
        upsert=True
    )
    
    return schedule_dict

@api_router.get("/lesson-types")
async def get_lesson_types():
    """Get all lesson types with their configuration"""
    schedule_config = await get_lesson_schedule_config()
    timeslot_config = await get_lesson_timeslot_config()
    
    result = []
    for lesson_type, info in LESSON_TYPES.items():
        result.append({
            "id": lesson_type,
            "nome": info["nome"],
            "capacita": info["capacita"],
            "max_settimanale": info["max_settimanale"],
            "descrizione": info["descrizione"],
            "giorni_disponibili": schedule_config.get(lesson_type, info.get("giorni_default", [0,1,2,3,4])),
            "fasce_orarie": timeslot_config.get(lesson_type, {})
        })
    return result

@api_router.get("/lesson-timeslots")
async def get_lesson_timeslots():
    """Get time slot configuration for all lesson types"""
    config = await get_lesson_timeslot_config()
    return config

@api_router.put("/lesson-timeslots")
async def update_lesson_timeslots(timeslots: LessonTimeSlotConfig):
    """Update time slot configuration for lesson types"""
    timeslots_dict = timeslots.model_dump()
    
    # Validate time formats
    for lesson_type, days_config in timeslots_dict.items():
        for day, times in days_config.items():
            for time_str in times:
                try:
                    datetime.strptime(time_str, "%H:%M")
                except ValueError:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Formato orario non valido: {time_str}. Usa HH:MM"
                    )
    
    # Upsert the configuration
    await db.lesson_timeslots.update_one(
        {},
        {"$set": timeslots_dict},
        upsert=True
    )
    
    return timeslots_dict

@api_router.put("/lesson-timeslots/{lesson_type}/{day}")
async def update_lesson_day_timeslots(lesson_type: str, day: int, times: List[str]):
    """Update time slots for a specific lesson type on a specific day"""
    if lesson_type not in LESSON_TYPES:
        raise HTTPException(status_code=400, detail="Tipo lezione non valido")
    if day < 0 or day > 4:
        raise HTTPException(status_code=400, detail="Giorno non valido (0-4)")
    
    # Validate time formats
    for time_str in times:
        try:
            datetime.strptime(time_str, "%H:%M")
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Formato orario non valido: {time_str}")
    
    # Sort times
    times = sorted(times)
    
    # Update configuration
    config = await get_lesson_timeslot_config()
    if lesson_type not in config:
        config[lesson_type] = {}
    config[lesson_type][str(day)] = times
    
    await db.lesson_timeslots.update_one(
        {},
        {"$set": config},
        upsert=True
    )
    
    return {"lesson_type": lesson_type, "day": day, "times": times}

@api_router.delete("/lesson-timeslots/{lesson_type}/{day}")
async def delete_lesson_day_timeslots(lesson_type: str, day: int):
    """Remove custom time slots for a specific lesson type on a specific day (uses defaults)"""
    if lesson_type not in LESSON_TYPES:
        raise HTTPException(status_code=400, detail="Tipo lezione non valido")
    
    config = await get_lesson_timeslot_config()
    if lesson_type in config and str(day) in config[lesson_type]:
        del config[lesson_type][str(day)]
        
        await db.lesson_timeslots.update_one(
            {},
            {"$set": config},
            upsert=True
        )
    
    return {"message": f"Fasce orarie personalizzate rimosse per {lesson_type} nel giorno {day}"}

# ==================== PRENOTAZIONI ENDPOINTS ====================

@api_router.get("/prenotazioni")
async def get_prenotazioni(data: Optional[str] = None, cliente_id: Optional[str] = None):
    query = {"stato": {"$ne": "cancellata"}}
    if data:
        query["data"] = data
    if cliente_id:
        query["cliente_id"] = cliente_id
    
    prenotazioni = await db.prenotazioni.find(query, {"_id": 0}).to_list(1000)
    
    if not prenotazioni:
        return prenotazioni
    
    # Batch fetch all clienti in one query (N+1 fix)
    cliente_ids = list(set(p["cliente_id"] for p in prenotazioni))
    clienti_list = await db.clienti.find({"id": {"$in": cliente_ids}}, {"_id": 0}).to_list(len(cliente_ids))
    clienti_map = {c["id"]: c for c in clienti_list}
    
    # Enrich with client name and lesson type name
    for p in prenotazioni:
        if isinstance(p.get('created_at'), str):
            p['created_at'] = datetime.fromisoformat(p['created_at'])
        cliente = clienti_map.get(p["cliente_id"])
        p["cliente_nome"] = f"{cliente['nome']} {cliente['cognome']}" if cliente else "Sconosciuto"
        p["tipo_lezione_nome"] = LESSON_TYPES.get(p["tipo_lezione"], {}).get("nome", p["tipo_lezione"])
    
    return prenotazioni

@api_router.get("/prenotazioni/cliente/{cliente_id}")
async def get_prenotazioni_cliente(cliente_id: str):
    prenotazioni = await db.prenotazioni.find(
        {"cliente_id": cliente_id, "stato": {"$ne": "cancellata"}},
        {"_id": 0}
    ).to_list(100)
    
    for p in prenotazioni:
        if isinstance(p.get('created_at'), str):
            p['created_at'] = datetime.fromisoformat(p['created_at'])
        p["tipo_lezione_nome"] = LESSON_TYPES.get(p["tipo_lezione"], {}).get("nome", p["tipo_lezione"])
    
    return prenotazioni

@api_router.post("/prenotazioni")
async def create_prenotazione(prenotazione_data: PrenotazioneCreate):
    # Validate lesson type
    if prenotazione_data.tipo_lezione not in LESSON_TYPES:
        raise HTTPException(status_code=400, detail="Tipo lezione non valido")
    
    lesson_info = LESSON_TYPES[prenotazione_data.tipo_lezione]
    
    # FIX: Check if slot is in the past
    if is_slot_in_past(prenotazione_data.data, prenotazione_data.ora_inizio):
        raise HTTPException(status_code=400, detail="Non puoi prenotare per un orario già passato")
    
    # Check if client exists
    cliente = await db.clienti.find_one({"id": prenotazione_data.cliente_id}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    if not cliente.get("abbonamento_attivo"):
        raise HTTPException(status_code=400, detail="Abbonamento non attivo")
    
    # FIX: Check if client has a late cancellation today (cancelled < 12h before)
    # They cannot book a recovery lesson on the same day
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if cliente.get("ultima_cancellazione_tardiva") == today:
        raise HTTPException(
            status_code=400, 
            detail="Hai cancellato una prenotazione con meno di 12 ore di anticipo oggi. Non puoi prenotare un recupero per oggi."
        )
    
    # Check weekly booking limit (total 3 per week)
    week_start = get_week_start(prenotazione_data.data)
    week_end = get_week_end(prenotazione_data.data)
    
    weekly_bookings = await db.prenotazioni.count_documents({
        "cliente_id": prenotazione_data.cliente_id,
        "data": {"$gte": week_start, "$lte": week_end},
        "stato": {"$ne": "cancellata"}
    })
    
    if weekly_bookings >= MAX_WEEKLY_BOOKINGS:
        raise HTTPException(
            status_code=400,
            detail=f"Hai raggiunto il limite di {MAX_WEEKLY_BOOKINGS} prenotazioni settimanali"
        )
    
    # Check lesson type weekly limit
    lesson_type_bookings = await db.prenotazioni.count_documents({
        "cliente_id": prenotazione_data.cliente_id,
        "tipo_lezione": prenotazione_data.tipo_lezione,
        "data": {"$gte": week_start, "$lte": week_end},
        "stato": {"$ne": "cancellata"}
    })
    
    if lesson_type_bookings >= lesson_info["max_settimanale"]:
        raise HTTPException(
            status_code=400,
            detail=f"Hai raggiunto il limite di {lesson_info['max_settimanale']} prenotazioni settimanali per {lesson_info['nome']}"
        )
    
    # Check slot capacity
    slot_bookings = await db.prenotazioni.count_documents({
        "data": prenotazione_data.data,
        "ora_inizio": prenotazione_data.ora_inizio,
        "tipo_lezione": prenotazione_data.tipo_lezione,
        "stato": {"$ne": "cancellata"}
    })
    
    if slot_bookings >= lesson_info["capacita"]:
        raise HTTPException(status_code=400, detail="Slot pieno, aggiungi alla lista d'attesa")
    
    # Check if client already has a booking at this time
    existing_booking = await db.prenotazioni.find_one({
        "cliente_id": prenotazione_data.cliente_id,
        "data": prenotazione_data.data,
        "ora_inizio": prenotazione_data.ora_inizio,
        "stato": {"$ne": "cancellata"}
    })
    
    if existing_booking:
        raise HTTPException(status_code=400, detail="Hai già una prenotazione a questo orario")
    
    # Create booking
    ora_fine = calculate_end_time(prenotazione_data.ora_inizio)
    prenotazione = Prenotazione(
        cliente_id=prenotazione_data.cliente_id,
        tipo_lezione=prenotazione_data.tipo_lezione,
        data=prenotazione_data.data,
        ora_inizio=prenotazione_data.ora_inizio,
        ora_fine=ora_fine
    )
    
    doc = prenotazione.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.prenotazioni.insert_one(doc)
    
    return {
        **prenotazione.model_dump(),
        "tipo_lezione_nome": lesson_info["nome"],
        "cliente_nome": f"{cliente['nome']} {cliente['cognome']}"
    }

@api_router.delete("/prenotazioni/{prenotazione_id}")
async def cancel_prenotazione(prenotazione_id: str, cliente_id: str, background_tasks: BackgroundTasks):
    prenotazione = await db.prenotazioni.find_one({"id": prenotazione_id}, {"_id": 0})
    if not prenotazione:
        raise HTTPException(status_code=404, detail="Prenotazione non trovata")
    
    if prenotazione["cliente_id"] != cliente_id:
        raise HTTPException(status_code=403, detail="Non autorizzato")
    
    # Check 12-hour cancellation policy
    booking_datetime = datetime.strptime(
        f"{prenotazione['data']} {prenotazione['ora_inizio']}",
        "%Y-%m-%d %H:%M"
    )
    # Adjust for Italy timezone (+1)
    now_italy = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    hours_until_booking = (booking_datetime - now_italy).total_seconds() / 3600
    
    can_recover = hours_until_booking >= 12
    
    await db.prenotazioni.update_one(
        {"id": prenotazione_id},
        {"$set": {
            "stato": "cancellata",
            "cancelled_at": datetime.now(timezone.utc).isoformat()
        }}
    )
    
    ticket_id = None
    
    # If cancellation is >= 12 hours before, create a recovery ticket and send email
    if can_recover:
        # Create recovery ticket
        ticket = TicketRecupero(
            cliente_id=cliente_id,
            prenotazione_originale_id=prenotazione_id,
            tipo_lezione=prenotazione["tipo_lezione"],
            motivo="Cancellazione volontaria con preavviso",
            data_scadenza=(datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d")
        )
        
        doc = ticket.model_dump()
        doc['created_at'] = doc['created_at'].isoformat()
        await db.ticket_recupero.insert_one(doc)
        ticket_id = ticket.id
        
        # Get client info and send email
        cliente = await db.clienti.find_one({"id": cliente_id}, {"_id": 0})
        if cliente:
            app_url = os.environ.get('APP_URL', '')
            prenotazione["tipo_lezione_nome"] = LESSON_TYPES.get(prenotazione["tipo_lezione"], {}).get("nome", "")
            
            # Send email in background
            background_tasks.add_task(
                send_recovery_ticket_email,
                cliente,
                prenotazione,
                "Cancellazione volontaria con preavviso",
                ticket.id,
                app_url
            )
    else:
        # Late cancellation - mark the client
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        await db.clienti.update_one(
            {"id": cliente_id},
            {
                "$set": {"ultima_cancellazione_tardiva": today},
                "$inc": {"cancellazioni_tardive": 1}
            }
        )
    
    # Notify waitlist
    waitlist_entry = await db.lista_attesa.find_one({
        "tipo_lezione": prenotazione["tipo_lezione"],
        "data": prenotazione["data"],
        "ora_inizio": prenotazione["ora_inizio"],
        "notificato": False
    }, {"_id": 0})
    
    if waitlist_entry:
        await db.lista_attesa.update_one(
            {"id": waitlist_entry["id"]},
            {"$set": {"notificato": True}}
        )
    
    return {
        "message": "Prenotazione cancellata",
        "can_recover": can_recover,
        "ticket_id": ticket_id,
        "hours_until_booking": hours_until_booking,
        "warning": None if can_recover else "Cancellazione tardiva: non hai diritto a un recupero"
    }

@api_router.delete("/prenotazioni/{prenotazione_id}/admin")
async def admin_cancel_prenotazione(prenotazione_id: str):
    """Admin can cancel any booking"""
    result = await db.prenotazioni.update_one(
        {"id": prenotazione_id},
        {"$set": {
            "stato": "cancellata",
            "cancelled_at": datetime.now(timezone.utc).isoformat()
        }}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Prenotazione non trovata")
    return {"message": "Prenotazione cancellata"}

# ==================== SLOTS & AVAILABILITY ====================

@api_router.get("/slots/{data}")
async def get_available_slots(data: str):
    """Get available slots for a specific date, including blocked times from Google Calendar"""
    # Check if it's a working day (Mon-Fri)
    date_obj = datetime.strptime(data, "%Y-%m-%d")
    if date_obj.weekday() > 4:  # Saturday or Sunday
        return {"slots": [], "message": "La palestra è chiusa nel weekend", "blocked_day": False}
    
    # Check if entire day is blocked from internal blocchi system (for ALL services)
    day_blocked, block_reason = await is_day_blocked(db, data, None)  # None means check for "all" services
    if day_blocked:
        return {
            "slots": [], 
            "message": f"Giorno bloccato: {block_reason}",
            "blocked_day": True,
            "block_reason": block_reason
        }
    
    settings = await db.settings.find_one({}, {"_id": 0})
    slot_duration = settings.get("slot_duration", 60) if settings else 60
    
    # Get lesson schedule and timeslot configuration
    schedule_config = await get_lesson_schedule_config()
    timeslot_config = await get_lesson_timeslot_config()
    weekday = date_obj.weekday()  # 0=Monday, 4=Friday
    
    all_slots = []
    
    for lesson_type, lesson_info in LESSON_TYPES.items():
        # Check if this lesson type is available on this day
        if not is_lesson_available_on_day(lesson_type, weekday, schedule_config):
            continue  # Skip this lesson type for this day
        
        # Check if entire day is blocked specifically for this service
        service_day_blocked, service_block_reason = await is_day_blocked(db, data, lesson_type)
        
        # Get specific time slots for this lesson type on this day
        custom_start_times = get_lesson_timeslots_for_day(lesson_type, weekday, timeslot_config)
        
        if custom_start_times and len(custom_start_times) > 0:
            # Use custom time slots configured by admin
            time_slots = []
            for start_time in custom_start_times:
                end_time = calculate_end_time(start_time, slot_duration)
                time_slots.append({"ora_inizio": start_time, "ora_fine": end_time})
        else:
            # Use default time slots (every hour from 8 to 20)
            opening_hour = settings.get("opening_hour", 8) if settings else 8
            closing_hour = settings.get("closing_hour", 20) if settings else 20
            time_slots = generate_time_slots(opening_hour, closing_hour, slot_duration)
        
        for time_slot in time_slots:
            # Skip past time slots
            if is_slot_in_past(data, time_slot["ora_inizio"]):
                continue
            
            # If entire day is blocked for this service, mark all slots as blocked
            if service_day_blocked:
                slot_blocked = True
                slot_block_reason = service_block_reason
            else:
                # Check if this specific slot is blocked from internal blocchi system for this service
                slot_blocked, slot_block_reason = await is_slot_blocked(db, data, time_slot["ora_inizio"], time_slot["ora_fine"], lesson_type)
            
            # Count current bookings
            bookings = await db.prenotazioni.count_documents({
                "data": data,
                "ora_inizio": time_slot["ora_inizio"],
                "tipo_lezione": lesson_type,
                "stato": {"$ne": "cancellata"}
            })
            
            posti_disponibili = lesson_info["capacita"] - bookings
            
            slot_data = {
                "ora_inizio": time_slot["ora_inizio"],
                "ora_fine": time_slot["ora_fine"],
                "tipo_lezione": lesson_type,
                "tipo_lezione_nome": lesson_info["nome"],
                "posti_disponibili": posti_disponibili,
                "capacita_totale": lesson_info["capacita"],
                "descrizione": lesson_info["descrizione"],
                "bloccato": slot_blocked,
                "motivo_blocco": slot_block_reason if slot_blocked else None
            }
            
            all_slots.append(slot_data)
    
    # Sort slots by time, then by lesson type
    all_slots.sort(key=lambda x: (x["ora_inizio"], x["tipo_lezione"]))
    
    return {"slots": all_slots, "data": data}

@api_router.get("/slots/{data}/cliente/{cliente_id}")
async def get_slots_for_cliente(data: str, cliente_id: str):
    """Get slots with client-specific availability info, including blocked slots"""
    # Check if it's a working day
    date_obj = datetime.strptime(data, "%Y-%m-%d")
    if date_obj.weekday() > 4:
        return {"slots": [], "message": "La palestra è chiusa nel weekend", "limits": {}, "blocked_day": False}
    
    week_start = get_week_start(data)
    week_end = get_week_end(data)
    
    # Get weekly booking counts
    weekly_bookings = await db.prenotazioni.count_documents({
        "cliente_id": cliente_id,
        "data": {"$gte": week_start, "$lte": week_end},
        "stato": {"$ne": "cancellata"}
    })
    
    # Get per-lesson-type counts
    lesson_counts = {}
    for lesson_type in LESSON_TYPES.keys():
        count = await db.prenotazioni.count_documents({
            "cliente_id": cliente_id,
            "tipo_lezione": lesson_type,
            "data": {"$gte": week_start, "$lte": week_end},
            "stato": {"$ne": "cancellata"}
        })
        lesson_counts[lesson_type] = count
    
    # Get all slots (including blocked info from Google Calendar)
    slots_response = await get_available_slots(data)
    
    # Check if day is blocked
    if slots_response.get("blocked_day"):
        return {
            **slots_response,
            "limits": {
                "weekly_bookings": weekly_bookings,
                "max_weekly": MAX_WEEKLY_BOOKINGS,
                "lesson_counts": lesson_counts
            }
        }
    
    # Add client-specific info
    for slot in slots_response.get("slots", []):
        lesson_type = slot["tipo_lezione"]
        lesson_info = LESSON_TYPES[lesson_type]
        
        # If slot is blocked from Google Calendar, can_book is False
        is_blocked = slot.get("bloccato", False)
        
        slot["can_book"] = (
            not is_blocked and
            weekly_bookings < MAX_WEEKLY_BOOKINGS and
            lesson_counts.get(lesson_type, 0) < lesson_info["max_settimanale"] and
            slot["posti_disponibili"] > 0
        )
        slot["weekly_limit_reached"] = weekly_bookings >= MAX_WEEKLY_BOOKINGS
        slot["lesson_limit_reached"] = lesson_counts.get(lesson_type, 0) >= lesson_info["max_settimanale"]
    
    return {
        **slots_response,
        "limits": {
            "weekly_bookings": weekly_bookings,
            "max_weekly": MAX_WEEKLY_BOOKINGS,
            "lesson_counts": lesson_counts
        }
    }

# ==================== LISTA D'ATTESA ====================

@api_router.get("/lista-attesa")
async def get_lista_attesa():
    entries = await db.lista_attesa.find({}, {"_id": 0}).to_list(500)
    
    if not entries:
        return entries
    
    # Batch fetch all clienti in one query (N+1 fix)
    cliente_ids = list(set(entry["cliente_id"] for entry in entries))
    clienti_list = await db.clienti.find({"id": {"$in": cliente_ids}}, {"_id": 0}).to_list(len(cliente_ids))
    clienti_map = {c["id"]: c for c in clienti_list}
    
    for entry in entries:
        if isinstance(entry.get('created_at'), str):
            entry['created_at'] = datetime.fromisoformat(entry['created_at'])
        cliente = clienti_map.get(entry["cliente_id"])
        entry["cliente_nome"] = f"{cliente['nome']} {cliente['cognome']}" if cliente else "Sconosciuto"
        entry["cliente_email"] = cliente.get("email", "") if cliente else ""
        entry["tipo_lezione_nome"] = LESSON_TYPES.get(entry["tipo_lezione"], {}).get("nome", entry["tipo_lezione"])
    
    return entries

@api_router.post("/lista-attesa")
async def add_to_lista_attesa(entry_data: ListaAttesaCreate):
    # Check if already in waitlist
    existing = await db.lista_attesa.find_one({
        "cliente_id": entry_data.cliente_id,
        "tipo_lezione": entry_data.tipo_lezione,
        "data": entry_data.data,
        "ora_inizio": entry_data.ora_inizio
    })
    
    if existing:
        raise HTTPException(status_code=400, detail="Già in lista d'attesa per questo slot")
    
    entry = ListaAttesa(**entry_data.model_dump())
    doc = entry.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.lista_attesa.insert_one(doc)
    
    return entry.model_dump()

@api_router.delete("/lista-attesa/{entry_id}")
async def remove_from_lista_attesa(entry_id: str):
    result = await db.lista_attesa.delete_one({"id": entry_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Voce non trovata")
    return {"message": "Rimosso dalla lista d'attesa"}

# ==================== LESSON TYPES ====================

@api_router.get("/tipi-lezione")
async def get_tipi_lezione():
    return LESSON_TYPES

# ==================== STATS ====================

@api_router.get("/stats")
async def get_stats():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    
    total_clienti = await db.clienti.count_documents({})
    clienti_attivi = await db.clienti.count_documents({"abbonamento_attivo": True})
    prenotazioni_oggi = await db.prenotazioni.count_documents({"data": today, "stato": {"$ne": "cancellata"}})
    lista_attesa_count = await db.lista_attesa.count_documents({"notificato": False})
    richieste_extra_pending = await db.richieste_extra.count_documents({"stato": "in_attesa"})
    
    # Week stats
    week_start = get_week_start(today)
    week_end = get_week_end(today)
    prenotazioni_settimana = await db.prenotazioni.count_documents({
        "data": {"$gte": week_start, "$lte": week_end},
        "stato": {"$ne": "cancellata"}
    })
    
    return {
        "total_clienti": total_clienti,
        "clienti_attivi": clienti_attivi,
        "prenotazioni_oggi": prenotazioni_oggi,
        "prenotazioni_settimana": prenotazioni_settimana,
        "lista_attesa": lista_attesa_count,
        "richieste_extra_pending": richieste_extra_pending
    }


@api_router.delete("/cleanup/orphan-data")
async def cleanup_orphan_data():
    """Elimina tutti i dati orfani (richieste, prenotazioni, etc. di clienti eliminati)"""
    # Get all active client IDs
    clienti = await db.clienti.find({}, {"id": 1, "_id": 0}).to_list(10000)
    client_ids = [c["id"] for c in clienti]
    
    # Delete orphan data
    results = {
        "richieste_extra": (await db.richieste_extra.delete_many({"cliente_id": {"$nin": client_ids}})).deleted_count,
        "prenotazioni": (await db.prenotazioni.delete_many({"cliente_id": {"$nin": client_ids}})).deleted_count,
        "lista_attesa": (await db.lista_attesa.delete_many({"cliente_id": {"$nin": client_ids}})).deleted_count,
        "ticket_recupero": (await db.ticket_recupero.delete_many({"cliente_id": {"$nin": client_ids}})).deleted_count,
        "payment_transactions": (await db.payment_transactions.delete_many({"cliente_id": {"$nin": client_ids}})).deleted_count,
    }
    
    return {"message": "Pulizia completata", "deleted": results}

# ==================== AGENDA GIORNALIERA (ADMIN) ====================

@api_router.get("/agenda/{data}")
async def get_agenda_giornaliera(data: str):
    """Vista agenda giornaliera per admin con tutti gli appuntamenti in ordine cronologico"""
    # Get all bookings for the day
    prenotazioni = await db.prenotazioni.find(
        {"data": data, "stato": {"$ne": "cancellata"}},
        {"_id": 0}
    ).to_list(500)
    
    if not prenotazioni:
        return {"data": data, "appuntamenti": [], "totale": 0}
    
    # Batch fetch all clienti
    cliente_ids = list(set(p["cliente_id"] for p in prenotazioni))
    clienti_list = await db.clienti.find({"id": {"$in": cliente_ids}}, {"_id": 0}).to_list(len(cliente_ids))
    clienti_map = {c["id"]: c for c in clienti_list}
    
    # Build agenda
    appuntamenti = []
    for p in prenotazioni:
        cliente = clienti_map.get(p["cliente_id"])
        appuntamenti.append({
            "id": p["id"],
            "ora_inizio": p["ora_inizio"],
            "ora_fine": p["ora_fine"],
            "cliente_nome": f"{cliente['nome']} {cliente['cognome']}" if cliente else "Sconosciuto",
            "cliente_telefono": cliente.get("telefono", "") if cliente else "",
            "tipo_lezione": p["tipo_lezione"],
            "tipo_lezione_nome": LESSON_TYPES.get(p["tipo_lezione"], {}).get("nome", p["tipo_lezione"]),
            "stato": p["stato"]
        })
    
    # Sort by time
    appuntamenti.sort(key=lambda x: x["ora_inizio"])
    
    # Group by time slot for summary
    per_orario = {}
    for app in appuntamenti:
        ora = app["ora_inizio"]
        if ora not in per_orario:
            per_orario[ora] = []
        per_orario[ora].append(app)
    
    return {
        "data": data,
        "appuntamenti": appuntamenti,
        "per_orario": per_orario,
        "totale": len(appuntamenti)
    }

# ==================== ABBONAMENTI SCADENZE ====================

@api_router.get("/clienti-in-scadenza")
async def get_clienti_in_scadenza(giorni: int = 3):
    """Get clients whose subscription expires in N days (default 3)"""
    target_date = (datetime.now(timezone.utc) + timedelta(days=giorni)).strftime("%Y-%m-%d")
    
    # Find clients expiring on target date
    clienti = await db.clienti.find({
        "abbonamento_attivo": True,
        "prossima_scadenza_mensile": target_date
    }, {"_id": 0}).to_list(100)
    
    for c in clienti:
        if isinstance(c.get('created_at'), str):
            c['created_at'] = datetime.fromisoformat(c['created_at'])
        c['giorni_alla_scadenza'] = giorni
    
    return {
        "clienti": clienti,
        "count": len(clienti),
        "data_scadenza": target_date,
        "message": f"{len(clienti)} clienti in scadenza tra {giorni} giorni"
    }

@api_router.post("/clienti/{cliente_id}/rinnova-abbonamento")
async def rinnova_abbonamento(cliente_id: str):
    """Admin renews client subscription for another month"""
    cliente = await db.clienti.find_one({"id": cliente_id}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    
    if not cliente.get('prossima_scadenza_mensile'):
        raise HTTPException(status_code=400, detail="Data scadenza non impostata")
    
    # Calculate next expiration (1 month from current expiration)
    current_expiry = datetime.strptime(cliente['prossima_scadenza_mensile'], "%Y-%m-%d")
    month = current_expiry.month + 1
    year = current_expiry.year
    if month > 12:
        month = 1
        year += 1
    day = min(current_expiry.day, [31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month-1])
    new_expiry = datetime(year, month, day)
    
    await db.clienti.update_one(
        {"id": cliente_id},
        {"$set": {
            "prossima_scadenza_mensile": new_expiry.strftime("%Y-%m-%d"),
            "abbonamento_attivo": True
        }}
    )
    
    return {
        "message": "Abbonamento rinnovato",
        "nuova_scadenza": new_expiry.strftime("%Y-%m-%d"),
        "giorni_aggiunti": (new_expiry - current_expiry).days
    }

# ==================== RICHIESTE LEZIONE EXTRA ====================

@api_router.get("/richieste-extra")
async def get_richieste_extra(stato: Optional[str] = None):
    """Get all extra lesson requests"""
    query = {}
    if stato:
        query["stato"] = stato
    
    richieste = await db.richieste_extra.find(query, {"_id": 0}).to_list(500)
    
    if not richieste:
        return richieste
    
    # Batch fetch clienti
    cliente_ids = list(set(r["cliente_id"] for r in richieste))
    clienti_list = await db.clienti.find({"id": {"$in": cliente_ids}}, {"_id": 0}).to_list(len(cliente_ids))
    clienti_map = {c["id"]: c for c in clienti_list}
    
    for r in richieste:
        if isinstance(r.get('created_at'), str):
            r['created_at'] = datetime.fromisoformat(r['created_at'])
        cliente = clienti_map.get(r["cliente_id"])
        r["cliente_nome"] = f"{cliente['nome']} {cliente['cognome']}" if cliente else "Sconosciuto"
        r["cliente_telefono"] = cliente.get("telefono", "") if cliente else ""
        r["tipo_lezione_nome"] = LESSON_TYPES.get(r["tipo_lezione"], {}).get("nome", r["tipo_lezione"])
    
    return richieste

@api_router.post("/richieste-extra")
async def create_richiesta_extra(richiesta_data: RichiestaExtraCreate):
    """Client requests an extra (4th) paid lesson"""
    # Check if client exists
    cliente = await db.clienti.find_one({"id": richiesta_data.cliente_id}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    
    # Check if slot has capacity
    lesson_info = LESSON_TYPES.get(richiesta_data.tipo_lezione)
    if not lesson_info:
        raise HTTPException(status_code=400, detail="Tipo lezione non valido")
    
    slot_bookings = await db.prenotazioni.count_documents({
        "data": richiesta_data.data,
        "ora_inizio": richiesta_data.ora_inizio,
        "tipo_lezione": richiesta_data.tipo_lezione,
        "stato": {"$ne": "cancellata"}
    })
    
    if slot_bookings >= lesson_info["capacita"]:
        raise HTTPException(status_code=400, detail="Slot pieno, non è possibile richiedere questa lezione")
    
    # Check if already requested
    existing = await db.richieste_extra.find_one({
        "cliente_id": richiesta_data.cliente_id,
        "data": richiesta_data.data,
        "ora_inizio": richiesta_data.ora_inizio,
        "stato": "in_attesa"
    })
    
    if existing:
        raise HTTPException(status_code=400, detail="Hai già una richiesta in attesa per questo slot")
    
    ora_fine = calculate_end_time(richiesta_data.ora_inizio)
    richiesta = RichiestaExtra(
        cliente_id=richiesta_data.cliente_id,
        tipo_lezione=richiesta_data.tipo_lezione,
        data=richiesta_data.data,
        ora_inizio=richiesta_data.ora_inizio,
        ora_fine=ora_fine
    )
    
    doc = richiesta.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.richieste_extra.insert_one(doc)
    
    return {
        **richiesta.model_dump(),
        "tipo_lezione_nome": lesson_info["nome"],
        "cliente_nome": f"{cliente['nome']} {cliente['cognome']}"
    }

@api_router.put("/richieste-extra/{richiesta_id}/approva")
async def approva_richiesta_extra(richiesta_id: str):
    """Admin approves extra lesson request - creates actual booking"""
    richiesta = await db.richieste_extra.find_one({"id": richiesta_id}, {"_id": 0})
    if not richiesta:
        raise HTTPException(status_code=404, detail="Richiesta non trovata")
    
    if richiesta["stato"] != "in_attesa":
        raise HTTPException(status_code=400, detail="Richiesta già processata")
    
    # Create actual booking
    prenotazione = Prenotazione(
        cliente_id=richiesta["cliente_id"],
        tipo_lezione=richiesta["tipo_lezione"],
        data=richiesta["data"],
        ora_inizio=richiesta["ora_inizio"],
        ora_fine=richiesta["ora_fine"],
        stato="confermata"
    )
    
    doc = prenotazione.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.prenotazioni.insert_one(doc)
    
    # Update request status
    await db.richieste_extra.update_one(
        {"id": richiesta_id},
        {"$set": {"stato": "approvata", "processed_at": datetime.now(timezone.utc).isoformat()}}
    )
    
    return {"message": "Richiesta approvata e prenotazione creata", "prenotazione_id": prenotazione.id}

@api_router.put("/richieste-extra/{richiesta_id}/rifiuta")
async def rifiuta_richiesta_extra(richiesta_id: str, note: Optional[str] = None):
    """Admin rejects extra lesson request"""
    richiesta = await db.richieste_extra.find_one({"id": richiesta_id}, {"_id": 0})
    if not richiesta:
        raise HTTPException(status_code=404, detail="Richiesta non trovata")
    
    if richiesta["stato"] != "in_attesa":
        raise HTTPException(status_code=400, detail="Richiesta già processata")
    
    update_data = {
        "stato": "rifiutata",
        "processed_at": datetime.now(timezone.utc).isoformat()
    }
    if note:
        update_data["note"] = note
    
    await db.richieste_extra.update_one({"id": richiesta_id}, {"$set": update_data})
    
    return {"message": "Richiesta rifiutata"}

@api_router.delete("/richieste-extra/{richiesta_id}")
async def delete_richiesta_extra(richiesta_id: str):
    """Delete extra lesson request"""
    result = await db.richieste_extra.delete_one({"id": richiesta_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Richiesta non trovata")
    return {"message": "Richiesta eliminata"}

@api_router.get("/richieste-extra/cliente/{cliente_id}")
async def get_richieste_cliente(cliente_id: str):
    """Get extra requests for a specific client"""
    richieste = await db.richieste_extra.find(
        {"cliente_id": cliente_id},
        {"_id": 0}
    ).to_list(100)
    
    for r in richieste:
        if isinstance(r.get('created_at'), str):
            r['created_at'] = datetime.fromisoformat(r['created_at'])
        r["tipo_lezione_nome"] = LESSON_TYPES.get(r["tipo_lezione"], {}).get("nome", r["tipo_lezione"])
    
    return richieste


# ==================== PAYMENT ENDPOINTS ====================

# Fixed price for extra lessons (defined server-side for security)
EXTRA_LESSON_PRICE = 15.00  # EUR
EXTRA_LESSON_CURRENCY = "EUR"


@api_router.post("/payments/create")
async def create_payment(payment_request: PaymentRequest):
    """
    Create a payment session for an extra lesson request.
    Supports Stripe and PayPal.
    """
    # Validate richiesta exists and is approved
    richiesta = await db.richieste_extra.find_one(
        {"id": payment_request.richiesta_extra_id},
        {"_id": 0}
    )
    
    if not richiesta:
        raise HTTPException(status_code=404, detail="Richiesta non trovata")
    
    if richiesta.get("stato") != "approvata":
        raise HTTPException(status_code=400, detail="La richiesta deve essere approvata prima del pagamento")
    
    # Check if already paid
    existing_payment = await db.payment_transactions.find_one({
        "richiesta_extra_id": payment_request.richiesta_extra_id,
        "status": "completed"
    })
    
    if existing_payment:
        raise HTTPException(status_code=400, detail="Questa richiesta è già stata pagata")
    
    # Get client info
    cliente = await db.clienti.find_one({"id": richiesta["cliente_id"]}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    
    # Get settings for price - usa db.settings (non db.impostazioni)
    settings = await db.settings.find_one({}, {"_id": 0})
    price = float(settings.get("extra_lesson_price", EXTRA_LESSON_PRICE)) if settings and settings.get("extra_lesson_price") else EXTRA_LESSON_PRICE
    
    origin_url = payment_request.origin_url.rstrip('/')
    
    if payment_request.payment_method == "stripe":
        # Stripe payment
        try:
            from emergentintegrations.payments.stripe.checkout import (
                StripeCheckout, 
                CheckoutSessionRequest
            )
            
            stripe_api_key = os.environ.get('STRIPE_API_KEY')
            if not stripe_api_key:
                raise HTTPException(status_code=500, detail="Stripe non configurato")
            
            webhook_url = f"{origin_url}/api/webhook/stripe"
            stripe_checkout = StripeCheckout(api_key=stripe_api_key, webhook_url=webhook_url)
            
            success_url = f"{origin_url}/dashboard?payment=success&session_id={{CHECKOUT_SESSION_ID}}"
            cancel_url = f"{origin_url}/dashboard?payment=cancelled"
            
            checkout_request = CheckoutSessionRequest(
                amount=price,
                currency=EXTRA_LESSON_CURRENCY.lower(),
                success_url=success_url,
                cancel_url=cancel_url,
                metadata={
                    "richiesta_extra_id": payment_request.richiesta_extra_id,
                    "cliente_id": richiesta["cliente_id"],
                    "tipo_lezione": richiesta["tipo_lezione"]
                }
            )
            
            session = await stripe_checkout.create_checkout_session(checkout_request)
            
            # Create payment transaction record
            payment = PaymentTransaction(
                richiesta_extra_id=payment_request.richiesta_extra_id,
                cliente_id=richiesta["cliente_id"],
                amount=price,
                currency=EXTRA_LESSON_CURRENCY,
                payment_method="stripe",
                session_id=session.session_id,
                status="pending"
            )
            
            doc = payment.model_dump()
            doc['created_at'] = doc['created_at'].isoformat()
            await db.payment_transactions.insert_one(doc)
            
            return {
                "success": True,
                "payment_method": "stripe",
                "checkout_url": session.url,
                "session_id": session.session_id
            }
            
        except Exception as e:
            logger.error(f"Stripe error: {e}")
            raise HTTPException(status_code=500, detail=f"Errore Stripe: {str(e)}")
    
    elif payment_request.payment_method == "paypal":
        # PayPal payment
        success_url = f"{origin_url}/dashboard?payment=success&paypal_order_id={{order_id}}"
        cancel_url = f"{origin_url}/dashboard?payment=cancelled"
        
        lesson_name = LESSON_TYPES.get(richiesta["tipo_lezione"], {}).get("nome", "Lezione Extra")
        description = f"Lezione Extra: {lesson_name} - {richiesta['data']}"
        
        result = create_paypal_order(
            amount=price,
            currency=EXTRA_LESSON_CURRENCY,
            description=description,
            return_url=success_url.replace("{order_id}", ""),  # PayPal adds token param
            cancel_url=cancel_url
        )
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=f"Errore PayPal: {result['error']}")
        
        # Create payment transaction record
        payment = PaymentTransaction(
            richiesta_extra_id=payment_request.richiesta_extra_id,
            cliente_id=richiesta["cliente_id"],
            amount=price,
            currency=EXTRA_LESSON_CURRENCY,
            payment_method="paypal",
            order_id=result["order_id"],
            status="pending"
        )
        
        doc = payment.model_dump()
        doc['created_at'] = doc['created_at'].isoformat()
        await db.payment_transactions.insert_one(doc)
        
        return {
            "success": True,
            "payment_method": "paypal",
            "checkout_url": result["approval_url"],
            "order_id": result["order_id"]
        }
    
    else:
        raise HTTPException(status_code=400, detail="Metodo di pagamento non supportato")


@api_router.get("/payments/status/{session_or_order_id}")
async def get_payment_status(session_or_order_id: str):
    """
    Check payment status for Stripe session or PayPal order.
    """
    # Try to find payment by session_id (Stripe) or order_id (PayPal)
    payment = await db.payment_transactions.find_one({
        "$or": [
            {"session_id": session_or_order_id},
            {"order_id": session_or_order_id}
        ]
    }, {"_id": 0})
    
    if not payment:
        raise HTTPException(status_code=404, detail="Pagamento non trovato")
    
    # If already completed, return cached status
    if payment["status"] == "completed":
        return {
            "status": "completed",
            "payment_method": payment["payment_method"],
            "amount": payment["amount"],
            "currency": payment["currency"]
        }
    
    # Check real status from payment provider
    if payment["payment_method"] == "stripe":
        try:
            from emergentintegrations.payments.stripe.checkout import StripeCheckout
            
            stripe_api_key = os.environ.get('STRIPE_API_KEY')
            stripe_checkout = StripeCheckout(api_key=stripe_api_key, webhook_url="")
            
            checkout_status = await stripe_checkout.get_checkout_status(payment["session_id"])
            
            if checkout_status.payment_status == "paid":
                # Update payment record
                await db.payment_transactions.update_one(
                    {"session_id": payment["session_id"]},
                    {"$set": {
                        "status": "completed",
                        "completed_at": datetime.now(timezone.utc).isoformat()
                    }}
                )
                
                # Update richiesta status to paid
                await db.richieste_extra.update_one(
                    {"id": payment["richiesta_extra_id"]},
                    {"$set": {"stato": "pagata"}}
                )
                
                return {
                    "status": "completed",
                    "payment_method": "stripe",
                    "amount": checkout_status.amount_total / 100,
                    "currency": checkout_status.currency
                }
            
            return {
                "status": checkout_status.status,
                "payment_status": checkout_status.payment_status,
                "payment_method": "stripe"
            }
            
        except Exception as e:
            logger.error(f"Stripe status check error: {e}")
            return {"status": "error", "error": str(e)}
    
    elif payment["payment_method"] == "paypal":
        result = get_paypal_order_status(payment["order_id"])
        
        if not result["success"]:
            return {"status": "error", "error": result["error"]}
        
        if result["status"] == "COMPLETED":
            # Update payment record
            await db.payment_transactions.update_one(
                {"order_id": payment["order_id"]},
                {"$set": {
                    "status": "completed",
                    "completed_at": datetime.now(timezone.utc).isoformat()
                }}
            )
            
            # Update richiesta status to paid
            await db.richieste_extra.update_one(
                {"id": payment["richiesta_extra_id"]},
                {"$set": {"stato": "pagata"}}
            )
            
            return {
                "status": "completed",
                "payment_method": "paypal",
                "amount": payment["amount"],
                "currency": payment["currency"]
            }
        
        return {
            "status": result["status"].lower(),
            "payment_method": "paypal"
        }
    
    return {"status": payment["status"]}


@api_router.post("/payments/paypal/capture/{order_id}")
async def capture_paypal_payment(order_id: str):
    """
    Capture a PayPal payment after user approval.
    Called when user returns from PayPal.
    """
    # Find payment record
    payment = await db.payment_transactions.find_one(
        {"order_id": order_id},
        {"_id": 0}
    )
    
    if not payment:
        raise HTTPException(status_code=404, detail="Pagamento non trovato")
    
    if payment["status"] == "completed":
        return {"status": "already_completed", "message": "Pagamento già completato"}
    
    # Capture the payment
    result = capture_paypal_order(order_id)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=f"Errore cattura PayPal: {result['error']}")
    
    if result["status"] == "COMPLETED":
        # Update payment record
        await db.payment_transactions.update_one(
            {"order_id": order_id},
            {"$set": {
                "status": "completed",
                "completed_at": datetime.now(timezone.utc).isoformat()
            }}
        )
        
        # Update richiesta status to paid
        await db.richieste_extra.update_one(
            {"id": payment["richiesta_extra_id"]},
            {"$set": {"stato": "pagata"}}
        )
        
        return {
            "status": "completed",
            "transaction_id": result["transaction_id"],
            "amount": result["amount"],
            "currency": result["currency"]
        }
    
    return {"status": result["status"]}


@api_router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    """
    Handle Stripe webhook events.
    """
    try:
        from emergentintegrations.payments.stripe.checkout import StripeCheckout
        
        stripe_api_key = os.environ.get('STRIPE_API_KEY')
        stripe_checkout = StripeCheckout(api_key=stripe_api_key, webhook_url="")
        
        body = await request.body()
        signature = request.headers.get("Stripe-Signature")
        
        webhook_response = await stripe_checkout.handle_webhook(body, signature)
        
        if webhook_response.payment_status == "paid":
            # Update payment record
            await db.payment_transactions.update_one(
                {"session_id": webhook_response.session_id},
                {"$set": {
                    "status": "completed",
                    "completed_at": datetime.now(timezone.utc).isoformat()
                }}
            )
            
            # Get payment to find richiesta_extra_id
            payment = await db.payment_transactions.find_one(
                {"session_id": webhook_response.session_id},
                {"_id": 0}
            )
            
            if payment:
                # Update richiesta status to paid
                await db.richieste_extra.update_one(
                    {"id": payment["richiesta_extra_id"]},
                    {"$set": {"stato": "pagata"}}
                )
        
        return {"status": "received"}
        
    except Exception as e:
        logger.error(f"Stripe webhook error: {e}")
        return {"status": "error", "error": str(e)}


@api_router.get("/payments/cliente/{cliente_id}")
async def get_client_payments(cliente_id: str):
    """Get all payments for a client"""
    payments = await db.payment_transactions.find(
        {"cliente_id": cliente_id},
        {"_id": 0}
    ).to_list(100)
    
    return payments



@api_router.post("/richieste-extra/{richiesta_id}/mark-paid")
async def mark_richiesta_paid(richiesta_id: str):
    """Mark an extra request as paid (admin function or for testing)"""
    result = await db.richieste_extra.update_one(
        {"id": richiesta_id},
        {"$set": {"stato": "pagata"}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Richiesta non trovata")
    return {"message": "Richiesta marcata come pagata"}


# ==================== PRENOTAZIONE CON TICKET RECUPERO ====================

class PrenotazioneRecuperoCreate(BaseModel):
    cliente_id: str
    ticket_id: str
    tipo_lezione: str
    data: str
    ora_inizio: str


@api_router.post("/prenotazioni/recupero")
async def create_prenotazione_recupero(data: PrenotazioneRecuperoCreate):
    """
    Create a booking using a recovery ticket.
    This does NOT count towards weekly limits.
    """
    # Validate lesson type
    if data.tipo_lezione not in LESSON_TYPES:
        raise HTTPException(status_code=400, detail="Tipo lezione non valido")
    
    lesson_info = LESSON_TYPES[data.tipo_lezione]
    
    # Check if slot is in the past
    if is_slot_in_past(data.data, data.ora_inizio):
        raise HTTPException(status_code=400, detail="Non puoi prenotare per un orario già passato")
    
    # Check if client exists
    cliente = await db.clienti.find_one({"id": data.cliente_id}, {"_id": 0})
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    if not cliente.get("abbonamento_attivo"):
        raise HTTPException(status_code=400, detail="Abbonamento non attivo")
    
    # Verify the recovery ticket
    ticket = await db.ticket_recupero.find_one({
        "id": data.ticket_id,
        "cliente_id": data.cliente_id,
        "utilizzato": False
    }, {"_id": 0})
    
    if not ticket:
        raise HTTPException(status_code=400, detail="Ticket di recupero non valido o già utilizzato")
    
    # Check if ticket is expired
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if ticket.get("data_scadenza") and ticket["data_scadenza"] < today:
        raise HTTPException(status_code=400, detail="Ticket di recupero scaduto")
    
    # Check slot capacity
    slot_bookings = await db.prenotazioni.count_documents({
        "data": data.data,
        "ora_inizio": data.ora_inizio,
        "tipo_lezione": data.tipo_lezione,
        "stato": {"$ne": "cancellata"}
    })
    
    if slot_bookings >= lesson_info["capacita"]:
        raise HTTPException(status_code=400, detail="Slot pieno, scegli un altro orario")
    
    # Check if client already has a booking at this time
    existing_booking = await db.prenotazioni.find_one({
        "cliente_id": data.cliente_id,
        "data": data.data,
        "ora_inizio": data.ora_inizio,
        "stato": {"$ne": "cancellata"}
    })
    
    if existing_booking:
        raise HTTPException(status_code=400, detail="Hai già una prenotazione a questo orario")
    
    # Create booking (marked as recovery)
    ora_fine = calculate_end_time(data.ora_inizio)
    prenotazione = Prenotazione(
        cliente_id=data.cliente_id,
        tipo_lezione=data.tipo_lezione,
        data=data.data,
        ora_inizio=data.ora_inizio,
        ora_fine=ora_fine
    )
    
    doc = prenotazione.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['is_recupero'] = True  # Mark as recovery booking
    doc['ticket_id'] = data.ticket_id
    await db.prenotazioni.insert_one(doc)
    
    # Mark ticket as used
    await db.ticket_recupero.update_one(
        {"id": data.ticket_id},
        {"$set": {
            "utilizzato": True,
            "used_at": datetime.now(timezone.utc).isoformat(),
            "prenotazione_recupero_id": prenotazione.id
        }}
    )
    
    return {
        **prenotazione.model_dump(),
        "tipo_lezione_nome": lesson_info["nome"],
        "cliente_nome": f"{cliente['nome']} {cliente['cognome']}",
        "is_recupero": True,
        "message": "Prenotazione di recupero creata con successo!"
    }


@api_router.get("/ticket-recupero/all")
async def get_all_tickets():
    """Admin endpoint: Get all recovery tickets"""
    tickets = await db.ticket_recupero.find({}, {"_id": 0}).to_list(500)
    
    if not tickets:
        return tickets
    
    # Batch fetch clienti
    cliente_ids = list(set(t["cliente_id"] for t in tickets))
    clienti_list = await db.clienti.find({"id": {"$in": cliente_ids}}, {"_id": 0}).to_list(len(cliente_ids))
    clienti_map = {c["id"]: c for c in clienti_list}
    
    for t in tickets:
        if isinstance(t.get('created_at'), str):
            t['created_at'] = datetime.fromisoformat(t['created_at'])
        cliente = clienti_map.get(t["cliente_id"])
        t["cliente_nome"] = f"{cliente['nome']} {cliente['cognome']}" if cliente else "Sconosciuto"
        t["tipo_lezione_nome"] = LESSON_TYPES.get(t["tipo_lezione"], {}).get("nome", t["tipo_lezione"])
    
    return tickets

# ==================== TICKET RECUPERO & CALENDAR SYNC ====================

@api_router.get("/ticket-recupero/cliente/{cliente_id}")
async def get_ticket_cliente(cliente_id: str):
    """Get recovery tickets for a specific client"""
    tickets = await db.ticket_recupero.find(
        {"cliente_id": cliente_id, "utilizzato": False},
        {"_id": 0}
    ).to_list(100)
    
    for t in tickets:
        if isinstance(t.get('created_at'), str):
            t['created_at'] = datetime.fromisoformat(t['created_at'])
        t["tipo_lezione_nome"] = LESSON_TYPES.get(t["tipo_lezione"], {}).get("nome", t["tipo_lezione"])
    
    return tickets

@api_router.post("/sync-calendar-blocks/{data}")
async def sync_calendar_blocks(data: str, background_tasks: BackgroundTasks):
    """
    Admin endpoint: Sync blocks for a specific date.
    Cancels conflicting bookings and sends recovery tickets via email.
    """
    # Get blocked events from internal blocchi system
    blocked_events = await get_blocked_events(db, data)
    
    if not blocked_events:
        return {"message": "Nessun blocco trovato per questa data", "cancelled": 0, "tickets_sent": 0}
    
    # Get all bookings for this date
    prenotazioni = await db.prenotazioni.find(
        {"data": data, "stato": {"$ne": "cancellata"}},
        {"_id": 0}
    ).to_list(500)
    
    cancelled_count = 0
    tickets_sent = 0
    
    # Get frontend URL for emails
    app_url = os.environ.get('APP_URL', '')
    
    for prenotazione in prenotazioni:
        should_cancel = False
        motivo = ""
        service_type = prenotazione["tipo_lezione"]
        
        # Check if this booking's service is affected by any blocks
        for block in blocked_events:
            affected_services = block.get('services', ['all'])
            
            # Skip if this service is not affected by this block
            if 'all' not in affected_services and service_type not in affected_services:
                continue
            
            if block['type'] == 'full_day':
                # Full day is blocked for this service
                should_cancel = True
                motivo = block.get('reason', 'Giorno chiuso')
                break
            elif block['type'] == 'time_slot':
                # Check if specific time slot is blocked for this service
                try:
                    slot_start = datetime.strptime(prenotazione['ora_inizio'], "%H:%M")
                    slot_end = datetime.strptime(prenotazione['ora_fine'], "%H:%M")
                    block_start = datetime.strptime(block['start_time'], "%H:%M")
                    block_end = datetime.strptime(block['end_time'], "%H:%M")
                    
                    # Check overlap
                    if slot_start < block_end and slot_end > block_start:
                        should_cancel = True
                        motivo = block.get('reason', 'Fascia oraria bloccata')
                        break
                except ValueError:
                    continue
        
        if should_cancel:
            # Cancel the booking
            await db.prenotazioni.update_one(
                {"id": prenotazione["id"]},
                {"$set": {
                    "stato": "cancellata",
                    "cancelled_at": datetime.now(timezone.utc).isoformat(),
                    "cancelled_by_calendar": True,
                    "cancellation_reason": motivo
                }}
            )
            cancelled_count += 1
            
            # Create recovery ticket
            ticket = TicketRecupero(
                cliente_id=prenotazione["cliente_id"],
                prenotazione_originale_id=prenotazione["id"],
                tipo_lezione=prenotazione["tipo_lezione"],
                motivo=motivo,
                data_scadenza=(datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%d")
            )
            
            doc = ticket.model_dump()
            doc['created_at'] = doc['created_at'].isoformat()
            await db.ticket_recupero.insert_one(doc)
            
            # Get client info and send email
            cliente = await db.clienti.find_one({"id": prenotazione["cliente_id"]}, {"_id": 0})
            if cliente:
                prenotazione["tipo_lezione_nome"] = LESSON_TYPES.get(prenotazione["tipo_lezione"], {}).get("nome", "")
                
                # Send email in background
                background_tasks.add_task(
                    send_recovery_ticket_email,
                    cliente,
                    prenotazione,
                    motivo,
                    ticket.id,
                    app_url
                )
                tickets_sent += 1
    
    return {
        "message": f"Sincronizzazione completata per {data}",
        "blocked_events": len(blocked_events),
        "cancelled": cancelled_count,
        "tickets_sent": tickets_sent
    }

@api_router.get("/calendar-blocks/{data}")
async def get_calendar_blocks(data: str):
    """Get blocked events for a specific date"""
    blocked_events = await get_blocked_events(db, data)
    
    return {
        "data": data,
        "blocked_events": blocked_events,
        "count": len(blocked_events)
    }

@api_router.get("/calendar-blocks-week")
async def get_calendar_blocks_week(start_date: str):
    """Get blocked events for a week starting from start_date"""
    from datetime import datetime, timedelta
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = start + timedelta(days=5)
    end_date = end.strftime("%Y-%m-%d")
    blocks = await get_blocchi_range(db, start_date, end_date)
    
    return {
        "start_date": start_date,
        "blocks_by_date": blocks,
        "total_blocked_days": len(blocks)
    }

# ==================== BLOCCHI CRUD ====================

class BloccoCreate(BaseModel):
    data: str
    tutto_il_giorno: bool = False
    ora_inizio: Optional[str] = None
    ora_fine: Optional[str] = None
    servizi: List[str] = ["all"]  # ["all"] or specific services
    motivo: str = "Bloccato"

@api_router.get("/blocchi")
async def get_blocchi():
    """Get all active blocks"""
    blocchi = await get_all_blocchi(db)
    return blocchi

@api_router.get("/blocchi/range")
async def get_blocchi_by_range(start_date: str, end_date: str):
    """Get blocks in a date range"""
    blocchi = await get_blocchi_range(db, start_date, end_date)
    return blocchi

@api_router.post("/blocchi")
async def create_new_blocco(blocco: BloccoCreate):
    """Create a new block"""
    blocco_data = blocco.dict()
    result = await create_blocco(db, blocco_data)
    return result

@api_router.delete("/blocchi/{blocco_id}")
async def delete_existing_blocco(blocco_id: str):
    """Delete a block"""
    success = await delete_blocco(db, blocco_id)
    if not success:
        raise HTTPException(status_code=404, detail="Blocco non trovato")
    return {"message": "Blocco eliminato"}

# ==================== PAGA CASH ====================

@api_router.post("/richieste-extra/{richiesta_id}/richiedi-cash")
async def richiedi_pagamento_cash(richiesta_id: str):
    """Client requests to pay in cash - requires admin confirmation"""
    richiesta = await db.richieste_extra.find_one({"id": richiesta_id})
    if not richiesta:
        raise HTTPException(status_code=404, detail="Richiesta non trovata")
    
    if richiesta.get("stato") != "approvata":
        raise HTTPException(status_code=400, detail="La richiesta deve essere approvata per richiedere pagamento")
    
    await db.richieste_extra.update_one(
        {"id": richiesta_id},
        {"$set": {"stato": "in_attesa_cash", "metodo_pagamento": "cash"}}
    )
    
    return {"message": "Richiesta di pagamento in contanti inviata. In attesa di conferma dall'admin."}

# ==================== CALENDARIO CLIENTE ====================

@api_router.get("/cliente/{cliente_id}/calendario")
async def get_cliente_calendario(cliente_id: str):
    """Get all bookings (past and future) for a client's calendar view"""
    # Get all bookings for this client
    prenotazioni = await db.prenotazioni.find(
        {"cliente_id": cliente_id},
        {"_id": 0}
    ).sort("data", 1).to_list(500)
    
    # Get extra lessons (paid)
    richieste_pagate = await db.richieste_extra.find(
        {"cliente_id": cliente_id, "stato": "pagata"},
        {"_id": 0}
    ).sort("data", 1).to_list(100)
    
    # Combine and format for calendar
    eventi = []
    
    for p in prenotazioni:
        eventi.append({
            "id": p["id"],
            "tipo": "prenotazione",
            "data": p["data"],
            "ora_inizio": p["ora_inizio"],
            "ora_fine": p["ora_fine"],
            "tipo_lezione": p["tipo_lezione"],
            "tipo_lezione_nome": p.get("tipo_lezione_nome", p["tipo_lezione"]),
            "stato": p["stato"]
        })
    
    for r in richieste_pagate:
        eventi.append({
            "id": r["id"],
            "tipo": "lezione_extra",
            "data": r["data"],
            "ora_inizio": r["ora_inizio"],
            "ora_fine": r["ora_fine"],
            "tipo_lezione": r["tipo_lezione"],
            "tipo_lezione_nome": r.get("tipo_lezione_nome", r["tipo_lezione"]),
            "stato": "pagata"
        })
    
    # Sort by date
    eventi.sort(key=lambda x: (x["data"], x["ora_inizio"]))
    
    return eventi

# ==================== ROOT ====================

@api_router.get("/")
async def root():
    return {"message": "PilatesFlow API", "version": "1.0.0"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    """Start scheduled tasks on application startup"""
    start_scheduler()
    logger.info("Application started with scheduled tasks")

@app.on_event("shutdown")
async def shutdown_db_client():
    stop_scheduler()
    client.close()
    logger.info("Application shutdown complete")
