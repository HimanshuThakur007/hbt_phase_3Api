# app/services/external_api.py
import requests
from flask import current_app

def fetch_items_from_market99(item_code=""):
    """
    POST to market99 API with access_key + item_code.
    Returns a list of item dicts.
    POST to market99 API to fetch all items.
    This function assumes the API returns all data if the 'page' parameter is omitted.
    Returns a list of all item dicts.
    """
    url = current_app.config.get("EXTERNAL_API_URL") or "https://market99.tech/api/item_master"
    access_key = current_app.config.get("EXTERNAL_API_ACCESS_KEY") or "78f4d7d2-86b2-418e-b78c-482fadc4605e"

    payload = {"access_key": access_key, "item_code": item_code}
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    payload = {
        "access_key": access_key,
        "item_code": item_code
    }
    
    current_app.logger.info("Fetching all items from the external API...")
    
    try:
        # Increased timeout for a potentially large response
        resp = requests.post(url, json=payload, timeout=180)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        current_app.logger.error(f"API request to fetch all items failed: {e}")
        raise

    # Many market APIs return {"data": [...]} or direct list — handle both.
    # Handle responses that are wrapped in a "data" key or are a direct list
    if isinstance(data, dict) and "data" in data and isinstance(data["data"], list):
        return data["data"]
    if isinstance(data, list):
        return data
    # Fallback: find first list in dict values
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                return v
        # otherwise treat dict itself as one-item list
        return [data]
    return []

def fetch_hbt_master_data(branch_code=""):
    """
    Fetches HBT Master Data from the external API for a specific branch.
    Returns a list of data dicts.
    """
    url = "https://www.market99.tech/api/HBT_Master_data.php"
    access_key = current_app.config.get("EXTERNAL_API_ACCESS_KEY2") or "78f4d7d2-86b2-418e-b78c-482fadc4605e"

    payload = {
        "access_key": access_key,
        "branch_code": branch_code
    }

    try:
        resp = requests.post(url, json=payload, timeout=60) # Increased timeout for potentially large response
        resp.raise_for_status()
        data = resp.json()

        # Handle responses that are wrapped in a "data" key
        if isinstance(data, dict) and "data" in data and isinstance(data["data"], list):
            return data["data"]
        # Handle responses that are a direct list of objects
        if isinstance(data, list):
            return data
        return []
    except requests.RequestException as e:
        current_app.logger.error(f"Error fetching HBT Master Data from API: {e}")
        raise

def fetch_branches_from_api(branch_code=""):
    """
    Fetches branch master data from the external API.
    Returns a list of branch dicts.
    """
    url = "https://www.market99.tech/api/branchmaster"
    # It's good practice to store keys in config, but using the provided one for now.
    # access_key = current_app.config.get("BRANCH_API_ACCESS_KEY") or "8c2d7f49-3a1b-4e6c-b72a-5f1a9e2c4d8b"
    access_key = "8c2d7f49-3a1b-4e6c-b72a-5f1a9e2c4d8b"

    payload = {
        "access_key": access_key,
        "branch_code": branch_code
    }

    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()

        if isinstance(data, dict) and "data" in data and isinstance(data["data"], list):
            return data["data"]
        if isinstance(data, list):
            return data
        return []
    except requests.RequestException as e:
        current_app.logger.error(f"Error fetching Branch Master from API: {e}")
        raise
