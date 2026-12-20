"""Domain models cho scoring module.

Các dataclass này là contract nội bộ của pipeline chấm điểm:
  - ScoringWeights   : trọng số 5 tiêu chí (tổng = 1.0)
  - ScoringInput     : đầu vào pipeline (JD context + CV context đã enriched)
  - ComponentScores  : điểm thành phần trước khi nhân trọng số
  - ScoringReasons   : lý do ngắn gọn per tiêu chí — dùng để lưu DB và hiển thị HR
  - PenaltyDetail    : chi tiết từng nguồn phạt
  - ScoringResult    : kết quả cuối — điểm + trọng số + lý do

Triết lý:
  - SkillScoreDetail, ExpItemScoreDetail được tính trong scorer để build ScoringReasons,
    nhưng KHÔNG lưu vào DB (quá chi tiết, không cần thiết cho HR đọc).
  - ScoringReasons lưu 1 string ngắn per tiêu chí — HR đọc được ngay.
  - ScoringResult được serialize thành JSONB, kích thước mục tiêu < 1KB.
"""

from dataclasses import dataclass, field
from uuid import UUID


# ===========================================================================
# Trọng số
# ===========================================================================


@dataclass
class ScoringWeights:
    """Trọng số 5 tiêu chí; tổng phải == 1.0 (validate ở application layer)."""

    tech_skills: float = 0.35
    experience_depth: float = 0.30
    domain_semantic: float = 0.20
    education: float = 0.10
    language_cert: float = 0.05


# ===========================================================================
# Đầu vào pipeline
# ===========================================================================


@dataclass
class JdScoringContext:
    """Phần JD cần thiết cho scoring — tách ra để không kéo toàn bộ JD entity."""

    jd_id: UUID
    level: str | None  # 'INTERN' | 'FRESHER' | 'JUNIOR' | 'MIDDLE' | 'SENIOR' | 'LEAD'

    must_have_skills: list[dict]     # [{canonical, min_proficiency}]
    nice_to_have_skills: list[dict]  # [{canonical}]

    min_experience_months: int | None
    max_experience_months: int | None

    domains: list[str]
    technical_focus: list[str]

    required_degree: str  # 'none' | 'college' | 'bachelor' | 'master' | 'phd'
    preferred_majors: list[str]
    education_is_strict: bool

    languages: list[dict]    # [{language, requirement_type, min_level}]
    cert_required: list[str]
    cert_preferred: list[str]

    skill_or_groups: list[dict] = field(default_factory=list)
    role: str = ''
    weights: ScoringWeights = field(default_factory=ScoringWeights)
    description: str = ''


@dataclass
class CvScoringContext:
    """Phần CV profile cần thiết cho scoring (đã qua enrichment bước extract)."""

    cv_id: UUID

    # {canonical: total_months_used}
    proven_skills: dict[str, int]
    declared_only_skills: set[str]

    work_experiences: list[dict]
    projects: list[dict]

    total_months_of_experience: int

    educations: list[dict]    # [{degree, is_tech_major, gpa, gpa_scale, field_of_study}]
    languages: list[dict]     # [{language_name, proficiency, certificate}]
    certificates: list[dict]  # [{name, issuing_organization, credibility_tier, expiration_date}]

    all_domains: list[str]
    all_technical_focus: list[str]

    job_hopping_detected: bool = False
    employment_gaps_months: int = 0
    keyword_stuffing_ratio: float = 0.0
    depth_evaluation_complete: bool = True
    experience_summary_text: str = ''


@dataclass
class ScoringInput:
    jd: JdScoringContext
    cv: CvScoringContext


# ===========================================================================
# Điểm thành phần (in-process, không lưu DB trực tiếp)
# ===========================================================================


@dataclass
class ComponentScores:
    """Điểm thành phần sau khi tính, trước khi nhân trọng số (thang 0-100)."""

    tech_skills: float = 0.0
    experience_depth: float = 0.0
    domain_semantic: float = 0.0
    education: float = 0.0
    language_cert: float = 0.0


