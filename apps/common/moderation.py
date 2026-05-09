import requests
from django.conf import settings


class ModerationError(Exception):
    pass


class ModerationTimeoutError(ModerationError):
    pass


class ModerationAPIError(ModerationError):
    pass


class ModerationService:
    APPROVED = "approved"
    REJECTED = "rejected"

    def __init__(self, url=None, api_key=None, timeout=None):
        self.url = url or settings.MODERATION_API_URL
        self.api_key = api_key or settings.MODERATION_API_KEY
        self.timeout = timeout or settings.MODERATION_TIMEOUT

    def moderate(self, text):
        if not text:
            return self.APPROVED

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "text": text
        }

        try:
            response = requests.post(
                self.url,
                json=payload,
                headers=headers,
                timeout=self.timeout
            )
        except requests.exceptions.Timeout:
            raise ModerationTimeoutError("Moderation API timeout")
        except requests.exceptions.RequestException as e:
            raise ModerationAPIError(f"Moderation API error: {str(e)}")

        if response.status_code == 200:
            data = response.json()
            status_val = data.get("status", self.APPROVED)
            if status_val == "approved":
                return self.APPROVED
            return self.REJECTED

        if response.status_code == 400:
            return self.REJECTED

        raise ModerationAPIError(f"Moderation API returned status {response.status_code}")
