from dataclasses import dataclass


@dataclass(frozen=True)
class DepthEvaluation:
    """LLM rubric đánh giá chiều sâu kỹ thuật của một mục work/project."""

    technical_complexity_score: int  # 1–5
    impact_score: int  # 1–5
    ownership_level: str  # "Lead"|"Feature Owner"|"Core Contributor"|"Contributor"|"Executor"
    evidence_quote: str  # Trích dẫn ngắn từ CV làm bằng chứng


@dataclass(frozen=True)
class ExperienceStats:
    """Tổng hợp thâm niên và ngữ cảnh nghề nghiệp toàn CV."""

    total_formal_exp_months: int
    total_internship_months: int
    avg_tenure_months: float
    domains: tuple[str, ...]
    technical_focus: tuple[str, ...]


@dataclass(frozen=True)
class ProvenSkill:
    """Kỹ năng có bằng chứng thực tế trong work/project (khác với kỹ năng chỉ liệt kê)."""

    canonical: str
    total_months_used: int
    work_exp_count: int
    project_count: int


@dataclass(frozen=True)
class RedFlags:
    """Tín hiệu rủi ro phát hiện từ CV."""

    job_hopping_detected: bool
    employment_gaps_months: int
    keyword_stuffing_ratio: float  # 0.0 – 1.0
