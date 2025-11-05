# Frontend (PyQt5) Refactoring Plan

## Purpose
The frontend application's main purpose is to:
1. **Rename files** based on database selections (Source, Location, Owner, Type, Book Part)
2. **Upload renamed files to S3**
3. **Optionally mark records in MySQL database** after upload

## Current State Analysis

### What Exists:
- ✅ File renaming functionality (`process_files()`)
- ✅ Dropdown selection for Source, Location, Owner, Type, Book Part
- ✅ Record code auto-generation
- ✅ CSV logging
- ❌ DB Arrangements UI (sidebar with management dialogs) - **NEEDS REMOVAL**
- ❌ JSON file storage - **NEEDS REPLACEMENT WITH MYSQL**
- ❌ No S3 upload - **NEEDS ADDITION**
- ❌ No option to skip DB marking - **NEEDS ADDITION**
- ❌ No quick-add for missing items - **NEEDS ADDITION**

### Current Structure:
```
frontend/main.py
├── __init__() - JSON file initialization
├── init_ui() - UI setup with sidebar
├── setup_sidebar() - DB Arrangements buttons (REMOVE)
├── load_db() - JSON file read (REPLACE)
├── save_db() - JSON file write (REMOVE/REPLACE)
├── update_record_info_dropdowns() - Populate dropdowns (UPDATE)
├── process_files() - Rename files locally (UPDATE for S3)
├── show_management_window() - DB management dialog (REMOVE)
└── Various DB management functions (REMOVE)
```

---

## Required Changes

### 1. Remove DB Arrangements UI ✅

**Remove:**
- `setup_sidebar()` method (lines ~275-340)
- Sidebar widget from main layout
- All "Manage Sources", "Manage Locations", etc. buttons
- `show_management_window()` method (lines ~907-980)
- `load_items()`, `save_item()`, `delete_item()` methods for DB management (lines ~982-1030)
- `show_record_codes_dialog()` method (lines ~1273-1530)

**Keep:**
- Dropdowns for Source, Location, Owner, Type, Book Part
- Quick-add functionality (NEW)

---

### 2. Connect to MySQL Database

#### Option A: Direct MySQL Connection (Recommended for standalone)
- Use `mysql-connector-python`
- Create `frontend/db_connection.py`
- Replace `load_db()` with MySQL queries

#### Option B: Backend API Integration (Recommended for unified system)
- Use `requests` library
- Create `frontend/api_client.py`
- Call backend Flask API endpoints

**Recommendation: Option B (API Integration)**
- Reuses backend validation
- Cleaner separation
- Easier to maintain

---

### 3. Add Quick-Add Functionality

**When to show:**
- User selects a dropdown (Source, Location, Owner, Type, Book Part)
- Selected item is "Choose Source" (empty)
- OR user clicks a "Quick Add" button next to each dropdown

**Quick-Add Dialog:**
- Small popup dialog
- Two fields: Code and Name
- Validate code format (3 digits for Location/Type, 4 digits for Owner)
- Check for duplicates via API
- Add to database via API
- Refresh dropdown after adding

**Code Format:**
- **Source**: Any format
- **Location**: 3 digits starting from 001 (not 000)
- **Record Owner**: 4 digits starting from 0001 (not 0000)
- **Record Type**: 3 digits starting from 001 (not 000)
- **Book Part**: Any format

---

### 4. Add S3 Upload Functionality

**Library:** `boto3`

**Configuration:**
- Create `frontend/config.py` for S3 credentials
- Or use environment variables
- Or read from a config file

**S3 Configuration Required:**
```python
AWS_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY
AWS_REGION
S3_BUCKET_NAME
```

**Upload Process:**
1. After renaming files locally (optional - can skip if already renamed)
2. Upload each renamed file to S3
3. Show upload progress
4. Handle upload errors

**S3 Upload Options:**
- Upload renamed files after processing
- Upload already renamed files (new folder selection)
- Upload to S3 path: `{SOURCE_CODE}/{LOCATION_CODE}/{OWNER_ID}/{TYPE_CODE}/{BOOK_PART}/`

---

### 5. Add Option to Mark/Not Mark in DB

**UI Element:**
- Checkbox: "Mark in Database after upload"
- Default: Checked (mark in DB)
- If unchecked: Upload to S3 only, don't mark in DB

**When Marked in DB:**
- After successful upload to S3
- Insert/Update record_codes table in MySQL
- Format: `{owner_id}_{type_code}` → `{record_name}` → `{record_code}`

**When Not Marked:**
- Only upload to S3
- Don't touch database
- Useful for already renamed files

---

### 6. Handle Already Renamed Files

**New Mode:**
- Toggle/Radio button: "New Files" vs "Already Renamed Files"
- OR: Separate button "Upload Already Renamed Files to S3"

**Already Renamed Files Mode:**
- User selects folder with already renamed files
- User selects Source, Location, Owner, Type (for S3 path only)
- System reads existing filenames (already in correct format)
- Uploads directly to S3
- **Does NOT mark in DB** (or gives option)
- No local renaming needed

