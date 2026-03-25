"""
Google Calendar Service for PilatesFlow
Reads blocked days/time slots from admin's Google Calendar
Events with title "CHIUSO" block that day or time slot
"""
import os
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict
from dotenv import load_dotenv

# Load environment variables
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)

# Configuration from environment
CALENDAR_ID = os.environ.get('GOOGLE_CALENDAR_ID', 'asdpowerhousepilates@gmail.com')
SERVICE_ACCOUNT_EMAIL = os.environ.get('GOOGLE_SERVICE_ACCOUNT_EMAIL', 'palestra@palestra-489001.iam.gserviceaccount.com')

# Parse private key - handle escaped newlines and quotes
_raw_key = os.environ.get('GOOGLE_PRIVATE_KEY', '')
# Remove surrounding quotes if present
if _raw_key.startswith('"') and _raw_key.endswith('"'):
    _raw_key = _raw_key[1:-1]
# Replace escaped newlines with actual newlines
GOOGLE_PRIVATE_KEY = _raw_key.replace('\\n', '\n')

SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']


def get_calendar_service():
    """Get authenticated Google Calendar service using Service Account"""
    if not GOOGLE_PRIVATE_KEY:
        logger.warning("GOOGLE_PRIVATE_KEY not configured")
        return None
    
    try:
        credentials_info = {
            "type": "service_account",
            "project_id": "palestra-489001",
            "private_key_id": "calendar_key",
            "private_key": GOOGLE_PRIVATE_KEY,
            "client_email": SERVICE_ACCOUNT_EMAIL,
            "client_id": "",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        
        credentials = service_account.Credentials.from_service_account_info(
            credentials_info, scopes=SCOPES
        )
        
        service = build('calendar', 'v3', credentials=credentials, cache_discovery=False)
        return service
    except Exception as e:
        logger.error(f"Error creating calendar service: {e}")
        return None


def get_blocked_events(date_str: str) -> List[Dict]:
    """
    Get all blocking events for a specific date from Google Calendar.
    Events can block all services or specific ones based on the event title.
    
    Event title formats:
    - "CHIUSO" or "FERIE" etc. -> blocks ALL services
    - "CHIUSO: Pilates Macchinari" -> blocks only Pilates Macchinari
    - "CHIUSO: Pilates Macchinari, Yoga" -> blocks Pilates Macchinari and Yoga
    - "Pilates Macchinari" -> blocks only Pilates Macchinari
    
    Returns list of blocked periods with start/end times and affected services.
    """
    service = get_calendar_service()
    if not service:
        logger.warning("Calendar service not available")
        return []
    
    # Service name mappings (Italian names to IDs)
    SERVICE_MAPPINGS = {
        'pilates macchinari': 'pilates_macchinari',
        'pilates tappetino': 'pilates_tappetino',
        'fitness': 'fitness',
        'yoga': 'yoga',
        'macchinari': 'pilates_macchinari',
        'tappetino': 'pilates_tappetino',
    }
    
    def parse_services_from_title(title: str) -> List[str]:
        """Parse which services are blocked from event title"""
        # In modalità "calendario dedicato ai blocchi", tutti gli eventi bloccano tutti i servizi
        # a meno che il titolo non specifichi esplicitamente un servizio
        title_lower = title.lower().strip()
        
        # Check for specific service names in the title
        found_services = []
        for service_name, service_id in SERVICE_MAPPINGS.items():
            if service_name in title_lower:
                if service_id not in found_services:
                    found_services.append(service_id)
        
        # If no specific services found, block ALL services
        if not found_services:
            return ['all']
        
        return found_services
    
    try:
        # Parse date and create time range for the day in Italy timezone
        date = datetime.strptime(date_str, "%Y-%m-%d")
        time_min = date.replace(hour=0, minute=0, second=0).isoformat() + '+01:00'
        time_max = date.replace(hour=23, minute=59, second=59).isoformat() + '+01:00'
        
        logger.info(f"Querying calendar for {date_str}: {time_min} to {time_max}")
        
        # Query calendar events
        events_result = service.events().list(
            calendarId=CALENDAR_ID,
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        blocked = []
        
        for event in events:
            summary = event.get('summary', 'Bloccato')
            start = event.get('start', {})
            end = event.get('end', {})
            
            # Parse which services are affected (from title if specified)
            affected_services = parse_services_from_title(summary)
            
            # Handle all-day events
            if 'date' in start:
                blocked.append({
                    'type': 'full_day',
                    'date': start['date'],
                    'reason': summary,
                    'services': affected_services  # ['all'] or ['pilates_macchinari', 'yoga', ...]
                })
            else:
                # Time-specific event
                start_time = start.get('dateTime', '')
                end_time = end.get('dateTime', '')
                
                if start_time and end_time:
                    # Parse datetime - Google Calendar returns local time with timezone offset
                    start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                    end_dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
                    
                    blocked.append({
                        'type': 'time_slot',
                        'date': date_str,
                        'start_time': start_dt.strftime("%H:%M"),
                        'end_time': end_dt.strftime("%H:%M"),
                        'reason': summary,
                        'services': affected_services  # ['all'] or specific services
                    })
        
        logger.info(f"Found {len(blocked)} blocked events for {date_str}")
        return blocked
        
    except HttpError as e:
        logger.error(f"Google Calendar API error: {e}")
        return []
    except Exception as e:
        logger.error(f"Error fetching blocked events: {e}")
        return []


def is_day_blocked(date_str: str, service_type: str = None) -> tuple:
    """
    Check if entire day is blocked for a specific service or all services.
    Returns (is_blocked: bool, reason: str or None)
    """
    blocked_events = get_blocked_events(date_str)
    
    for event in blocked_events:
        if event['type'] == 'full_day':
            affected = event.get('services', ['all'])
            # Check if this service is affected
            if 'all' in affected or service_type is None or service_type in affected:
                return True, event.get('reason', 'Giorno chiuso')
    
    return False, None


def is_slot_blocked(date_str: str, ora_inizio: str, ora_fine: str, service_type: str = None) -> tuple:
    """
    Check if a specific time slot is blocked for a specific service.
    Returns (is_blocked: bool, reason: str or None)
    """
    blocked_events = get_blocked_events(date_str)
    
    # First check if entire day is blocked for this service
    for event in blocked_events:
        if event['type'] == 'full_day':
            affected = event.get('services', ['all'])
            if 'all' in affected or service_type is None or service_type in affected:
                return True, event.get('reason', 'Giorno chiuso')
    
    # Then check time-specific blocks
    slot_start = datetime.strptime(ora_inizio, "%H:%M")
    slot_end = datetime.strptime(ora_fine, "%H:%M")
    
    for event in blocked_events:
        if event['type'] == 'time_slot':
            affected = event.get('services', ['all'])
            
            # Check if this service is affected
            if 'all' not in affected and service_type is not None and service_type not in affected:
                continue  # This block doesn't affect this service
            
            try:
                block_start = datetime.strptime(event['start_time'], "%H:%M")
                block_end = datetime.strptime(event['end_time'], "%H:%M")
                
                # Check if slot overlaps with blocked period
                if slot_start < block_end and slot_end > block_start:
                    return True, event.get('reason', 'Fascia oraria bloccata')
            except ValueError:
                continue
    
    return False, None


def get_blocks_for_week(start_date: str, days: int = 5) -> Dict[str, List[Dict]]:
    """
    Get all blocks for a week starting from start_date.
    Returns dict with date as key and list of blocks as value.
    """
    blocks = {}
    start = datetime.strptime(start_date, "%Y-%m-%d")
    
    for i in range(days):
        current_date = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        day_blocks = get_blocked_events(current_date)
        if day_blocks:
            blocks[current_date] = day_blocks
    
    return blocks
