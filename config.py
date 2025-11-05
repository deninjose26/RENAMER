import os


class Config:
    # Backend API Configuration
    API_BASE_URL = os.getenv('API_BASE_URL', 'http://127.0.0.1:5000')
    
    # S3 Configuration
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID', 'DO801DZCVYXWU9FN8L98')
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY', 'yK/eup8nMaFCMSJumbeMLTa338LrkYwX8icdVMDn350')
    AWS_REGION = os.getenv('AWS_REGION', 'blr1')
    S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME', 'purvaj-scan-original')
    
    # S3 Path Structure: postprocessed/{source}/{location}/{owner}/{type}/{book_part}/{filename}
    S3_PATH_FORMAT = 'postprocessed/{source}/{location}/{owner}/{type}/{record_code}/{book_part}/{filename}'
