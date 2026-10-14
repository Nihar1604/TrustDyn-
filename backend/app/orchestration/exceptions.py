"""Exceptions specific to orchestration, task analysis, workflow planning, state transitions, trust engine,
and dynamic agent selection."""

from app.core.exceptions import AppException


class OrchestrationException(AppException):
    """Base exception for orchestration engine errors."""

    def __init__(
        self,
        message: str,
        code: str = "ORCHESTRATION_ERROR",
        status_code: int = 500,
        details=None,
    ):
        super().__init__(message=message, code=code, status_code=status_code, details=details)


class TaskAnalysisException(OrchestrationException):
    """Raised when task analysis fails to parse or classify user intent."""

    def __init__(self, message: str = "Failed to analyze task", details=None):
        super().__init__(
            message=message,
            code="TASK_ANALYSIS_ERROR",
            status_code=422,
            details=details,
        )


class TaskDecompositionException(OrchestrationException):
    """Raised when task decomposition fails to generate a valid subtask graph."""

    def __init__(self, message: str = "Failed to decompose task", details=None):
        super().__init__(
            message=message,
            code="TASK_DECOMPOSITION_ERROR",
            status_code=422,
            details=details,
        )


class CyclicDependencyException(TaskDecompositionException):
    """Raised when subtask dependencies form a cycle in the DAG."""

    def __init__(
        self,
        message: str = "Cyclic dependency detected in subtask execution graph",
        details=None,
    ):
        super().__init__(
            message=message,
            details=details,
        )


class InvalidStateTransitionException(OrchestrationException):
    """Raised when an invalid state transition is attempted on a workflow or subtask."""

    def __init__(
        self,
        entity_type: str,
        current_state: str,
        target_state: str,
        message: str = None,
        details=None,
    ):
        msg = message or f"Cannot transition {entity_type} from state '{current_state}' to '{target_state}'"
        super().__init__(
            message=msg,
            code="INVALID_STATE_TRANSITION",
            status_code=400,
            details=details
            or {"entity_type": entity_type, "current_state": current_state, "target_state": target_state},
        )


class WorkflowNotFoundException(OrchestrationException):
    """Raised when a requested workflow is not found in the database."""

    def __init__(self, workflow_id: str):
        super().__init__(
            message=f"Workflow with ID '{workflow_id}' was not found",
            code="WORKFLOW_NOT_FOUND",
            status_code=404,
            details={"workflow_id": workflow_id},
        )


class WorkflowStepNotFoundException(OrchestrationException):
    """Raised when a requested workflow step is not found in the database."""

    def __init__(self, step_id: str, workflow_id: str = None):
        super().__init__(
            message=f"Workflow step with ID '{step_id}' was not found",
            code="WORKFLOW_STEP_NOT_FOUND",
            status_code=404,
            details={"step_id": step_id, "workflow_id": workflow_id},
        )


class WorkflowExecutionException(OrchestrationException):
    """Raised when an execution or scheduling violation occurs in a workflow."""

    def __init__(self, message: str, details=None):
        super().__init__(
            message=message,
            code="WORKFLOW_EXECUTION_ERROR",
            status_code=400,
            details=details,
        )


class TrustException(AppException):
    """Base exception for trust engine and profile evaluation errors."""

    def __init__(
        self,
        message: str = "Trust engine error",
        code: str = "TRUST_ERROR",
        status_code: int = 500,
        details=None,
    ):
        super().__init__(message=message, code=code, status_code=status_code, details=details)


class TrustProfileNotFoundException(TrustException):
    """Raised when an agent trust profile does not exist."""

    def __init__(self, agent_id: str):
        super().__init__(
            message=f"Trust profile for agent '{agent_id}' was not found",
            code="TRUST_PROFILE_NOT_FOUND",
            status_code=404,
            details={"agent_id": agent_id},
        )


class InvalidTrustObservationException(TrustException):
    """Raised when a submitted trust observation contains invalid or conflicting metrics."""

    def __init__(self, message: str, details=None):
        super().__init__(
            message=message,
            code="INVALID_TRUST_OBSERVATION",
            status_code=422,
            details=details,
        )


class InvalidTrustConfigurationException(TrustException):
    """Raised when trust parameters or component weights violate constraints."""

    def __init__(self, message: str, details=None):
        super().__init__(
            message=message,
            code="INVALID_TRUST_CONFIG",
            status_code=400,
            details=details,
        )


