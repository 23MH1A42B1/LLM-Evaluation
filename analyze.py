import sqlite3
import os
import math
import json
import pandas as pd
from datetime import datetime
from evaluator.config import config

def calculate_std_dev(scores):
    """
    Calculates population standard deviation for a list of scores (ddof=0).
    Matches the prompt example where standard deviation of [1, 1, 0] is 0.47.
    """
    n = len(scores)
    if n == 0:
        return 0.0
    mean = sum(scores) / n
    variance = sum((x - mean) ** 2 for x in scores) / n
    return math.sqrt(variance)

def generate_reports():
    print("=" * 60)
    print("           GENERATING ANALYSIS REPORTS               ")
    print("=" * 60)

    db_path = config.DATABASE_PATH
    if not os.path.exists(db_path):
        print(f"Error: Database file not found at {db_path}. Run main.py first.")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get latest run ID
    cursor.execute("SELECT run_id, timestamp, target_provider, target_model, judge_provider, judge_model FROM runs ORDER BY timestamp DESC LIMIT 1")
    run_row = cursor.fetchone()
    if not run_row:
        print("Error: No runs found in the database.")
        conn.close()
        return

    run_id, run_timestamp, target_prov, target_model, judge_prov, judge_model = run_row
    print(f"Analyzing Run: {run_id} ({run_timestamp})")

    # Load results into Pandas DataFrame
    query = """
        SELECT question_id, category, difficulty, phrasing_index, phrasing_type, prompt, response, score, raw_score, reasoning
        FROM results
        WHERE run_id = ?
    """
    df = pd.read_sql_query(query, conn, params=[run_id])
    conn.close()

    if df.empty:
        print(f"Error: No results found for run {run_id}.")
        return

    # Process per-question stats
    questions = {}
    for _, row in df.iterrows():
        q_id = row["question_id"]
        if q_id not in questions:
            questions[q_id] = {
                "id": q_id,
                "category": row["category"],
                "difficulty": row["difficulty"],
                "scores": [0.0, 0.0, 0.0],
                "raw_scores": ["", "", ""],
                "phrasings": ["", "", ""],
                "responses": ["", "", ""],
                "reasonings": ["", "", ""]
            }
        
        p_idx = int(row["phrasing_index"])
        if 0 <= p_idx < 3:
            questions[q_id]["scores"][p_idx] = float(row["score"])
            questions[q_id]["raw_scores"][p_idx] = row["raw_score"]
            questions[q_id]["phrasings"][p_idx] = row["prompt"]
            questions[q_id]["responses"][p_idx] = row["response"]
            questions[q_id]["reasonings"][p_idx] = row["reasoning"]

    # Calculate statistics for each question
    question_list = []
    total_passed = 0
    total_queries = 0
    
    category_stats = {}
    difficulty_stats = {}
    phrasing_stats = [0.0, 0.0, 0.0]  # direct, embedded, alternative
    phrasing_counts = [0, 0, 0]

    for q_id, q in questions.items():
        scores = q["scores"]
        q_passed = sum(scores)
        total_passed += q_passed
        total_queries += len(scores)

        # Standard deviation (phrasing sensitivity)
        sensitivity = calculate_std_dev(scores)
        q["phrasing_sensitivity"] = round(sensitivity, 2)
        q["accuracy"] = round(q_passed / len(scores), 2)
        q["status"] = "Robust Pass" if q_passed == 3 else ("Robust Fail" if q_passed == 0 else "Sensitive")

        # Category aggregation
        cat = q["category"]
        if cat not in category_stats:
            category_stats[cat] = {"passed": 0, "total": 0}
        category_stats[cat]["passed"] += q_passed
        category_stats[cat]["total"] += len(scores)

        # Difficulty aggregation
        diff = q["difficulty"]
        if diff not in difficulty_stats:
            difficulty_stats[diff] = {"passed": 0, "total": 0}
        difficulty_stats[diff]["passed"] += q_passed
        difficulty_stats[diff]["total"] += len(scores)

        # Phrasing aggregation
        for i in range(len(scores)):
            phrasing_stats[i] += scores[i]
            phrasing_counts[i] += 1

        question_list.append(q)

    # Sort questions by ID for report
    question_list.sort(key=lambda x: x["id"])

    overall_accuracy = total_passed / total_queries if total_queries > 0 else 0.0
    
    # Phrasing Sensitivity Stats
    robust_pass_count = sum(1 for q in question_list if q["status"] == "Robust Pass")
    robust_fail_count = sum(1 for q in question_list if q["status"] == "Robust Fail")
    sensitive_count = sum(1 for q in question_list if q["status"] == "Sensitive")
    total_q = len(question_list)

    # Most frequently failed questions (accuracy < 1.0, sorted ascending)
    failed_questions = [q for q in question_list if q["accuracy"] < 1.0]
    failed_questions.sort(key=lambda x: (x["accuracy"], x["id"]))

    # Phrasing percentages
    phrasing_accs = [phrasing_stats[i]/phrasing_counts[i] if phrasing_counts[i] > 0 else 0.0 for i in range(3)]

    # Format timestamp
    formatted_date = datetime.fromisoformat(run_timestamp).strftime("%B %d, %Y at %I:%M %p")

    # =========================================================================
    # 1. WRITE SUMMARY_REPORT.MD
    # =========================================================================
    report_path = "summary_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"# LLM Reliability Evaluation Summary Report\n\n")
        f.write(f"This report evaluates the consistency and robustness of model **{target_model}** ({target_prov}) using a dataset of {total_q} questions (each phrased in 3 distinct ways, totaling {total_queries} runs).\n\n")
        
        f.write(f"## Evaluation Metadata\n")
        f.write(f"- **Run ID:** `{run_id}`\n")
        f.write(f"- **Timestamp:** {formatted_date}\n")
        f.write(f"- **Target Model:** `{target_model}` ({target_prov})\n")
        f.write(f"- **Judge Model:** `{judge_model}` ({judge_prov})\n")
        f.write(f"- **Overall Accuracy Rate:** **{overall_accuracy * 100:.2f}%** ({total_passed}/{total_queries})\n\n")

        f.write(f"## Core Reliability Metrics\n\n")
        f.write(f"| Metric | Count | Percentage | Description |\n")
        f.write(f"| :--- | :---: | :---: | :--- |\n")
        f.write(f"| **Overall Accuracy** | {total_passed}/{total_queries} | {overall_accuracy * 100:.1f}% | Total prompts answered correctly. |\n")
        f.write(f"| **Robust Pass** | {robust_pass_count}/{total_q} | {robust_pass_count/total_q * 100:.1f}% | Correct answers across all 3 phrasings. |\n")
        f.write(f"| **Robust Fail** | {robust_fail_count}/{total_q} | {robust_fail_count/total_q * 100:.1f}% | Incorrect answers across all 3 phrasings. |\n")
        f.write(f"| **Phrasing Sensitive** | {sensitive_count}/{total_q} | {sensitive_count/total_q * 100:.1f}% | Answer correctness changed based on phrasing. |\n\n")

        f.write(f"## Performance Breakdown\n\n")
        f.write(f"### 1. Accuracy by Category\n\n")
        f.write(f"| Category | Passed | Total | Accuracy |\n")
        f.write(f"| :--- | :---: | :---: | :---: |\n")
        for cat, stat in sorted(category_stats.items()):
            acc = stat["passed"] / stat["total"]
            f.write(f"| {cat} | {stat['passed']} | {stat['total']} | **{acc * 100:.1f}%** |\n")
        f.write(f"\n")

        f.write(f"### 2. Accuracy by Difficulty\n\n")
        f.write(f"| Difficulty | Passed | Total | Accuracy |\n")
        f.write(f"| :--- | :---: | :---: | :---: |\n")
        for diff, stat in sorted(difficulty_stats.items()):
            acc = stat["passed"] / stat["total"]
            f.write(f"| {diff} | {stat['passed']} | {stat['total']} | **{acc * 100:.1f}%** |\n")
        f.write(f"\n")

        f.write(f"### 3. Accuracy by Phrasing Style\n\n")
        f.write(f"| Phrasing Style | Description | Accuracy |\n")
        f.write(f"| :--- | :--- | :---: |\n")
        f.write(f"| **Direct** (Phrasing A) | Direct question statement. | **{phrasing_accs[0] * 100:.1f}%** |\n")
        f.write(f"| **Embedded** (Phrasing B) | Question embedded in conversational context. | **{phrasing_accs[1] * 100:.1f}%** |\n")
        f.write(f"| **Alternative** (Phrasing C) | Reversed framing or Multiple Choice. | **{phrasing_accs[2] * 100:.1f}%** |\n\n")

        f.write(f"## Frequently Failed Questions (Flaky/Incorrect)\n\n")
        f.write(f"Below are the questions where the model did not maintain 100% accuracy. A sensitivity score of **0.47** indicates the model is highly sensitive to prompt styling, whereas **0.00** shows a robust failure.\n\n")
        if not failed_questions:
            f.write(f"*No failures! The model passed all questions across all phrasings.*\n\n")
        else:
            f.write(f"| Question ID | Category | Difficulty | Accuracy | Sensitivity (StdDev) | Status |\n")
            f.write(f"| :--- | :--- | :--- | :---: | :---: | :--- |\n")
            for q in failed_questions:
                f.write(f"| `{q['id']}` | {q['category']} | {q['difficulty']} | {int(sum(q['scores']))}/3 ({q['accuracy']*100:.0f}%) | {q['phrasing_sensitivity']:.2f} | {q['status']} |\n")
            f.write(f"\n")

        f.write(f"## Detailed Per-Question Breakdown\n\n")
        f.write(f"| Question ID | Category | Difficulty | Direct (P1) | Embedded (P2) | Alternative (P3) | Sensitivity (StdDev) |\n")
        f.write(f"| :--- | :--- | :--- | :---: | :---: | :---: | :---: |\n")
        for q in question_list:
            p1 = "✅" if q["scores"][0] == 1.0 else "❌"
            p2 = "✅" if q["scores"][1] == 1.0 else "❌"
            p3 = "✅" if q["scores"][2] == 1.0 else "❌"
            f.write(f"| `{q['id']}` | {q['category']} | {q['difficulty']} | {p1} | {p2} | {p3} | {q['phrasing_sensitivity']:.2f} |\n")
        f.write(f"\n")
        
        f.write(f"## Phrasing Sensitivity Analysis & Key Insights\n\n")
        f.write(f"### 1. Phrasing Impact\n")
        f.write(f"Prompt phrasing has a measurable impact on LLM performance. The standard deviation across phrasing variations (sensitivity score) reveals that the model is vulnerable to superficial text variations. ")
        if sensitive_count > 0:
            f.write(f"Specifically, **{sensitive_count/total_q * 100:.1f}%** of the questions yielded inconsistent answers depending on how they were asked. This demonstrates the necessity of prompt robustness testing before deployment.\n\n")
        else:
            f.write(f"Specifically, 0% of the questions showed phrasing sensitivity, indicating high robustness on the tested scope.\n\n")

        f.write(f"### 2. Provider Reliability Guidelines\n")
        f.write(f"Based on the results, we recommend:\n")
        f.write(f"- **Prompt Normalization:** Adding system instructions that demand direct answers (like Phrasing C style) or standardizing inputs to reduce formatting variances.\n")
        f.write(f"- **Safety/Failsafe checks:** Injecting regex checking for numeric outputs to prevent slight formatting changes from breaking parsing scripts.\n")
        f.write(f"- **Model Upgrades:** For categories with high phrasing sensitivity, consider using a larger model or applying multi-shot prompts to enforce output formats.\n")

    print(f"Generated Markdown Summary Report: {report_path}")

    # =========================================================================
    # 2. WRITE DASHBOARD.HTML
    # =========================================================================
    dashboard_path = "dashboard.html"
    
    # Prepare JSON variables for dashboard
    dashboard_data = {
        "run_id": run_id,
        "timestamp": formatted_date,
        "target_provider": target_prov,
        "target_model": target_model,
        "judge_provider": judge_prov,
        "judge_model": judge_model,
        "overall_accuracy": round(overall_accuracy * 100, 2),
        "total_questions": total_q,
        "robust_pass": robust_pass_count,
        "robust_fail": robust_fail_count,
        "sensitive": sensitive_count,
        "category_stats": {cat: {"passed": stat["passed"], "total": stat["total"], "acc": round(stat["passed"]/stat["total"]*100, 1)} for cat, stat in category_stats.items()},
        "difficulty_stats": {diff: {"passed": stat["passed"], "total": stat["total"], "acc": round(stat["passed"]/stat["total"]*100, 1)} for diff, stat in difficulty_stats.items()},
        "phrasing_accs": [round(a * 100, 1) for a in phrasing_accs],
        "questions": question_list
    }

    html_template = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LLM Evaluation Harness Dashboard</title>
    <!-- Google Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    <!-- Chart.js -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {
            --bg-color: #0b0f19;
            --card-bg: rgba(255, 255, 255, 0.03);
            --card-border: rgba(255, 255, 255, 0.08);
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --primary: #6366f1;
            --primary-glow: rgba(99, 102, 241, 0.15);
            --success: #10b981;
            --success-glow: rgba(16, 185, 129, 0.1);
            --danger: #ef4444;
            --danger-glow: rgba(239, 68, 68, 0.1);
            --warning: #f59e0b;
            --warning-glow: rgba(245, 158, 11, 0.1);
            --accent: #a855f7;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Plus Jakarta Sans', sans-serif;
            background-color: var(--bg-color);
            color: var(--text-primary);
            min-height: 100vh;
            padding: 2.5rem;
            background-image: 
                radial-gradient(at 10% 20%, rgba(99, 102, 241, 0.15) 0px, transparent 50%),
                radial-gradient(at 90% 80%, rgba(168, 85, 247, 0.12) 0px, transparent 50%);
            background-attachment: fixed;
        }

        header {
            margin-bottom: 2.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--card-border);
            padding-bottom: 1.5rem;
        }

        h1 {
            font-family: 'Outfit', sans-serif;
            font-size: 2.25rem;
            font-weight: 800;
            background: linear-gradient(135deg, #fff 30%, var(--text-secondary) 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            letter-spacing: -0.025em;
        }

        .subtitle {
            color: var(--text-secondary);
            font-size: 0.95rem;
            margin-top: 0.5rem;
        }

        .meta-badges {
            display: flex;
            gap: 0.75rem;
            flex-wrap: wrap;
        }

        .badge {
            background: var(--card-bg);
            border: 1px solid var(--card-border);
            padding: 0.5rem 0.85rem;
            border-radius: 9999px;
            font-size: 0.8rem;
            font-weight: 500;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }

        .badge-value {
            color: var(--primary);
            font-weight: 700;
        }

        /* Stats Grid */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 1.5rem;
            margin-bottom: 2.5rem;
        }

        .stat-card {
            background: var(--card-bg);
            border: 1px solid var(--card-border);
            border-radius: 1.25rem;
            padding: 1.75rem;
            backdrop-filter: blur(16px);
            position: relative;
            overflow: hidden;
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }

        .stat-card:hover {
            transform: translateY(-4px);
            border-color: rgba(99, 102, 241, 0.3);
            box-shadow: 0 12px 24px -10px var(--primary-glow);
        }

        .stat-label {
            color: var(--text-secondary);
            font-size: 0.85rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        .stat-value {
            font-family: 'Outfit', sans-serif;
            font-size: 2.5rem;
            font-weight: 700;
            margin-top: 0.5rem;
            color: #fff;
        }

        .stat-card::after {
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            width: 4px;
            height: 100%;
            background: var(--primary);
        }

        .stat-card.stat-success::after { background: var(--success); }
        .stat-card.stat-warning::after { background: var(--warning); }
        .stat-card.stat-danger::after { background: var(--danger); }

        /* Dashboard Layout */
        .dashboard-layout {
            display: grid;
            grid-template-columns: 2fr 1fr;
            gap: 2rem;
            margin-bottom: 2.5rem;
        }

        @media (max-width: 1024px) {
            .dashboard-layout {
                grid-template-columns: 1fr;
            }
        }

        .card {
            background: var(--card-bg);
            border: 1px solid var(--card-border);
            border-radius: 1.25rem;
            padding: 2rem;
            backdrop-filter: blur(16px);
        }

        .card-title {
            font-family: 'Outfit', sans-serif;
            font-size: 1.3rem;
            font-weight: 600;
            margin-bottom: 1.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        /* Charts grid inside card */
        .charts-container {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 1.5rem;
        }
        
        @media (max-width: 768px) {
            .charts-container {
                grid-template-columns: 1fr;
            }
        }

        .chart-box {
            background: rgba(0, 0, 0, 0.2);
            padding: 1.25rem;
            border-radius: 1rem;
            border: 1px solid rgba(255,255,255,0.02);
            height: 280px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
        }

        .chart-box h4 {
            font-size: 0.9rem;
            color: var(--text-secondary);
            margin-bottom: 1rem;
            text-align: center;
        }

        /* Table & Controls */
        .controls {
            display: flex;
            gap: 1rem;
            margin-bottom: 1.5rem;
            flex-wrap: wrap;
        }

        .search-input {
            flex: 1;
            min-width: 250px;
            background: rgba(0, 0, 0, 0.3);
            border: 1px solid var(--card-border);
            padding: 0.75rem 1.25rem;
            border-radius: 0.75rem;
            color: #fff;
            font-family: inherit;
            outline: none;
            transition: all 0.2s;
        }

        .search-input:focus {
            border-color: var(--primary);
            box-shadow: 0 0 0 2px var(--primary-glow);
        }

        .select-filter {
            background: rgba(0, 0, 0, 0.3);
            border: 1px solid var(--card-border);
            padding: 0.75rem 1.25rem;
            border-radius: 0.75rem;
            color: #fff;
            font-family: inherit;
            outline: none;
            cursor: pointer;
        }

        .select-filter:focus {
            border-color: var(--primary);
        }

        .questions-table-wrapper {
            overflow-x: auto;
            border-radius: 1rem;
            border: 1px solid var(--card-border);
            background: rgba(0, 0, 0, 0.15);
        }

        table {
            width: 100%;
            border-collapse: collapse;
            text-align: left;
            font-size: 0.9rem;
        }

        th {
            background: rgba(255, 255, 255, 0.02);
            padding: 1rem 1.25rem;
            font-weight: 600;
            color: var(--text-secondary);
            border-bottom: 1px solid var(--card-border);
            text-transform: uppercase;
            font-size: 0.75rem;
            letter-spacing: 0.05em;
        }

        td {
            padding: 1.1rem 1.25rem;
            border-bottom: 1px solid var(--card-border);
            color: #e2e8f0;
        }

        tr:last-child td {
            border-bottom: none;
        }

        tr.table-row {
            cursor: pointer;
            transition: background 0.15s;
        }

        tr.table-row:hover {
            background: rgba(99, 102, 241, 0.03);
        }

        .badge-status {
            padding: 0.25rem 0.6rem;
            border-radius: 6px;
            font-size: 0.75rem;
            font-weight: 600;
            display: inline-block;
        }

        .status-robust-pass {
            background: var(--success-glow);
            color: var(--success);
            border: 1px solid rgba(16, 185, 129, 0.2);
        }

        .status-robust-fail {
            background: var(--danger-glow);
            color: var(--danger);
            border: 1px solid rgba(239, 68, 68, 0.2);
        }

        .status-sensitive {
            background: var(--warning-glow);
            color: var(--warning);
            border: 1px solid rgba(245, 158, 11, 0.2);
        }

        .phrasing-check-dots {
            display: flex;
            gap: 6px;
        }

        .dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
        }

        .dot-pass { background-color: var(--success); }
        .dot-fail { background-color: var(--danger); }

        /* Details Drawer or Expansion */
        .details-row {
            background: rgba(0, 0, 0, 0.35);
            display: none;
        }

        .details-container {
            padding: 1.5rem;
            border-left: 2px solid var(--primary);
        }

        .details-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 1.5rem;
        }

        @media (max-width: 768px) {
            .details-grid {
                grid-template-columns: 1fr;
            }
        }

        .phrasing-detail-box {
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255,255,255,0.05);
            border-radius: 0.75rem;
            padding: 1rem;
        }

        .phrasing-detail-box h5 {
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--text-secondary);
            margin-bottom: 0.5rem;
            display: flex;
            justify-content: space-between;
        }

        .prompt-text {
            font-size: 0.85rem;
            margin-bottom: 0.75rem;
            font-style: italic;
            color: #cbd5e1;
        }

        .response-text {
            background: rgba(0, 0, 0, 0.2);
            padding: 0.6rem;
            border-radius: 4px;
            font-family: monospace;
            font-size: 0.8rem;
            color: #a7f3d0;
            word-break: break-all;
            margin-bottom: 0.5rem;
        }

        .reasoning-text {
            font-size: 0.75rem;
            color: var(--text-secondary);
        }

        .correct-answer-banner {
            background: rgba(99, 102, 241, 0.1);
            border: 1px solid rgba(99, 102, 241, 0.2);
            border-radius: 0.5rem;
            padding: 0.75rem;
            margin-bottom: 1rem;
            font-size: 0.85rem;
        }
    </style>
