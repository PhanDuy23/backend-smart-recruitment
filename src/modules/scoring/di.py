"""Dependency injection cho scoring module.

Tất cả scorer là stateless — scope APP (singleton per process).
CvScoringOrchestrator nhận IScoringService qua DI.
"""

from dishka import Provider, Scope

from modules.scoring.application.cv_scoring_orchestrator import CvScoringOrchestrator
from modules.scoring.application.use_cases.ranking_eval import (
    GetSessionRankingEvalHandler,
    PutSessionRankingEvalHandler,
    RunFixtureRankingEvalHandler,
)
from modules.scoring.application.scorers.domain_scorer import DomainScorer
from modules.scoring.application.scorers.education_scorer import EducationScorer
from modules.scoring.application.scorers.exp_depth_scorer import ExpDepthScorer
from modules.scoring.application.scorers.hard_filter import HardFilter
from modules.scoring.application.scorers.lang_cert_scorer import LangCertScorer
from modules.scoring.application.scorers.penalty_calculator import PenaltyCalculator
from modules.scoring.application.scorers.tech_skills_scorer import TechSkillsScorer
from modules.scoring.application.scoring_service import ScoringService
from modules.scoring.domain.interfaces import (
    IDomainScorer,
    IEducationScorer,
    IExpDepthScorer,
    IHardFilter,
    ILangCertScorer,
    IPenaltyCalculator,
    IScoringService,
    ITechSkillsScorer,
)

scoring_provider = Provider(scope=Scope.APP)

# Sub-scorers
scoring_provider.provide(HardFilter, provides=IHardFilter)
scoring_provider.provide(TechSkillsScorer, provides=ITechSkillsScorer)
scoring_provider.provide(ExpDepthScorer, provides=IExpDepthScorer)
scoring_provider.provide(DomainScorer, provides=IDomainScorer)
scoring_provider.provide(EducationScorer, provides=IEducationScorer)
scoring_provider.provide(LangCertScorer, provides=ILangCertScorer)
scoring_provider.provide(PenaltyCalculator, provides=IPenaltyCalculator)

# Aggregator
scoring_provider.provide(ScoringService, provides=IScoringService)

# Orchestrator (dùng bởi UploadAndExtractCvHandler)
scoring_provider.provide(CvScoringOrchestrator)

ranking_eval_provider = Provider(scope=Scope.REQUEST)
ranking_eval_provider.provide(GetSessionRankingEvalHandler)
ranking_eval_provider.provide(PutSessionRankingEvalHandler)
ranking_eval_provider.provide(RunFixtureRankingEvalHandler)
