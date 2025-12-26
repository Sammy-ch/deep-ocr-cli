import os
import requests
import json
import logging
import time

class LLMWhispererClient:
    def __init__(self, api_key, base_url=None):
        self.api_key = api_key
        # Default to V2 endpoint
        self.base_url = base_url or "https://llmwhisperer-api.us-central.unstract.com/api/v2"
        
        if not self.api_key:
            raise ValueError("API Key is required. Please check your .env file.")
        
        self.headers = {
            "unstract-key": self.api_key
        }

    def whisper(self, file_path=None, url=None, mode="form", output_mode="layout_preserving", 
                pages_to_extract=None, use_webhook=None, webhook_metadata=None):
        """
        Initiates the conversion process for a document using raw binary upload or URL.
        """
        endpoint = f"{self.base_url}/whisper"
        
        params = {
            "mode": mode,
            "output_mode": output_mode,
        }

        if pages_to_extract:
            params["pages_to_extract"] = pages_to_extract
        if use_webhook:
            params["use_webhook"] = use_webhook
        if webhook_metadata:
            params["webhook_metadata"] = webhook_metadata
        
        headers = self.headers.copy()

        if url and not file_path:
            # New workflow: url_in_post=true and URL in body as text/plain
            params["url_in_post"] = "true"
            headers["Content-Type"] = "text/plain"
            response = requests.post(endpoint, headers=headers, params=params, data=url, timeout=30)
        elif file_path:
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File not found: {file_path}")
            
            # Binary upload workflow: application/octet-stream and raw bytes in body
            headers["Content-Type"] = "application/octet-stream"
            logging.info(f"Uploading {os.path.basename(file_path)} as binary stream...")
            
            with open(file_path, "rb") as f:
                response = requests.post(endpoint, headers=headers, params=params, data=f, timeout=120)
        else:
            raise ValueError("Either file_path or url must be provided.")

        if response.status_code == 202:
            return response.json()
        else:
            logging.error(f"Error starting whisper: {response.status_code} - {response.text}")
            response.raise_for_status()

    def whisper_status(self, whisper_hash):
        """Checks the status of the extraction process."""
        endpoint = f"{self.base_url}/whisper-status"
        params = {"whisper_hash": whisper_hash}
        response = requests.get(endpoint, headers=self.headers, params=params, timeout=30)
        
        if response.status_code == 200:
            return response.json()
        else:
            logging.error(f"Error checking status: {response.status_code} - {response.text}")
            response.raise_for_status()

    def whisper_retrieve(self, whisper_hash, text_only=True):
        """Retrieves the converted text."""
        endpoint = f"{self.base_url}/whisper-retrieve"
        params = {
            "whisper_hash": whisper_hash,
            "text_only": str(text_only).lower()
        }
        response = requests.get(endpoint, headers=self.headers, params=params, timeout=30)
        
        if response.status_code == 200:
            if "application/json" in response.headers.get("Content-Type", ""):
                return response.json()
            else:
                return {"extracted_text": response.text}
        else:
            logging.error(f"Error retrieving result: {response.status_code} - {response.text}")
            response.raise_for_status()

    def get_usage_info(self):
        """Check the usage metrics."""
        endpoint = f"{self.base_url}/get-usage-info"
        response = requests.get(endpoint, headers=self.headers, timeout=30)
        if response.status_code == 200:
            return response.json()
        else:
            response.raise_for_status()
