"""CLI command handlers for Machine Learning Predictive Intelligence & Learning Engine."""

import argparse
import json

from app.cli.context import get_cli_db
from app.cli.display import (
    Colors,
    colorize,
    print_card,
    print_error,
    print_header,
    print_success,
    print_table,
    print_warning,
)
from app.core.config import get_settings
from app.ml.dataset_builder import DatasetBuilder
from app.ml.model_registry import default_model_registry
from app.ml.prediction_service import default_prediction_service
from app.ml.training import MLTrainingService
from app.models.agent import Agent


def handle_ml_status(args: argparse.Namespace) -> int:
    """Display Machine Learning subsystem status, models available, and dataset statistics."""
    as_json = getattr(args, "json", False)
    settings = get_settings()

    models = default_model_registry.list_models()
    active_models = [m for m in models if m.status == "ACTIVE"]

    with get_cli_db() as db:
        builder = DatasetBuilder(min_samples=settings.ml_min_training_samples)
        dataset = builder.build_from_db(db=db)
        stats = dataset.statistics

    payload = {
        "ml_enabled": settings.ml_enabled,
        "models_count": len(models),
        "active_models_count": len(active_models),
        "active_models": [m.model_name for m in active_models],
        "model_dir": settings.ml_model_dir,
        "min_training_samples": settings.ml_min_training_samples,
        "dataset_statistics": stats.to_dict(),
    }

    if as_json:
        print(json.dumps(payload, indent=2))
        return 0

    print_header("MACHINE LEARNING PREDICTIVE INTELLIGENCE", "Advisory ML models & baseline learning engine")

    ml_status_str = (
        colorize("ENABLED", Colors.BRIGHT_GREEN) if settings.ml_enabled else colorize("DISABLED", Colors.BRIGHT_RED)
    )
    data_status_str = (
        colorize("SUFFICIENT", Colors.BRIGHT_GREEN)
        if stats.is_sufficient
        else colorize("INSUFFICIENT", Colors.BRIGHT_YELLOW)
    )

    summary_items = [
        ("ML Predictive Engine", ml_status_str),
        ("Active Model Artifacts", f"{len(active_models)} online"),
        ("Model Directory", settings.ml_model_dir),
        ("Historical Telemetry Samples", f"{stats.total_rows} recorded"),
        ("Data Sufficiency Status", data_status_str),
        ("Minimum Required Samples", str(settings.ml_min_training_samples)),
    ]
    print_card("ML Engine Diagnostic Summary", summary_items)

    if active_models:
        print(f"\n{Colors.BOLD}Registered Active Models:{Colors.RESET}")
        headers = ["Model Name", "Type", "Version", "Trained Samples", "Timestamp"]
        rows = [
            [
                m.model_name,
                m.model_type,
                m.version,
                str(m.training_samples),
                m.training_timestamp[:19].replace("T", " "),
            ]
            for m in active_models
        ]
        print_table(headers, rows)
    else:
        print_warning("No trained model artifacts currently active. Run 'python -m app.cli ml train' to initialize.")

    return 0


def handle_ml_dataset(args: argparse.Namespace) -> int:
    """Inspect the extracted ML training dataset profile and data quality metrics."""
    as_json = getattr(args, "json", False)
    settings = get_settings()

    with get_cli_db() as db:
        builder = DatasetBuilder(min_samples=settings.ml_min_training_samples)
        dataset = builder.build_from_db(db=db)
        stats = dataset.statistics

    if as_json:
        print(json.dumps(stats.to_dict(), indent=2))
        return 0

    print_header("ML DATASET & QUALITY PROFILE", "Historical execution telemetry feature matrix")

    suff_color = Colors.BRIGHT_GREEN if stats.is_sufficient else Colors.BRIGHT_YELLOW
    items = [
        ("Total Telemetry Rows", str(stats.total_rows)),
        ("Successful Executions", str(stats.successful_rows)),
        ("Failed Executions", str(stats.failed_rows)),
        ("Anomalous Profiles", str(stats.anomaly_rows)),
        ("Unique Agents Tracked", str(stats.unique_agents)),
        ("Unique Task Categories", str(stats.unique_task_categories)),
        ("Feature Vector Dimension", f"{stats.feature_count} features"),
        ("Missing Values Imputed", str(stats.missing_value_count)),
        ("Training Sufficiency", colorize(stats.status_message, suff_color)),
    ]
    print_card("Dataset Statistical Profile", items)
    return 0


