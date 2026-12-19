
import csv
import html

from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = PROJECT_ROOT / "evaluation" / "reports"

CLASSIFICATION_HISTORY = (
    REPORT_DIR / "classification-history.csv"
)

DIAGNOSTIC_HISTORY = (
    REPORT_DIR / "diagnostic-history.csv"
)

OUTPUT_PATH = (
    REPORT_DIR / "smartassist-quality-dashboard.html"
)


def load_history(path, required_columns):
    """Load and validate a historical CSV."""

    if not path.exists():
        raise FileNotFoundError(
            f"Historical data not found: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError(f"Missing CSV headers: {path.name}")

        missing = required_columns - set(reader.fieldnames)

        if missing:
            raise ValueError(
                f"Missing columns in {path.name}: {sorted(missing)}"
            )

        records = list(reader)

    if not records:
        raise ValueError(f"No records found in {path.name}")

    return sorted(
        records,
        key=lambda item: item["generated_at_utc"]
    )


def numeric(value):
    """Convert historical CSV values to numbers."""

    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid numeric dashboard value: {value!r}")


def display_number(value, suffix=""):
    """Format a numeric dashboard value."""

    return f"{numeric(value):,.2f}{suffix}"


def trend(records, field):
    """Compare the latest result with the previous result."""

    if len(records) < 2:
        return "Baseline established", "neutral"

    previous = numeric(records[-2][field])
    latest = numeric(records[-1][field])

    change = round(latest - previous, 2)

    if change > 0:
        return f"Improved by {change:.2f} percentage points", "positive"

    if change < 0:
        return f"Declined by {abs(change):.2f} percentage points", "negative"

    return "Unchanged", "neutral"


def make_metric_card(label, value, detail=""):
    return f"""
    <div class="metric-card">
        <div class="metric-label">{html.escape(str(label))}</div>
        <div class="metric-value">{html.escape(str(value))}</div>
        <div class="metric-detail">{html.escape(str(detail))}</div>
    </div>
    """


def make_table(headers, rows):
    """Create an HTML table safely."""

    header_html = "".join(
        f"<th>{html.escape(str(header))}</th>"
        for header in headers
    )

    row_html = ""

    for row in rows:
        cells = "".join(
            f"<td>{html.escape(str(value))}</td>"
            for value in row
        )

        row_html += f"<tr>{cells}</tr>"

    return f"""
    <div class="table-wrap">
        <table>
            <thead><tr>{header_html}</tr></thead>
            <tbody>{row_html}</tbody>
        </table>
    </div>
    """


def build_dashboard(classification_records, diagnostic_records):
    """Generate the combined offline quality dashboard."""

    classification = classification_records[-1]
    diagnostic = diagnostic_records[-1]

    classification_trend = trend(
        classification_records,
        "exact_accuracy_pct"
    )

    diagnostic_trend = trend(
        diagnostic_records,
        "overall_accuracy_pct"
    )

    classification_cards = "".join([
        make_metric_card(
            "Classification accuracy",
            display_number(
                classification["exact_accuracy_pct"], "%"
            ),
            "All-case accuracy, including failed API requests"
        ),
        make_metric_card(
            "Execution coverage",
            display_number(
                classification["execution_coverage_pct"], "%"
            ),
            f"{classification['successful_predictions']} successful predictions"
        ),
        make_metric_card(
            "Classification cases",
            classification["total_cases"],
            "Labelled evaluation cases"
        ),
        make_metric_card(
            "API errors",
            classification["api_errors"],
            "Unsuccessful classification requests"
        )
    ])

    intent_rows = []

    intent_fields = sorted(
        key for key in classification
        if key.endswith("_recall_pct")
    )

    for field in intent_fields:
        intent = field[:-len("_recall_pct")]

        support = classification.get(
            f"{intent}_support", "N/A"
        )

        correct = classification.get(
            f"{intent}_correct", "N/A"
        )

        intent_rows.append([
            intent,
            f"{correct}/{support}",
            display_number(classification[field], "%")
        ])

    function_fields = sorted(
        key for key in diagnostic
        if key.startswith("get_") or key.startswith("detect_")
        if key.endswith("_accuracy_pct")
    )

    function_rows = []

    for field in function_fields:
        function_name = field[:-len("_accuracy_pct")]

        total = diagnostic.get(
            f"{function_name}_total", "N/A"
        )

        passed = diagnostic.get(
            f"{function_name}_passed", "N/A"
        )

        function_rows.append([
            function_name,
            f"{passed}/{total}",
            display_number(diagnostic[field], "%")
        ])

    safety_cards = "".join([
        make_metric_card(
            "Sensitivity / recall",
            display_number(
                diagnostic["sensitivity_pct"], "%"
            ),
            "Genuine hazards detected in the evaluation set"
        ),
        make_metric_card(
            "Specificity",
            display_number(
                diagnostic["specificity_pct"], "%"
            ),
            "Non-hazards correctly rejected"
        ),
        make_metric_card(
            "False positives",
            diagnostic["false_positives"],
            "Non-hazards incorrectly flagged"
        ),
        make_metric_card(
            "False negatives",
            diagnostic["false_negatives"],
            "Hazards missed in the evaluation set"
        )
    ])

    diagnostic_cards = "".join([
        make_metric_card(
            "Diagnostic accuracy",
            display_number(
                diagnostic["overall_accuracy_pct"], "%"
            ),
            "All diagnostic evaluation cases"
        ),
        make_metric_card(
            "Diagnostic action accuracy",
            display_number(
                diagnostic["action_accuracy_pct"], "%"
            ),
            "Diagnostic workflow outputs"
        ),
        make_metric_card(
            "Safety accuracy",
            display_number(
                diagnostic["safety_accuracy_pct"], "%"
            ),
            "Electrical safety screening cases"
        ),
        make_metric_card(
            "Critical safety failures",
            diagnostic["critical_safety_failures"],
            "Critical cases not passed"
        )
    ])

    html_document = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>SmartAssist AI — Quality Dashboard</title>

<style>
* {{ box-sizing: border-box; }}

body {{
    margin: 0;
    background: #f4f6fa;
    color: #172033;
    font-family: Arial, sans-serif;
}}

.container {{
    max-width: 1180px;
    margin: auto;
    padding: 30px 22px;
}}

.header {{
    background: #172b4d;
    color: white;
    padding: 30px;
    border-radius: 14px;
    margin-bottom: 26px;
}}

.header h1 {{
    margin: 0 0 10px;
    font-size: 29px;
}}

.header p {{
    color: #d3def0;
    margin: 5px 0;
}}

.section {{
    margin: 28px 0;
}}

.section h2 {{
    font-size: 21px;
    margin-bottom: 14px;
}}

.metrics {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 15px;
}}

