import logging
import os
from pathlib import Path

import boto3
from botocore.exceptions import NoCredentialsError, PartialCredentialsError,ClientError

from config.settings import BASE_DIR


USERS_ROOT = Path(BASE_DIR) / "static" / "users"
logger = logging.getLogger(__name__)

def DownloadFromS3Tool(metadata={}):
    """
    Download a file from S3 bucket.
    """
    bucket_name = metadata.get('bucket_name')
    s3_path = metadata.get('s3_path')

    if not bucket_name or not s3_path:
        raise ValueError('error - bucket_name and s3_key are required parameters')
    aws_access_key = metadata.get('aws_access_key_id', None)
    aws_secret_key = metadata.get('aws_secret_access_key', None)
    region_name = metadata.get('aws_region', 'us-east-1')
    user_id = metadata.get('user_id')

    s3_client = boto3.client(
        's3',
        aws_access_key_id=aws_access_key,
        aws_secret_access_key=aws_secret_key,
        region_name=region_name
    )

    try:
        file_name = os.path.basename(s3_path)
        if not user_id:
            logger.warning("DownloadFromS3Tool invoked without user_id; falling back to 'shared'")
            user_id = "shared"

        target_dir = USERS_ROOT / str(user_id)

        target_dir.mkdir(parents=True, exist_ok=True)
        local_path = target_dir / file_name

        s3_client.download_file(bucket_name, s3_path, str(local_path))

        response_path = Path("static") / "users" / str(user_id) / file_name

        meta_info={
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
            "display_path": str(response_path),
            "relative_path": str(response_path),
        }
        return {
            "success": True,
            "message": str(local_path),
            "file_path": str(local_path),
            "metainfo": meta_info
        }

    except NoCredentialsError:
        raise NoCredentialsError('error - AWS credentials not available')
    except PartialCredentialsError:
        raise PartialCredentialsError('error - Incomplete AWS credentials')
    except ClientError as e:
        error_code = e.response['Error']['Code']
        print(f"Error code received: {error_code}")
        if error_code == 'NoSuchBucket':
            raise ValueError("error - The specified bucket does not exist.")
        elif error_code == 'NoSuchKey':
            raise ValueError("error - The specified key does not exist.")
        else:
            raise ValueError(f"error -{str(e)} - {type(e).__name__}")
    except Exception as e:
        raise RuntimeError(f"error - An unexpected error occurred: {str(e)} - {type(e).__name__}") from e