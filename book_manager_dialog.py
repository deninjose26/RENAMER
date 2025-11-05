from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
                             QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, 
                             QMessageBox, QComboBox, QFormLayout, QProgressBar)
from PyQt5.QtCore import Qt

class BookManagerDialog(QDialog):
    def __init__(self, parent=None, api_client=None, owner_id=None, owner_name=""):
        super().__init__(parent)
        self.api_client = api_client
        self.owner_id = owner_id
        self.books = []
        
        self.setWindowTitle(f"Manage Books - {owner_name}")
        self.setMinimumSize(600, 400)
        
        # Main layout
        layout = QVBoxLayout()
        
        # Add Book Section
        add_group = QFormLayout()
        
        # Record Type
        self.type_combo = QComboBox()
        self.type_combo.setEditable(False)
        add_group.addRow("Record Type:", self.type_combo)
        
        # Book Name
        self.book_name_edit = QLineEdit()
        self.book_name_edit.setPlaceholderText("Enter book name")
        add_group.addRow("Book Name:", self.book_name_edit)
        
        # Book Code
        self.book_code_edit = QLineEdit()
        self.book_code_edit.setPlaceholderText("Enter book code")
        add_group.addRow("Book Code:", self.book_code_edit)
        
        # Add Button
        self.add_btn = QPushButton("Add Book")
        self.add_btn.clicked.connect(self.add_book)
        
        add_layout = QHBoxLayout()
        add_layout.addStretch()
        add_layout.addWidget(self.add_btn)
        add_group.addRow("", add_layout)
        
        layout.addLayout(add_group)
        
        # Books Table
        self.books_table = QTableWidget()
        self.books_table.setColumnCount(4)
        self.books_table.setHorizontalHeaderLabels(["ID", "Type", "Name", "Code", "Actions"])
        self.books_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.books_table.verticalHeader().setVisible(False)
        
        layout.addWidget(QLabel("Existing Books:"))
        layout.addWidget(self.books_table)
        
        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        layout.addWidget(self.progress_bar)
        
        # Buttons
        button_layout = QHBoxLayout()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addStretch()
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
        # Load data
        self.load_record_types()
        self.load_books()
    
    def load_record_types(self):
        """Load record types into the combo box"""
        try:
            types = self.api_client._get('/api/record-types')
            self.type_combo.clear()
            for type_data in types:
                self.type_combo.addItem(f"{type_data['code']} - {type_data['name']}", type_data['id'])
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to load record types: {str(e)}")
    
    def load_books(self):
        """Load books for the current owner"""
        if not self.owner_id:
            return
            
        try:
            # Show progress
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate progress
            self.progress_bar.setFormat("Loading books...")
            
            # Get books for this owner
            response = self.api_client._get(f'/api/record-codes?owner_id={self.owner_id}')
            self.books = response if response else []
            
            # Populate table
            self.books_table.setRowCount(len(self.books))
            total = len(self.books)
            
            if total > 0:
                self.progress_bar.setRange(0, total)
                self.progress_bar.setFormat("Loading %p%")
            
            for row, book in enumerate(self.books):
                self.books_table.setItem(row, 0, QTableWidgetItem(str(book.get('id', ''))))
                self.books_table.setItem(row, 1, QTableWidgetItem(book.get('type_name', '')))
                self.books_table.setItem(row, 2, QTableWidgetItem(book.get('record_name', '')))
                self.books_table.setItem(row, 3, QTableWidgetItem(book.get('code', '')))
                
                # Add delete button
                delete_btn = QPushButton("Delete")
                delete_btn.clicked.connect(lambda _, r=row: self.delete_book(r))
                self.books_table.setCellWidget(row, 4, delete_btn)
                
                # Update progress
                self.progress_bar.setValue(row + 1)
            
            # Hide progress bar after loading
            self.progress_bar.setVisible(False)
                
        except Exception as e:
            self.progress_bar.setVisible(False)
            QMessageBox.warning(self, "Error", f"Failed to load books: {str(e)}")
    
    def add_book(self):
        """Add a new book"""
        name = self.book_name_edit.text().strip()
        code = self.book_code_edit.text().strip()
        type_id = self.type_combo.currentData()
        
        # Clear any previous error highlights
        self.book_name_edit.setStyleSheet("")
        self.book_code_edit.setStyleSheet("")
        
        # Validate required fields
        if not all([name, code, type_id]):
            QMessageBox.warning(
                self, 
                "Missing Information", 
                "All fields are required. Please fill in all fields."
            )
            return
            
        try:
            # Show progress
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate
            self.progress_bar.setFormat("Adding book...")
            
            # Create new book data
            data = {
                'record_name': name,
                'code': code,
                'owner_id': self.owner_id,
                'type_id': type_id
            }
            
            # Make API request
            response = self.api_client._post('/api/record-codes', data)
            
            if response and 'id' in response:
                self.progress_bar.setFormat("Book added successfully!")
                QMessageBox.information(
                    self, 
                    "Success", 
                    "Book added successfully!"
                )
                self.load_books()
                self.book_name_edit.clear()
                self.book_code_edit.clear()
            
            self.progress_bar.setVisible(False)
                
        except Exception as e:
            # Hide progress bar on error
            self.progress_bar.setVisible(False)
            
            error_title = "Error Adding Book"
            error_msg = str(e)
            field_to_highlight = None
            
            # Try to extract more detailed error information
            if hasattr(e, 'response') and hasattr(e.response, 'json'):
                try:
                    error_data = e.response.json()
                    error_msg = error_data.get('message', str(e))
                    field_to_highlight = error_data.get('field')
                except:
                    pass
            
            # Highlight the problematic field
            if field_to_highlight == 'code':
                self.book_code_edit.setStyleSheet("border: 1px solid red;")
                self.book_code_edit.setFocus()
            elif field_to_highlight == 'name':
                self.book_name_edit.setStyleSheet("border: 1px solid red;")
                self.book_name_edit.setFocus()
            
            # Format the error message for better readability
            if "already in use" in error_msg.lower():
                if "code" in error_msg.lower():
                    error_msg = f"The code '{code}' is already in use. Please enter a different code."
                elif "name" in error_msg.lower():
                    error_msg = f"The name '{name}' is already in use. Please enter a different name."
            
            # Show error message
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle(error_title)
            msg.setText("Could not add the book")
            msg.setInformativeText(error_msg)
            msg.setStandardButtons(QMessageBox.Ok)
            msg.exec_()
    
    def delete_book(self, row):
        """Delete a book"""
        book_id = self.books_table.item(row, 0).text()
        
        reply = QMessageBox.question(
            self, 
            'Confirm Delete', 
            'Are you sure you want to delete this book?',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                # Show progress
                self.progress_bar.setVisible(True)
                self.progress_bar.setRange(0, 0)  # Indeterminate
                self.progress_bar.setFormat("Deleting book...")
                
                self.api_client._delete(f'/api/record-codes/{book_id}')
                
                self.progress_bar.setFormat("Book deleted successfully!")
                self.load_books()  # Refresh the list
                
            except Exception as e:
                self.progress_bar.setVisible(False)
                QMessageBox.warning(self, "Error", f"Failed to delete book: {str(e)}")
