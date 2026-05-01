# accounts/utils/common.py
import requests

from configure.models import SMSConfig


def send_sms(to, message):
    try:
        # Get active SMS configuration
        config = SMSConfig.objects.filter(is_active=True).first()
        if not config:
            print("No active SMS configuration found")
            return None

        url = config.sms_path
        payload = {
            'apikey': config.api_key,
            'to': to,
            'message': message,
            'sender': config.sender_id
        }

        response = requests.post(url, data=payload, timeout=10)
        response.raise_for_status()  # Raises HTTPError if status != 200
        return response.text  # or response.json() if API returns JSON

    except requests.exceptions.RequestException as e:
        print(f"SMS sending failed: {e}")
        return None
    except Exception as e:
        print(f"Unexpected error: {e}")
        return None