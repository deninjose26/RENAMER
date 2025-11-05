import os
import boto3
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from PyQt5.QtCore import QObject, pyqtSignal, QRunnable, QThreadPool

from config import config

class UploadSignals(QObject):
    """Signals for upload operations"""
    progress = pyqtSignal(int)  # Progress percentage
    finished = pyqtSignal(bool, str)  # success, message
    error = pyqtSignal(str)  # error message

class S3Uploader(QRunnable):
    """Handles file uploads to S3"""
    
    def __init__(self, file_path: str, s3_key: str, content_type: str = 'application/octet-stream'):
        super().__init__()
        self.file_path = file_path
        self.s3_key = s3_key
        self.content_type = content_type
        self.signals = UploadSignals()
        
        # Configure S3 client
        self.s3_client = boto3.client(
            's3',
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID') or config.get('s3.access_key'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY') or config.get('s3.secret_key'),
            region_name=os.getenv('AWS_REGION') or config.get('s3.region')
        )
    
    def run(self):
        """Upload file to S3 with progress tracking"""
        try:
            file_size = os.path.getsize(self.file_path)
            uploaded = 0
            
            def progress_callback(bytes_amount):
                nonlocal uploaded
                uploaded += bytes_amount
                progress = int((uploaded / file_size) * 100)
                self.signals.progress.emit(progress)
            
            self.s3_client.upload_file(
                self.file_path,
                config.get('s3.bucket_name', 'default-bucket'),
                self.s3_key,
                Callback=progress_callback,
                ExtraArgs={
                    'ContentType': self.content_type,
                    'ACL': 'private'  # or 'public-read' if files should be publicly accessible
                }
            )
            
            self.signals.finished.emit(True, f"Successfully uploaded {os.path.basename(self.file_path)}")
            
        except Exception as e:
            self.signals.error.emit(f"Upload failed: {str(e)}")
            self.signals.finished.emit(False, str(e))

class S3Manager:
    """Manages S3 upload operations"""
    
    def __init__(self):
        self.thread_pool = QThreadPool()
        self.thread_pool.setMaxThreadCount(5)  # Limit concurrent uploads
    
    def upload_file(self, file_path: str, s3_key: str, 
                   progress_callback=None, 
                   finished_callback=None,
                   error_callback=None) -> None:
        """
        Upload a file to S3 in a background thread
        
        Args:
            file_path: Local path to the file
            s3_key: S3 key (path) where the file will be stored
            progress_callback: Callback for upload progress (receives percentage)
            finished_callback: Callback when upload completes (receives success, message)
            error_callback: Callback for errors (receives error message)
        """
        if not os.path.exists(file_path):
            if error_callback:
                error_callback(f"File not found: {file_path}")
            return
        
        # Determine content type based on file extension
        content_type = self._get_content_type(file_path)
        
        # Create and configure uploader
        uploader = S3Uploader(file_path, s3_key, content_type)
        
        # Connect signals
        if progress_callback:
            uploader.signals.progress.connect(progress_callback)
        
        if finished_callback:
            uploader.signals.finished.connect(finished_callback)
        
        if error_callback:
            uploader.signals.error.connect(error_callback)
        
        # Start upload in a background thread
        self.thread_pool.start(uploader)
    
    def _get_content_type(self, file_path: str) -> str:
        """Get MIME type based on file extension"""
        ext = Path(file_path).suffix.lower()
        content_types = {
            '.pdf': 'application/pdf',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.doc': 'application/msword',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            '.xls': 'application/vnd.ms-excel',
            '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            '.txt': 'text/plain',
            '.csv': 'text/csv',
        }
        return content_types.get(ext, 'application/octet-stream')
    
    def generate_s3_key(self, source_code: str, location_code: str, owner_id: str, 
                       type_code: str, book_part: str, filename: str) -> str:
        """
        Generate S3 key based on file naming convention
        Format: {source_code}/{location_code}/{owner_id}/{type_code}/{book_part}/{filename}
        """
        # Clean and validate inputs
        parts = [
            source_code.strip().strip('/'),
            location_code.strip().strip('/'),
            owner_id.strip().strip('/'),
            type_code.strip().strip('/'),
            book_part.strip().strip('/'),
            os.path.basename(filename)  # Ensure we only take the filename, not the path
        ]
        
        # Remove any empty parts and join with forward slashes
        return '/'.join(part for part in parts if part)
