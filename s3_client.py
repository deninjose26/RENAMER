"""
S3 Client for uploading files to AWS S3
"""
import os
import boto3
import urllib3
from botocore.exceptions import ClientError, NoCredentialsError
from botocore.config import Config as BotoConfig
from typing import Optional, Callable

# Disable SSL warnings when SSL verification is disabled
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Handle both package and script execution
try:
    from .config import Config
except ImportError:
    from config import Config


class S3Client:
    """Client for uploading files to AWS S3"""
    
    def __init__(self):
        self.bucket_name = Config.S3_BUCKET_NAME
        self.region = Config.AWS_REGION
        self.access_key = Config.AWS_ACCESS_KEY_ID
        self.secret_key = Config.AWS_SECRET_ACCESS_KEY
        
        # Initialize S3 client
        if self.access_key and self.secret_key:
            # For DigitalOcean Spaces, use custom endpoint
            endpoint_url = f"https://{self.region}.digitaloceanspaces.com"
            
            # Configure boto3 to disable SSL verification if needed
            # Note: In production, you should fix SSL certificates instead
            boto_config = BotoConfig(
                signature_version='s3v4',
                s3={'addressing_style': 'virtual'}
            )
            
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                endpoint_url=endpoint_url,
                region_name=self.region,
                config=boto_config,
                verify=False  # Disable SSL verification
            )
        else:
            # Try using default credentials (environment variables or IAM role)
            try:
                self.s3_client = boto3.client('s3', region_name=self.region)
            except Exception as e:
                raise Exception(f"Failed to initialize S3 client: {str(e)}")
    
    def upload_file(self, local_path: str, s3_key: str, 
                   progress_callback: Optional[Callable[[int, int], None]] = None) -> bool:
        """
        Upload a single file to S3
        
        Args:
            local_path: Path to local file
            s3_key: S3 key (path) for the file
            progress_callback: Optional callback function(uploaded_bytes, total_bytes)
        
        Returns:
            True if successful, raises exception on error
        """
        try:
            file_size = os.path.getsize(local_path)
            
            # Create callback for progress if provided
            if progress_callback:
                def callback(bytes_uploaded):
                    progress_callback(bytes_uploaded, file_size)
            else:
                callback = None
            
            self.s3_client.upload_file(
                local_path,
                self.bucket_name,
                s3_key,
                Callback=callback
            )
            return True
        except FileNotFoundError:
            raise Exception(f"File not found: {local_path}")
        except NoCredentialsError:
            raise Exception("AWS credentials not found")
        except ClientError as e:
            raise Exception(f"S3 upload error: {str(e)}")
    
    def upload_directory(self, local_dir: str, s3_prefix: str,
                        file_filter: Optional[Callable[[str], bool]] = None,
                        progress_callback: Optional[Callable[[int, int, str], None]] = None) -> tuple[int, int, list]:
        """
        Upload all files in a directory to S3
        
        Args:
            local_dir: Path to local directory
            s3_prefix: S3 prefix (folder path) for all files
            file_filter: Optional function to filter files (returns True to include)
            progress_callback: Optional callback function(file_index, total_files, filename)
        
        Returns:
            Tuple of (uploaded_count, failed_count, failed_files)
        """
        uploaded = 0
        failed = 0
        failed_files = []
        
        # Get all files in directory (recursive)
        all_files = []
        for root, dirs, files in os.walk(local_dir):
            for file in files:
                file_path = os.path.join(root, file)
                if file_filter is None or file_filter(file_path):
                    all_files.append(file_path)
        
        total_files = len(all_files)
        
        for index, file_path in enumerate(all_files, 1):
            try:
                # Calculate relative path from local_dir
                rel_path = os.path.relpath(file_path, local_dir)
                # Convert Windows path separators to forward slashes
                rel_path = rel_path.replace('\\', '/')
                
                # Construct S3 key
                s3_key = f"{s3_prefix.rstrip('/')}/{rel_path}" if s3_prefix else rel_path
                
                # Upload file
                self.upload_file(file_path, s3_key)
                
                uploaded += 1
                
                if progress_callback:
                    progress_callback(index, total_files, os.path.basename(file_path))
                    
            except Exception as e:
                failed += 1
                failed_files.append((file_path, str(e)))
                
                if progress_callback:
                    progress_callback(index, total_files, os.path.basename(file_path))
        
        return uploaded, failed, failed_files
    
    def file_exists(self, s3_key: str) -> bool:
        """Check if a file exists in S3"""
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except ClientError:
            return False
    
    def test_connection(self) -> tuple[bool, str]:
        """Test S3 connection and credentials"""
        try:
            # Try to list bucket (will fail if credentials are wrong or bucket doesn't exist)
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            return True, "Connection successful"
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                return False, f"Bucket '{self.bucket_name}' not found"
            elif error_code == '403':
                return False, "Access denied. Check your AWS credentials."
            else:
                return False, f"S3 error: {str(e)}"
        except NoCredentialsError:
            return False, "AWS credentials not found"
        except Exception as e:
            return False, f"Connection error: {str(e)}"
    
    def generate_s3_path(self, source_code: str, location_code: str, owner_code: str,
                        type_code: str, book_part: str, filename: str) -> str:
        """
        Generate S3 path based on the configured format
        
        Args:
            source_code: Source code
            location_code: Location code
            owner_code: Record owner code
            type_code: Record type code
            book_part: Book part code
            filename: Filename
        
        Returns:
            S3 key (path) for the file
        """
        path = Config.S3_PATH_FORMAT.format(
            source=source_code,
            location=location_code,
            owner=owner_code,
            type=type_code,
            book_part=book_part,
            filename=filename
        )
        # Ensure path doesn't start with /
        return path.lstrip('/')

