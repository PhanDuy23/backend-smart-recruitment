"""Domain constants cho scoring module.

Nguồn gốc giá trị: docs/socring/rule scoring.md.

Các hằng số được nhóm theo thành phần tương ứng trong pipeline:
  - [WEIGHTS]      Preset trọng số theo level
  - [TECH]         S_tech — độ khớp kỹ năng kỹ thuật
  - [EXP]          S_exp_depth — chiều sâu kinh nghiệm
  - [DOMAIN]       S_domain — domain & semantic fit
  - [PENALTY]      P_penalty — điểm phạt
  - [DEFAULTS]     Điểm mặc định khi JD không yêu cầu tiêu chí
"""

from typing import Final

# ===========================================================================
# [WEIGHTS] Preset trọng số theo level
# Mỗi preset phải thoả: sum(values) == 1.0
# ===========================================================================

SCORING_WEIGHTS_PRESETS: Final[dict[str, dict[str, float]]] = {
    'INTERN': {
        'tech_skills':       0.30,
        'experience_depth':  0.15,
        'domain_semantic':   0.10,
        'education':         0.30,
        'language_cert':     0.15,
    },
    'FRESHER': {
        'tech_skills':       0.35,
        'experience_depth':  0.20,
        'domain_semantic':   0.10,
        'education':         0.25,
        'language_cert':     0.10,
    },
    'JUNIOR': {
        'tech_skills':       0.35,
        'experience_depth':  0.25,
        'domain_semantic':   0.15,
        'education':         0.15,
        'language_cert':     0.10,
    },
    'MIDDLE': {
        'tech_skills':       0.35,
        'experience_depth':  0.30,
        'domain_semantic':   0.20,
        'education':         0.10,
        'language_cert':     0.05,
    },
    'SENIOR': {
        'tech_skills':       0.30,
        'experience_depth':  0.35,
        'domain_semantic':   0.25,
        'education':         0.05,
        'language_cert':     0.05,
    },
    'LEAD': {
        'tech_skills':       0.25,
        'experience_depth':  0.40,
        'domain_semantic':   0.25,
        'education':         0.05,
        'language_cert':     0.05,
    },
}

# Fallback khi JD không có level (khớp với default ScoringWeightsDTO ở jd/dtos/common.py)
DEFAULT_SCORING_WEIGHTS: Final[dict[str, float]] = SCORING_WEIGHTS_PRESETS['MIDDLE']

# ===========================================================================
# [TECH] S_tech — độ khớp kỹ năng kỹ thuật
# ===========================================================================

# Tỷ trọng nhóm must_have / nice_to_have trong S_tech
MUST_HAVE_WEIGHT_IN_TECH: Final[float] = 0.80
NICE_TO_HAVE_WEIGHT_IN_TECH: Final[float] = 0.20

# Hệ số điểm kỹ năng Declared-only (có trong skills[] nhưng không proven trong exp/project)
DECLARED_ONLY_SCORE_FACTOR: Final[float] = 0.25

# Cap months_used theo level — tránh cộng điểm vô hạn theo thâm niên
# Ứng viên dùng kỹ năng vượt mốc vẫn được tính đủ điểm, không cộng thêm
MONTHS_USED_CAP_BY_LEVEL: Final[dict[str, int]] = {
    'INTERN':   12,
    'FRESHER':  18,
    'JUNIOR':   24,
    'MIDDLE':   36,
    'SENIOR':   60,
    'LEAD':     60,
}
DEFAULT_MONTHS_USED_CAP: Final[int] = 36  # fallback khi JD không có level

# ===========================================================================
# [EXP] S_exp_depth — chiều sâu kinh nghiệm
# ===========================================================================

# Công thức tổng hợp: S = TOP_WEIGHT * avg(top-N) + ALL_WEIGHT * avg(all)
EXP_DEPTH_TOP_N: Final[int] = 3
EXP_DEPTH_TOP_WEIGHT: Final[float] = 0.60
EXP_DEPTH_ALL_WEIGHT: Final[float] = 0.40

