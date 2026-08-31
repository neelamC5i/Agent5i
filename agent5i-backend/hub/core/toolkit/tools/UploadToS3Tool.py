import boto3
from botocore.exceptions import NoCredentialsError, PartialCredentialsError
import os
import ast
from datetime import datetime


def UploadToS3Tool(metadata={}):
    """
    Uploads a file to S3.
    """
    aws_access_key = metadata.get('aws_access_key_id', None)
    aws_secret_key = metadata.get('aws_secret_access_key', None)
    region_name = metadata.get('aws_region', 'us-east-1')

    s3_client = boto3.client(
        's3',
        aws_access_key_id=aws_access_key,
        aws_secret_access_key=aws_secret_key,
        region_name=region_name
    )
    try:
        bucket_name = metadata.get("bucket_name")
        s3_path = metadata.get("s3_path")
        local_path = metadata.get("file_path")
        print(local_path)

        if isinstance(local_path, str):
            try:
                result = ast.literal_eval(local_path)
                if isinstance(result, list):
                    local_path = result
                elif isinstance(result, dict):
                    local_path = result
                elif isinstance(result, tuple):
                    local_path = result
            except (ValueError, SyntaxError):
                pass

        if isinstance(local_path, list):
            meta_info = []
            for file_info in local_path:
                print(file_info)
                file_path = file_info.get('path')
                if os.path.isfile(file_path):
                    # Extract the last two parent directory structure
                    path_parts = file_path.split(os.sep)
                    if len(path_parts) >= 3:
                        current_date = datetime.now().strftime("%d %b %Y")
                        s3_path = os.path.join(
                            current_date,
                            path_parts[-3],
                            path_parts[-2],
                            os.path.basename(file_path)
                        )
                    else:
                        s3_path = os.path.basename(file_path)

                    # Upload file
                    s3_client.upload_file(
                        Filename=file_path,
                        Bucket=bucket_name,
                        Key=s3_path
                    )

                    print(
                        f"File '{file_path}' uploaded to '{s3_path}' in bucket '{bucket_name}'.")
                else:

                    print(f"File '{file_path}' not found.")
                meta_info = {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                }

            return {
                "success": True,
                "message": f"Uploaded {len(meta_info)} file(s) to S3.",
                "metainfo": meta_info
            }
        else:
            # Single file upload
            if not os.path.isfile(local_path):
                raise FileNotFoundError(f"File not found: {local_path}") 

            if "current_date" in s3_path:
                current_date = datetime.now().strftime("%d %b %Y")
                s3_path = s3_path.replace("current_date", current_date) 

            response = s3_client.upload_file(
            Filename=metadata.get("file_path"),
            Bucket=bucket_name,
            Key=s3_path
        )

            print(
                f"File '{local_path}' uploaded to '{s3_path}' in bucket '{bucket_name}'.")

            meta_info = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0,
            }
            return {
                "success": True,
                "message": f"{bucket_name}/{s3_path}",
                "metainfo": meta_info
            }

    except NoCredentialsError:
        raise NoCredentialsError('error - AWS credentials not available')
    except PartialCredentialsError:
        raise PartialCredentialsError('error - Incomplete AWS credentials')
    except Exception as e:
        raise RuntimeError(
            f"error - An unexpected error occurred: {str(e)} - {type(e).__name__}") from e