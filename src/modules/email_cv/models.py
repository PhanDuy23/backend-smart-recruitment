from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from core.persistence.orm import AppBase
from modules.jobs.models import RecruitmentSessionModel
from modules.users.infrastructure.persistence.models.orm import UserModel


class GmailTableBase(DeclarativeBase):
    """Gmail ORM tables share AppBase.metadata but must not use sqlactive TimestampMixin.

    ActiveRecordBaseModel adds created_at/updated_at; legacy gmail_* tables have no such columns.
    """

    __abstract__ = True
    metadata = AppBase.metadata


class OAuthState(GmailTableBase):
    __tablename__ = 'gmail_oauth_states'

    state_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    browser_hash: Mapped[str] = mapped_column(String(64))
    admin_id: Mapped[UUID]
    verifier_encrypted: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class GmailConnection(GmailTableBase):
    __tablename__ = 'gmail_connections'

    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    mailbox: Mapped[str] = mapped_column(String(255))
    client_id: Mapped[str] = mapped_column(String(255))
    access_encrypted: Mapped[str] = mapped_column(Text)
    refresh_encrypted: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    connected_by: Mapped[UUID]
    requires_reconnect: Mapped[bool] = mapped_column(Boolean, default=False)


class GmailSyncState(GmailTableBase):
    __tablename__ = 'gmail_sync_states'

    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    mailbox: Mapped[str] = mapped_column(String(255))
    history_id: Mapped[str | None] = mapped_column(String(255))
    bootstrap_history_id: Mapped[str | None] = mapped_column(String(255))
    bootstrap_page_token: Mapped[str | None] = mapped_column(Text)
    history_page_token: Mapped[str | None] = mapped_column(Text)
    pending_batch: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_poll_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    consecutive_failures: Mapped[int] = mapped_column(default=0, server_default='0')


class GmailCvImport(GmailTableBase):
    __tablename__ = 'gmail_cv_imports'

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    mailbox: Mapped[str] = mapped_column(String(255))
    message_id: Mapped[str] = mapped_column(String(255))
    part_id: Mapped[str] = mapped_column(String(255))
    sender: Mapped[str] = mapped_column(String(500))
    subject: Mapped[str] = mapped_column(Text)
    filename: Mapped[str] = mapped_column(String(500))
    s3_key: Mapped[str] = mapped_column(String(1000))
    cv_id: Mapped[UUID] = mapped_column(index=True)
    cv_file_id: Mapped[UUID]
    recruitment_session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(RecruitmentSessionModel.id, ondelete='RESTRICT')
    )
    recipient_addresses: Mapped[str] = mapped_column(Text, server_default='[]')
    intake_status: Mapped[str] = mapped_column(
        String(30), server_default='UNCLASSIFIED'
    )
    routing_reason: Mapped[str] = mapped_column(String(60), server_default='NOT_ROUTED')
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class GmailIntakeEvent(GmailTableBase):
    __tablename__ = 'gmail_intake_events'

    id: Mapped[UUID] = mapped_column(primary_key=True)
    import_id: Mapped[str] = mapped_column(
        ForeignKey(GmailCvImport.id, ondelete='RESTRICT'), index=True
    )
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey(UserModel.id, ondelete='RESTRICT')
    )
    action: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str] = mapped_column(Text)
    session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(RecruitmentSessionModel.id, ondelete='RESTRICT')
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# Backwards compat: tests and older imports use `Base` from this module
Base = GmailTableBase
