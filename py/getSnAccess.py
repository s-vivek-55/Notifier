import requests
import time
import logging

logger = logging.getLogger(__name__)

class ServiceNowClient:
    def __init__(self, tenant_id, client_id, client_secret, resource_url):
        self.token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        self.client_id = client_id
        self.client_secret = client_secret
        self.scope = f"api://{client_id}/.default"
        self.resource_url = resource_url
        
        self.access_token = None
        self.expires_at = 0

    def get_token(self):
        """Fetches a new token if the current one is missing or expired."""
        # Check if token is still valid (with a 60-second buffer)
        if self.access_token and time.time() < self.expires_at - 60:
            logger.debug("Token is still valid, reusing existing token")
            return self.access_token
        
        logger.info("Fetching new access token from Microsoft OAuth...")
        payload = {
            'grant_type': 'client_credentials',
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'scope': self.scope
        }
        headers = {'Content-Type': 'application/x-www-form-urlencoded'}

        response = requests.post(self.token_url, data=payload, headers=headers)
        response.raise_for_status()
        
        data = response.json()
        self.access_token = data['access_token']
        # 'expires_in' is usually 3600 seconds
        self.expires_at = time.time() + data['expires_in']
        
        logger.info(f"Access token successfully generated (expires in {data['expires_in']} seconds)")
        return self.access_token

    def call_api(self, endpoint, query_params=None):
        """Generic method to call ServiceNow APIs with automatic token handling."""
        token = self.get_token()
        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
        
        url = f"{self.resource_url.rstrip('/')}/{endpoint.lstrip('/')}"
        response = requests.get(url, headers=headers, params=query_params)
        
        # If token expired unexpectedly (401), clear token and retry once
        if response.status_code == 401:
            logger.warning("Token expired unexpectedly (401), refreshing token and retrying...")
            self.access_token = None
            return self.call_api(endpoint)
            
        return response.json()