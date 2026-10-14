"""Task Analyzer module extracting task category, required capabilities, complexity, and decomposition requirements."""

import re
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Set

from app.models.task import TaskComplexity, TaskPriority, TaskType
from app.orchestration.exceptions import TaskAnalysisException
from app.schemas.task import TaskAnalysisResult


class BaseTaskAnalyzer(ABC):
    """Abstract base class for task analysis engines (Rule-based, LLM, or Hybrid)."""

    @abstractmethod
    def analyze(
        self,
        description: str,
        context: Optional[dict] = None,
    ) -> TaskAnalysisResult:
        """Analyze a user task description and return structured analysis."""
        pass


class RuleBasedTaskAnalyzer(BaseTaskAnalyzer):
    """Deterministic rule-based task analyzer utilizing regex patterns and semantic heuristics."""

    # Domain keyword patterns
    CAPABILITY_PATTERNS: Dict[str, List[str]] = {
        "data_analysis": [
            r"\bdataset\b",
            r"\bdata\b",
            r"\bcsv\b",
            r"\bstatistics\b",
            r"\bstatistical\b",
            r"\bdistribution\b",
            r"\bpandas\b",
            r"\bsql\b",
            r"\banomal(y|ies)\b",
            r"\bmetrics\b",
            r"\boutlier(s)?\b",
            r"\btable\b",
            r"\bpattern(s)?\b",
            r"\bdata analysis\b",
        ],
        "statistics": [
            r"\bstatistic(s|al)?\b",
            r"\bdistribution\b",
            r"\bmetrics\b",
            r"\banomal(y|ies)\b",
            r"\boutlier(s)?\b",
            r"\bunusual\b",
            r"\bpattern(s)?\b",
        ],
        "coding": [
            r"\bcode\b",
            r"\bcoding\b",
            r"\bprogramming\b",
            r"\bpython\b",
            r"\bjavascript\b",
            r"\bscript\b",
            r"\bfunction\b",
            r"\bdebug(ging)?\b",
            r"\balgorithm\b",
            r"\brefactor(ing)?\b",
            r"\bimplement(ation)?\b",
            r"\bclass(es)?\b",
            r"\bsyntax\b",
            r"\bprogram\b",
            r"\bbackend\b",
            r"\bfrontend\b",
            r"\bapi\b",
        ],
        "research": [
            r"\bresearch\b",
            r"\binvestigate\b",
            r"\bfind information\b",
            r"\bweb search\b",
            r"\bsearch\b",
            r"\bpaper(s)?\b",
            r"\bliterature\b",
            r"\bexplore\b",
            r"\bsurvey\b",
            r"\bstudy\b",
            r"\bcompare\b",
            r"\bsynthesize\b",
        ],
        "security_analysis": [
            r"\bsecur(e|ity)\b",
            r"\bvulnerabilit(y|ies)\b",
            r"\bthreat(s)?\b",
            r"\battack(s)?\b",
            r"\binjection\b",
            r"\baudit\b",
            r"\brisk(s)?\b",
            r"\bbreach\b",
            r"\bexploit\b",
            r"\bsanitiz(e|ation)\b",
            r"\bguard\b",
            r"\bprompt injection\b",
        ],
        "verification": [
            r"\bverif(y|ication)\b",
            r"\bfact check(ing)?\b",
            r"\bvalidat(e|ion)\b",
            r"\bcheck\b",
            r"\bquality assurance\b",
            r"\bqa\b",
            r"\bconsistency\b",
            r"\bconclusions\b",
        ],
        "summarization": [
            r"\bsummar(y|ize|ization)\b",
            r"\breport\b",
            r"\bconclusion(s)?\b",
            r"\boverview\b",
            r"\bdigest\b",
            r"\bbrief\b",
            r"\bcreate a report\b",
            r"\bprepare a report\b",
            r"\bgenerate a report\b",
        ],
    }

    # Complex workflow indicators
    COMPLEXITY_INDICATORS: List[str] = [
        r"\bcomplex\b",
        r"\bcomprehensive\b",
        r"\bdeep\b",
        r"\banalyze\b",
        r"\bexplain\b",
        r"\bverify\b",
        r"\bcompare\b",
        r"\bend-to-end\b",
        r"\bdetect anomalies\b",
        r"\bstep by step\b",
        r"\bmulti-stage\b",
    ]

    def analyze(
        self,
        description: str,
        context: Optional[dict] = None,
    ) -> TaskAnalysisResult:
        """Analyze task description using deterministic pattern matching and heuristics."""
        if not description or not description.strip():
            raise TaskAnalysisException(message="Task description cannot be empty")

        clean_text = description.strip().lower()

        # 1. Detect required capabilities
        detected_capabilities: Set[str] = set()
        for cap, patterns in self.CAPABILITY_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, clean_text):
                    detected_capabilities.add(cap)
                    break

        # If data_analysis detected and patterns/metrics involved, ensure statistics capability
        if "data_analysis" in detected_capabilities and (
            "statistic" in clean_text or "pattern" in clean_text or "anomal" in clean_text
        ):
            detected_capabilities.add("statistics")

        # 2. Determine Task Type
        primary_domains = [
            c for c in detected_capabilities if c in ["data_analysis", "coding", "research", "security_analysis"]
        ]

        if len(primary_domains) > 1:
            task_type = TaskType.MULTI_DOMAIN
        elif "data_analysis" in detected_capabilities:
            task_type = TaskType.DATA_ANALYSIS
        elif "coding" in detected_capabilities:
            task_type = TaskType.CODING
        elif "security_analysis" in detected_capabilities:
            task_type = TaskType.SECURITY
        elif "research" in detected_capabilities:
            task_type = TaskType.RESEARCH
        else:
            task_type = TaskType.GENERAL

        # 3. Determine Complexity Heuristics
        complexity_score = 0

        # Factor A: Capability diversity
        complexity_score += len(detected_capabilities) * 2

        # Factor B: Word count and sentence structure
        words = clean_text.split()
        if len(words) > 25:
            complexity_score += 4
        elif len(words) > 12:
            complexity_score += 2

        # Factor C: Complex keyword presence
        for indicator in self.COMPLEXITY_INDICATORS:
            if re.search(indicator, clean_text):
                complexity_score += 2

        # Factor D: Action verbs / sequencing tokens
        conjunctions = len(re.findall(r"\b(and|then|after|also|before|finally|additionally)\b", clean_text))
        complexity_score += conjunctions

        # Map score to Complexity enum
        if complexity_score >= 8 or (len(detected_capabilities) >= 3 and len(words) > 10):
            complexity = TaskComplexity.HIGH
        elif complexity_score >= 4 or len(detected_capabilities) >= 2:
            complexity = TaskComplexity.MEDIUM
        else:
            complexity = TaskComplexity.LOW

        # Critical override for explicit high-risk tasks
        if "exploit" in clean_text and "breach" in clean_text:
            complexity = TaskComplexity.CRITICAL

        # 4. Determine Decomposition Decision
        # Tasks with HIGH/CRITICAL complexity or >= 2 capabilities or composite structure require decomposition
        is_simple_greeting = len(words) <= 4 and task_type == TaskType.GENERAL
        is_single_trivial_action = (
            complexity == TaskComplexity.LOW
            and len(detected_capabilities) <= 1
            and (
                "hello" in clean_text
                or "reverse" in clean_text
                or "say" in clean_text
                or "print" in clean_text
                or len(words) <= 6
            )
        )

        requires_decomp = not (is_simple_greeting or is_single_trivial_action) and (
            complexity in [TaskComplexity.HIGH, TaskComplexity.CRITICAL]
            or len(detected_capabilities) >= 2
            or len(words) > 12
        )

        # Ensure capabilities list is sorted for deterministic responses
        cap_list = sorted(list(detected_capabilities))

        # Default fallback if no specific capability matched
        if not cap_list:
            cap_list = ["general_assistance"]

        reasoning = (
            f"Detected {len(cap_list)} capabilities: {cap_list}. "
            f"Classified as {task_type.value} with {complexity.value} complexity."
        )

        return TaskAnalysisResult(
            task_type=task_type,
            complexity=complexity,
            required_capabilities=cap_list,
            requires_decomposition=requires_decomp,
            priority=TaskPriority.MEDIUM,
            confidence=0.95,
            reasoning=reasoning,
        )


task_analyzer = RuleBasedTaskAnalyzer()
