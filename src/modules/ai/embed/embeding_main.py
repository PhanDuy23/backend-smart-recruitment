"""Pipeline embedding chinh - dieu phoi toan bo qua trinh embed CV."""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from modules.ai.embed.dto.cv_embed_input import CvEmbedInputDTO
from modules.ai.embed.dto.summary import SummaryEmbedInputDTO
from modules.ai.embed.service.summary_embed import embed_summary

logger = logging.getLogger(__name__)


async def embedding_cv(input: CvEmbedInputDTO, session: AsyncSession) -> None:
    """Dieu phoi pipeline embedding cho mot CV.

    Kiem tra tung section, neu co du lieu thi tao DTO tuong ung
    va goi service xu ly.

    Args:
        input:   Du lieu CV da chuan hoa theo CvEmbedInputDTO.
        session: SQLAlchemy async session de ghi ket qua vao DB.
    """
    logger.info('Starting embedding pipeline for cv_id=%s', input.cv_id)

    # ── Summary ────────────────────────────────────────────────────────────────
    if input.summary:
        await embed_summary(
            SummaryEmbedInputDTO(
                cv_id=input.cv_id,
                tenant_id=input.tenant_id,
                summary=input.summary,
            ),
            session,
        )

    logger.info('Embedding pipeline completed for cv_id=%s', input.cv_id)
    await session.commit()