.metric-card {{
    background: white;
    border: 1px solid #e1e6ef;
    border-radius: 12px;
    padding: 20px;
    min-height: 125px;
}}

.metric-label {{
    color: #64748b;
    font-size: 13px;
}}

.metric-value {{
    font-size: 29px;
    font-weight: 700;
    margin: 12px 0 8px;
}}

.metric-detail {{
    color: #8490a3;
    font-size: 12px;
}}

.panel {{
    background: white;
    padding: 20px;
    border: 1px solid #e1e6ef;
    border-radius: 12px;
    margin-top: 15px;
}}

.table-wrap {{
    overflow-x: auto;
}}

table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
}}

th, td {{
    padding: 12px;
    text-align: left;
    border-bottom: 1px solid #edf0f5;
}}

th {{
    color: #64748b;
    background: #f8fafc;
}}

.trend {{
    display: inline-block;
    padding: 7px 12px;
    border-radius: 20px;
    font-size: 12px;
}}

.positive {{
    background: #dcfce7;
    color: #166534;
}}

.negative {{
    background: #fee2e2;
    color: #991b1b;
}}

.neutral {{
    background: #e2e8f0;
    color: #475569;
}}

.note {{
    background: white;
    border-left: 4px solid #94a3b8;
    padding: 17px;
    border-radius: 6px;
    color: #64748b;
    font-size: 13px;
    line-height: 1.6;
}}

.footer {{
    color: #8792a5;
    font-size: 12px;
    text-align: center;
    margin: 35px 0 10px;
}}

