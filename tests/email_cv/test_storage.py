from unittest.mock import Mock
import pytest
from botocore.exceptions import ClientError
from core.config import S3Config
from modules.email_cv.storage import S3CvStorage
from modules.email_cv.google_client import GmailOAuthError


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ('code', 'expected'),
    [
        ('AccessDenied', 's3:PutObject'),
        ('NoSuchBucket', 'S3__BUCKET'),
        ('ExpiredToken', 'hết hạn'),
    ],
)
async def test_upload_reports_actionable_aws_error_without_raw_details(
    monkeypatch, code, expected
):
    client = Mock()
    client.put_object.side_effect = ClientError(
        {'Error': {'Code': code, 'Message': 'private AWS request details'}}, 'PutObject'
    )
    monkeypatch.setattr('modules.email_cv.storage.boto3.client', lambda *a, **k: client)
    storage = S3CvStorage(S3Config(bucket='example-test-bucket'))
    with pytest.raises(GmailOAuthError) as error:
        await storage.put('cv/email/test.pdf', b'%PDF-test', 'application/pdf')
    assert expected in error.value.detail
    assert 'private AWS request details' not in error.value.detail
    client.close.assert_called_once()