@dataclass
class SkillScoreDetail:
    """In-process only — dùng để build ScoringReasons.tech, không lưu DB."""

    canonical: str
    evidence: str           # 'proven' | 'declared_only' | 'missing'
    months_used: int
    months_capped: int
    proficiency_met: bool
    score_contribution: float


@dataclass
class ExpItemScoreDetail:
    """In-process only — dùng để build ScoringReasons.exp, không lưu DB."""

    item_type: str       # 'work_experience' | 'project'
    title: str
    complexity_score: float
    impact_score: float
    ownership_level: str
    normalized_score: float
    used_fallback: bool


# ===========================================================================
# Lý do — lưu DB, hiển thị HR
# ===========================================================================


@dataclass
class ScoringReasons:
    """Lý do ngắn gọn cho từng tiêu chí và penalty.

    Mỗi field là 1 câu mô tả kết quả của tiêu chí đó — đủ để HR hiểu
    mà không cần đọc dữ liệu kỹ thuật chi tiết.

    Ví dụ:
      tech     = "Kỹ năng bắt buộc: 4/5 đã chứng minh... Kỹ năng ưu tiên: 2/4..."
      exp      = "avg top-3: 76.2, avg all: 68.4. Tất cả đã được đánh giá."
      domain   = "1/2 domains khớp (thiếu: e-commerce). 3/3 technical focus khớp."
      edu      = "bachelor đúng yêu cầu, đúng ngành kỹ thuật, GPA 3.5/4.0."
      lang_cert= "English đạt advanced (yêu cầu intermediate). AWS cert khớp."
      penalty  = "Thiếu golang (-10.0). Thiếu 3 tháng kinh nghiệm (-3.0)."
    """

    tech: str = ''
    exp: str = ''
    domain: str = ''
    edu: str = ''
    lang_cert: str = ''
    penalty: str = ''


# ===========================================================================
# Penalty
# ===========================================================================


@dataclass
class PenaltyDetail:
    """Chi tiết từng nguồn trừ điểm."""

    missing_must_have_skills: list[str] = field(default_factory=list)
    missing_must_have_penalty: float = 0.0

    exp_range_shortage_months: int = 0
    exp_range_penalty: float = 0.0

    hard_constraint_violations: list[str] = field(default_factory=list)
    hard_constraint_penalty: float = 0.0

    job_hopping_penalty: float = 0.0
    employment_gap_penalty: float = 0.0
    keyword_stuffing_penalty: float = 0.0

    @property
    def total(self) -> float:
        return (
            self.missing_must_have_penalty
            + self.exp_range_penalty
            + self.hard_constraint_penalty
            + self.job_hopping_penalty
            + self.employment_gap_penalty
            + self.keyword_stuffing_penalty
        )


# ===========================================================================
# Kết quả cuối — serialize thành JSONB lưu cvs.score_detail
# ===========================================================================


@dataclass
class ScoringResult:
    """Kết quả chấm điểm hoàn chỉnh cho một cặp (CV, JD).

    Cấu trúc lưu DB (JSONB) mục tiêu < 1KB:
      final_score, weighted_sum, disqualified, has_unevaluated_items
      component_scores  — điểm 5 tiêu chí
      weights_used      — trọng số đã áp dụng (quan trọng để audit)
      penalty_total     — tổng điểm bị trừ
      reasons           — 1 câu mô tả per tiêu chí + penalty
    """

    cv_id: UUID
    jd_id: UUID

    final_score: float
    weighted_sum: float

    component_scores: ComponentScores
    weights_used: ScoringWeights
    penalty: PenaltyDetail
    reasons: ScoringReasons

    disqualified: bool = False
    disqualification_reasons: list[str] = field(default_factory=list)

    has_unevaluated_items: bool = False
    unevaluated_item_titles: list[str] = field(default_factory=list)
