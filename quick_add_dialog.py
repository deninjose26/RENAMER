"""
Quick Add Dialog for adding new items (Source, Location, Owner, Type, Book Part)
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLineEdit, 
                             QPushButton, QLabel, QMessageBox)
from PyQt5.QtCore import Qt

# Handle both package and script execution
try:
    from .api_client import APIClient
except ImportError:
    from api_client import APIClient


class QuickAddDialog(QDialog):
    """Dialog for quickly adding new items to the database"""
    
    # Entity type configuration
    ENTITY_CONFIG = {
        'sources': {
            'title': 'Add New Source',
            'code_label': 'Code:',
            'code_format': 'any',  # any, 3digit, 4digit
            'code_placeholder': 'Enter code',
            'min_code': None,
            'max_code': None
        },
        'locations': {
            'title': 'Add New Location',
            'code_label': 'Code (3 digits, start from 001):',
            'code_format': '3digit',
            'code_placeholder': '001',
            'min_code': '001',
            'max_code': None
        },
        'record_owners': {
            'title': 'Add New Record Owner',
            'code_label': 'Code (4 digits, start from 0001):',
            'code_format': '4digit',
            'code_placeholder': '0001',
            'min_code': '0001',
            'max_code': None
        },
        'record-types': {
            'title': 'Add New Record Type',
            'code_label': 'Code (3 digits, start from 001):',
            'code_format': '3digit',
            'code_placeholder': '001',
            'min_code': '001',
            'max_code': None
        },
        'book-parts': {
            'title': 'Add New Book Part',
            'code_label': 'Code:',
            'code_format': 'any',
            'code_placeholder': 'Enter code',
            'min_code': None,
            'max_code': None
        }
    }
    
    def __init__(self, parent, entity_type: str, api_client: APIClient):
        super().__init__(parent)
        self.entity_type = entity_type
        self.api_client = api_client
        self.config = self.ENTITY_CONFIG.get(entity_type, {})
        
        self.setWindowTitle(self.config.get('title', 'Add New Item'))
        self.setMinimumWidth(400)
        
        self.init_ui()
        
        # Connect signals
        self.code_input.textChanged.connect(self.on_code_changed)
        self.name_input.textChanged.connect(self.on_name_changed)
        
        # Real-time duplicate checking
        self.code_check_timer = None
        self.name_check_timer = None
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Form
        form = QFormLayout()
        form.setSpacing(10)
        
        # Code input
        code_label = QLabel(self.config.get('code_label', 'Code:'))
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText(self.config.get('code_placeholder', 'Enter code'))
        
        # Convert to uppercase on input
        self.code_input.textChanged.connect(
            lambda: self.uppercase_text(self.code_input)
        )
        
        form.addRow(code_label, self.code_input)
        
        # Code validation label
        self.code_validation_label = QLabel()
        self.code_validation_label.setWordWrap(True)
        self.code_validation_label.setStyleSheet("color: red; font-size: 12px;")
        form.addRow("", self.code_validation_label)
        
        # Name input
        name_label = QLabel("Name:")
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter name")
        
        # Convert to uppercase on input
        self.name_input.textChanged.connect(
            lambda: self.uppercase_text(self.name_input)
        )
        
        form.addRow(name_label, self.name_input)
        
        # Name validation label
        self.name_validation_label = QLabel()
        self.name_validation_label.setWordWrap(True)
        self.name_validation_label.setStyleSheet("color: red; font-size: 12px;")
        form.addRow("", self.name_validation_label)
        
        layout.addLayout(form)
        
        # Buttons
        button_layout = QFormLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setDefault(True)
        self.add_button.clicked.connect(self.add_item)
        self.add_button.setEnabled(False)  # Disabled until valid input
        
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        
        button_layout.addRow(self.add_button, cancel_button)
        layout.addLayout(button_layout)
    
    def uppercase_text(self, line_edit):
        """Convert text to uppercase as user types"""
        cursor_pos = line_edit.cursorPosition()
        text = line_edit.text().upper()
        if line_edit.text() != text:
            line_edit.setText(text)
            line_edit.setCursorPosition(cursor_pos)
    
    def validate_code_format(self, code: str) -> tuple[bool, str]:
        """Validate code format based on entity type"""
        if not code:
            return False, ""
        
        code_format = self.config.get('code_format', 'any')
        min_code = self.config.get('min_code')
        
        if code_format == '3digit':
            if not code.isdigit():
                return False, "Code must be numeric"
            if len(code) > 3:
                return False, "Code must be 3 digits or less"
            # Pad to 3 digits for comparison
            padded_code = code.zfill(3)
            if padded_code == '000':
                return False, "Code cannot be '000'. Must start from '001'"
            if min_code and padded_code < min_code:
                return False, f"Code must be at least '{min_code}'"
            return True, ""
        
        elif code_format == '4digit':
            if not code.isdigit():
                return False, "Code must be numeric"
            if len(code) > 4:
                return False, "Code must be 4 digits or less"
            # Pad to 4 digits for comparison
            padded_code = code.zfill(4)
            if padded_code == '0000':
                return False, "Code cannot be '0000'. Must start from '0001'"
            if min_code and padded_code < min_code:
                return False, f"Code must be at least '{min_code}'"
            return True, ""
        
        else:  # 'any'
            return True, ""
    
    def on_code_changed(self):
        """Handle code input changes"""
        code = self.code_input.text().strip()
        
        # Format validation
        is_valid, error_msg = self.validate_code_format(code)
        
        if not is_valid:
            self.code_validation_label.setText(error_msg)
            self.code_validation_label.setStyleSheet("color: red; font-size: 12px;")
            self.add_button.setEnabled(False)
            return
        
        # Check for duplicates (with delay for real-time checking)
        if code:
            # Use a simple approach - check immediately
            try:
                # Format code properly for checking
                if self.config.get('code_format') == '3digit':
                    formatted_code = code.zfill(3)
                elif self.config.get('code_format') == '4digit':
                    formatted_code = code.zfill(4)
                else:
                    formatted_code = code
                
                exists = self.api_client.check_code_exists(self.entity_type, formatted_code)
                if exists:
                    self.code_validation_label.setText("Code already exists")
                    self.code_validation_label.setStyleSheet("color: red; font-size: 12px;")
                    self.add_button.setEnabled(False)
                else:
                    self.code_validation_label.setText("")
                    self.check_form_validity()
            except Exception as e:
                self.code_validation_label.setText(f"Error: {str(e)}")
                self.code_validation_label.setStyleSheet("color: red; font-size: 12px;")
                self.add_button.setEnabled(False)
        else:
            self.code_validation_label.setText("")
            self.check_form_validity()
    
    def on_name_changed(self):
        """Handle name input changes"""
        name = self.name_input.text().strip()
        
        if name:
            # Check for duplicates
            try:
                exists = self.api_client.check_name_exists(self.entity_type, name)
                if exists:
                    self.name_validation_label.setText("Name already exists")
                    self.name_validation_label.setStyleSheet("color: red; font-size: 12px;")
                    self.add_button.setEnabled(False)
                else:
                    self.name_validation_label.setText("")
                    self.check_form_validity()
            except Exception as e:
                self.name_validation_label.setText(f"Error: {str(e)}")
                self.name_validation_label.setStyleSheet("color: red; font-size: 12px;")
                self.add_button.setEnabled(False)
        else:
            self.name_validation_label.setText("")
            self.check_form_validity()
    
    def check_form_validity(self):
        """Check if form is valid and enable/disable add button"""
        code = self.code_input.text().strip()
        name = self.name_input.text().strip()
        
        # Check code format
        is_valid, _ = self.validate_code_format(code)
        if not is_valid:
            self.add_button.setEnabled(False)
            return
        
        # Check if code duplicate check passed (empty validation label)
        if self.code_validation_label.text():
            self.add_button.setEnabled(False)
            return
        
        # Check if name duplicate check passed (empty validation label)
        if self.name_validation_label.text():
            self.add_button.setEnabled(False)
            return
        
        # Both fields must be filled
        if code and name:
            self.add_button.setEnabled(True)
        else:
            self.add_button.setEnabled(False)
    
    def add_item(self):
        """Add new item to database"""
        code = self.code_input.text().strip().upper()
        name = self.name_input.text().strip().upper()
        
        if not code or not name:
            QMessageBox.warning(self, "Error", "Please fill all fields")
            return
        
        # Format code properly
        code_format = self.config.get('code_format', 'any')
        if code_format == '3digit':
            formatted_code = code.zfill(3)
        elif code_format == '4digit':
            formatted_code = code.zfill(4)
        else:
            formatted_code = code
        
        try:
            # Call appropriate API method
            if self.entity_type == 'sources':
                self.api_client.add_source(formatted_code, name)
            elif self.entity_type == 'locations':
                self.api_client.add_location(formatted_code, name)
            elif self.entity_type == 'record_owners':
                self.api_client.add_record_owner(formatted_code, name)
            elif self.entity_type == 'record-types':
                self.api_client.add_record_type(formatted_code, name)
            elif self.entity_type == 'book-parts':
                self.api_client.add_book_part(formatted_code, name)
            
            QMessageBox.information(self, "Success", f"{self.config.get('title')} added successfully!")
            self.accept()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to add item: {str(e)}")
    
    def get_result(self) -> tuple[str, str]:
        """Get the result after dialog is accepted"""
        if self.result() == QDialog.Accepted:
            code = self.code_input.text().strip().upper()
            code_format = self.config.get('code_format', 'any')
            if code_format == '3digit':
                formatted_code = code.zfill(3)
            elif code_format == '4digit':
                formatted_code = code.zfill(4)
            else:
                formatted_code = code
            name = self.name_input.text().strip().upper()
            return formatted_code, name
        return None, None

