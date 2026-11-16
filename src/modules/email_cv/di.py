from dishka import Provider, Scope
from sqlactive import DBConnection

from core.config import settings
from modules.email_cv.google_client import GoogleGmailClient
from modules.email_cv.service import GmailOAuthService
from modules.email_cv.storage import S3CvStorage
from modules.email_cv.sync import GmailCvSyncService


def get_gmail_service(conn: DBConnection) -> GmailOAuthService:
    return GmailOAuthService(conn, settings.gmail, GoogleGmailClient())


provider = Provider(scope=Scope.APP)
provider.provide(get_gmail_service)


def get_sync_service(oauth: GmailOAuthService) -> GmailCvSyncService:
    return GmailCvSyncService(oauth, S3CvStorage(settings.s3))


provider.provide(get_sync_service)

from modules.email_cv.auto_sync import GmailAutoSyncService

provider.provide(GmailAutoSyncService)

from modules.email_cv.intake import GmailIntakeService


def get_intake_service(conn: DBConnection) -> GmailIntakeService:
    return GmailIntakeService(conn, S3CvStorage(settings.s3))


provider.provide(get_intake_service)

from modules.email_cv.candidate_email_service import CandidateEmailService
from modules.email_cv.candidate_email_worker import CandidateEmailWorker

provider.provide(CandidateEmailService)
provider.provide(CandidateEmailWorker)

from modules.email_cv.invitation_service import InterviewInvitationService

provider.provide(InterviewInvitationService)

from modules.email_cv.template_service import EmailTemplateService

provider.provide(EmailTemplateService)

from modules.email_cv.draft_service import EmailDraftService

provider.provide(EmailDraftService)
