# Task Analysis & Decomposition Architecture

This document details the **Task Analyzer** and **Task Decomposer** subsystem implemented in **Day 3** of the **Trust-Aware Dynamic Multi-Agent Orchestration Platform**.

---

## 1. Architectural Workflow

```mermaid
flowchart TD
    User([User Natural Language Task]) --> API["API Layer (/api/v1/tasks/analyze, /decompose)"]
    API --> TaskService["TaskService"]
    
    subgraph Task_Analysis_Layer ["1. Task Analysis (TaskAnalyzer)"]
        TA["TaskAnalyzer (RuleBased / Future LLM)"]
        CapDetect["Capability Detector (Keywords & Semantics)"]
        CompEval["Complexity Evaluator (Signal Heuristics)"]
        DecompDecision["Decomposition Decision Engine"]
        
        TA --> CapDetect
        TA --> CompEval
        TA --> DecompDecision
    end
    
    subgraph Task_Decomposition_Layer ["2. Task Decomposition (TaskDecomposer)"]
        TD["TaskDecomposer"]
        StratData["Data Analysis 5-Stage Pipeline"]
        StratCode["Coding 4-Stage Pipeline"]
        StratSec["Security 4-Stage Pipeline"]
        StratRes["Research 4-Stage Pipeline"]
        StratMulti["Multi-Domain Parallel Branching DAG"]
        
        DAGValidator["DAG Validator (Cycle & Dependency Checker)"]
        
        TD --> StratData
        TD --> StratCode
        TD --> StratSec
        TD --> StratRes
        TD --> StratMulti
        TD --> DAGValidator
    end
    
    subgraph Persistence_Layer ["3. Database Persistence"]
        DBTask[("Task Record (tasks table)")]
        DBSubTask[("SubTask Records (subtasks table)")]
    end
    
    TaskService --> TA
    TA -->|TaskAnalysisResult| TD
    TD -->|SubTask DAG| TaskService
    TaskService --> DBTask
    DBTask --> DBSubTask
    TaskService -->|Structured DAG Output| User
```

---

## 2. Task Analysis Engine (`TaskAnalyzer`)

The `TaskAnalyzer` translates unstructured user prompts into structured metadata without making premature agent allocations.

### Extensible Base Interface
```python
class BaseTaskAnalyzer(ABC):
    @abstractmethod
    def analyze(self, description: str, context: Optional[dict] = None) -> TaskAnalysisResult:
        pass
```
*Current Implementation: `RuleBasedTaskAnalyzer` (deterministic heuristics and regex matching). The architecture is designed so `LLMTaskAnalyzer` or `HybridTaskAnalyzer` can be dropped in seamlessly in Phase 10.*

### Capability & Domain Extraction
The analyzer extracts required specialized capabilities across 6 core capability clusters:
- `data_analysis`, `statistics`
- `coding`, `code_generation`
- `research`, `web_search`
- `security_analysis`, `threat_detection`
- `verification`
- `summarization`, `report_generation`

### Complexity & Decomposition Decision Heuristics
Complexity is evaluated from multiple orthogonal signals:
1. **Capability Diversity**: Number of distinct specialized capabilities required.
2. **Structural Length & Clauses**: Presence of sequencing conjunctions (`then`, `after`, `additionally`).
3. **Complexity Tokens**: Keywords signaling deep analysis (`comprehensive`, `anomalies`, `end-to-end`, `verify`).
4. **Decomposition Threshold**: Tasks with $\ge 2$ capabilities or `HIGH`/`CRITICAL` complexity require decomposition; simple one-step tasks (`LOW` complexity) remain atomic single-subtask units.

---

## 3. Task Decomposition Engine (`TaskDecomposer`)

The `TaskDecomposer` transforms analyzed tasks into a Directed Acyclic Graph (DAG) of executable subtasks with explicit dependencies and required capability contracts.

### Subtask DAG Specifications

#### Data Analysis Pipeline (5 Stages)
```text
S1: Data Ingestion & Schema Profiling [data_analysis] (deps: [])
    ↓
S2: Pattern & Anomaly Detection [data_analysis, statistics] (deps: [S1])
    ↓
S3: Contextual Root Cause Analysis [data_analysis, research] (deps: [S2])
    ↓
S4: Statistical Consistency Verification [verification] (deps: [S3])
    ↓
S5: Final Analysis & Executive Summary Report [summarization, report_generation] (deps: [S4])
```

