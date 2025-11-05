import os
import sys
import json
import shutil
from pathlib import Path
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QLabel, 
                            QLineEdit, QPushButton, QFileDialog, QComboBox, QMessageBox, 
                            QGroupBox, QFormLayout, QListWidget, QTabWidget, QWidget, 
                            QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, 
                            QStyle, QInputDialog, QCheckBox, QDialogButtonBox, QFrame, 
                            QScrollArea, QSplitter, QToolButton, QSizePolicy, QSpacerItem,
                            QAbstractScrollArea, QTextEdit, QProgressBar, QListWidgetItem,
                            QDialog, QRadioButton, QButtonGroup, QScrollArea, QSizePolicy)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QFont, QPixmap

# Import our modules - handle both package and script execution
try:
    from .api_client import APIClient
    from .s3_client import S3Client
    from .quick_add_dialog import QuickAddDialog
    from .config import Config
    from .login_dialog import LoginDialog
except ImportError:
    # If running as main script, use absolute imports
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from api_client import APIClient
    from s3_client import S3Client
    from quick_add_dialog import QuickAddDialog
    from config import Config
    from login_dialog import LoginDialog

class RecordRenamerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Record Renamer Tool")
        # Set minimum window size for responsiveness
        self.setMinimumSize(900, 700)
        # Default size - will adjust to screen
        screen = QApplication.primaryScreen().geometry()
        width = min(1200, int(screen.width() * 0.8))
        height = min(900, int(screen.height() * 0.8))
        self.resize(width, height)
        # Center window on screen
        self.move((screen.width() - width) // 2, (screen.height() - height) // 2)
        # Ensure window appears in taskbar
        self.setWindowFlags(Qt.Window)
        
        # Get the application directory
        self.app_dir = os.path.dirname(os.path.abspath(__file__))
        # Set window icon
        icon_path = os.path.join(self.app_dir, 'Icon.ico')
        if os.path.exists(icon_path):
            icon = QIcon(icon_path)
            self.setWindowIcon(icon)
        else:
            print('[WARNING] Icon.ico not found, taskbar icon may not appear.')
        
        # Initialize API client
        try:
            self.api_client = APIClient()
            # Test API connection
            if not self.api_client.health_check():
                QMessageBox.warning(self, "API Connection", 
                                  "Cannot connect to backend API. Please ensure the backend server is running.")
        except Exception as e:
            QMessageBox.critical(self, "API Error", 
                               f"Failed to initialize API client: {str(e)}\nPlease check your configuration.")
            self.api_client = None
        
        # Initialize S3 client
        try:
            self.s3_client = S3Client()
        except Exception as e:
            QMessageBox.warning(self, "S3 Warning", 
                              f"S3 client initialization failed: {str(e)}\nS3 upload will be disabled.")
            self.s3_client = None
        
        # Data storage (will be loaded from API)
        self.db = {
            'sources': {},
            'locations': {},
            'record_owners': {},
            'record_types': {},
            'book_parts': {},
            'record_codes': {}
        }
        
        # Default renaming fields and order
        self.renaming_fields = [
            ('sources', 'Source'),
            ('locations', 'Location'),
            ('record_owners', 'Record Owner'),
            ('record_types', 'Record Type'),
            ('record_name', 'Record Name'),
            ('record_type_code', 'Type Code')
        ]
        
        # UI Setup
        self.init_ui()
        self.load_db()
        self.update_record_info_dropdowns()
    
    def load_config(self):
        """Load configuration from config.json or create default"""
        default_path = os.path.join(self.app_dir, 'db.json')
        
        # Default config
        default_config = {
            'db_path': default_path,
            'renaming_fields': [
                ('sources', 'Source'),
                ('locations', 'Location'),
                ('record_owners', 'Record Owner'),
                ('record_types', 'Record Type'),
                ('record_name', 'Record Name'),
                ('record_type_code', 'Type Code')
            ]
        }
        
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    
                    # Update renaming fields if they exist in config
                    if 'renaming_fields' in config:
                        self.renaming_fields = [(f[0], f[1]) for f in config['renaming_fields']]
                    
                    return config.get('db_path', default_path)
            except Exception as e:
                print(f"Error loading config: {e}")
                return default_path
        else:
            # Create default config
            try:
                with open(self.config_file, 'w') as f:
                    json.dump(default_config, f, indent=2)
                self.renaming_fields = default_config['renaming_fields']
            except Exception as e:
                print(f"Error creating default config: {e}")
            return default_path
    
    def save_config(self):
        """Save current configuration to config.json"""
        try:
            # Load existing config to preserve other settings
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
            else:
                config = {}
            
            # Update our settings
            config['db_path'] = self.db_path
            config['renaming_fields'] = self.renaming_fields
            
            # Save back to file
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
                
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def change_database_location(self):
        """Open a dialog to change the database location"""
        current_db = self.db_path
        
        # Ask user if they want to create a new database or use an existing one
        reply = QMessageBox.question(
            self, 
            'Database Location',
            'Would you like to create a new database or select an existing one?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes
        )
        
        if reply == QMessageBox.StandardButton.Cancel:
            return
            
        # Ask for the new database location
        if reply == QMessageBox.StandardButton.Yes:  # Create new
            new_db_path, _ = QFileDialog.getSaveFileName(
                self,
                'Select New Database Location',
                os.path.dirname(current_db) if current_db else os.path.expanduser('~'),
                'JSON Files (*.json);;All Files (*)'
            )
        else:  # Open existing
            new_db_path, _ = QFileDialog.getOpenFileName(
                self,
                'Select Database File',
                os.path.dirname(current_db) if current_db else os.path.expanduser('~'),
                'JSON Files (*.json);;All Files (*)'
            )
        
        if new_db_path:  # User didn't cancel
            if not new_db_path.lower().endswith('.json'):
                new_db_path += '.json'
                
            # If creating new, initialize with empty database
            if reply == QMessageBox.StandardButton.Yes and not os.path.exists(new_db_path):
                try:
                    with open(new_db_path, 'w') as f:
                        json.dump(self.db, f, indent=2)
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to create new database: {e}")
                    return
            
            # Update the path
            if self.update_db_path(new_db_path):
                # Reload the database
                self.load_db()
                QMessageBox.information(self, "Success", f"Database location updated to:\n{new_db_path}")
    
    def update_db_path(self, new_path):
        """Update the database path in config"""
        try:
            # Convert to absolute path
            new_path = os.path.abspath(new_path)
            
            # Save the new path to config
            config = {'db_path': new_path}
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
                
            # Update the current path
            self.db_path = new_path
            return True
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to update database path: {e}")
            return False
    
    def init_ui(self):
        # Set application style for a modern look
        self.setStyleSheet("""
            QMainWindow, QDialog, QWidget {
                background-color: #f5f5f5;
                font-family: 'Segoe UI', Arial, sans-serif;
            }
            QGroupBox {
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                margin-top: 10px;
                padding-top: 12px;
                font-weight: bold;
                color: #2c3e50;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 3px;
            }
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                padding: 6px 12px;
                border-radius: 4px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QPushButton:pressed {
                background-color: #2472a4;
            }
            QLineEdit, QComboBox {
                padding: 6px;
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                min-height: 24px;
            }
            QTabWidget::pane {
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                margin-top: 8px;
            }
            QTabBar::tab {
                background: #e0e0e0;
                padding: 8px 16px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #f5f5f5;
                border-bottom: 2px solid #3498db;
            }
            QTextEdit {
                border: 1px solid #d0d0d0;
                border-radius: 4px;
                padding: 4px;
                background: white;
            }
        """)

        # Create menu bar with modern styling
        menubar = self.menuBar()
        menubar.setStyleSheet("""
            QMenuBar {
                background-color: #f0f0f0;
                padding: 4px;
                border: none;
            }
            QMenuBar::item {
                padding: 4px 8px;
                background: transparent;
                border-radius: 4px;
            }
            QMenuBar::item:selected {
                background: #e0e0e0;
            }
        """)
        
        # File menu with modern styling
        file_menu = menubar.addMenu('&File')
        file_menu.setStyleSheet("""
            QMenu {
                background-color: white;
                border: 1px solid #d0d0d0;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 24px 6px 12px;
            }
            QMenu::item:selected {
                background-color: #e0e0e0;
                color: #2c3e50;
            }
        """)
        
        # Add Export/Import actions
        export_action = file_menu.addAction('📤 Export Data...')
        export_action.triggered.connect(self.export_data)
        import_action = file_menu.addAction('📥 Import Data...')
        import_action.triggered.connect(self.import_data)
        
        # Add action to change database location
        change_db_action = file_menu.addAction('🔧 Change Database Location...')
        change_db_action.triggered.connect(self.change_database_location)
        
        # Add separator
        file_menu.addSeparator()
        
        # Exit action
        exit_action = file_menu.addAction('🚪 Exit')
        exit_action.triggered.connect(self.close)
        
        # Settings menu
        settings_menu = menubar.addMenu('&Settings')
        settings_menu.setStyleSheet(file_menu.styleSheet())
        
        # Add renaming fields configuration
        renaming_fields_action = settings_menu.addAction('⚙️ Configure Renaming Fields...')
        renaming_fields_action.triggered.connect(self.configure_renaming_fields)
        
        # Main widget and layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        
        # Main layout with better spacing
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(16, 8, 16, 12)
        main_layout.setSpacing(12)
        
        # Create tab widget with modern styling
        self.tab_widget = QTabWidget()
        self.tab_widget.setDocumentMode(True)
        
        # Tab 1: New Files (Rename & Upload)
        new_files_tab = QWidget()
        new_files_layout = QVBoxLayout(new_files_tab)
        new_files_layout.setContentsMargins(12, 12, 12, 12)
        new_files_layout.setSpacing(12)
        
        # Create a scroll area for the new files tab
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(12)
        
        # Source folder
        self.setup_path_frames(scroll_layout, only_source=True)

        # Record Info Frame
        self.setup_record_info_frame(scroll_layout)
        
        # Destination folder
        self.setup_path_frames(scroll_layout, only_dest=True)
        
        scroll_layout.addStretch()
        scroll.setWidget(scroll_content)
        new_files_layout.addWidget(scroll)
        
        # Tab 2: Already Renamed Files (Upload Only)
        already_renamed_tab = QWidget()
        already_renamed_layout = QVBoxLayout(already_renamed_tab)
        already_renamed_layout.setContentsMargins(12, 12, 12, 12)
        already_renamed_layout.setSpacing(12)
        
        # Create a scroll area for the already renamed tab
        scroll_renamed = QScrollArea()
        scroll_renamed.setWidgetResizable(True)
        scroll_content_renamed = QWidget()
        scroll_layout_renamed = QVBoxLayout(scroll_content_renamed)
        scroll_layout_renamed.setContentsMargins(0, 0, 0, 0)
        scroll_layout_renamed.setSpacing(12)
        
        # Source folder for already renamed files
        source_group_renamed = QGroupBox("Source Folder")
        source_layout_renamed = QHBoxLayout()
        source_layout_renamed.setContentsMargins(8, 12, 8, 8)
        source_layout_renamed.setSpacing(8)
        
        self.source_edit_renamed = QLineEdit()
        self.source_edit_renamed.setReadOnly(True)
        self.source_edit_renamed.setPlaceholderText("Select source folder containing renamed files...")
        
        browse_btn_renamed = QPushButton("Browse...")
        browse_btn_renamed.setMinimumWidth(100)
        browse_btn_renamed.clicked.connect(self.browse_source_renamed)
        
        source_layout_renamed.addWidget(QLabel("Source:"), 0)
        source_layout_renamed.addWidget(self.source_edit_renamed, 1)
        source_layout_renamed.addWidget(browse_btn_renamed, 0)
        source_group_renamed.setLayout(source_layout_renamed)
        
        # Record Info for S3 path (only dropdowns, no record name/code)
        record_info_group_renamed = QGroupBox("Record Information (for S3 Path)")
        record_form_renamed = QFormLayout()
        record_form_renamed.setSpacing(10)
        record_form_renamed.setContentsMargins(12, 12, 12, 12)
        record_form_renamed.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        
        # Store combo boxes for already renamed tab
        self.source_combo_renamed = QComboBox()
        self.location_combo_renamed = QComboBox()
        self.owner_combo_renamed = QComboBox()
        self.type_combo_renamed = QComboBox()
        self.book_part_combo_renamed = QComboBox()
        
        # Style combos
        for combo in [self.source_combo_renamed, self.location_combo_renamed, 
                     self.owner_combo_renamed, self.type_combo_renamed, 
                     self.book_part_combo_renamed]:
            combo.setMinimumHeight(28)
        
        # Add form rows with proper spacing
        record_form_renamed.addRow("Source:", self.source_combo_renamed)
        record_form_renamed.addRow("Location:", self.location_combo_renamed)
        record_form_renamed.addRow("Record Owner:", self.owner_combo_renamed)
        record_form_renamed.addRow("Record Type:", self.type_combo_renamed)
        record_form_renamed.addRow("Book Part:", self.book_part_combo_renamed)
        
        record_info_group_renamed.setLayout(record_form_renamed)
        
        # Add widgets to the scroll layout
        scroll_layout_renamed.addWidget(source_group_renamed)
        scroll_layout_renamed.addWidget(record_info_group_renamed)
        scroll_layout_renamed.addStretch()
        
        scroll_renamed.setWidget(scroll_content_renamed)
        already_renamed_layout.addWidget(scroll_renamed)
        
        # Add tabs with icons
        self.tab_widget.addTab(new_files_tab, "🔄 New Files")
        self.tab_widget.addTab(already_renamed_tab, "📤 Upload Only")
        
        # Set tab bar style
        self.tab_widget.tabBar().setDocumentMode(True)
        self.tab_widget.tabBar().setExpanding(True)
        
        main_layout.addWidget(self.tab_widget)
        
        # Progress bar
        from PyQt5.QtWidgets import QProgressBar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setVisible(False)
        self.progress_bar.setAlignment(Qt.AlignCenter)
        self.progress_bar.setFormat('%p%')
        self.progress_bar.setMinimumHeight(24)
        main_layout.addWidget(self.progress_bar)
        
        # Bottom panel with controls
        bottom_panel = QWidget()
        bottom_layout = QHBoxLayout(bottom_panel)
        bottom_layout.setContentsMargins(0, 8, 0, 0)
        bottom_layout.setSpacing(16)
        
        # DB Marking checkbox with better styling
        db_mark_checkbox = QCheckBox("Mark in Database after upload to S3")
        db_mark_checkbox.setChecked(True)
        db_mark_checkbox.setStyleSheet("""
            QCheckBox {
                padding: 6px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
            }
        """)
        self.db_mark_checkbox = db_mark_checkbox
        
        # Process/Upload button with improved styling
        process_btn = QPushButton("🚀 Process & Upload Files to S3")
        process_btn.setMinimumHeight(36)
        process_btn.setStyleSheet("""
            QPushButton {
                background-color: #2ecc71;
                color: white;
                font-weight: bold;
                padding: 8px 16px;
                min-width: 200px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #27ae60;
            }
            QPushButton:pressed {
                background-color: #219653;
            }
        """)
        process_btn.clicked.connect(self.process_files)
        
        # Add widgets to bottom layout
        bottom_layout.addWidget(db_mark_checkbox, 1)
        bottom_layout.addWidget(process_btn, 0, Qt.AlignRight)
        
        main_layout.addWidget(bottom_panel)
        
        # Add footer with logo
        footer = QWidget()
        footer.setStyleSheet("""
            QWidget#footer {
                background-color: #f0f0f0;
                border-top: 1px solid #d0d0d0;
                padding: 8px 16px;
            }
            QLabel#version {
                color: #7f8c8d;
                font-size: 11px;
            }
        """)
        footer.setObjectName("footer")
        
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(8, 4, 8, 4)
        footer_layout.setSpacing(12)
        
        # Add version label
        version_label = QLabel("v1.0.0")
        version_label.setObjectName("version")
        footer_layout.addWidget(version_label)
        
        # Add spacer
        footer_layout.addStretch()
        
        # Add logo
        logo_path = os.path.join(self.app_dir, 'logo1.png')
        if os.path.exists(logo_path):
            logo_label = QLabel()
            pixmap = QPixmap(logo_path)
            # Scale logo to a reasonable height while maintaining aspect ratio
            logo_height = 24
            logo_label.setPixmap(pixmap.scaledToHeight(logo_height, Qt.SmoothTransformation))
            logo_label.setStyleSheet("padding: 2px;")
            footer_layout.addWidget(logo_label)
        
        # Add copyright
        copyright_label = QLabel("© 2023 Record Renamer")
        copyright_label.setStyleSheet("color: #7f8c8d; font-size: 11px;")
        footer_layout.addWidget(copyright_label)
        
        main_layout.addWidget(footer)
        
        # Store references
        self.new_files_tab = new_files_tab
        self.already_renamed_tab = already_renamed_tab
    
    
    def browse_source_renamed(self):
        """Browse source folder for already renamed files"""
        folder = QFileDialog.getExistingDirectory(self, "Select Source Folder")
        if folder:
            self.source_edit_renamed.setText(folder)
    
    def setup_path_frames(self, layout, only_source=False, only_dest=False):
        if not only_dest:
            # Source folder
            source_group = QGroupBox("Source Folder")
            # Standard Windows style applied globally
            source_layout = QHBoxLayout()
            self.source_edit = QLineEdit()
            self.source_edit.setReadOnly(True)
            self.source_edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            browse_btn = QPushButton("Browse...")
            browse_btn.setMinimumWidth(80)
            browse_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            browse_btn.clicked.connect(self.browse_source)
            source_layout.addWidget(self.source_edit, stretch=1)
            source_layout.addWidget(browse_btn)
            source_group.setLayout(source_layout)
            layout.addWidget(source_group)
        if not only_source:
            # Destination folder
            dest_group = QGroupBox("Destination Folder")
            # Standard Windows style applied globally
            dest_layout = QHBoxLayout()
            self.dest_edit = QLineEdit()
            self.dest_edit.setReadOnly(True)
            self.dest_edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            dest_browse_btn = QPushButton("Browse...")
            dest_browse_btn.setMinimumWidth(80)
            dest_browse_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            dest_browse_btn.clicked.connect(self.browse_destination)
            dest_layout.addWidget(self.dest_edit, stretch=1)
            dest_layout.addWidget(dest_browse_btn)
            dest_group.setLayout(dest_layout)
            layout.addWidget(dest_group)
    
    def setup_record_info_frame(self, layout):
        group = QGroupBox("Record Information")
        form = QFormLayout()
        form.setSpacing(8)
        form.setContentsMargins(10, 8, 10, 8)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        # Source Combo + Search Button
        source_row = QHBoxLayout()
        self.source_combo = QComboBox()
        self.source_combo.setEditable(False)
        self.source_combo.currentIndexChanged.connect(self.update_locations)
        source_row.addWidget(self.source_combo, 1)
        
        source_search_btn = QPushButton()
        source_search_btn.setFixedWidth(24)
        source_search_btn.setFixedHeight(24)
        source_search_btn.setToolTip("Search Source")
        style = self.style() if hasattr(self, 'style') else QApplication.style()
        source_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        source_search_btn.setIcon(source_icon)
        source_search_btn.clicked.connect(self.open_source_search_dialog)
        source_row.addWidget(source_search_btn)
        
        form.addRow("Source:", source_row)

        # Location Combo + Search Button
        location_row = QHBoxLayout()
        self.location_combo = QComboBox()
        self.location_combo.setEditable(False)
        self.location_combo.currentIndexChanged.connect(self.update_record_owners)
        location_row.addWidget(self.location_combo, 1)
        
        location_search_btn = QPushButton()
        location_search_btn.setFixedWidth(24)
        location_search_btn.setFixedHeight(24)
        location_search_btn.setToolTip("Search Location")
        location_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        location_search_btn.setIcon(location_icon)
        location_search_btn.clicked.connect(self.open_location_search_dialog)
        location_row.addWidget(location_search_btn)
        
        form.addRow("Location:", location_row)

        # Record Owner Combo + Search Button
        owner_row = QHBoxLayout()
        self.owner_combo = QComboBox()
        self.owner_combo.setEditable(False)
        self.owner_combo.currentIndexChanged.connect(self.update_record_books)
        owner_row.addWidget(self.owner_combo, 1)
        
        owner_search_btn = QPushButton()
        owner_search_btn.setFixedWidth(24)
        owner_search_btn.setFixedHeight(24)
        owner_search_btn.setToolTip("Search Record Owner")
        search_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        owner_search_btn.setIcon(search_icon)
        owner_search_btn.clicked.connect(self.open_owner_search_dialog)
        owner_row.addWidget(owner_search_btn)
        
        form.addRow("Record Owner:", owner_row)

        # Record Type Combo + Search Button
        type_row = QHBoxLayout()
        self.type_combo = QComboBox()
        self.type_combo.setEditable(False)
        self.type_combo.currentIndexChanged.connect(self.update_book_parts)
        type_row.addWidget(self.type_combo, 1)
        
        type_search_btn = QPushButton()
        type_search_btn.setFixedWidth(24)
        type_search_btn.setFixedHeight(24)
        type_search_btn.setToolTip("Search Record Type")
        type_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        type_search_btn.setIcon(type_icon)
        type_search_btn.clicked.connect(self.open_type_search_dialog)
        type_row.addWidget(type_search_btn)
        
        form.addRow("Record Type:", type_row)

        # Book Part Combo + Search Button
        book_part_row = QHBoxLayout()
        self.book_part_combo = QComboBox()
        self.book_part_combo.setEditable(False)
        book_part_row.addWidget(self.book_part_combo, 1)
        
        book_part_search_btn = QPushButton()
        book_part_search_btn.setFixedWidth(24)
        book_part_search_btn.setFixedHeight(24)
        book_part_search_btn.setToolTip("Search Book Part")
        book_part_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        book_part_search_btn.setIcon(book_part_icon)
        book_part_search_btn.clicked.connect(self.open_book_part_search_dialog)
        book_part_row.addWidget(book_part_search_btn)
        
        form.addRow("Book Part:", book_part_row)

        # Record Book/Name field (selection only)
        book_row = QHBoxLayout()
        self.record_book_combo = QComboBox()
        self.record_book_combo.setEditable(False)
        self.record_book_combo.setPlaceholderText("Select a book")
        book_row.addWidget(self.record_book_combo, 1)
        
        # Manage Books button
        self.manage_books_btn = QPushButton("Manage Books")
        self.manage_books_btn.setFixedWidth(100)
        self.manage_books_btn.clicked.connect(self.manage_books)
        book_row.addWidget(self.manage_books_btn)
        
        form.addRow("Record Book/Name:", book_row)
        
        # Store the current book list for the selected owner
        self.current_owner_books = {}
        
        # Connect signals
        self.owner_combo.currentIndexChanged.connect(self.update_record_books)
        
        group.setLayout(form)
        layout.addWidget(group)
        self.record_info_form = form
        
    def manage_books(self):
        """Open the book management dialog"""
        owner_id = self.owner_combo.currentData()
        owner_name = self.owner_combo.currentText()
        
        if not owner_id:
            QMessageBox.warning(self, "Error", "Please select a Record Owner first.")
            return
            
        # Import here to avoid circular imports
        from book_manager_dialog import BookManagerDialog
        
        dialog = BookManagerDialog(
            parent=self,
            api_client=self.api_client,
            owner_id=owner_id,
            owner_name=owner_name
        )
        
        # If the dialog was accepted and we need to refresh the books
        if dialog.exec_() == QDialog.Accepted:
            self.update_record_books()  # Refresh the books list
        
    def update_record_books(self):
        # Get selected values
        source_code = self.source_combo.currentData()
        location_code = self.location_combo.currentData()
        owner_code = self.owner_combo.currentData()
        
        if not owner_code:
            self.record_book_combo.clear()
            self.record_book_combo.setPlaceholderText("Select a Record Owner first")
            self.record_book_combo.setEnabled(False)
            self.manage_books_btn.setEnabled(False)
            return
            
        self.record_book_combo.setEnabled(True)
        self.manage_books_btn.setEnabled(True)
        self.record_book_combo.clear()
        self.record_book_combo.setPlaceholderText("Loading books...")
        
        # Make API call to get books based on selected filters
        try:
            # Build query parameters
            params = {'owner_code': owner_code}
            if source_code:
                params['source_code'] = source_code
            if location_code:
                params['location_code'] = location_code
                
            # Make API call
            response = self.api_client._get('/api/record-codes', params=params)
            
            if response and isinstance(response, list):
                # Store the full record data for reference (including code)
                self.current_owner_books = {}
                for record in response:
                    if 'record_name' in record and 'id' in record:
                        # Store full record data including code
                        self.current_owner_books[record['id']] = {
                            'name': record['record_name'],
                            'code': record.get('code', '')
                        }
                
                # Add books to combo box
                if self.current_owner_books:
                    self.record_book_combo.clear()
                    self.record_book_combo.addItem("", "")  # Add empty option
                    for book_id, book_data in self.current_owner_books.items():
                        self.record_book_combo.addItem(book_data['name'], book_id)
                    self.record_book_combo.setPlaceholderText("Select a book")
                else:
                    self.record_book_combo.setPlaceholderText("No books found. Click 'Manage Books' to add.")
            else:
                self.record_book_combo.setPlaceholderText("No books found. Click 'Manage Books' to add.")
                
        except Exception as e:
            print(f"Error loading books: {str(e)}")
            self.record_book_combo.setPlaceholderText("Error loading books")
        
        # Update record types based on selected owner (if needed)
        self.update_record_types()

    def update_record_info_dropdowns(self):
        # Populate all dropdowns from DB
        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItem('Choose Source', '')
        for code, name in self.db['sources'].items():
            display = f"{name} ({code})"
            self.source_combo.addItem(display, code)
        self.source_combo.blockSignals(False)
        
        # Initialize with empty values for other dropdowns
        self.location_combo.clear()
        self.location_combo.addItem('Choose Location', '')
        
        self.owner_combo.blockSignals(True)
        self.owner_combo.clear()
        self.owner_combo.addItem('Choose Record Owner', '')
        for code, name in self.db['record_owners'].items():
            display = f"{name} ({code})"
            self.owner_combo.addItem(display, code)
        self.owner_combo.blockSignals(False)
        
        self.type_combo.clear()
        self.type_combo.addItem('Choose Record Type', '')
        
        self.book_part_combo.clear()
        self.book_part_combo.addItem('Choose Book Part', '')
        
        # Initialize the record book combo
        self.record_book_combo.clear()
        self.record_book_combo.setPlaceholderText("Select a Record Owner first")
        self.record_book_combo.setEnabled(False)
        if hasattr(self, 'manage_books_btn'):
            self.manage_books_btn.setEnabled(False)
        
        # Also update the renamed tab combos
        if hasattr(self, 'source_combo_renamed'):
            self.source_combo_renamed.blockSignals(True)
            self.source_combo_renamed.clear()
            self.source_combo_renamed.addItem('Choose Source', '')
            for code, name in self.db['sources'].items():
                display = f"{name} ({code})"
                self.source_combo_renamed.addItem(display, code)
            self.source_combo_renamed.blockSignals(False)
            
            # Update other combos for renamed tab
            self.update_locations_renamed()
        
        self.update_locations()

    def update_locations(self):
        source_code = self.source_combo.currentData()
        self.location_combo.clear()
        self.location_combo.addItem('Choose Location', '')
        
        if not source_code:
            self.update_record_books()  # Update books when source is cleared
            return
            
        # Filter locations based on selected source
        locations = {}
        for loc_code, loc_name in self.db['locations'].items():
            # In a real app, you might have a relationship between sources and locations
            # For now, just show all locations
            locations[loc_code] = loc_name
            
        for code, name in locations.items():
            self.location_combo.addItem(f"{name} ({code})", code)
            
        # Update books when source changes
        self.update_record_books()
    
    def update_locations_renamed(self):
        """Update location combo for already renamed tab"""
        if hasattr(self, 'location_combo_renamed'):
            self.location_combo_renamed.blockSignals(True)
            self.location_combo_renamed.clear()
            self.location_combo_renamed.addItem('Choose Location', '')
            for code, name in self.db['locations'].items():
                display = f"{name} ({code})"
                self.location_combo_renamed.addItem(display, code)
            self.location_combo_renamed.blockSignals(False)
            self.update_record_owners_renamed()

    def open_location_search_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Search Location")
        dialog.setMinimumSize(400, 400)
        layout = QVBoxLayout(dialog)
        search_bar = QLineEdit()
        search_bar.setPlaceholderText("Type to search by name or code...")
        # Add search icon
        from PyQt5.QtWidgets import QStyle
        style = self.style() if hasattr(self, 'style') else QApplication.style()
        search_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        search_bar.addAction(search_icon, QLineEdit.LeadingPosition)
        layout.addWidget(search_bar)
        list_widget = QListWidget()
        layout.addWidget(list_widget)
        # Fill list
        locations = list(self.db['locations'].items())
        def populate_list(filter_text=""):
            list_widget.clear()
            filtered = [(code, name) for code, name in locations if filter_text.lower() in code.lower() or filter_text.lower() in name.lower()]
            for idx, (code, name) in enumerate(filtered, 1):
                list_widget.addItem(f"{idx}. {name} ({code})")
        populate_list()
        search_bar.textChanged.connect(lambda text: populate_list(text))
        # Double-click or select & OK
        def select_location():
            item = list_widget.currentItem()
            if item:
                text = item.text()
                # Extract code from "Name (CODE)"
                code = text.split('(')[-1].replace(')','').strip()
                idx = self.location_combo.findData(code)
                if idx == -1:
                    idx = self.location_combo.findText(text)
                if idx != -1:
                    self.location_combo.setCurrentIndex(idx)
                dialog.accept()
        list_widget.itemDoubleClicked.connect(lambda _: select_location())
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(select_location)
        btns.rejected.connect(dialog.reject)
        layout.addWidget(btns)
        dialog.exec_()

    def update_record_owners(self):
        self.owner_combo.blockSignals(True)
        self.owner_combo.clear()
        self.owner_combo.addItem('Choose Record Owner', '')
        for code, name in self.db['record_owners'].items():
            display = f"{name} ({code})"
            self.owner_combo.addItem(display, code)
        self.owner_combo.blockSignals(False)
        
        # Update record types and books when owner changes
        self.update_record_types()
        self.update_record_books()
    
    def update_record_owners_renamed(self):
        """Update owner combo for already renamed tab"""
        if hasattr(self, 'owner_combo_renamed'):
            self.owner_combo_renamed.blockSignals(True)
            self.owner_combo_renamed.clear()
            self.owner_combo_renamed.addItem('Choose Record Owner', '')
            for code, name in self.db['record_owners'].items():
                display = f"{name} ({code})"
                self.owner_combo_renamed.addItem(display, code)
            self.owner_combo_renamed.blockSignals(False)
            self.update_record_types_renamed()

    def open_owner_search_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Search Record Owner")
        dialog.setMinimumSize(400, 400)
        layout = QVBoxLayout(dialog)
        search_bar = QLineEdit()
        search_bar.setPlaceholderText("Type to search by name or code...")
        # Add search icon
        from PyQt5.QtWidgets import QStyle
        style = self.style() if hasattr(self, 'style') else QApplication.style()
        search_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        search_bar.addAction(search_icon, QLineEdit.LeadingPosition)
        layout.addWidget(search_bar)
        list_widget = QListWidget()
        layout.addWidget(list_widget)
        # Fill list
        owners = list(self.db['record_owners'].items())
        def populate_list(filter_text=""):
            list_widget.clear()
            filtered = [(code, name) for code, name in owners if filter_text.lower() in code.lower() or filter_text.lower() in name.lower()]
            for idx, (code, name) in enumerate(filtered, 1):
                list_widget.addItem(f"{idx}. {name} ({code})")
        populate_list()
        search_bar.textChanged.connect(lambda text: populate_list(text))
        # Double-click or select & OK
        def select_owner():
            item = list_widget.currentItem()
            if item:
                text = item.text()
                # Extract code from "Name (CODE)"
                code = text.split('(')[-1].replace(')','').strip()
                idx = self.owner_combo.findData(code)
                if idx == -1:
                    # fallback: try to select by display text
                    idx = self.owner_combo.findText(text)
                if idx != -1:
                    self.owner_combo.setCurrentIndex(idx)
                dialog.accept()
        list_widget.itemDoubleClicked.connect(lambda _: select_owner())
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(select_owner)
        btns.rejected.connect(dialog.reject)
        layout.addWidget(btns)
        dialog.exec_()

    def update_record_types(self):
        self.type_combo.blockSignals(True)
        self.type_combo.clear()
        self.type_combo.addItem('Choose Record Type', '')
        for code, name in self.db['record_types'].items():
            display = f"{name} ({code})"
            self.type_combo.addItem(display, code)
        self.type_combo.blockSignals(False)
        self.update_book_parts()
    
    def update_record_types_renamed(self):
        """Update type combo for already renamed tab"""
        if hasattr(self, 'type_combo_renamed'):
            self.type_combo_renamed.blockSignals(True)
            self.type_combo_renamed.clear()
            self.type_combo_renamed.addItem('Choose Record Type', '')
            for code, name in self.db['record_types'].items():
                display = f"{name} ({code})"
                self.type_combo_renamed.addItem(display, code)
            self.type_combo_renamed.blockSignals(False)
            self.update_book_parts_renamed()

    def open_type_search_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Search Record Type")
        dialog.setMinimumSize(400, 400)
        layout = QVBoxLayout(dialog)
        search_bar = QLineEdit()
        search_bar.setPlaceholderText("Type to search by name or code...")
        # Add search icon
        from PyQt5.QtWidgets import QStyle
        style = self.style() if hasattr(self, 'style') else QApplication.style()
        search_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        search_bar.addAction(search_icon, QLineEdit.LeadingPosition)
        layout.addWidget(search_bar)
        list_widget = QListWidget()
        layout.addWidget(list_widget)
        # Fill list
        types = list(self.db['record_types'].items())
        def populate_list(filter_text=""):
            list_widget.clear()
            filtered = [(code, name) for code, name in types if filter_text.lower() in code.lower() or filter_text.lower() in name.lower()]
            for idx, (code, name) in enumerate(filtered, 1):
                list_widget.addItem(f"{idx}. {name} ({code})")
        populate_list()
        search_bar.textChanged.connect(lambda text: populate_list(text))
        # Double-click or select & OK
        def select_type():
            item = list_widget.currentItem()
            if item:
                text = item.text()
                # Extract code from "Name (CODE)"
                code = text.split('(')[-1].replace(')','').strip()
                idx = self.type_combo.findData(code)
                if idx == -1:
                    idx = self.type_combo.findText(text)
                if idx != -1:
                    self.type_combo.setCurrentIndex(idx)
                dialog.accept()
        list_widget.itemDoubleClicked.connect(lambda _: select_type())
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(select_type)
        btns.rejected.connect(dialog.reject)
        layout.addWidget(btns)
        dialog.exec_()

    def open_book_part_search_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Search Book Part")
        dialog.setMinimumSize(400, 400)
        layout = QVBoxLayout(dialog)
        search_bar = QLineEdit()
        search_bar.setPlaceholderText("Type to search by name or code...")
        # Add search icon
        from PyQt5.QtWidgets import QStyle
        style = self.style() if hasattr(self, 'style') else QApplication.style()
        search_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        search_bar.addAction(search_icon, QLineEdit.LeadingPosition)
        layout.addWidget(search_bar)
        list_widget = QListWidget()
        layout.addWidget(list_widget)
        # Fill list
        book_parts = list(self.db.get('book_parts', {}).items())
        def populate_list(filter_text=""):
            list_widget.clear()
            filtered = [(code, name) for code, name in book_parts if filter_text.lower() in code.lower() or filter_text.lower() in name.lower()]
            for idx, (code, name) in enumerate(filtered, 1):
                list_widget.addItem(f"{idx}. {name} ({code})")
        populate_list()
        search_bar.textChanged.connect(lambda text: populate_list(text))
        # Double-click or select & OK
        def select_book_part():
            item = list_widget.currentItem()
            if item:
                text = item.text()
                # Extract code from "Name (CODE)"
                code = text.split('(')[-1].replace(')','').strip()
                idx = self.book_part_combo.findData(code)
                if idx == -1:
                    idx = self.book_part_combo.findText(text)
                if idx != -1:
                    self.book_part_combo.setCurrentIndex(idx)
                dialog.accept()
        list_widget.itemDoubleClicked.connect(lambda _: select_book_part())
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(select_book_part)
        btns.rejected.connect(dialog.reject)
        layout.addWidget(btns)
        dialog.exec_()

    def open_source_search_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Search Source")
        dialog.setMinimumSize(400, 400)
        layout = QVBoxLayout(dialog)
        search_bar = QLineEdit()
        search_bar.setPlaceholderText("Type to search by name or code...")
        # Add search icon
        from PyQt5.QtWidgets import QStyle
        style = self.style() if hasattr(self, 'style') else QApplication.style()
        search_icon = style.standardIcon(QStyle.SP_FileDialogContentsView)
        search_bar.addAction(search_icon, QLineEdit.LeadingPosition)
        layout.addWidget(search_bar)
        list_widget = QListWidget()
        layout.addWidget(list_widget)
        # Fill list
        sources = list(self.db['sources'].items())
        def populate_list(filter_text=""):
            list_widget.clear()
            filtered = [(code, name) for code, name in sources if filter_text.lower() in code.lower() or filter_text.lower() in name.lower()]
            for idx, (code, name) in enumerate(filtered, 1):
                list_widget.addItem(f"{idx}. {name} ({code})")
        populate_list()
        search_bar.textChanged.connect(lambda text: populate_list(text))
        # Double-click or select & OK
        def select_source():
            item = list_widget.currentItem()
            if item:
                text = item.text()
                # Extract code from "Name (CODE)"
                code = text.split('(')[-1].replace(')','').strip()
                idx = self.source_combo.findData(code)
                if idx == -1:
                    idx = self.source_combo.findText(text)
                if idx != -1:
                    self.source_combo.setCurrentIndex(idx)
                dialog.accept()
        list_widget.itemDoubleClicked.connect(lambda _: select_source())
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(select_source)
        btns.rejected.connect(dialog.reject)
        layout.addWidget(btns)
        dialog.exec_()

    def update_book_parts(self):
        self.book_part_combo.clear()
        self.book_part_combo.addItem('Choose Book Part', '')
        for code, name in self.db.get('book_parts', {}).items():
            display = f"{name} ({code})"
            self.book_part_combo.addItem(display, code)
    
    def update_book_parts_renamed(self):
        """Update book part combo for already renamed tab"""
        if hasattr(self, 'book_part_combo_renamed'):
            self.book_part_combo_renamed.clear()
            self.book_part_combo_renamed.addItem('Choose Book Part', '')
            for code, name in self.db.get('book_parts', {}).items():
                display = f"{name} ({code})"
                self.book_part_combo_renamed.addItem(display, code)

    def quick_add(self, entity_type: str):
        """Quick add dialog for adding new items"""
        if not self.api_client:
            QMessageBox.warning(self, "API Error", "API client not available. Cannot add items.")
            return
        
        dialog = QuickAddDialog(self, entity_type, self.api_client)
        if dialog.exec_() == QDialog.Accepted:
            code, name = dialog.get_result()
            # Reload data from API
            self.load_db()
            
            # Select the newly added item in the appropriate dropdown
            combo_map = {
                'sources': self.source_combo,
                'locations': self.location_combo,
                'record_owners': self.owner_combo,
                'record_types': self.type_combo,
                'book_parts': self.book_part_combo
            }
            
            combo = combo_map.get(entity_type)
            if combo:
                # Find and select the new item
                idx = combo.findData(code)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
                else:
                    # Try by text if not found by data
                    for i in range(combo.count()):
                        if code in combo.itemText(i):
                            combo.setCurrentIndex(i)
                            break
    
    # Removed update_record_code() - users now manually enter record codes

    def validate_record_code(self):
        # Call this before processing files to ensure no duplicate codes
        owner_id = self.owner_combo.currentData()
        type_code = self.type_combo.currentData()
        record_name = self.record_book_combo.currentText().strip()
        if not owner_id or not type_code or not record_name:
            return True  # Let other validation handle empty fields
        key = f"{owner_id}_{type_code}"
        if 'record_codes' not in self.db:
            self.db['record_codes'] = {}
        if key not in self.db['record_codes'] or not isinstance(self.db['record_codes'][key], dict):
            self.db['record_codes'][key] = {}
        code_map = self.db['record_codes'][key]
        # Check if code is used for another record name
        for name, val in code_map.items():
            if name != record_name and val == code:
                QMessageBox.warning(self, "Duplicate Record Code", f"The code {code} is already assigned to '{name}'. Please choose a different code.")
                return False
        return True

    def browse_source(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Source Folder")
        if folder:
            self.source_edit.setText(folder)
            # Update record info dropdowns when source is selected
            self.update_record_info_dropdowns()

    def browse_destination(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Destination Folder")
        if folder:
            self.dest_edit.setText(folder)


    
    def setup_log_area(self, layout):
        group = QGroupBox("Log")
        group.setStyleSheet("""
            QGroupBox {
                border: 1.5px solid #b4bcd0;
                border-radius: 12px;
                margin-top: 10px;
                background-color: #f5f7fa;
                padding: 8px 8px 8px 8px;
                font-weight: bold;
                font-size: 15px;
            }
        """)
        log_layout = QVBoxLayout()
        log_layout.setSpacing(10)
        log_layout.setContentsMargins(12, 8, 12, 8)
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setFixedHeight(60)
        # Standard Windows style applied globally
        self.log_area.setFont(QFont('Consolas', 9))  # Standard monospace font
        log_layout.addWidget(self.log_area)
        # Progress bar for loading/processing
        from PyQt5.QtWidgets import QProgressBar
        self.progress_bar = QProgressBar()
        from PyQt5.QtCore import Qt
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setVisible(False)
        self.progress_bar.setAlignment(Qt.AlignCenter)
        self.progress_bar.setFormat('%p%')
        # Standard Windows style applied globally
        log_layout.addWidget(self.progress_bar)
        group.setLayout(log_layout)
        layout.addWidget(group, 1)
    
    def show_management_window(self, db_type):
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Manage {db_type.replace('_', ' ').title()}")
        dialog.setMinimumSize(400, 500)
        
        layout = QVBoxLayout(dialog)
        
        # Optional search bar for record owners
        search_bar = None
        if db_type == 'record_owners':
            search_bar = QLineEdit()
            search_bar.setPlaceholderText("Search Record Owner...")
            # Add search bar BEFORE list widget
            layout.addWidget(search_bar)
        # List widget
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        
        # For search to work, always cache all items for record owners
        self._all_items = []
        
        # Form for adding/editing
        form = QFormLayout()
        
        self.code_edit = QLineEdit()
        self.name_edit = QLineEdit()
        
        form.addRow("Code:", self.code_edit)
        form.addRow("Name:", self.name_edit)
        
        layout.addLayout(form)
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        add_btn = QPushButton("Add/Update")
        add_btn.clicked.connect(lambda: self.save_item(db_type))
        
        delete_btn = QPushButton("Delete")
        delete_btn.clicked.connect(lambda: self.delete_item(db_type))
        
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(delete_btn)
        
        layout.addLayout(btn_layout)
        
        # Save original load_items to restore later
        orig_load_items = self.load_items
        self.load_items(db_type)
        
        # Connect selection changed
        self.list_widget.itemSelectionChanged.connect(self.on_item_selected)
        
        # Add search functionality for record owners
        if db_type == 'record_owners' and search_bar:
            def filter_items():
                text = search_bar.text().lower()
                self.list_widget.clear()
                for code, name in self._all_items:
                    if text in code.lower() or text in name.lower():
                        self.list_widget.addItem(f"{code}: {name}")
            def load_items_with_cache(db_type):
                self.list_widget.clear()
                self._all_items = list(self.db[db_type].items())
                for code, name in self._all_items:
                    self.list_widget.addItem(f"{code}: {name}")
            search_bar.textChanged.connect(filter_items)
            # Override load_items for this dialog only
            self.load_items = load_items_with_cache
            self.load_items(db_type)
        
        dialog.exec_()
        # Restore original load_items after dialog closes
        self.load_items = orig_load_items
    
    def load_items(self, db_type):
        """Load items - no longer used (kept for backward compatibility)"""
        pass
    
    def on_item_selected(self):
        selected = self.list_widget.currentItem()
        if selected:
            code, name = selected.text().split(":", 1)
            self.code_edit.setText(code.strip())
            self.name_edit.setText(name.strip())
    
    def save_item(self, db_type):
        code = self.code_edit.text().strip()
        name = self.name_edit.text().strip()
        
        if not code or not name:
            QMessageBox.warning(self, "Error", "Both code and name are required")
            return
        
        self.db[db_type][code] = name
        self.save_db()
        self.load_items(db_type)
        self.code_edit.clear()
        self.name_edit.clear()
        self.update_record_info_dropdowns()
    
    def delete_item(self, db_type):
        selected = self.list_widget.currentItem()
        if not selected:
            QMessageBox.warning(self, "Error", "Please select an item to delete")
            return
            
        item = selected.text()
        code = item.split(":")[0].strip()
        
        reply = QMessageBox.question(
            self, 
            'Confirm Delete', 
            f'Delete {item}?',
            QMessageBox.Yes | QMessageBox.No, 
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.db[db_type].pop(code, None)
            self.save_db()
            self.load_items(db_type)
            self.update_record_info_dropdowns()
    
    def configure_renaming_fields(self):
        """Open a dialog to configure which fields to include in the renaming"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Configure Renaming Fields")
        dialog.setMinimumSize(400, 400)
        
        layout = QVBoxLayout(dialog)
        
        # Available fields
        available_fields = [
            ('sources', 'Source'),
            ('locations', 'Location'),
            ('record_owners', 'Record Owner'),
            ('record_types', 'Record Type'),
            ('record_name', 'Record Name'),
            ('record_type_code', 'Type Code')
        ]
        
        # Current fields
        current_fields = [f[0] for f in self.renaming_fields]
        
        # Create list widget
        list_widget = QListWidget()
        
        # Add checkboxes for each field
        for field_id, field_name in available_fields:
            item = QListWidgetItem(field_name)
            item.setData(Qt.ItemDataRole.UserRole, field_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if field_id in current_fields else Qt.CheckState.Unchecked)
            list_widget.addItem(item)
        
        # Add move up/down buttons
        btn_up = QPushButton("Move Up")
        btn_down = QPushButton("Move Down")
        
        def move_item(direction):
            current_row = list_widget.currentRow()
            if current_row >= 0:
                new_row = current_row + direction
                if 0 <= new_row < list_widget.count():
                    item = list_widget.takeItem(current_row)
                    list_widget.insertItem(new_row, item)
                    list_widget.setCurrentRow(new_row)
        
        btn_up.clicked.connect(lambda: move_item(-1))
        btn_down.clicked.connect(lambda: move_item(1))
        
        # Button layout
        btn_layout = QHBoxLayout()
        btn_layout.addWidget(btn_up)
        btn_layout.addWidget(btn_down)
        
        # Dialog buttons
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        
        # Add widgets to layout
        layout.addWidget(QLabel("Select and order fields to include in the renaming:"))
        layout.addWidget(list_widget)
        layout.addLayout(btn_layout)
        layout.addWidget(button_box)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Save the new field order and selection
            self.renaming_fields = []
            for i in range(list_widget.count()):
                item = list_widget.item(i)
                if item.checkState() == Qt.CheckState.Checked:
                    field_id = item.data(Qt.ItemDataRole.UserRole)
                    field_name = next(name for id, name in available_fields if id == field_id)
                    self.renaming_fields.append((field_id, field_name))
            
            # Save to config
            self.save_config()
    
    def process_files(self):
        """Process files: rename (if new files mode) and upload to S3, optionally mark in DB"""
        # Show progress bar
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.progress_bar.setFormat('%p%')
        
        # Get mode (new files or already renamed) from tab index
        is_new_files_mode = (self.tab_widget.currentIndex() == 0)
        
        if is_new_files_mode:
            source = self.source_edit.text()
            dest = self.dest_edit.text()
            record_name = self.record_book_combo.currentText().strip()
            source_code = self.source_combo.currentData() or ''
            location_code = self.location_combo.currentData() or ''
            owner_code = self.owner_combo.currentData() or ''
            type_code = self.type_combo.currentData() or ''
            book_part = self.book_part_combo.currentData() or ''
            
            # Get record code from selected book
            book_id = self.record_book_combo.currentData()
            if book_id and book_id in self.current_owner_books:
                record_code = self.current_owner_books[book_id]['code']
            else:
                record_code = ''
        else:
            source = self.source_edit_renamed.text()
            dest = ""  # No destination for already renamed files
            record_name = ""  # Not needed for already renamed files
            source_code = self.source_combo_renamed.currentData() or ''
            location_code = self.location_combo_renamed.currentData() or ''
            owner_code = self.owner_combo_renamed.currentData() or ''
            type_code = self.type_combo_renamed.currentData() or ''
            book_part = self.book_part_combo_renamed.currentData() or ''
            record_code = ""  # Not needed for already renamed files

        # Validate required fields
        if is_new_files_mode:
            if not all([source, dest, record_name, source_code, location_code, owner_code, type_code, book_part, record_code]):
                QMessageBox.warning(self, "Missing Fields", "Please fill all required fields.")
                self.progress_bar.setVisible(False)
                return
        else:
            # Already renamed mode - only need source and dropdowns for S3 path
            if not all([source, source_code, location_code, owner_code, type_code, book_part]):
                QMessageBox.warning(self, "Missing Fields", "Please select source folder and all dropdowns for S3 path.")
                self.progress_bar.setVisible(False)
                return

        # Validate record_code format and prevent '000' (only for new files mode)
        if is_new_files_mode:
            if not record_code:
                QMessageBox.warning(self, "Missing Record Code", "Please enter a record code.")
                self.progress_bar.setVisible(False)
                return
            # Ensure record code is properly formatted (3 digits, zero-padded)
            record_code = record_code.strip().zfill(3)
            # Validate it's not '000'
            if record_code == '000':
                QMessageBox.warning(self, "Invalid Record Code", "Record code cannot be '000'. Please enter a valid code (001-999).")
                self.progress_bar.setVisible(False)
                return
            # Validate format (must be numeric and 3 digits max)
            if not record_code.isdigit():
                QMessageBox.warning(self, "Invalid Record Code", "Record code must be numeric (e.g., 001, 002, 003).")
                self.progress_bar.setVisible(False)
                return
            if len(record_code) > 3:
                QMessageBox.warning(self, "Invalid Record Code", "Record code must be 3 digits or less (will be padded to 3 digits).")
                self.progress_bar.setVisible(False)
                return
        
        # Map record type name to code for {RECORD_TYPE_CODE}
        type_map = {
            "Record": "RE",
            "Cover": "CO",
            "Index/Suchi": "IN"
        }
        record_type_name = self.db['record_types'].get(type_code, '')
        record_type_code = type_map.get(record_type_name, type_code)

        # Validate record code uniqueness before processing (only for new files mode)
        if is_new_files_mode and not self.validate_record_code():
            self.progress_bar.setVisible(False)
            return

        # Count total files to process for progress bar
        total_files = 0
        for root, _, files in os.walk(source):
            for file in files:
                if file.lower().endswith(('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.pdf')):
                    total_files += 1
        
        if total_files == 0:
            QMessageBox.information(self, "No Files", "No image files found in the source directory.")
            self.progress_bar.setVisible(False)
            return

        processed = 0
        skipped = 0
        error_files = []
        csv_rows = []
        processed_files = 0
        
        # S3 key prefix: {SOURCE_CODE}/{LOCATION_CODE}/{OWNER_CODE}/{TYPE_CODE}/{BOOK_PART}/
        s3_key_prefix = f"{source_code}/{location_code}/{owner_code}/{type_code}/{book_part}"
        
        for root, _, files in os.walk(source):
            for file in files:
                if file.lower().endswith(('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.pdf')):
                    original_filename = file
                    current_file_path = os.path.join(root, file)
                    new_filename = ""
                    
                    if is_new_files_mode:
                        # New Files Mode: Rename locally first, then upload to S3
                        # Extract the last number before extension
                        name_wo_ext = os.path.splitext(file)[0]
                        import re
                        last_num = None
                        # 1. Try to extract number in parentheses at the end: e.g. _(013)
                        paren_match = re.search(r'_\((\d+)\)$', name_wo_ext)
                        if paren_match:
                            last_num = paren_match.group(1).lstrip('0') or '0'
                            last_num = last_num.zfill(5)
                        else:
                            # 2. Otherwise, extract the last group of digits, remove leading zeros, pad to 5
                            found = re.findall(r'(\d+)(?!.*\d)', name_wo_ext)
                            if found:
                                num = found[-1].lstrip('0') or '0'
                                last_num = num.zfill(5)
                        
                        if not last_num:
                            error_files.append(file)
                            processed_files += 1
                            if total_files > 0:
                                self.progress_bar.setValue(int(processed_files * 100 / total_files))
                                QApplication.processEvents()
                            continue
                        
                        ext = os.path.splitext(file)[1].lower()
                        new_filename = f"{source_code}_{location_code}_{owner_code}_{record_type_code}_{record_code}_{book_part}_{last_num}{ext}"
                        
                        # Rename file locally first
                        rel_path = os.path.relpath(root, source)
                        dest_path = os.path.join(dest, rel_path)
                        os.makedirs(dest_path, exist_ok=True)
                        dest_file = os.path.join(dest_path, new_filename)
                        
                        if os.path.exists(dest_file):
                            self.log_message(f"Skipped (exists locally): {file} -> {new_filename}")
                            skipped += 1
                        else:
                            shutil.copy2(current_file_path, dest_file)
                            self.log_message(f"Renamed locally: {file} -> {new_filename}")
                            processed += 1
                        
                        # Use renamed file for S3 upload
                        file_to_upload = dest_file
                    else:
                        # Already Renamed Files Mode: Upload directly to S3
                        new_filename = original_filename
                        file_to_upload = current_file_path
                    
                    # Upload to S3
                    s3_object_key = f"{s3_key_prefix}/{new_filename}"
                    
                    if self.s3_client:
                        try:
                            self.log_message(f"Uploading to S3: {new_filename}...")
                            self.s3_client.upload_file(file_to_upload, s3_object_key)
                            self.log_message(f"✓ Successfully uploaded {new_filename} to S3")
                            
                            # Mark in DB if checkbox is checked
                            if self.db_mark_checkbox.isChecked() and self.api_client and is_new_files_mode:
                                try:
                                    self.api_client.mark_record_in_db(owner_code, type_code, record_name, record_code)
                                    self.log_message(f"✓ Marked {record_name} in database")
                                except Exception as e:
                                    self.log_message(f"⚠ Failed to mark in DB: {str(e)}")
                            
                            # Add to CSV rows
                            csv_rows.append((original_filename, new_filename))
                            
                        except Exception as e:
                            self.log_message(f"✗ Failed to upload {new_filename} to S3: {str(e)}")
                            skipped += 1
                            error_files.append(f"{file} (S3 upload failed)")
                    else:
                        self.log_message(f"⚠ S3 client not available. Skipping upload for {new_filename}")
                        skipped += 1
                    
                    # Update progress bar
                    processed_files += 1
                    if total_files > 0:
                        percent = int(processed_files * 100 / total_files)
                        self.progress_bar.setValue(percent)
                        QApplication.processEvents()

        # Write/append CSV to the second last folder of destination path (only for new files mode)
        if is_new_files_mode and csv_rows and dest:
            import csv
            dest_path_obj = Path(dest)
            if len(dest_path_obj.parts) >= 2:
                second_last_folder = dest_path_obj.parts[-2]
                parent_of_dest = dest_path_obj.parent
                csv_filename = f"{second_last_folder}.csv"
                csv_file_path = parent_of_dest / csv_filename
                # Append rows, but keep header only once if file exists and is properly formatted
                write_header = not csv_file_path.exists()
                # If file exists, check if it has the correct header
                if csv_file_path.exists():
                    try:
                        with open(csv_file_path, 'r', newline='', encoding='utf-8') as f:
                            reader = csv.reader(f)
                            first_row = next(reader, None)
                            if first_row != ["Old Image Name", "New Image Name"]:
                                write_header = True
                    except Exception:
                        write_header = True
                with open(csv_file_path, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    if write_header:
                        writer.writerow(["Old Image Name", "New Image Name"])
                    for row in csv_rows:
                        writer.writerow(row)

        # Hide progress bar after processing
        self.progress_bar.setVisible(False)

        msg = f"Processing complete!\nProcessed: {processed}\nSkipped: {skipped}"
        if self.s3_client:
            msg += f"\nUploaded to S3: {processed}"

        if error_files:
            msg += f"\nFiles with issues: {', '.join(error_files[:5])}"
            if len(error_files) > 5:
                msg += f" ...and {len(error_files)-5} more."
            QMessageBox.warning(self, "Processing Complete", msg)
        else:
            QMessageBox.information(self, "Complete", msg)

    
    def log_message(self, message):
        """Log message to console (log area has been removed from UI)"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] {message}")

    def show_record_codes_dialog(self):
        """Show a dialog with all record codes organized by record owner with edit/delete functionality"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Record Codes Management")
        dialog.setMinimumSize(900, 600)
        
        layout = QVBoxLayout(dialog)
        
        # Search bar
        search_layout = QHBoxLayout()
        search_bar = QLineEdit()
        search_bar.setPlaceholderText("Search by owner, type, name, or code...")
        search_icon = self.style().standardIcon(QStyle.SP_FileDialogContentsView)
        search_bar.addAction(search_icon, QLineEdit.LeadingPosition)
        
        # Add search bar to layout
        search_layout.addWidget(search_bar)
        layout.addLayout(search_layout)
        
        # Create table widget with better styling
        table = QTableWidget()
        table.setColumnCount(5)  # Owner, Type, Name, Code, Actions
        table.setHorizontalHeaderLabels(["Record Owner", "Record Type", "Record Name", "Code", "Actions"])
        
        # Configure header
        header = table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignLeft)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Owner
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Type
        header.setSectionResizeMode(2, QHeaderView.Stretch)           # Name (takes remaining space)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Code
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Actions
        
        # Set row height
        table.verticalHeader().setDefaultSectionSize(36)
        table.verticalHeader().setVisible(False)
        
        # Enable sorting and selection
        table.setSortingEnabled(True)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        
        # Styling
        table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                gridline-color: #f0f0f0;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #f8f9fa;
                padding: 8px;
                border: none;
                border-right: 1px solid #e0e0e0;
                font-weight: bold;
                color: #333333;
            }
            QTableWidget::item {
                padding: 4px 8px;
                border-bottom: 1px solid #f0f0f0;
            }
            QTableWidget::item:selected {
                background-color: #e3f2fd;
                color: #000000;
            }
        """)
        
        # Set alternating row colors
        table.setAlternatingRowColors(True)
        table.setStyleSheet(table.styleSheet() + """
            QTableWidget {
                alternate-background-color: #f8f9fa;
            }
        """)
        
        # Store row data for editing
        row_data = []
        
        def edit_record(row):
            # Get current data
            owner_item = table.item(row, 0)
            type_item = table.item(row, 1)
            name_item = table.item(row, 2)
            code_item = table.item(row, 3)
            
            # Get owner_id from the owner text (which is in format "Name (ID)")
            owner_text = owner_item.text()
            owner_id = owner_text[owner_text.rfind('(')+1:-1]
            
            # Get record type ID
            type_text = type_item.text()
            type_id = type_text[type_text.rfind('(')+1:-1] if '(' in type_text else ''
            
            # Create edit dialog
            edit_dialog = QDialog(dialog)
            edit_dialog.setWindowTitle("Edit Record")
            edit_layout = QFormLayout(edit_dialog)
            
            # Record name
            name_edit = QLineEdit(name_item.text())
            edit_layout.addRow("Record Name:", name_edit)
            
            # Code
            code_edit = QLineEdit(code_item.text())
            edit_layout.addRow("Code:", code_edit)
            
            # Buttons
            btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            btn_box.accepted.connect(edit_dialog.accept)
            btn_box.rejected.connect(edit_dialog.reject)
            edit_layout.addRow(btn_box)
            
            if edit_dialog.exec_() == QDialog.Accepted:
                new_name = name_edit.text().strip()
                new_code = code_edit.text().strip()
                
                if new_name and new_code:
                    # Update the table
                    name_item.setText(new_name)
                    code_item.setText(new_code)
                    
                    # Update the database
                    key = f"{owner_id}_{type_id}"
                    if key in self.db['record_codes'] and name_item.data(Qt.UserRole + 1) in self.db['record_codes'][key]:
                        # Remove old entry if name changed
                        if name_item.data(Qt.UserRole + 1) != new_name:
                            del self.db['record_codes'][key][name_item.data(Qt.UserRole + 1)]
                        # Add/update with new data
                        self.db['record_codes'][key][new_name] = new_code
                        name_item.setData(Qt.UserRole + 1, new_name)  # Update stored name
                        self.save_db()
        
        def delete_record(row):
            owner_item = table.item(row, 0)
            name_item = table.item(row, 2)
            
            # Get owner_id from the owner text (which is in format "Name (ID)")
            owner_text = owner_item.text()
            owner_id = owner_text[owner_text.rfind('(')+1:-1]
            
            # Get record type ID
            type_item = table.item(row, 1)
            type_text = type_item.text()
            type_id = type_text[type_text.rfind('(')+1:-1] if '(' in type_text else ''
            
            # Confirm deletion
            reply = QMessageBox.question(
                dialog, 
                'Confirm Deletion', 
                f'Are you sure you want to delete this record?\n\nRecord: {name_item.text()}\nOwner: {owner_text}\nCode: {table.item(row, 3).text()}',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                # Remove from database
                key = f"{owner_id}_{type_id}"
                if key in self.db['record_codes'] and name_item.data(Qt.UserRole + 1) in self.db['record_codes'][key]:
                    del self.db['record_codes'][key][name_item.data(Qt.UserRole + 1)]
                    # Remove the key if no more records for this owner+type
                    if not self.db['record_codes'][key]:
                        del self.db['record_codes'][key]
                    self.save_db()
                    # Refresh the table
                    populate_table()
        
        # Populate table with record codes
        def populate_table():
            table.setRowCount(0)
            row_data.clear()
            
            filter_text = search_bar.text().lower()
            
            # Get all record owners
            for owner_id, owner_name in sorted(self.db['record_owners'].items(), key=lambda x: x[1].lower()):
                    
                # Get record types for this owner
                for type_id, type_name in self.db['record_types'].items():
                    key = f"{owner_id}_{type_id}"
                    if key in self.db['record_codes']:
                        record_data = self.db['record_codes'][key]
                        # Handle both string and dictionary formats
                        if isinstance(record_data, str):
                            # For backward compatibility with old format
                            record_items = [('', record_data)]
                        else:
                            # New format with record names as keys
                            record_items = record_data.items()
                            
                        for record_name, code in record_items:
                            # Ensure code is string
                            code = str(code)
                            # Apply filter
                            if (filter_text in owner_name.lower() or 
                                filter_text in type_name.lower() or
                                filter_text in record_name.lower() or 
                                filter_text in code.lower()):
                                
                                row = table.rowCount()
                                table.insertRow(row)
                                
                                # Store the original record name for editing
                                table.setItem(row, 0, QTableWidgetItem(f"{owner_name} ({owner_id})"))
                                table.setItem(row, 1, QTableWidgetItem(f"{type_name} ({type_id})"))
                                
                                name_item = QTableWidgetItem(record_name or "(No name)")
                                name_item.setData(Qt.UserRole + 1, record_name)  # Store original name for editing
                                table.setItem(row, 2, name_item)
                                
                                code_item = QTableWidgetItem(code)
                                table.setItem(row, 3, code_item)
                                
                                # Action buttons with better styling
                                btn_widget = QWidget()
                                btn_layout = QHBoxLayout(btn_widget)
                                btn_layout.setContentsMargins(5, 2, 5, 2)
                                btn_layout.setSpacing(6)
                                
                                # Edit button
                                edit_btn = QPushButton("Edit")
                                edit_btn.setFixedSize(60, 26)
                                edit_btn.setStyleSheet("""
                                    QPushButton {
                                        background-color: #4a90e2;
                                        color: white;
                                        border: none;
                                        border-radius: 4px;
                                        padding: 2px 8px;
                                        font-size: 11px;
                                    }
                                    QPushButton:hover {
                                        background-color: #3a7bc8;
                                    }
                                    QPushButton:pressed {
                                        background-color: #2c6cb0;
                                    }
                                """)
                                edit_btn.clicked.connect(lambda _, r=row: edit_record(r))
                                
                                # Delete button
                                delete_btn = QPushButton("Delete")
                                delete_btn.setFixedSize(60, 26)
                                delete_btn.setStyleSheet("""
                                    QPushButton {
                                        background-color: #ff6b6b;
                                        color: white;
                                        border: none;
                                        border-radius: 4px;
                                        padding: 2px 8px;
                                        font-size: 11px;
                                    }
                                    QPushButton:hover {
                                        background-color: #e05a5a;
                                    }
                                    QPushButton:pressed {
                                        background-color: #c74a4a;
                                    }
                                """)
                                delete_btn.clicked.connect(lambda _, r=row: delete_record(r))
                                
                                btn_layout.addWidget(edit_btn)
                                btn_layout.addWidget(delete_btn)
                                btn_layout.setAlignment(Qt.AlignCenter)
                                
                                table.setCellWidget(row, 4, btn_widget)
                                
                                # Store row data
                                row_data.append({
                                    'owner_id': owner_id,
                                    'type_id': type_id,
                                    'record_name': record_name,
                                    'code': code
                                })
        
        # Connect search bar
        search_bar.textChanged.connect(populate_table)
        
        # Add table to layout
        layout.addWidget(table)
        
        # Add buttons layout with better styling
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(0, 10, 0, 0)
        buttons_layout.setSpacing(10)
        
        # Refresh button with icon
        refresh_btn = QPushButton("Refresh")
        refresh_icon = self.style().standardIcon(QStyle.SP_BrowserReload)
        refresh_btn.setIcon(refresh_icon)
        refresh_btn.setStyleSheet("""
            QPushButton {
                padding: 6px 12px;
                background-color: #f8f9fa;
                border: 1px solid #ced4da;
                border-radius: 4px;
                min-width: 90px;
            }
            QPushButton:hover {
                background-color: #e2e6ea;
            }
            QPushButton:pressed {
                background-color: #d6dbe0;
            }
        """)
        refresh_btn.clicked.connect(populate_table)
        
        # Close button with icon
        close_btn = QPushButton("Close")
        close_icon = self.style().standardIcon(QStyle.SP_DialogCloseButton)
        close_btn.setIcon(close_icon)
        close_btn.setStyleSheet("""
            QPushButton {
                padding: 6px 12px;
                background-color: #6c757d;
                color: white;
                border: none;
                border-radius: 4px;
                min-width: 90px;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
            QPushButton:pressed {
                background-color: #4e555b;
            }
        """)
        close_btn.clicked.connect(dialog.accept)
        
        buttons_layout.addStretch()
        buttons_layout.addWidget(refresh_btn)
        buttons_layout.addWidget(close_btn)
        
        layout.addLayout(buttons_layout)
        
        # Set dialog styles
        dialog.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
            }
            QLineEdit {
                padding: 8px;
                border: 1px solid #ced4da;
                border-radius: 4px;
                font-size: 13px;
                min-width: 300px;
            }
            QLineEdit:focus {
                border: 1px solid #80bdff;
                outline: none;
            }
        """)
        
        # Initial population
        populate_table()
        
        # Show dialog
        dialog.exec_()
    
    def load_db(self):
        """Load data from MySQL via API"""
        if not self.api_client:
            QMessageBox.warning(self, "API Error", "API client not available. Cannot load data.")
            return
        
        try:
            # Load data from API
            self.db['sources'] = self.api_client.get_sources_dict()
            self.db['locations'] = self.api_client.get_locations_dict()
            self.db['record_owners'] = self.api_client.get_record_owners_dict()
            self.db['record_types'] = self.api_client.get_record_types_dict()
            self.db['book_parts'] = self.api_client.get_book_parts_dict()
            
            # Record codes are loaded on-demand, not all at once
            self.db['record_codes'] = {}
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load data from API: {e}")
            # Keep existing data if available
        
        self.update_record_info_dropdowns()
    
    def save_db(self):
        """No longer needed - data is saved directly to MySQL via API"""
        # This function is kept for backward compatibility but does nothing
        # All saves happen directly to MySQL through API calls
        pass

    def export_data(self):
        from PyQt5.QtWidgets import QInputDialog, QFileDialog, QMessageBox
        formats = ["JSON", "XLSX"]
        fmt, ok = QInputDialog.getItem(self, "Export Format", "Choose export format:", formats, 0, False)
        if not ok:
            return
        if fmt == "JSON":
            path, _ = QFileDialog.getSaveFileName(self, "Export as JSON", "db_export.json", "JSON Files (*.json)")
            if not path:
                return
            try:
                with open(path, 'w') as f:
                    json.dump(self.db, f, indent=2)
                QMessageBox.information(self, "Export", f"Exported data as JSON to {path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", str(e))
        else:
            try:
                import openpyxl
                from openpyxl import Workbook
            except ImportError:
                QMessageBox.critical(self, "Missing Dependency", "openpyxl is required for XLSX export. Please install it with pip install openpyxl.")
                return
            path, _ = QFileDialog.getSaveFileName(self, "Export as XLSX", "db_export.xlsx", "Excel Files (*.xlsx)")
            if not path:
                return
            wb = Workbook()
            for key in ['sources','locations','record_owners','record_types','book_parts','record_codes']:
                ws = wb.create_sheet(title=key)
                if key != 'record_codes':
                    ws.append(["Code", "Name"])
                    for k, v in self.db.get(key, {}).items():
                        ws.append([k, v])
                else:
                    ws.append(["Owner_Type", "Record Name", "Code"])
                    for owner_type, val in self.db.get('record_codes', {}).items():
                        if isinstance(val, dict):
                            for record_name, code in val.items():
                                ws.append([owner_type, record_name, code])
                        else:
                            ws.append([owner_type, "", val])
            # Remove the default sheet if empty
            if 'Sheet' in wb.sheetnames and not wb['Sheet'].max_row:
                wb.remove(wb['Sheet'])
            try:
                wb.save(path)
                QMessageBox.information(self, "Export", f"Exported data as XLSX to {path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", str(e))

    def import_data(self):
        from PyQt5.QtWidgets import QInputDialog, QFileDialog, QMessageBox
        formats = ["JSON", "XLSX"]
        fmt, ok = QInputDialog.getItem(self, "Import Format", "Choose import format:", formats, 0, False)
        if not ok:
            return
        if fmt == "JSON":
            path, _ = QFileDialog.getOpenFileName(self, "Import from JSON", "", "JSON Files (*.json)")
            if not path:
                return
            try:
                with open(path, 'r') as f:
                    db = json.load(f)
                # Ensure all keys exist
                for key in ['sources','locations','record_owners','record_types','book_parts','record_codes']:
                    if key not in db:
                        db[key] = {}
                self.db = db
                self.save_db()
                self.update_record_info_dropdowns()
                QMessageBox.information(self, "Import", f"Imported data from JSON {path}")
            except Exception as e:
                QMessageBox.critical(self, "Import Error", str(e))
        else:
            try:
                import openpyxl
            except ImportError:
                QMessageBox.critical(self, "Missing Dependency", "openpyxl is required for XLSX import. Please install it with pip install openpyxl.")
                return
            path, _ = QFileDialog.getOpenFileName(self, "Import from XLSX", "", "Excel Files (*.xlsx)")
            if not path:
                return
            try:
                wb = openpyxl.load_workbook(path)
                db = {k:{} for k in ['sources','locations','record_owners','record_types','book_parts','record_codes']}
                for key in db:
                    if key in wb.sheetnames:
                        ws = wb[key]
                        rows = list(ws.iter_rows(values_only=True))
                        if not rows or len(rows)<2:
                            continue
                        for row in rows[1:]:
                            if row[0] is not None:
                                db[key][str(row[0])] = row[1] if row[1] is not None else ''
                self.db = db
                self.save_db()
                self.update_record_info_dropdowns()
                QMessageBox.information(self, "Import", f"Imported data from XLSX {path}")
            except Exception as e:
                QMessageBox.critical(self, "Import Error", str(e))

if __name__ == "__main__":
    import sys
    import os
    from PyQt5.QtGui import QIcon
    app = QApplication(sys.argv)
    # Set the application icon globally for taskbar
    app_dir = os.path.dirname(os.path.abspath(__file__))
    icon_path = os.path.join(app_dir, 'Icon.ico')
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    
    # Set Fusion style for a modern look
    app.setStyle('Fusion')
    
    # Set standard Windows desktop application style
    app.setStyleSheet("""
        QMainWindow, QDialog {
            background-color: #f5f5f5;
            font-size: 9pt;
            font-family: 'Segoe UI', 'Microsoft YaHei', Arial, sans-serif;
        }
        QLabel {
            font-size: 9pt;
            color: #000000;
        }
        QGroupBox {
            font-weight: bold;
            font-size: 9pt;
            border: 1px solid #c0c0c0;
            border-radius: 4px;
            margin-top: 12px;
            padding-top: 12px;
            padding-bottom: 8px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 8px;
            padding: 0 4px;
            color: #000000;
        }
        QPushButton {
            padding: 4px 16px;
            border: 1px solid #c0c0c0;
            border-radius: 3px;
            background-color: #f0f0f0;
            font-size: 9pt;
            min-height: 22px;
            min-width: 75px;
        }
        QPushButton:hover {
            background-color: #e8e8e8;
            border-color: #999999;
        }
        QPushButton:pressed {
            background-color: #d0d0d0;
            border-color: #666666;
        }
        QPushButton:default {
            background-color: #0078d4;
            color: white;
            border-color: #0078d4;
        }
        QPushButton:default:hover {
            background-color: #106ebe;
        }
        QLineEdit, QComboBox, QTextEdit {
            padding: 3px 5px;
            border: 1px solid #c0c0c0;
            border-radius: 2px;
            font-size: 9pt;
            background: white;
            min-height: 22px;
        }
        QLineEdit:focus, QComboBox:focus, QTextEdit:focus {
            border: 1px solid #0078d4;
        }
        QLineEdit:disabled {
            background-color: #f0f0f0;
            color: #808080;
        }
        QComboBox {
            padding: 2px 5px;
        }
        QComboBox::drop-down {
            border: none;
            width: 20px;
            padding-right: 2px;
        }
        QComboBox::down-arrow {
            width: 0;
            height: 0;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-top: 5px solid #000000;
        }
        QComboBox QAbstractItemView {
            border: 1px solid #c0c0c0;
            selection-background-color: #0078d4;
            selection-color: white;
            padding: 2px;
        }
        QTextEdit, QListWidget {
            background-color: white;
            border: 1px solid #c0c0c0;
        }
        QListWidget::item {
            padding: 2px;
        }
        QListWidget::item:hover {
            background: #e8f4fd;
        }
        QListWidget::item:selected {
            background: #0078d4;
            color: white;
        }
        QMenuBar {
            background: white;
            border-bottom: 1px solid #c0c0c0;
            padding: 1px;
        }
        QMenuBar::item {
            padding: 4px 8px;
            border-radius: 2px;
        }
        QMenuBar::item:selected {
            background: #e8f4fd;
        }
        QMenu {
            background: white;
            border: 1px solid #c0c0c0;
            padding: 2px;
        }
        QMenu::item {
            padding: 4px 20px;
        }
        QMenu::item:selected {
            background: #0078d4;
            color: white;
        }
        QMenu::separator {
            height: 1px;
            background: #c0c0c0;
            margin: 2px 0px;
        }
        QCheckBox {
            font-size: 9pt;
            spacing: 4px;
        }
        QCheckBox::indicator {
            width: 13px;
            height: 13px;
            border: 1px solid #c0c0c0;
            border-radius: 2px;
            background: white;
        }
        QCheckBox::indicator:hover {
            border-color: #999999;
        }
        QCheckBox::indicator:checked {
            background: #0078d4;
            border-color: #0078d4;
            image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTAiIGhlaWdodD0iMTAiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+PHBhdGggZD0iTTguNSAxLjVsLTQuNSA0LjUtMS41LTEuNUwxIDcuNWw1IDVsNy03eiIgZmlsbD0id2hpdGUiLz48L3N2Zz4=);
        }
        QRadioButton {
            font-size: 9pt;
            spacing: 4px;
        }
        QRadioButton::indicator {
            width: 13px;
            height: 13px;
            border: 1px solid #c0c0c0;
            border-radius: 7px;
            background: white;
        }
        QRadioButton::indicator:hover {
            border-color: #999999;
        }
        QRadioButton::indicator:checked {
            background: white;
            border: 3px solid #0078d4;
        }
        QProgressBar {
            border: 1px solid #c0c0c0;
            border-radius: 2px;
            background: white;
            height: 20px;
            text-align: center;
            font-size: 8pt;
            color: #000000;
        }
        QProgressBar::chunk {
            background-color: #0078d4;
            border-radius: 1px;
        }
        QTabWidget::pane {
            border: 1px solid #c0c0c0;
            background: white;
            top: -1px;
        }
        QTabBar::tab {
            background: #f0f0f0;
            color: #000000;
            padding: 6px 12px;
            margin-right: 2px;
            border: 1px solid #c0c0c0;
            border-bottom: none;
            border-top-left-radius: 3px;
            border-top-right-radius: 3px;
        }
        QTabBar::tab:selected {
            background: white;
            color: #000000;
            border-bottom: 1px solid white;
        }
        QTabBar::tab:hover {
            background: #e8e8e8;
        }
        QDialogButtonBox QPushButton {
            font-size: 9pt;
            min-width: 75px;
        }
        QScrollArea {
            border: 1px solid #c0c0c0;
            background: white;
        }
        QScrollBar:vertical {
            border: none;
            background: #f0f0f0;
            width: 12px;
        }
        QScrollBar::handle:vertical {
            background: #c0c0c0;
            border-radius: 4px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background: #a0a0a0;
        }
        QScrollBar:horizontal {
            border: none;
            background: #f0f0f0;
            height: 12px;
        }
        QScrollBar::handle:horizontal {
            background: #c0c0c0;
            border-radius: 4px;
            min-width: 20px;
        }
        QScrollBar::handle:horizontal:hover {
            background: #a0a0a0;
        }
    """)
    
    # Show login dialog first
    login_dialog = LoginDialog()
    if login_dialog.exec_() == QDialog.Accepted and login_dialog.is_authenticated():
        # User authenticated successfully, show main window
        window = RecordRenamerApp()
        window.show()
        sys.exit(app.exec_())
    else:
        # User cancelled or failed authentication
        sys.exit(0)
