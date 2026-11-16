from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import Date, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from core.persistence.orm import AppBase


class CompanyProfileModel(AppBase):
    __tablename__ = 'company_profile'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    established_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_signature: Mapped[str | None] = mapped_column(Text, nullable=True)