def handle_ml_train(args: argparse.Namespace) -> int:
    """Train all three baseline ML models and register artifacts in the model registry."""
    as_json = getattr(args, "json", False)
    force_synthetic = getattr(args, "synthetic", False)
    version = getattr(args, "version", "1.0.0")

    trainer = MLTrainingService()

    with get_cli_db() as db:
        res = trainer.train_all(
            db=db,
            force_synthetic=force_synthetic,
            version=version,
        )

    if as_json:
        print(json.dumps(res.to_dict(), indent=2))
        return 0 if res.status == "SUCCESS" else 1

    print_header("MODEL TRAINING & REGISTRATION", f"Baseline training pipeline (version {version})")

    if res.status == "SUCCESS":
        print_success(f"{res.message} in {res.training_duration_ms:.1f}ms")

        # Failure Predictor Card
        fp_m = res.failure_predictor_metrics
        fp_items = [
            ("Accuracy", f"{fp_m.get('accuracy', 0.0):.2%}"),
            ("Precision", f"{fp_m.get('precision', 0.0):.2%}"),
            ("Recall", f"{fp_m.get('recall', 0.0):.2%}"),
            ("F1 Score", f"{fp_m.get('f1', 0.0):.2%}"),
            ("ROC-AUC", f"{fp_m.get('roc_auc', 0.0):.3f}" if fp_m.get("roc_auc") is not None else "N/A"),
        ]
        print_card("Failure Predictor (Logistic Regression)", fp_items)

        # Anomaly Detector Card
        ad_m = res.anomaly_detector_metrics
        ad_items = [
            ("Anomaly Count", str(ad_m.get("anomaly_count", 0))),
            ("Anomaly Ratio", f"{ad_m.get('anomaly_ratio', 0.0):.2%}"),
            ("Score Range", f"[{ad_m.get('score_min', 0.0):.3f}, {ad_m.get('score_max', 0.0):.3f}]"),
            ("Mean Anomaly Score", f"{ad_m.get('score_mean', 0.0):.3f}"),
        ]
        print_card("Anomaly Detector (Isolation Forest)", ad_items)

        # Performance Predictor Card
        pp_m = res.performance_predictor_metrics
        pp_items = [
            ("Mean Absolute Error (MAE)", f"{pp_m.get('mae', 0.0):.4f}"),
            ("Root Mean Squared Error (RMSE)", f"{pp_m.get('rmse', 0.0):.4f}"),
            ("R² Score", f"{pp_m.get('r2', 0.0):.3f}" if pp_m.get("r2") is not None else "N/A"),
        ]
        print_card("Performance Predictor (Random Forest)", pp_items)
        return 0
    else:
        print_warning(f"Training status: {res.status}")
        print(f"{Colors.DIM}{res.message}{Colors.RESET}")
        print("\nTip: To run initial benchmarking before collecting telemetry, use '--synthetic':")
        print(f"  {Colors.BOLD}python -m app.cli ml train --synthetic{Colors.RESET}")
        return 1


def handle_ml_evaluate(args: argparse.Namespace) -> int:
    """Evaluate registered active models against historical evaluation dataset."""
    as_json = getattr(args, "json", False)
    models = default_model_registry.list_models()
    active_models = [m for m in models if m.status == "ACTIVE"]

    if as_json:
        print(json.dumps([m.to_dict() for m in active_models], indent=2))
        return 0

    print_header("MODEL EVALUATION BENCHMARKS", "Statistical evaluation of active model artifacts")
    if not active_models:
        print_warning("No active models registered. Train models with 'python -m app.cli ml train'.")
        return 1

    headers = ["Model Name", "Type", "Version", "Key Evaluation Metrics"]
    rows = []
    for m in active_models:
        met = m.metrics
        met_str = ", ".join([f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in list(met.items())[:3]])
        rows.append([m.model_name, m.model_type, m.version, met_str])

    print_table(headers, rows)
    return 0


