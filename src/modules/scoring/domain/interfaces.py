"""ABC interfaces cho scoring module.

IScoringService là contract duy nhất application layer gọi vào.
Các sub-scorer là internal — không expose ra ngoài nhưng được định nghĩa
ở đây để dễ test và swap implementation.
"""

from abc import ABC, abstractmethod

from modules.scoring.domain.models import (
    CvScoringContext,
    JdScoringContext,
    PenaltyDetail,
    ScoringInput,
    ScoringResult,
)


class IScoringService(ABC):
    """Entry point chính của pipeline chấm điểm.

    Nhận ScoringInput (JD + CV đã enriched), trả ScoringResult hoàn chỉnh
    bao gồm điểm, lý do chi tiết (explanations), và penalty breakdown.
    """

    @abstractmethod
    def score(self, input_data: ScoringInput) -> ScoringResult:
        """Chấm điểm một cặp (CV, JD) và trả về kết quả đầy đủ."""


# ---------------------------------------------------------------------------
# Sub-scorer interfaces — dùng nội bộ, có thể inject riêng để test
# ---------------------------------------------------------------------------


class ITechSkillsScorer(ABC):
    """Tính S_tech: độ khớp kỹ năng kỹ thuật (0–100).

    Trả về cả điểm lẫn SkillScoreDetail list để build explanations.
    """

    @abstractmethod
    def score(self, cv: CvScoringContext, jd: JdScoringContext) -> tuple[float, list]:
        """Returns (score, list[SkillScoreDetail])."""


class IExpDepthScorer(ABC):
    """Tính S_exp_depth: chiều sâu kinh nghiệm (0–100).

    Dựa trên depth_evaluation đã có trong work_experiences/projects
    (kết quả LLM-as-a-Judge từ bước ai/extract trước).
    Dùng DEPTH_EVAL_FALLBACK_SCORE khi depth_evaluation = None.
    """

    @abstractmethod
    def score(self, cv: CvScoringContext, jd: JdScoringContext) -> tuple[float, list]:
        """Returns (score, list[ExpItemScoreDetail])."""


class IDomainScorer(ABC):
    """Tính S_domain: độ phù hợp domain + technical focus (0–100).

    Rule-based thuần: tỷ lệ khớp domains (0.60) + technical_focus (0.40).
    Không dùng vector/embedding.
    """

    @abstractmethod
    def score(self, cv: CvScoringContext, jd: JdScoringContext) -> tuple[float, dict]:
        """Returns (score, domain_detail_dict)."""


class IEducationScorer(ABC):
    """Tính S_edu: học vấn (0–100)."""

    @abstractmethod
    def score(self, cv: CvScoringContext, jd: JdScoringContext) -> tuple[float, dict]:
        """Returns (score, edu_detail_dict)."""


class ILangCertScorer(ABC):
    """Tính S_lang_cert: ngoại ngữ & chứng chỉ (0–100)."""

    @abstractmethod
    def score(self, cv: CvScoringContext, jd: JdScoringContext) -> tuple[float, dict]:
        """Returns (score, lang_cert_detail_dict)."""


class IPenaltyCalculator(ABC):
    """Tính P_penalty: điểm trừ trực tiếp từ các rủi ro và vi phạm.

    Trả PenaltyDetail đầy đủ — application layer đọc .total và lưu toàn bộ detail.
    """

    @abstractmethod
    def calculate(self, cv: CvScoringContext, jd: JdScoringContext) -> PenaltyDetail:
        ...


class IHardFilter(ABC):
    """Kiểm tra hard filter (knockout rule) trước khi tính điểm.

    Trả về (disqualified: bool, reasons: list[str]).
    Nếu disqualified = True, pipeline bỏ qua tính điểm.
    """

    @abstractmethod
    def check(self, cv: CvScoringContext, jd: JdScoringContext) -> tuple[bool, list[str]]:
        ...