**File Format Detection:**
- Expected format: `{SOURCE}_{LOCATION}_{OWNER}_{TYPE}_{CODE}_{BOOK}_{5D}.{ext}`
- Parse filename to extract components
- Validate format matches expected pattern

---

## Implementation Plan

### Phase 1: Database Integration

1. **Create API Client**
   - File: `frontend/api_client.py`
   - Methods:
     - `get_sources()`
     - `get_locations()`
     - `get_record_owners()`
     - `get_record_types()`
     - `get_book_parts()`
     - `get_record_codes(owner_id, type_code)`
     - `add_source(code, name)`
     - `add_location(code, name)`
     - `add_record_owner(code, name)`
     - `add_record_type(code, name)`
     - `add_book_part(code, name)`
     - `check_code_exists(entity_type, code)`
     - `check_name_exists(entity_type, name)`
     - `get_next_record_code(owner_id, type_code)`
     - `mark_record_in_db(owner_id, type_code, record_name, record_code)`

2. **Update Load Functions**
   - Replace `load_db()` to fetch from API
   - Update `update_record_info_dropdowns()` to use API data

3. **Update Record Code Generation**
   - Replace `update_record_code()` to query API for next code
   - Remove JSON-based code mapping

---

### Phase 2: Remove DB Management UI

1. **Remove Sidebar**
   - Remove `setup_sidebar()` call from `init_ui()`
   - Remove sidebar layout

2. **Remove Management Functions**
   - Remove `show_management_window()`
   - Remove `load_items()`, `save_item()`, `delete_item()` for DB management
   - Remove `show_record_codes_dialog()`
   - Remove menu items for DB management

3. **Clean Up Menu Bar**
   - Remove "Change Database Location" menu item
   - Keep only essential menus (Settings, Exit)

---

### Phase 3: Add Quick-Add Functionality

1. **Create Quick-Add Dialog**
   - File: `frontend/quick_add_dialog.py`
   - Dialog class with code/name inputs
   - Validation for code format
   - Duplicate checking via API
   - Add button that calls API

2. **Add Quick-Add Buttons**
   - Add small "+" button next to each dropdown
   - Or add "Quick Add" option in dropdown menu

3. **Refresh Dropdowns**
   - After quick-add, refresh the specific dropdown
   - Select the newly added item

---

### Phase 4: Add S3 Upload

1. **Create S3 Client**
   - File: `frontend/s3_client.py`
   - Methods:
     - `upload_file(local_path, s3_key)`
     - `upload_directory(local_dir, s3_prefix)`
     - `check_file_exists(s3_key)`
     - `get_upload_progress()` (if needed)

2. **Create Config File**
   - File: `frontend/config.py`
   - Store S3 credentials (or read from env vars)
   - Store S3 bucket name

3. **Update Process Files**
   - After renaming, upload to S3
   - Show upload progress
   - Handle errors

4. **Add S3 Path Configuration**
   - S3 path format: `{SOURCE}/{LOCATION}/{OWNER}/{TYPE}/{BOOK_PART}/{filename}`
   - Make configurable if needed

---

### Phase 5: Add DB Marking Option

1. **Add UI Element**
   - Checkbox: "Mark in Database after upload"
   - Place near Process/Upload button

2. **Update Process Logic**
   - Check checkbox state
   - If checked: Call `mark_record_in_db()` after upload
   - If unchecked: Skip DB marking

3. **Handle Errors**
   - If S3 upload succeeds but DB marking fails: Show warning
   - Allow retry for DB marking

---

### Phase 6: Handle Already Renamed Files

1. **Add Mode Toggle**
   - Radio buttons or tab: "New Files" / "Already Renamed Files"
   - OR: Separate button "Upload Already Renamed Files"

2. **Parse Filenames**
   - Function to parse filename format
   - Extract components: source, location, owner, type, code, book_part, number

3. **Upload Logic**
   - Skip renaming step
   - Read filenames directly
   - Upload to S3 based on parsed components
   - Optionally mark in DB (user choice)

---

## File Structure After Refactoring

```
frontend/
├── main.py                    # Main application (cleaned up)
├── api_client.py              # API client for backend
├── s3_client.py               # S3 upload client
├── config.py                  # Configuration (S3, API, etc.)
├── quick_add_dialog.py        # Quick-add dialog
└── requirements.txt           # Updated dependencies
```

---

## Code Changes Summary

### Files to Modify:
1. **`frontend/main.py`** - Major refactoring
   - Remove: ~500 lines (DB management UI)
   - Add: ~200 lines (S3 upload, API integration, quick-add)
   - Update: ~300 lines (replace JSON with API)

2. **Create New Files:**
   - `frontend/api_client.py` - ~300 lines
   - `frontend/s3_client.py` - ~150 lines
   - `frontend/config.py` - ~50 lines
   - `frontend/quick_add_dialog.py` - ~200 lines

