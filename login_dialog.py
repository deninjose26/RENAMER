"""
Login Dialog for Record Renamer Tool
"""
import os
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
                               QLineEdit, QPushButton, QLabel, QMessageBox, QDialogButtonBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QPixmap

# Hardcoded credentials
HARDCODED_USERNAME = "admin"
HARDCODED_PASSWORD = "admin123"


class LoginDialog(QDialog):
    """Login dialog with hardcoded credentials"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Record Renamer - Login")
        self.setMinimumWidth(350)
        self.setMinimumHeight(250)
        self.setWindowFlags(Qt.Dialog | Qt.MSWindowsFixedSizeDialogHint)
        self.setModal(True)
        
        # Get the application directory for logo
        self.app_dir = os.path.dirname(os.path.abspath(__file__))
        
        # Store authentication result
        self.authenticated = False
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize UI components"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        # Logo
        logo_label = QLabel()
        logo_label.setAlignment(Qt.AlignCenter)
        logo_path = os.path.join(self.app_dir, 'logo1.png')
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path)
            # Scale logo to fit nicely (max width 200px, maintain aspect ratio)
            if pixmap.width() > 200:
                pixmap = pixmap.scaledToWidth(200, Qt.SmoothTransformation)
            logo_label.setPixmap(pixmap)
        else:
            # Fallback text if logo not found
            logo_label.setText("Record Renamer Tool")
            logo_label.setStyleSheet("font-size: 14pt; font-weight: bold;")
        main_layout.addWidget(logo_label)
        
        main_layout.addSpacing(5)
        
        # Subtitle
        subtitle_label = QLabel("Please enter your credentials to continue")
        subtitle_label.setAlignment(Qt.AlignCenter)
        subtitle_label.setStyleSheet("color: #666666;")
        main_layout.addWidget(subtitle_label)
        
        main_layout.addSpacing(10)
        
        # Form layout for username and password
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        form_layout.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        
        # Username field
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("Enter username")
        self.username_edit.setMinimumHeight(28)
        form_layout.addRow("Username:", self.username_edit)
        
        # Password field
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("Enter password")
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setMinimumHeight(28)
        form_layout.addRow("Password:", self.password_edit)
        
        # Connect Enter key to login
        self.password_edit.returnPressed.connect(self.login)
        self.username_edit.returnPressed.connect(lambda: self.password_edit.setFocus())
        
        main_layout.addLayout(form_layout)
        
        # Error label (initially hidden)
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: red; font-size: 9pt;")
        self.error_label.setAlignment(Qt.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        main_layout.addWidget(self.error_label)
        
        main_layout.addSpacing(10)

        # Standard dialog buttons (OK/Cancel)
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        # Make OK the default for Enter key
        ok_button = button_box.button(QDialogButtonBox.Ok)
        if ok_button is not None:
            ok_button.setText("Login")
            ok_button.setDefault(True)
        cancel_button = button_box.button(QDialogButtonBox.Cancel)
        if cancel_button is not None:
            cancel_button.setText("Cancel")
        button_box.accepted.connect(self.login)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)
        
        # Set focus on username field
        self.username_edit.setFocus()
    
    def login(self):
        """Validate credentials and authenticate"""
        username = self.username_edit.text().strip()
        password = self.password_edit.text().strip()
        
        # Clear previous error
        self.error_label.setVisible(False)
        
        # Validate inputs
        if not username:
            self.show_error("Please enter a username.")
            self.username_edit.setFocus()
            return
        
        if not password:
            self.show_error("Please enter a password.")
            self.password_edit.setFocus()
            return
        
        # Check credentials
        if username == HARDCODED_USERNAME and password == HARDCODED_PASSWORD:
            self.authenticated = True
            self.accept()
        else:
            self.show_error("Invalid username or password. Please try again.")
            self.password_edit.clear()
            self.password_edit.setFocus()
    
    def show_error(self, message):
        """Display error message"""
        self.error_label.setText(message)
        self.error_label.setVisible(True)
    
    def is_authenticated(self):
        """Return authentication status"""
        return self.authenticated

