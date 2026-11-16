from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from core.persistence.orm import AppBase
from modules.users.infrastructure.persistence.models.orm import UserModel


class EmailTemplateModel(AppBase):
    __tablename__ = 'email_templates'
    __table_args__ = (
        CheckConstraint(
            'NOT is_default OR is_active', name='email_template_default_active'
        ),
        Index(
            'uq_email_templates_active_default',
            'kind',
            unique=True,
            postgresql_where=text('is_default AND is_active'),
            sqlite_where=text('is_default AND is_active'),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text('true')
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text('false')
    )
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey(UserModel.id, ondelete='SET NULL'), nullable=True
    )
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey(UserModel.id, ondelete='SET NULL'), nullable=True
    )