def handle_ml_predict(args: argparse.Namespace) -> int:
    """Execute advisory ML predictions for a specified candidate agent and task specification."""
    as_json = getattr(args, "json", False)
    agent_id = args.agent
    task_spec = args.task or "Execute general computational orchestration subtask"
    complexity = args.complexity or "MEDIUM"

    with get_cli_db() as db:
        # Resolve agent
        agent = (
            db.query(Agent)
            .filter((Agent.id == agent_id) | (Agent.id.startswith(agent_id)) | (Agent.name == agent_id))
            .first()
        )
        if not agent:
            print_error(f"Agent '{agent_id}' not found in registry.")
            return 1

        resolved_agent_id = agent.id
        resolved_agent_name = agent.name
        resolved_agent_type = agent.agent_type or "GENERAL"

        task_ctx = {
            "specification": task_spec,
            "complexity": complexity,
            "agent_id": resolved_agent_id,
        }

        # Run advisory predictions
        pred_fail = default_prediction_service.predict_failure(
            agent_id=resolved_agent_id,
            task_context=task_ctx,
            db=db,
        )
        pred_anom = default_prediction_service.predict_anomaly(
            execution_context=task_ctx,
            db=db,
        )
        pred_perf = default_prediction_service.predict_performance(
            agent_id=resolved_agent_id,
            task_context=task_ctx,
            db=db,
        )

    payload = {
        "agent_id": resolved_agent_id,
        "agent_name": resolved_agent_name,
        "agent_type": resolved_agent_type,
        "task_specification": task_spec,
        "complexity": complexity,
        "failure_prediction": pred_fail.to_dict(),
        "anomaly_prediction": pred_anom.to_dict(),
        "performance_prediction": pred_perf.to_dict(),
    }

    if as_json:
        print(json.dumps(payload, indent=2))
        return 0

    print_header("ML ADVISORY INFERENCE", f"Candidate: {resolved_agent_name} ({resolved_agent_id[:8]}...)")

    fail_p = pred_fail.prediction if pred_fail.prediction is not None else 0.5
    fail_color = Colors.BRIGHT_RED if fail_p >= 0.5 else Colors.BRIGHT_GREEN
    anom_verdict = (
        colorize("ANOMALY DETECTED", Colors.BRIGHT_RED)
        if pred_anom.is_positive
        else colorize("NOMINAL PROFILE", Colors.BRIGHT_GREEN)
    )
    perf_s = pred_perf.prediction if pred_perf.prediction is not None else 0.5

    items = [
        ("Candidate Agent", f"{resolved_agent_name} ({resolved_agent_type})"),
        ("Target Task Complexity", complexity),
        ("P(Failure)", colorize(f"{fail_p:.2%}", fail_color)),
        ("Anomaly Status", anom_verdict),
        ("Predicted Performance Score", f"{perf_s:.3f} / 1.000"),
        ("Model Confidence", f"{pred_fail.confidence:.2%}"),
        ("Governance Notice", "Advisory only; deterministic policy engine retains authority"),
    ]
    print_card("Advisory Prediction Summary", items)

    # Narrative explainability
    if pred_fail.explanation and pred_fail.explanation.get("narrative"):
        print(f"\n{Colors.BOLD}Explainability Narrative:{Colors.RESET}")
        print(f"{Colors.DIM}{pred_fail.explanation['narrative']}{Colors.RESET}\n")

    return 0


def handle_ml_models(args: argparse.Namespace) -> int:
    """List all registered versioned ML models and artifact storage paths."""
    as_json = getattr(args, "json", False)
    models = default_model_registry.list_models()

    if as_json:
        print(json.dumps([m.to_dict() for m in models], indent=2))
        return 0

    print_header("REGISTERED ML MODELS", "Tracked artifacts in model registry")
    if not models:
        print_warning("No model artifacts registered in manifest.json. Train models to populate.")
        return 0

    headers = ["Model Name", "Type", "Version", "Status", "Samples", "Model Path"]
    rows = []
    for m in models:
        st_color = Colors.BRIGHT_GREEN if m.status == "ACTIVE" else Colors.DIM
        rows.append(
            [
                m.model_name,
                m.model_type,
                m.version,
                colorize(m.status, st_color),
                str(m.training_samples),
                m.model_path[-38:] if len(m.model_path) > 38 else m.model_path,
            ]
        )
    print_table(headers, rows)
    return 0


def register_ml_commands(subparsers: argparse._SubParsersAction) -> None:
    """Register 'ml' subcommands into top-level CLI argument parser."""
    ml_parser = subparsers.add_parser(
        "ml",
        help="Machine Learning predictive intelligence, training, and explainability",
    )
    ml_subs = ml_parser.add_subparsers(dest="ml_subcommand", help="ML subcommands")

    # ml status
    status_p = ml_subs.add_parser("status", help="Show ML engine status, models online, and data sufficiency")
    status_p.add_argument("--json", action="store_true", help="Output status in JSON format")
    status_p.set_defaults(func=handle_ml_status)

    # ml dataset
    dataset_p = ml_subs.add_parser("dataset", help="Inspect training dataset profile and quality")
    dataset_p.add_argument("--json", action="store_true", help="Output dataset statistics in JSON format")
    dataset_p.set_defaults(func=handle_ml_dataset)

    # ml train
    train_p = ml_subs.add_parser("train", help="Train baseline ML models and register artifacts")
    train_p.add_argument("--synthetic", action="store_true", help="Bootstrap with synthetic dataset for benchmarking")
    train_p.add_argument("--version", default="1.0.0", help="Model version identifier")
    train_p.add_argument("--json", action="store_true", help="Output training results in JSON format")
    train_p.set_defaults(func=handle_ml_train)

    # ml evaluate
    eval_p = ml_subs.add_parser("evaluate", help="Evaluate active model metrics")
    eval_p.add_argument("--json", action="store_true", help="Output evaluation in JSON format")
    eval_p.set_defaults(func=handle_ml_evaluate)

    # ml predict
    predict_p = ml_subs.add_parser("predict", help="Execute advisory ML inference for an agent candidate")
    predict_p.add_argument("--agent", required=True, help="Agent UUID, prefix, or name")
    predict_p.add_argument("--task", help="Task specification description")
    predict_p.add_argument("--complexity", choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"], default="MEDIUM")
    predict_p.add_argument("--json", action="store_true", help="Output prediction in JSON format")
    predict_p.set_defaults(func=handle_ml_predict)

    # ml models
    models_p = ml_subs.add_parser("models", help="List registered models in manifest")
    models_p.add_argument("--json", action="store_true", help="Output registered models in JSON format")
    models_p.set_defaults(func=handle_ml_models)
