"""
Payment Service for PilatesFlow
Handles Stripe and PayPal payments for extra lessons
"""
import os
import logging
import base64
import requests
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

# Load environment variables
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

logger = logging.getLogger(__name__)

# PayPal Configuration
PAYPAL_CLIENT_ID = os.environ.get('PAYPAL_CLIENT_ID')
PAYPAL_SECRET = os.environ.get('PAYPAL_SECRET')
PAYPAL_BASE_URL = os.environ.get('PAYPAL_BASE_URL', 'https://api-m.sandbox.paypal.com')


def get_paypal_access_token():
    """Get PayPal OAuth access token"""
    if not PAYPAL_CLIENT_ID or not PAYPAL_SECRET:
        logger.error("PayPal credentials not configured")
        return None
    
    auth = base64.b64encode(f"{PAYPAL_CLIENT_ID}:{PAYPAL_SECRET}".encode()).decode()
    
    headers = {
        "Authorization": f"Basic {auth}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    
    try:
        response = requests.post(
            f"{PAYPAL_BASE_URL}/v1/oauth2/token",
            headers=headers,
            data="grant_type=client_credentials"
        )
        response.raise_for_status()
        return response.json().get("access_token")
    except Exception as e:
        logger.error(f"Error getting PayPal token: {e}")
        return None


def create_paypal_order(amount: float, currency: str, description: str, return_url: str, cancel_url: str):
    """
    Create a PayPal order for payment
    Returns: {"success": bool, "order_id": str, "approval_url": str, "error": str}
    """
    access_token = get_paypal_access_token()
    if not access_token:
        return {"success": False, "error": "Failed to get PayPal access token"}
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    order_data = {
        "intent": "CAPTURE",
        "purchase_units": [{
            "amount": {
                "currency_code": currency.upper(),
                "value": f"{amount:.2f}"
            },
            "description": description
        }],
        "application_context": {
            "return_url": return_url,
            "cancel_url": cancel_url,
            "brand_name": "PowerHouse Pilates",
            "landing_page": "BILLING",
            "user_action": "PAY_NOW"
        }
    }
    
    try:
        response = requests.post(
            f"{PAYPAL_BASE_URL}/v2/checkout/orders",
            headers=headers,
            json=order_data
        )
        response.raise_for_status()
        data = response.json()
        
        # Find approval URL
        approval_url = None
        for link in data.get("links", []):
            if link.get("rel") == "approve":
                approval_url = link.get("href")
                break
        
        return {
            "success": True,
            "order_id": data.get("id"),
            "approval_url": approval_url,
            "error": None
        }
    except Exception as e:
        logger.error(f"Error creating PayPal order: {e}")
        return {"success": False, "error": str(e)}


def capture_paypal_order(order_id: str):
    """
    Capture a PayPal order after user approval
    Returns: {"success": bool, "transaction_id": str, "status": str, "error": str}
    """
    access_token = get_paypal_access_token()
    if not access_token:
        return {"success": False, "error": "Failed to get PayPal access token"}
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(
            f"{PAYPAL_BASE_URL}/v2/checkout/orders/{order_id}/capture",
            headers=headers
        )
        response.raise_for_status()
        data = response.json()
        
        # Get transaction details
        capture = data.get("purchase_units", [{}])[0].get("payments", {}).get("captures", [{}])[0]
        
        return {
            "success": True,
            "transaction_id": capture.get("id"),
            "status": data.get("status"),
            "amount": capture.get("amount", {}).get("value"),
            "currency": capture.get("amount", {}).get("currency_code"),
            "error": None
        }
    except Exception as e:
        logger.error(f"Error capturing PayPal order: {e}")
        return {"success": False, "error": str(e)}


def get_paypal_order_status(order_id: str):
    """
    Get the status of a PayPal order
    Returns: {"success": bool, "status": str, "error": str}
    """
    access_token = get_paypal_access_token()
    if not access_token:
        return {"success": False, "error": "Failed to get PayPal access token"}
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(
            f"{PAYPAL_BASE_URL}/v2/checkout/orders/{order_id}",
            headers=headers
        )
        response.raise_for_status()
        data = response.json()
        
        return {
            "success": True,
            "status": data.get("status"),
            "error": None
        }
    except Exception as e:
        logger.error(f"Error getting PayPal order status: {e}")
        return {"success": False, "error": str(e)}
