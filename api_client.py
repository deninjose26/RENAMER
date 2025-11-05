"""
API Client for Backend Flask Application
Handles all database operations via REST API
"""
import requests
from typing import Dict, List, Optional, Tuple

# Handle both package and script execution
try:
    from .config import Config
except ImportError:
    from config import Config


class APIClient:
    """Client for interacting with the backend API"""
    
    def __init__(self, base_url: str = None):
        self.base_url = base_url or Config.API_BASE_URL
        self.session = requests.Session()
        self.session.timeout = 10  # 10 second timeout
    
    def _get(self, endpoint: str, params: dict = None) -> dict:
        """Make GET request to API"""
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")
    
    def _post(self, endpoint: str, data: dict) -> dict:
        """Make POST request to API"""
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.post(url, json=data)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            # For 4XX and 5XX responses, include the response in the exception
            if e.response is not None:
                try:
                    error_data = e.response.json()
                    error_msg = error_data.get('message', str(e))
                    error = Exception(error_msg)
                    error.response = e.response
                    raise error
                except ValueError:
                    # If response is not JSON, use the status text
                    error = Exception(f"{e.response.status_code} {e.response.reason}")
                    error.response = e.response
                    raise error
            raise Exception(f"API request failed: {str(e)}")
        except requests.exceptions.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")
    
    def _put(self, endpoint: str, data: dict) -> dict:
        """Make PUT request to API"""
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.put(url, json=data)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")
    
    def _delete(self, endpoint: str) -> dict:
        """Make DELETE request to API"""
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.delete(url)
            response.raise_for_status()
            return response.json() if response.content else {}
        except requests.exceptions.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")
    
    # ========== GET Methods (returns list of dicts) ==========
    
    def get_sources(self) -> List[dict]:
        """Get all sources"""
        return self._get('/api/sources')
    
    def get_locations(self) -> List[dict]:
        """Get all locations"""
        return self._get('/api/locations')
    
    def get_record_owners(self) -> List[dict]:
        """Get all record owners"""
        return self._get('/api/record-owners')
    
    def get_record_types(self) -> List[dict]:
        """Get all record types"""
        return self._get('/api/record-types')
    
    def get_book_parts(self) -> List[dict]:
        """Get all book parts"""
        return self._get('/api/book-parts')
    
    def get_record_codes(self, owner_code: str = None, type_code: str = None) -> List[dict]:
        """Get all record codes, optionally filtered by owner_code and type_code"""
        # Backend returns all record codes, we filter client-side by code
        all_codes = self._get('/api/record-codes')
        
        if owner_code or type_code:
            filtered = []
            for rc in all_codes:
                if owner_code and rc.get('owner_code') != owner_code:
                    continue
                if type_code and rc.get('type_code') != type_code:
                    continue
                filtered.append(rc)
            return filtered
        
        return all_codes
    
    # ========== GET Methods (returns dict: {code: name}) ==========
    
    def get_sources_dict(self) -> Dict[str, str]:
        """Get sources as dictionary {code: name}"""
        sources = self.get_sources()
        return {item['code']: item['name'] for item in sources}
    
    def get_locations_dict(self) -> Dict[str, str]:
        """Get locations as dictionary {code: name}"""
        locations = self.get_locations()
        return {item['code']: item['name'] for item in locations}
    
    def get_record_owners_dict(self) -> Dict[str, str]:
        """Get record owners as dictionary {code: name}"""
        owners = self.get_record_owners()
        return {item['code']: item['name'] for item in owners}
    
    def get_record_types_dict(self) -> Dict[str, str]:
        """Get record types as dictionary {code: name}"""
        types = self.get_record_types()
        return {item['code']: item['name'] for item in types}
    
    def get_book_parts_dict(self) -> Dict[str, str]:
        """Get book parts as dictionary {code: name}"""
        parts = self.get_book_parts()
        return {item['code']: item['name'] for item in parts}
    
    # ========== ADD Methods ==========
    
    def add_source(self, code: str, name: str) -> dict:
        """Add new source"""
        return self._post('/api/sources', {'code': code, 'name': name})
    
    def add_location(self, code: str, name: str) -> dict:
        """Add new location"""
        return self._post('/api/locations', {'code': code, 'name': name})
    
    def add_record_owner(self, code: str, name: str) -> dict:
        """Add new record owner"""
        return self._post('/api/record-owners', {'code': code, 'name': name})
    
    def add_record_type(self, code: str, name: str) -> dict:
        """Add new record type"""
        return self._post('/api/record-types', {'code': code, 'name': name})
    
    def add_book_part(self, code: str, name: str) -> dict:
        """Add new book part"""
        return self._post('/api/book-parts', {'code': code, 'name': name})
    
    # ========== Validation Methods ==========
    
    def check_code_exists(self, entity_type: str, code: str, exclude_id: int = None) -> bool:
        """Check if code already exists"""
        params = {'type': entity_type, 'code': code}
        if exclude_id:
            params['exclude_id'] = exclude_id
        result = self._get('/api/check-code', params=params)
        return result.get('exists', False)
    
    def check_name_exists(self, entity_type: str, name: str, exclude_id: int = None) -> bool:
        """Check if name already exists"""
        params = {'type': entity_type, 'name': name}
        if exclude_id:
            params['exclude_id'] = exclude_id
        result = self._get('/api/check-name', params=params)
        return result.get('exists', False)
    
    # ========== Record Code Methods ==========
    
    def get_next_record_code(self, owner_code: str, type_code: str) -> str:
        """Get next available record code for owner/type combination"""
        # Get all record codes for this owner/type
        record_codes = self.get_record_codes(owner_code, type_code)
        
        # Extract used codes
        used_codes = set()
        for rc in record_codes:
            code = rc.get('code', '')
            if code.isdigit() and code != '000':
                used_codes.add(int(code))
        
        # Find next available code
        next_code = 1
        while next_code in used_codes:
            next_code += 1
        
        # Return as 3-digit string (padded)
        return str(next_code).zfill(3)
    
    def mark_record_in_db(self, owner_code: str, type_code: str, record_name: str, record_code: str) -> dict:
        """Mark record in database after upload to S3"""
        # First, get owner_id and type_id from codes
        owners = self.get_record_owners()
        types = self.get_record_types()
        
        owner_id = None
        type_id = None
        
        for owner in owners:
            if owner['code'] == owner_code:
                owner_id = owner['id']
                break
        
        for rtype in types:
            if rtype['code'] == type_code:
                type_id = rtype['id']
                break
        
        if not owner_id or not type_id:
            raise Exception(f"Owner or Type not found: owner_code={owner_code}, type_code={type_code}")
        
        # Check if record already exists
        record_codes = self.get_record_codes(owner_code, type_code)
        existing_record = None
        
        for rc in record_codes:
            if rc.get('record_name') == record_name:
                existing_record = rc
                break
        
        if existing_record:
            # Update existing record
            return self._put(f"/api/record-codes/{existing_record['id']}", {
                'owner_id': owner_id,
                'type_id': type_id,
                'record_name': record_name,
                'code': record_code
            })
        else:
            # Add new record
            return self._post('/api/record-codes', {
                'owner_id': owner_id,
                'type_id': type_id,
                'record_name': record_name,
                'code': record_code
            })
    
    # ========== Health Check ==========
    
    def health_check(self) -> bool:
        """Check if API is available"""
        try:
            response = self.session.get(f"{self.base_url}/", timeout=5)
            return response.status_code < 500
        except:
            return False