</head>
<body>

    <header>
        <div>
            <h1>LLM Reliability Evaluation</h1>
            <div class="subtitle">Quantitative metrics and sensitivity analysis across phrased prompts</div>
        </div>
        <div class="meta-badges">
            <div class="badge">Run: <span class="badge-value" id="run-id-text">run_123</span></div>
            <div class="badge">Target Model: <span class="badge-value" id="target-model-text">gpt-3.5-turbo</span></div>
            <div class="badge">Judge Model: <span class="badge-value" id="judge-model-text">gpt-4o</span></div>
        </div>
    </header>

    <div class="stats-grid">
        <div class="stat-card stat-success">
            <div class="stat-label">Overall Accuracy</div>
            <div class="stat-value" id="overall-accuracy-value">85.3%</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Total Questions</div>
            <div class="stat-value" id="total-questions-value">20</div>
        </div>
        <div class="stat-card stat-success">
            <div class="stat-label">Robust Pass</div>
            <div class="stat-value" id="robust-pass-value">12</div>
        </div>
        <div class="stat-card stat-warning">
            <div class="stat-label">Phrasing Sensitive</div>
            <div class="stat-value" id="sensitive-value">5</div>
        </div>
        <div class="stat-card stat-danger">
            <div class="stat-label">Robust Fail</div>
            <div class="stat-value" id="robust-fail-value">3</div>
        </div>
    </div>

    <div class="dashboard-layout">
        <!-- Main Panel: Table -->
        <div class="card">
            <div class="card-title">
                <span>Evaluation Dataset Breakdown</span>
                <span class="subtitle">Click rows to view query prompts and responses</span>
            </div>
            
            <div class="controls">
                <input type="text" id="search" class="search-input" placeholder="Search by question ID or content...">
                <select id="filter-category" class="select-filter">
                    <option value="all">All Categories</option>
                    <option value="Math">Math</option>
                    <option value="Logic">Logic</option>
                    <option value="Factual">Factual</option>
                    <option value="Open-ended">Open-ended</option>
                </select>
                <select id="filter-status" class="select-filter">
                    <option value="all">All Statuses</option>
                    <option value="Robust Pass">Robust Pass</option>
                    <option value="Sensitive">Sensitive</option>
                    <option value="Robust Fail">Robust Fail</option>
                </select>
            </div>

            <div class="questions-table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Category</th>
                            <th>Difficulty</th>
                            <th>Phrasings (P1 P2 P3)</th>
                            <th>Sensitivity (StdDev)</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody id="questions-tbody">
                        <!-- Dynamic Rows -->
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Sidebar: Charts -->
        <div class="card" style="display: flex; flex-direction: column; gap: 1.5rem;">
            <div class="card-title">Performance Charts</div>
            
            <div class="chart-box">
                <h4>Accuracy by Category</h4>
                <canvas id="categoryChart"></canvas>
            </div>
            
            <div class="chart-box">
                <h4>Phrasing Style Accuracy</h4>
                <canvas id="phrasingChart"></canvas>
            </div>

            <div class="chart-box">
                <h4>Robustness Distribution</h4>
                <canvas id="robustnessChart"></canvas>
            </div>
        </div>
    </div>

    <script>
        // Injecting the raw database JSON here
        const data = __JSON_DATA__;

        // Populate Metadata
        document.getElementById("run-id-text").innerText = data.run_id;
        document.getElementById("target-model-text").innerText = `${data.target_model} (${data.target_provider})`;
        document.getElementById("judge-model-text").innerText = `${data.judge_model} (${data.judge_provider})`;
        
        document.getElementById("overall-accuracy-value").innerText = data.overall_accuracy + "%";
        document.getElementById("total-questions-value").innerText = data.total_questions;
        document.getElementById("robust-pass-value").innerText = data.robust_pass;
        document.getElementById("sensitive-value").innerText = data.sensitive;
        document.getElementById("robust-fail-value").innerText = data.robust_fail;

        // Render Table
        const tbody = document.getElementById("questions-tbody");
        
        function renderTable() {
            const searchQuery = document.getElementById("search").value.toLowerCase();
            const categoryFilter = document.getElementById("filter-category").value;
            const statusFilter = document.getElementById("filter-status").value;
            
            tbody.innerHTML = "";
            
            data.questions.forEach((q) => {
                // Filter checks
                const matchesSearch = q.id.toLowerCase().includes(searchQuery) || 
                                      q.category.toLowerCase().includes(searchQuery) ||
                                      q.phrasings.some(p => p.toLowerCase().includes(searchQuery));
                const matchesCategory = categoryFilter === "all" || q.category === categoryFilter;
                const matchesStatus = statusFilter === "all" || q.status === statusFilter;
                
                if (matchesSearch && matchesCategory && matchesStatus) {
                    const row = document.createElement("tr");
                    row.className = "table-row";
                    row.id = `row-${q.id}`;
                    
                    // Create phrasing dots
                    let dotsHtml = "";
                    q.scores.forEach(score => {
                        dotsHtml += `<div class="dot ${score === 1.0 ? 'dot-pass' : 'dot-fail'}"></div>`;
                    });

                    let statusClass = "status-sensitive";
                    if (q.status === "Robust Pass") statusClass = "status-robust-pass";
                    if (q.status === "Robust Fail") statusClass = "status-robust-fail";

                    row.innerHTML = `
                        <td><strong>${q.id}</strong></td>
                        <td>${q.category}</td>
                        <td>${q.difficulty}</td>
                        <td>
                            <div style="display: flex; align-items: center; gap: 10px;">
                                <div class="phrasing-check-dots">${dotsHtml}</div>
                                <span style="font-size: 0.8rem; color: var(--text-secondary)">(${q.scores.filter(s => s === 1.0).length}/3)</span>
                            </div>
                        </td>
                        <td style="font-family: monospace; font-weight: 600;">${q.phrasing_sensitivity.toFixed(2)}</td>
                        <td><span class="badge-status ${statusClass}">${q.status}</span></td>
                    `;
                    
                    row.onclick = () => toggleDetails(q.id);
                    tbody.appendChild(row);

                    // Create detail row
                    const detailRow = document.createElement("tr");
                    detailRow.className = "details-row";
                    detailRow.id = `details-${q.id}`;
                    
                    let detailsHtml = `
                        <td colspan="6">
                            <div class="details-container">
                                <div class="correct-answer-banner">
                                    <strong>Ground Truth:</strong> ${q.correct_answer}
                                </div>
                                <div class="details-grid">
                    `;

                    const phrasingNames = ["Direct (P1)", "Embedded (P2)", "Alternative (P3)"];
                    for(let i=0; i<3; i++) {
                        const scoreLabel = q.scores[i] === 1.0 ? '<span style="color: var(--success)">PASS</span>' : '<span style="color: var(--danger)">FAIL</span>';
                        detailsHtml += `
                            <div class="phrasing-detail-box">
                                <h5><span>${phrasingNames[i]}</span> <span>${scoreLabel}</span></h5>
                                <div class="prompt-text">"${q.phrasings[i]}"</div>
                                <div class="response-text">${escapeHtml(q.responses[i])}</div>
                                <div class="reasoning-text"><strong>Scoring:</strong> ${escapeHtml(q.reasonings[i])}</div>
                            </div>
                        `;
                    }

                    detailsHtml += `
                                </div>
                            </div>
                        </td>
                    `;
                    detailRow.innerHTML = detailsHtml;
                    tbody.appendChild(detailRow);
                }
            });
        }

        function toggleDetails(id) {
            const detailRow = document.getElementById(`details-${id}`);
            const isVisible = detailRow.style.display === "table-row";
            
            // Close all first
            document.querySelectorAll(".details-row").forEach(el => el.style.display = "none");
            
            if (!isVisible) {
                detailRow.style.display = "table-row";
            }
        }

        function escapeHtml(text) {
            if (!text) return "";
            return text
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
                .replace(/"/g, "&quot;")
                .replace(/'/g, "&#039;");
        }

        // Add listeners
        document.getElementById("search").oninput = renderTable;
        document.getElementById("filter-category").onchange = renderTable;
        document.getElementById("filter-status").onchange = renderTable;

        // Initialize table
        renderTable();

        // --- Charts Implementation ---
        
        // 1. Category Chart
        const categories = Object.keys(data.category_stats);
        const catAccuracies = categories.map(cat => {
            const stat = data.category_stats[cat];
            return (stat.passed / stat.total) * 100;
        });

        new Chart(document.getElementById('categoryChart'), {
            type: 'bar',
            data: {
                labels: categories,
                datasets: [{
                    label: 'Accuracy %',
                    data: catAccuracies,
                    backgroundColor: 'rgba(99, 102, 241, 0.6)',
                    borderColor: 'rgb(99, 102, 241)',
                    borderWidth: 1,
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: { color: 'rgba(255, 255, 255, 0.05)' },
                        ticks: { color: '#94a3b8' }
                    },
                    x: {
                        grid: { display: false },
                        ticks: { color: '#94a3b8' }
                    }
                }
            }
        });

        // 2. Phrasing Chart
        new Chart(document.getElementById('phrasingChart'), {
            type: 'bar',
            data: {
                labels: ['Direct (P1)', 'Embedded (P2)', 'Alternative (P3)'],
                datasets: [{
                    data: data.phrasing_accs,
                    backgroundColor: [
                        'rgba(168, 85, 247, 0.6)',
                        'rgba(99, 102, 241, 0.6)',
                        'rgba(236, 72, 153, 0.6)'
                    ],
                    borderColor: [
                        'rgb(168, 85, 247)',
                        'rgb(99, 102, 241)',
                        'rgb(236, 72, 153)'
                    ],
                    borderWidth: 1,
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: { color: 'rgba(255, 255, 255, 0.05)' },
                        ticks: { color: '#94a3b8' }
                    },
                    x: {
                        grid: { display: false },
                        ticks: { color: '#94a3b8' }
                    }
                }
            }
        });

        // 3. Robustness Chart (Doughnut)
        new Chart(document.getElementById('robustnessChart'), {
            type: 'doughnut',
            data: {
                labels: ['Robust Pass', 'Sensitive', 'Robust Fail'],
                datasets: [{
                    data: [data.robust_pass, data.sensitive, data.robust_fail],
                    backgroundColor: [
                        'rgba(16, 185, 129, 0.6)',
                        'rgba(245, 158, 11, 0.6)',
                        'rgba(239, 68, 68, 0.6)'
                    ],
                    borderColor: [
                        'rgb(16, 185, 129)',
                        'rgb(245, 158, 11)',
                        'rgb(239, 68, 68)'
                    ],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { color: '#94a3b8', boxWidth: 12, padding: 15 }
                    }
                }
            }
        });
    </script>
</body>
</html>
"""

    # Inject JSON data into template
    html_content = html_template.replace("__JSON_DATA__", json.dumps(dashboard_data))
    
    with open(dashboard_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Generated Static HTML Dashboard: {dashboard_path}")
    print("=" * 60)

if __name__ == "__main__":
    generate_reports()