class TrustUpdateException(TrustException):
    """Raised when applying a trust update fails."""

    def __init__(self, message: str, details=None):
        super().__init__(
            message=message,
            code="TRUST_UPDATE_ERROR",
            status_code=500,
            details=details,
        )


class AgentSelectionException(AppException):
    """Base exception for dynamic agent selection errors."""

    def __init__(
        self,
        message: str = "Agent selection error",
        code: str = "AGENT_SELECTION_ERROR",
        status_code: int = 500,
        details=None,
    ):
        super().__init__(message=message, code=code, status_code=status_code, details=details)


class NoEligibleAgentException(AgentSelectionException):
    """Raised when no candidate agent satisfies the eligibility constraints for a subtask."""

    def __init__(
        self,
        message: str = "No eligible agent available for this task or workflow step",
        details=None,
    ):
        super().__init__(
            message=message,
            code="NO_ELIGIBLE_AGENT",
            status_code=422,
            details=details,
        )


class InvalidSelectionRequestException(AgentSelectionException):
    """Raised when an agent selection request payload is malformed or inconsistent."""

    def __init__(self, message: str, details=None):
        super().__init__(
            message=message,
            code="INVALID_SELECTION_REQUEST",
            status_code=422,
            details=details,
        )


class SecurityException(AppException):
    """Base exception for security monitoring and policy enforcement errors."""

    def __init__(
        self,
        message: str = "Security monitoring error",
        code: str = "SECURITY_ERROR",
        status_code: int = 400,
        details=None,
    ):
        super().__init__(message=message, code=code, status_code=status_code, details=details)


class SecurityViolationException(SecurityException):
    """Raised when an agent execution or task payload triggers a critical security violation."""

    def __init__(self, message: str, details=None):
        super().__init__(
            message=message,
            code="SECURITY_VIOLATION",
            status_code=403,
            details=details,
        )


class PromptInjectionDetectedException(SecurityViolationException):
    """Raised when prompt injection indicators are detected in input or task payloads."""

    def __init__(self, message: str = "Prompt injection attempt detected", details=None):
        super().__init__(
            message=message,
            details=details,
        )
        self.code = "PROMPT_INJECTION_DETECTED"


class UnauthorizedActionException(SecurityViolationException):
    """Raised when an agent attempts an unauthorized tool invocation or action."""

    def __init__(self, message: str = "Unauthorized action or tool invocation", details=None):
        super().__init__(
            message=message,
            details=details,
        )
        self.code = "UNAUTHORIZED_ACTION"


class HighRiskAgentException(SecurityException):
    """Raised when an agent is rejected due to excessive risk evaluation score."""

    def __init__(self, message: str = "Agent risk score exceeds acceptable security limits", details=None):
        super().__init__(
            message=message,
            code="HIGH_RISK_AGENT",
            status_code=422,
            details=details,
        )


class RiskAssessmentException(AppException):
    """Raised when risk evaluation calculation fails or parameters are invalid."""

    def __init__(self, message: str = "Risk assessment error", details=None):
        super().__init__(
            message=message,
            code="RISK_ASSESSMENT_ERROR",
            status_code=500,
            details=details,
        )


class RecoveryException(AppException):
    """Base exception for workflow step failure recovery and agent replacement."""

    def __init__(
        self,
        message: str = "Workflow step recovery error",
        code: str = "RECOVERY_ERROR",
        status_code: int = 500,
        details=None,
    ):
        super().__init__(message=message, code=code, status_code=status_code, details=details)


class RecoveryExhaustedException(RecoveryException):
    """Raised when all retry and agent replacement avenues for a step have been exhausted."""

    def __init__(self, message: str = "All recovery attempts and replacements exhausted", details=None):
        super().__init__(
            message=message,
            code="RECOVERY_EXHAUSTED",
            status_code=422,
            details=details,
        )


class UnrecoverableSecurityViolationException(RecoveryException):
    """Raised when an unrecoverable security incident terminates execution."""

    def __init__(self, message: str = "Unrecoverable security breach prevents continuation", details=None):
        super().__init__(
            message=message,
            code="UNRECOVERABLE_SECURITY_VIOLATION",
            status_code=403,
            details=details,
        )


class NoReplacementAgentAvailableException(RecoveryException):
    """Raised when no qualified replacement candidate is available in the registry."""

    def __init__(self, message: str = "No eligible replacement agent available", details=None):
        super().__init__(
            message=message,
            code="NO_REPLACEMENT_AGENT_AVAILABLE",
            status_code=422,
            details=details,
        )