#### Multi-Domain Pipeline with Parallel Branches
```text
                     S1: Scope & Requirement Mapping [research]
                                    /        \
                                   /          \
  S2: Domain & Data Processing                 S3: Parallel Security Screening
   [data_analysis, coding] (deps: [S1])         [security_analysis] (deps: [S1])
                                   \          /
                                    \        /
                    S4: Joint Verification & Integrity Check
                           [verification] (deps: [S2, S3])
                                        ↓
                  S5: Comprehensive Multi-Domain Deliverable
                      [summarization, report_generation] (deps: [S4])
```

### DAG Cycle & Dependency Validation
All generated subtask graphs are validated via **Kahn's Topological Sorting Algorithm** (`validate_dag()`). If any cyclic dependency or missing predecessor is detected, a `CyclicDependencyException` is raised before downstream scheduling or database persistence.

---

## 4. End-to-End API Example

### Request: `POST /api/v1/tasks/decompose`
```json
{
  "description": "Analyze this customer dataset, detect unusual behavior, explain the findings, verify the conclusions, and create a final report."
}
```

### Response:
```json
{
  "task_id": null,
  "description": "Analyze this customer dataset, detect unusual behavior, explain the findings, verify the conclusions, and create a final report.",
  "task_type": "DATA_ANALYSIS",
  "complexity": "HIGH",
  "requires_decomposition": true,
  "total_subtasks": 5,
  "subtasks": [
    {
      "id": "S1",
      "task_id": null,
      "title": "Inspect dataset and ingest records",
      "description": "Load, validate schema, and profile dataset for task...",
      "required_capabilities": ["data_analysis"],
      "priority": "HIGH",
      "dependencies": [],
      "estimated_complexity": "LOW",
      "status": "PENDING",
      "input_context": {},
      "expected_output": {"schema_validated": true, "record_count": "int"}
    },
    {
      "id": "S2",
      "task_id": null,
      "title": "Detect unusual patterns and anomalies",
      "description": "Apply statistical anomaly detection algorithms on ingested data.",
      "required_capabilities": ["data_analysis", "statistics"],
      "priority": "HIGH",
      "dependencies": ["S1"],
      "estimated_complexity": "MEDIUM",
      "status": "PENDING",
      "input_context": {"source_subtask": "S1"},
      "expected_output": {"anomalies_detected": "list", "statistical_metrics": "dict"}
    },
    {
      "id": "S3",
      "task_id": null,
      "title": "Contextualize and explain detected patterns",
      "description": "Synthesize root cause analysis for identified anomalies and trends.",
      "required_capabilities": ["data_analysis", "research"],
      "priority": "MEDIUM",
      "dependencies": ["S2"],
      "estimated_complexity": "MEDIUM",
      "status": "PENDING",
      "input_context": {"source_subtask": "S2"},
      "expected_output": {"pattern_explanations": "list"}
    },
    {
      "id": "S4",
      "task_id": null,
      "title": "Verify conclusions and statistical consistency",
      "description": "Cross-check statistical significance and validate analytical deductions.",
      "required_capabilities": ["verification"],
      "priority": "HIGH",
      "dependencies": ["S3"],
      "estimated_complexity": "LOW",
      "status": "PENDING",
      "input_context": {"source_subtask": "S3"},
      "expected_output": {"verified": true, "confidence_score": "float"}
    },
    {
      "id": "S5",
      "task_id": null,
      "title": "Generate final analysis report",
      "description": "Compile executive summary, metrics visualization tables, and recommendations.",
      "required_capabilities": ["summarization", "report_generation"],
      "priority": "MEDIUM",
      "dependencies": ["S4"],
      "estimated_complexity": "LOW",
      "status": "PENDING",
      "input_context": {"source_subtasks": ["S1", "S2", "S3", "S4"]},
      "expected_output": {"report_markdown": "str", "status": "completed"}
    }
  ]
}
```
