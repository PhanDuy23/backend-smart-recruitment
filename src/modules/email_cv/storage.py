import asyncio
from contextlib import closing
from urllib.parse import urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

from core.config import S3Config
from core.logger import get_app_logger
from modules.email_cv.google_client import GmailOAuthError

logger = get_app_logger('email_cv.storage')


def storage_client_error(error: ClientError, operation: str) -> GmailOAuthError:
    code = str(error.response.get('Error', {}).get('Code', 'Unknown'))
    # Log identifiers only: AWS messages may contain sensitive request details.
    logger.error(
        'S3 operation failed',
        operation=operation,
        aws_error_code=code,
        request_id=error.response.get('ResponseMetadata', {}).get('RequestId'),
    )
    if code in {'AccessDenied', 'AllAccessDisabled', '403'}:
        return GmailOAuthError(
            f'AWS từ chối quyền S3 ({code}). Kiểm tra IAM/bucket policy cho s3:{operation} trên thư mục CV.',
            503,
        )
    if code == 'NoSuchBucket':
        return GmailOAuthError('Bucket S3 không tồn tại. Kiểm tra S3__BUCKET.', 503)
    if code == 'NoSuchKey' and operation == 'GetObject':
        return GmailOAuthError(
            'File CV không tồn tại trên kho lưu trữ (đã xóa hoặc chưa được tải lên).',
            404,
        )
    if code in {
        'ExpiredToken',
        'InvalidAccessKeyId',
        'SignatureDoesNotMatch',
        'InvalidToken',
    }:
        return GmailOAuthError(
            f'AWS credentials không hợp lệ hoặc hết hạn ({code}). Cập nhật credentials rồi thử lại.',
            503,
        )
    return GmailOAuthError(
        f'Không thể truy cập S3 ({code}). Xem log backend để kiểm tra.', 503
    )


def resolve_s3_object_key(file_path: str, expected_bucket: str) -> str:
    """Map cv_files.file_path (s3:// URI or plain key) to an S3 object key."""
    source = urlparse(file_path)
    if source.scheme == 's3':
        if (
            source.netloc
            and expected_bucket
            and source.netloc != expected_bucket
        ):
            raise GmailOAuthError(
                'File CV được lưu ở bucket S3 khác cấu hình hiện tại.',
                404,
            )
        key = source.path.lstrip('/')
        if not key:
            raise GmailOAuthError('Đường dẫn file CV không hợp lệ.', 422)
        return key
    return file_path


class S3CvStorage:
    def __init__(self, config: S3Config) -> None:
        self.config = config

    def configured(self) -> None:
        if not self.config.bucket.strip():
            raise GmailOAuthError('Configure S3__BUCKET before syncing CVs.', 503)
        if len(self.config.prefix) > 200:
            raise GmailOAuthError('S3 prefix is too long.', 503)

    async def put(self, key: str, content: bytes, content_type: str) -> None:
        self.configured()

        def upload() -> None:
            # Uses the AWS credential chain: local profile / environment / IAM role.
            with closing(
                boto3.client(
                    's3',
                    region_name=self.config.region,
                    config=Config(
                        connect_timeout=10,
                        read_timeout=30,
                        retries={'max_attempts': 2, 'mode': 'standard'},
                    ),
                )
            ) as client:
                client.put_object(
                    Bucket=self.config.bucket,
                    Key=key,
                    Body=content,
                    ContentType=content_type,
                )

        try:
            await asyncio.to_thread(upload)
        except NoCredentialsError:
            raise GmailOAuthError(
                'AWS credentials not found. Configure an AWS profile or IAM role for the backend.',
                503,
            ) from None
        except ClientError as error:
            raise storage_client_error(error, 'PutObject') from None
        except BotoCoreError as error:
            logger.error('S3 upload failed', error_type=type(error).__name__)
            raise GmailOAuthError(
                'Cannot save CV to S3. Check bucket and AWS permissions.', 503
            ) from None

    async def read(self, key: str) -> bytes:
        self.configured()
        object_key = resolve_s3_object_key(key, self.config.bucket)

        def download() -> bytes:
            from core.config import settings

            with closing(
                boto3.client(
                    's3',
                    region_name=self.config.region,
                    config=Config(
                        connect_timeout=10,
                        read_timeout=30,
                        retries={'max_attempts': 2, 'mode': 'standard'},
                    ),
                )
            ) as client:
                result = client.get_object(
                    Bucket=self.config.bucket, Key=object_key
                )
                with closing(result['Body']) as body:
                    content = body.read(settings.upload.max_file_size_bytes + 1)
                    if len(content) > settings.upload.max_file_size_bytes:
                        raise GmailOAuthError('File CV vượt giới hạn dung lượng.', 413)
                    return content

        try:
            return await asyncio.to_thread(download)
        except ClientError as error:
            raise storage_client_error(error, 'GetObject') from None
        except BotoCoreError as error:
            logger.error('S3 download failed', error_type=type(error).__name__)
            raise GmailOAuthError(
                'Không đọc được file CV. Kiểm tra quyền S3 hoặc thử lại.', 503
            ) from None