# Fallback khi depth_evaluation = None (enrichment chưa chạy / mô tả quá sơ sài)
# Thấp hơn trung bình (2.5/5) vì thiếu bằng chứng là tín hiệu tiêu cực nhẹ
# Không dùng 0 để tránh phạt oan do lỗi kỹ thuật enrichment
DEPTH_EVAL_FALLBACK_SCORE: Final[float] = 2.0       # trên thang 1–5
DEPTH_EVAL_FALLBACK_OWNERSHIP: Final[str] = 'Executor'  # mức thấp nhất

# Hệ số overlap skill item vs JD (Java/UI không được điểm sâu ngang Frontend)
EXP_STACK_RELEVANCE_FLOOR: Final[float] = 0.25
EXP_STACK_RELEVANCE_SPAN: Final[float] = 0.75
EXP_STACK_RELEVANCE_NO_ITEM_SKILLS_ALIGNED: Final[float] = 0.70
EXP_STACK_RELEVANCE_NO_ITEM_SKILLS: Final[float] = 0.25

# Ngưỡng thiếu experience_range để bắt đầu tính penalty (tháng)
EXP_RANGE_PENALTY_THRESHOLD_MONTHS: Final[int] = 6

# ===========================================================================
# [DOMAIN] S_domain — domain & technical focus fit (rule-based thuần)
# Không dùng semantic similarity / embedding.
# ===========================================================================

DOMAIN_MATCH_WEIGHT: Final[float] = 0.60   # tỷ lệ domain JD được khớp trong CV
FOCUS_MATCH_WEIGHT: Final[float] = 0.40    # tỷ lệ technical_focus JD được khớp

# ===========================================================================
# [PENALTY] P_penalty — điểm phạt trực tiếp
# ===========================================================================

# Deprecated: thiếu must-have không còn vào penalty (chỉ S_tech). Giữ tên cho tương thích doc cũ.
PENALTY_MAX_MISSING_SKILLS: Final[float] = 0.0

# Job hopping: không gắn cờ khi thâm niên formal còn quá ngắn
JOB_HOPPING_MIN_FORMAL_MONTHS: Final[int] = 12

# Experience range (tính sau khi vượt EXP_RANGE_PENALTY_THRESHOLD_MONTHS)
PENALTY_PER_MONTH_BELOW_MIN_EXP: Final[float] = 1.0
PENALTY_MAX_EXP_RANGE: Final[float] = 15.0

# Hard constraint violations (is_strict education, required language/cert)
PENALTY_HARD_CONSTRAINT_VIOLATION: Final[float] = 10.0
PENALTY_HARD_CONSTRAINT_MAX: Final[float] = 20.0

# Red flags
PENALTY_JOB_HOPPING: Final[float] = 5.0
PENALTY_EMPLOYMENT_GAP: Final[float] = 4.0

# Keyword stuffing — ratio = JD-claimed declared_only / JD-claimed listed
KEYWORD_STUFFING_THRESHOLD: Final[float] = 0.50        # bắt đầu phạt
PENALTY_KEYWORD_STUFFING_MILD: Final[float] = 3.0
KEYWORD_STUFFING_HEAVY_THRESHOLD: Final[float] = 0.75  # phạt nặng hơn
PENALTY_KEYWORD_STUFFING_HEAVY: Final[float] = 8.0
# Bỏ qua stuffing khi đã thiếu must-have nặng (tránh chồng phạt với S_tech thấp)
KEYWORD_STUFFING_SKIP_MISSING_RATIO: Final[float] = 0.70

# Giảm phạt skill/stuffing khi S_tech đã phản ánh fit kém
PENALTY_LOW_TECH_SKILL_THRESHOLD: Final[float] = 30.0
PENALTY_LOW_TECH_MIN_FACTOR: Final[float] = 0.45

# Trần tổng penalty
PENALTY_MAX_TOTAL: Final[float] = 32.0

# ===========================================================================
# [DEFAULTS] Điểm mặc định khi JD không yêu cầu tiêu chí
# ===========================================================================

DEFAULT_SCORE_NO_SKILLS: Final[float] = 100.0    # Không có must_have → không thể thiếu
DEFAULT_SCORE_NO_DOMAIN: Final[float] = 75.0
DEFAULT_SCORE_NO_EDUCATION: Final[float] = 75.0
DEFAULT_SCORE_NO_LANG_CERT: Final[float] = 75.0
