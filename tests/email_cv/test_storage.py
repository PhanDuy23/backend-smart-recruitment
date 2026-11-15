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


@pytest.mark.asyncio
async def test_read_missing_object_returns_404_not_access_error(monkeypatch):
    client = Mock()
    client.get_object.side_effect = ClientError(
        {'Error': {'Code': 'NoSuchKey', 'Message': 'private AWS request details'}},
        'GetObject',
    )
    monkeypatch.setattr('modules.email_cv.storage.boto3.client', lambda *a, **k: client)
    storage = S3CvStorage(S3Config(bucket='example-test-bucket'))
    with pytest.raises(GmailOAuthError) as error:
        await storage.read('cvs/missing.pdf')
    assert error.value.status == 404
    assert 'không tồn tại' in error.value.detail
    assert 'NoSuchKey' not in error.value.detail


@pytest.mark.asyncio
async def test_read_resolves_s3_uri_before_get_object(monkeypatch):
    client = Mock()
    client.get_object.return_value = {'Body': Mock(read=Mock(return_value=b'%PDF-ok'))}
    client.get_object.return_value['Body'].close = Mock()
    monkeypatch.setattr('modules.email_cv.storage.boto3.client', lambda *a, **k: client)
    bucket = 'smart-recruitment-cv-b2a914d5189eb93cc9615f4241'
    storage = S3CvStorage(S3Config(bucket=bucket))
    uri = (
        f's3://{bucket}/cv/manual/a1bc4f4d-528b-48d2-bc02-82d8b3995a50.pdf'
    )
    content = await storage.read(uri)
    assert content == b'%PDF-ok'
    client.get_object.assert_called_once_with(
        Bucket=bucket,
        Key='cv/manual/a1bc4f4d-528b-48d2-bc02-82d8b3995a50.pdf',
    )


@pytest.mark.asyncio
async def test_read_rejects_s3_uri_with_wrong_bucket():
    storage = S3CvStorage(S3Config(bucket='configured-bucket'))
    with pytest.raises(GmailOAuthError) as error:
        await storage.read('s3://other-bucket/cv/manual/file.pdf')
    assert error.value.status == 404
    assert 'bucket' in error.value.detail.lower()