@media(max-width: 600px) {{
    .container {{ padding: 15px; }}
    .header h1 {{ font-size: 23px; }}
}}
</style>
</head>

<body>
<div class="container">

<div class="header">
    <h1>SmartAssist AI</h1>
    <p>Product Quality & Reliability Dashboard</p>
    <p>Generated: {html.escape(datetime.now(timezone.utc).isoformat(timespec="seconds"))}</p>
</div>

<section class="section">
    <h2>01 — AI Classification Performance</h2>
    <div class="metrics">
        {classification_cards}
    </div>
    <div class="panel">
        <h3>Per-intent recall</h3>
        {make_table(
            ["Intent", "Correct / Total", "Recall"],
            intent_rows
        )}
        <p>
            Trend:
            <span class="trend {classification_trend[1]}">
                {html.escape(classification_trend[0])}
            </span>
        </p>
    </div>
</section>

<section class="section">
    <h2>02 — Diagnostic Workflow Performance</h2>
    <div class="metrics">
        {diagnostic_cards}
    </div>
    <div class="panel">
        <h3>Function-level accuracy</h3>
        {make_table(
            ["Diagnostic function", "Passed / Total", "Accuracy"],
            function_rows
        )}
        <p>
            Trend:
            <span class="trend {diagnostic_trend[1]}">
                {html.escape(diagnostic_trend[0])}
            </span>
        </p>
    </div>
</section>

<section class="section">
    <h2>03 — Electrical Safety Performance</h2>
    <div class="metrics">
        {safety_cards}
    </div>
    <div class="panel">
        <h3>Safety confusion matrix</h3>
        {make_table(
            ["Metric", "Result"],
            [
                ["True positives", diagnostic["true_positives"]],
                ["True negatives", diagnostic["true_negatives"]],
                ["False positives", diagnostic["false_positives"]],
                ["False negatives", diagnostic["false_negatives"]]
            ]
        )}
    </div>
</section>

<div class="note">
    <strong>Evaluation note:</strong>
    These scores represent performance on the saved, curated
    evaluation datasets. They are not independent production
    performance estimates or certification of electrical safety.
    Classification and diagnostic metrics are intentionally
    reported separately.
    <br><br>
    Classification report:
    {html.escape(classification["report_file"])}
    <br>
    Diagnostic report:
    {html.escape(diagnostic["report_file"])}
</div>

<div class="footer">
    SmartAssist AI · Sternet Smart Homes · Offline Quality Dashboard
</div>

</div>
</body>
</html>
"""

    return html_document


def run_dashboard():
    """Load both historical scorecards and create the dashboard."""

    classification_records = load_history(
        CLASSIFICATION_HISTORY,
        {
            "generated_at_utc",
            "report_file",
            "total_cases",
            "successful_predictions",
            "api_errors",
            "execution_coverage_pct",
            "exact_accuracy_pct",
        }
    )

    diagnostic_records = load_history(
        DIAGNOSTIC_HISTORY,
        {
            "generated_at_utc",
            "report_file",
            "total_cases",
            "overall_accuracy_pct",
            "action_accuracy_pct",
            "safety_accuracy_pct",
            "critical_safety_failures",
            "execution_errors",
            "true_positives",
            "true_negatives",
            "false_positives",
            "false_negatives",
            "sensitivity_pct",
            "specificity_pct",
        }
    )

    document = build_dashboard(
        classification_records,
        diagnostic_records
    )

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_PATH.write_text(
        document,
        encoding="utf-8"
    )

    print("=" * 60)
    print("       SMARTASSIST AI - QUALITY DASHBOARD")
    print("=" * 60)

    print("Classification accuracy:",
          classification_records[-1]["exact_accuracy_pct"], "%")

    print("Diagnostic accuracy:",
          diagnostic_records[-1]["overall_accuracy_pct"], "%")

    print("Classification history records:",
          len(classification_records))

    print("Diagnostic history records:",
          len(diagnostic_records))

    print("\nDashboard saved:", OUTPUT_PATH)
    print("=" * 60)

    return OUTPUT_PATH


if __name__ == "__main__":
    run_dashboard()