### Lines Changed:
- **Removed**: ~500 lines (DB management UI)
- **Added**: ~900 lines (new functionality)
- **Modified**: ~300 lines (API integration)
- **Net Change**: +700 lines

---

## Dependencies to Add

```txt
boto3>=1.28.0           # S3 upload
requests>=2.31.0        # API calls (if using API)
mysql-connector-python>=8.0.33  # Direct MySQL (if using direct connection)
```

---

## UI Changes

### Before:
```
┌─────────────────────────────────────────┐
│ [DB Arrangements Sidebar] │ Main Content │
│ ├─ Manage Sources          │ Source:     │
│ ├─ Manage Locations        │ Location:   │
│ ├─ Manage Record Owners     │ Owner:      │
│ ├─ Manage Record Types     │ Type:       │
│ ├─ Manage Book Parts       │ Book Part:  │
│ └─ View Record Codes       │ ...         │
└─────────────────────────────────────────┘
```

### After:
```
┌─────────────────────────────────────────┐
│            Main Content                  │
│ Source:     [Dropdown] [+ Quick Add]    │
│ Location:   [Dropdown] [+ Quick Add]    │
│ Owner:      [Dropdown] [+ Quick Add]    │
│ Type:       [Dropdown] [+ Quick Add]    │
│ Book Part:  [Dropdown] [+ Quick Add]    │
│ Record Name: [Input]                     │
│ Record Code: [Auto-generated]            │
│                                         │
│ [✓] Mark in Database after upload      │
│ [Upload Files to S3]                    │
└─────────────────────────────────────────┘
```

---

## Testing Checklist

### Database Integration:
- [ ] Dropdowns populate from MySQL/API
- [ ] Quick-add creates new items in database
- [ ] Record code generation queries MySQL
- [ ] Duplicate validation works
- [ ] Code format validation (3/4 digits)

### S3 Upload:
- [ ] Files upload to S3 successfully
- [ ] Progress indicator works
- [ ] Error handling (network, credentials, etc.)
- [ ] S3 path structure correct
- [ ] Upload already renamed files works

### DB Marking:
- [ ] Checkbox controls DB marking
- [ ] Records marked in DB after upload (if checked)
- [ ] Records NOT marked if unchecked
- [ ] Already renamed files option skips DB marking

### File Processing:
- [ ] File renaming works correctly
- [ ] Filename format matches expected pattern
- [ ] Already renamed files detected correctly
- [ ] CSV logging works

---

## Migration Steps

1. **Backup Current Code**
   - Create git branch: `frontend-refactoring`

2. **Add Dependencies**
   - Update `requirements.txt`
   - Install: `pip install boto3 requests`

3. **Create New Files**
   - Create `api_client.py`, `s3_client.py`, `config.py`, `quick_add_dialog.py`

4. **Update main.py**
   - Remove DB management UI code
   - Replace JSON operations with API calls
   - Add S3 upload logic
   - Add quick-add buttons

5. **Test Each Phase**
   - Test database connection
   - Test quick-add
   - Test S3 upload
   - Test DB marking option

6. **Deploy**
   - Test with real data
   - Verify S3 credentials
   - Verify database connection

---

## Configuration Example

### `frontend/config.py`:
```python
import os

class Config:
    # Backend API
    API_BASE_URL = os.getenv('API_BASE_URL', 'http://127.0.0.1:5000')
    
    # S3 Configuration
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID', '')
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY', '')
    AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
    S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME', 'record-renamer-bucket')
    
    # S3 Path Structure
    S3_PATH_FORMAT = '{source}/{location}/{owner}/{type}/{book_part}/{filename}'
```

---

## Error Handling

### Database Errors:
- Connection failure: Show error, allow retry
- API timeout: Show error, suggest checking backend
- Duplicate code/name: Show warning, prevent save

### S3 Errors:
- Credentials invalid: Show error, check config
- Bucket not found: Show error, check bucket name
- Upload failure: Log error, allow retry
- Network error: Show error, allow retry

### File Processing Errors:
- Invalid filename format: Log warning, skip file
- File access error: Log error, continue with others
- Already exists: Log info, skip file

---

## Next Steps

1. ✅ Review this plan
2. Create API client wrapper
3. Remove DB management UI
4. Add quick-add functionality
5. Add S3 upload
6. Add DB marking option
7. Test thoroughly
8. Deploy

---

## Questions to Clarify

1. **S3 Credentials**: Where should credentials be stored? (config file, environment variables, user input?)
2. **S3 Bucket**: What's the bucket name?
3. **S3 Path**: Should path structure be configurable?
4. **Already Renamed Files**: Should there be a separate mode/tab, or a button?
5. **Quick-Add UI**: Button next to each dropdown, or menu option?
6. **API Base URL**: What's the backend URL? (default: http://127.0.0.1:5000)
7. **Error Recovery**: Should failed uploads be retried automatically?
8. **Progress Indication**: Need progress bar for S3 uploads?

