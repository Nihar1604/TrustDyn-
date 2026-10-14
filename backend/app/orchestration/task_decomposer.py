"""Task Decomposer module translating high-level tasks into dependency-aware SubTask DAGs."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from app.models.task import TaskComplexity, TaskPriority, TaskType
from app.orchestration.exceptions import CyclicDependencyException, TaskDecompositionException
from app.schemas.task import SubTaskCreate, TaskAnalysisResult


def validate_dag(subtasks: List[SubTaskCreate]) -> None:
    """Validate that the subtask graph forms a valid Directed Acyclic Graph (DAG) with no cycles."""
    task_ids = {st.id for st in subtasks if st.id}
    adj_list: Dict[str, List[str]] = {st.id: [] for st in subtasks if st.id}
    in_degree: Dict[str, int] = {st.id: 0 for st in subtasks if st.id}

    for st in subtasks:
        if not st.id:
            continue
        for dep in st.dependencies:
            if dep not in task_ids:
                raise TaskDecompositionException(message=f"Subtask '{st.id}' references unknown dependency '{dep}'")
            adj_list[dep].append(st.id)
            in_degree[st.id] += 1

    # Kahn's algorithm for topological sorting / cycle detection
    queue = [st_id for st_id, deg in in_degree.items() if deg == 0]
    visited_count = 0

    while queue:
        curr = queue.pop(0)
        visited_count += 1
        for neighbor in adj_list[curr]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    if visited_count != len(task_ids):
        raise CyclicDependencyException(
            message=f"Cycle detected in subtask dependency graph. Visited {visited_count} of {len(task_ids)} nodes."
        )


class BaseTaskDecomposer(ABC):
    """Abstract base class for task decomposition strategies."""

    @abstractmethod
    def decompose(
        self,
        analysis: TaskAnalysisResult,
        description: str,
        context: Optional[dict] = None,
    ) -> List[SubTaskCreate]:
        """Decompose a task into an ordered, dependency-aware list of subtasks."""
        pass


class RuleBasedTaskDecomposer(BaseTaskDecomposer):
    """Deterministic rule-based task decomposer generating structured DAG execution pipelines."""

    def decompose(
        self,
        analysis: TaskAnalysisResult,
        description: str,
        context: Optional[dict] = None,
    ) -> List[SubTaskCreate]:
        """Decompose a task based on its inferred domain, capabilities, and complexity."""
        context = context or {}

        # 1. Simple task path (Single subtask)
        if not analysis.requires_decomposition:
            subtask = SubTaskCreate(
                id="S1",
                title=f"Execute: {description[:80].strip()}",
                description=description,
                required_capabilities=analysis.required_capabilities,
                priority=analysis.priority,
                dependencies=[],
                estimated_complexity=analysis.complexity,
                input_context=context,
                expected_output={"format": "direct_execution_result"},
            )
            return [subtask]

        # 2. Domain-specific composite decomposition pipelines
        if analysis.task_type == TaskType.DATA_ANALYSIS:
            subtasks = self._decompose_data_analysis(description, context)
        elif analysis.task_type == TaskType.CODING:
            subtasks = self._decompose_coding(description, context)
        elif analysis.task_type == TaskType.SECURITY:
            subtasks = self._decompose_security(description, context)
        elif analysis.task_type == TaskType.RESEARCH:
            subtasks = self._decompose_research(description, context)
        elif analysis.task_type == TaskType.MULTI_DOMAIN:
            subtasks = self._decompose_multi_domain(description, analysis, context)
        else:
            subtasks = self._decompose_general_composite(description, analysis, context)

        # Validate DAG acyclicity
        validate_dag(subtasks)
        return subtasks

    def _decompose_data_analysis(self, description: str, context: dict) -> List[SubTaskCreate]:
        """Generate a 5-stage Data Analysis DAG."""
        return [
            SubTaskCreate(
                id="S1",
                title="Inspect dataset and ingest records",
                description=f"Load, validate schema, and profile dataset for task: '{description}'",
                required_capabilities=["data_analysis"],
                priority=TaskPriority.HIGH,
                dependencies=[],
                estimated_complexity=TaskComplexity.LOW,
                input_context=context,
                expected_output={"schema_validated": True, "record_count": "int"},
            ),
            SubTaskCreate(
                id="S2",
                title="Detect unusual patterns and anomalies",
                description="Apply statistical anomaly detection algorithms on ingested data.",
                required_capabilities=["data_analysis", "statistics"],
                priority=TaskPriority.HIGH,
                dependencies=["S1"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S1"},
                expected_output={"anomalies_detected": "list", "statistical_metrics": "dict"},
            ),
            SubTaskCreate(
                id="S3",
                title="Contextualize and explain detected patterns",
                description="Synthesize root cause analysis for identified anomalies and trends.",
                required_capabilities=["data_analysis", "research"],
                priority=TaskPriority.MEDIUM,
                dependencies=["S2"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S2"},
                expected_output={"pattern_explanations": "list"},
            ),
            SubTaskCreate(
                id="S4",
                title="Verify conclusions and statistical consistency",
                description="Cross-check statistical significance and validate analytical deductions.",
                required_capabilities=["verification"],
                priority=TaskPriority.HIGH,
                dependencies=["S3"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtask": "S3"},
                expected_output={"verified": True, "confidence_score": "float"},
            ),
            SubTaskCreate(
                id="S5",
                title="Generate final analysis report",
                description="Compile executive summary, metrics visualization tables, and recommendations.",
                required_capabilities=["summarization", "report_generation"],
                priority=TaskPriority.MEDIUM,
                dependencies=["S4"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtasks": ["S1", "S2", "S3", "S4"]},
                expected_output={"report_markdown": "str", "status": "completed"},
            ),
        ]

    def _decompose_coding(self, description: str, context: dict) -> List[SubTaskCreate]:
        """Generate a 4-stage Software Engineering / Coding DAG."""
        return [
            SubTaskCreate(
                id="S1",
                title="Analyze technical requirements and interface contracts",
                description=f"Extract functional specs, constraints, and dependencies for: '{description}'",
                required_capabilities=["research", "coding"],
                priority=TaskPriority.HIGH,
                dependencies=[],
                estimated_complexity=TaskComplexity.LOW,
                input_context=context,
                expected_output={"technical_spec": "dict"},
            ),
            SubTaskCreate(
                id="S2",
                title="Design software architecture and algorithmic logic",
                description="Formulate data structures, class schemas, and algorithm complexity boundaries.",
                required_capabilities=["coding"],
                priority=TaskPriority.HIGH,
                dependencies=["S1"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S1"},
                expected_output={"design_plan": "str"},
            ),
            SubTaskCreate(
                id="S3",
                title="Implement code solution and unit test cases",
                description="Write production-grade source code following modern patterns.",
                required_capabilities=["coding", "code_generation"],
                priority=TaskPriority.HIGH,
                dependencies=["S2"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S2"},
                expected_output={"source_code": "str", "tests": "str"},
            ),
            SubTaskCreate(
                id="S4",
                title="Validate code quality, run tests, and verify syntax",
                description="Execute automated tests and verify compliance against requirements.",
                required_capabilities=["verification", "coding"],
                priority=TaskPriority.HIGH,
                dependencies=["S3"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtask": "S3"},
                expected_output={"tests_passed": True, "coverage": "float"},
            ),
        ]

    def _decompose_security(self, description: str, context: dict) -> List[SubTaskCreate]:
        """Generate a 4-stage Security Analysis DAG."""
        return [
            SubTaskCreate(
                id="S1",
                title="Profile target architecture and attack surface",
                description=f"Map target endpoints, inputs, and threat vectors for: '{description}'",
                required_capabilities=["security_analysis"],
                priority=TaskPriority.HIGH,
                dependencies=[],
                estimated_complexity=TaskComplexity.LOW,
                input_context=context,
                expected_output={"threat_surface": "dict"},
            ),
            SubTaskCreate(
                id="S2",
                title="Identify vulnerabilities and assess risk scores",
                description="Scan for prompt injections, memory leaks, permission violations, and CVEs.",
                required_capabilities=["security_analysis", "threat_detection"],
                priority=TaskPriority.HIGH,
                dependencies=["S1"],
                estimated_complexity=TaskComplexity.HIGH,
                input_context={"source_subtask": "S1"},
                expected_output={"vulnerabilities": "list", "risk_level": "str"},
            ),
            SubTaskCreate(
                id="S3",
                title="Verify findings and evaluate exploitability",
                description=(
                    "Validate that identified vulnerabilities are true positives " "with exploit proof-of-concept."
                ),
                required_capabilities=["security_analysis", "verification"],
                priority=TaskPriority.HIGH,
                dependencies=["S2"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S2"},
                expected_output={"verified_threats": "list"},
            ),
            SubTaskCreate(
                id="S4",
                title="Generate security audit and mitigation report",
                description="Formulate remediation guidelines, patch recommendations, and security advisories.",
                required_capabilities=["security_analysis", "summarization"],
                priority=TaskPriority.MEDIUM,
                dependencies=["S3"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtasks": ["S1", "S2", "S3"]},
                expected_output={"security_audit_report": "str"},
            ),
        ]

    def _decompose_research(self, description: str, context: dict) -> List[SubTaskCreate]:
        """Generate a 4-stage Research DAG."""
        return [
            SubTaskCreate(
                id="S1",
                title="Perform literature survey and web search discovery",
                description=f"Gather relevant papers, documentation, and empirical studies for: '{description}'",
                required_capabilities=["research", "web_search"],
                priority=TaskPriority.HIGH,
                dependencies=[],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context=context,
                expected_output={"sources": "list", "raw_extracts": "list"},
            ),
            SubTaskCreate(
                id="S2",
                title="Synthesize and extract key domain findings",
                description="Analyze gathered information and extract core comparative arguments.",
                required_capabilities=["research", "summarization"],
                priority=TaskPriority.MEDIUM,
                dependencies=["S1"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S1"},
                expected_output={"synthesis": "dict"},
            ),
            SubTaskCreate(
                id="S3",
                title="Verify citations and factual claim consistency",
                description="Check factual truth, author citations, and reference validity.",
                required_capabilities=["verification", "research"],
                priority=TaskPriority.HIGH,
                dependencies=["S2"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtask": "S2"},
                expected_output={"verified_claims": "list"},
            ),
            SubTaskCreate(
                id="S4",
                title="Draft research brief and executive digest",
                description="Structure cohesive academic brief with executive takeaways.",
                required_capabilities=["summarization", "report_generation"],
                priority=TaskPriority.MEDIUM,
                dependencies=["S3"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtasks": ["S1", "S2", "S3"]},
                expected_output={"research_brief": "str"},
            ),
        ]

    def _decompose_multi_domain(
        self, description: str, analysis: TaskAnalysisResult, context: dict
    ) -> List[SubTaskCreate]:
        """Generate a Multi-Domain DAG with parallel execution branches."""
        # S1 (Initiation) -> [S2 (Data/Code analysis) || S3 (Security audit)] -> S4 (Verification) -> S5 (Synthesis)
        return [
            SubTaskCreate(
                id="S1",
                title="Analyze multi-domain scope and coordinate requirements",
                description=f"Decompose cross-domain scope for: '{description}'",
                required_capabilities=["research"],
                priority=TaskPriority.HIGH,
                dependencies=[],
                estimated_complexity=TaskComplexity.LOW,
                input_context=context,
                expected_output={"scope": "dict"},
            ),
            SubTaskCreate(
                id="S2",
                title="Perform domain processing and data transformation",
                description="Execute core analytical and implementation workflows in parallel.",
                required_capabilities=["data_analysis", "coding"],
                priority=TaskPriority.HIGH,
                dependencies=["S1"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S1"},
                expected_output={"domain_results": "dict"},
            ),
            SubTaskCreate(
                id="S3",
                title="Conduct parallel security screening and risk evaluation",
                description="Execute independent threat and policy auditing in parallel with domain processing.",
                required_capabilities=["security_analysis"],
                priority=TaskPriority.HIGH,
                dependencies=["S1"],  # Parallel branch with S2!
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S1"},
                expected_output={"security_audit": "dict"},
            ),
            SubTaskCreate(
                id="S4",
                title="Verify joint multi-domain output integrity",
                description="Validate combined outputs from domain processing (S2) and security audit (S3).",
                required_capabilities=["verification"],
                priority=TaskPriority.HIGH,
                dependencies=["S2", "S3"],  # Join step!
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtasks": ["S2", "S3"]},
                expected_output={"joint_verified": True},
            ),
            SubTaskCreate(
                id="S5",
                title="Compile comprehensive multi-domain deliverables",
                description="Synthesize final cross-functional report and artifact deliverables.",
                required_capabilities=["summarization", "report_generation"],
                priority=TaskPriority.MEDIUM,
                dependencies=["S4"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtasks": ["S1", "S2", "S3", "S4"]},
                expected_output={"final_deliverable": "dict"},
            ),
        ]

    def _decompose_general_composite(
        self, description: str, analysis: TaskAnalysisResult, context: dict
    ) -> List[SubTaskCreate]:
        """Generate a generic 3-stage composite DAG."""
        return [
            SubTaskCreate(
                id="S1",
                title="Information gathering and initial processing",
                description=f"Gather context and preprocess inputs for: '{description}'",
                required_capabilities=["research"],
                priority=TaskPriority.HIGH,
                dependencies=[],
                estimated_complexity=TaskComplexity.LOW,
                input_context=context,
                expected_output={"context_ready": True},
            ),
            SubTaskCreate(
                id="S2",
                title="Core workflow execution",
                description="Execute primary task objectives.",
                required_capabilities=analysis.required_capabilities or ["general_assistance"],
                priority=TaskPriority.HIGH,
                dependencies=["S1"],
                estimated_complexity=TaskComplexity.MEDIUM,
                input_context={"source_subtask": "S1"},
                expected_output={"execution_results": "dict"},
            ),
            SubTaskCreate(
                id="S3",
                title="Review and synthesize final deliverables",
                description="Verify and format output for user delivery.",
                required_capabilities=["summarization", "verification"],
                priority=TaskPriority.MEDIUM,
                dependencies=["S2"],
                estimated_complexity=TaskComplexity.LOW,
                input_context={"source_subtask": "S2"},
                expected_output={"final_result": "str"},
            ),
        ]


task_decomposer = RuleBasedTaskDecomposer()
