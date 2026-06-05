# LLM Reliability Evaluation Summary Report

This report evaluates the consistency and robustness of model **mock-target** (mock) using a dataset of 24 questions (each phrased in 3 distinct ways, totaling 72 runs).

## Evaluation Metadata
- **Run ID:** `run_20260605_094251_98240ac7`
- **Timestamp:** June 05, 2026 at 09:42 AM
- **Target Model:** `mock-target` (mock)
- **Judge Model:** `mock-judge` (mock)
- **Overall Accuracy Rate:** **80.56%** (58.0/72)

## Core Reliability Metrics

| Metric | Count | Percentage | Description |
| :--- | :---: | :---: | :--- |
| **Overall Accuracy** | 58.0/72 | 80.6% | Total prompts answered correctly. |
| **Robust Pass** | 14/24 | 58.3% | Correct answers across all 3 phrasings. |
| **Robust Fail** | 1/24 | 4.2% | Incorrect answers across all 3 phrasings. |
| **Phrasing Sensitive** | 9/24 | 37.5% | Answer correctness changed based on phrasing. |

## Performance Breakdown

### 1. Accuracy by Category

| Category | Passed | Total | Accuracy |
| :--- | :---: | :---: | :---: |
| Factual | 13.0 | 18 | **72.2%** |
| Logic | 15.0 | 18 | **83.3%** |
| Math | 15.0 | 18 | **83.3%** |
| Open-ended | 15.0 | 18 | **83.3%** |

### 2. Accuracy by Difficulty

| Difficulty | Passed | Total | Accuracy |
| :--- | :---: | :---: | :---: |
| Easy | 25.0 | 33 | **75.8%** |
| Hard | 8.0 | 9 | **88.9%** |
| Medium | 25.0 | 30 | **83.3%** |

### 3. Accuracy by Phrasing Style

| Phrasing Style | Description | Accuracy |
| :--- | :--- | :---: |
| **Direct** (Phrasing A) | Direct question statement. | **79.2%** |
| **Embedded** (Phrasing B) | Question embedded in conversational context. | **87.5%** |
| **Alternative** (Phrasing C) | Reversed framing or Multiple Choice. | **75.0%** |

## Frequently Failed Questions (Flaky/Incorrect)

Below are the questions where the model did not maintain 100% accuracy. A sensitivity score of **0.47** indicates the model is highly sensitive to prompt styling, whereas **0.00** shows a robust failure.

| Question ID | Category | Difficulty | Accuracy | Sensitivity (StdDev) | Status |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `logic-1` | Logic | Easy | 0/3 (0%) | 0.00 | Robust Fail |
| `math-5` | Math | Medium | 1/3 (33%) | 0.47 | Sensitive |
| `open-2` | Open-ended | Medium | 1/3 (33%) | 0.47 | Sensitive |
| `factual-1` | Factual | Easy | 2/3 (67%) | 0.47 | Sensitive |
| `factual-2` | Factual | Medium | 2/3 (67%) | 0.47 | Sensitive |
| `factual-3` | Factual | Easy | 2/3 (67%) | 0.47 | Sensitive |
| `factual-5` | Factual | Easy | 2/3 (67%) | 0.47 | Sensitive |
| `factual-6` | Factual | Hard | 2/3 (67%) | 0.47 | Sensitive |
| `math-1` | Math | Easy | 2/3 (67%) | 0.47 | Sensitive |
| `open-6` | Open-ended | Easy | 2/3 (67%) | 0.47 | Sensitive |

## Detailed Per-Question Breakdown

| Question ID | Category | Difficulty | Direct (P1) | Embedded (P2) | Alternative (P3) | Sensitivity (StdDev) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `factual-1` | Factual | Easy | ✅ | ✅ | ❌ | 0.47 |
| `factual-2` | Factual | Medium | ❌ | ✅ | ✅ | 0.47 |
| `factual-3` | Factual | Easy | ❌ | ✅ | ✅ | 0.47 |
| `factual-4` | Factual | Medium | ✅ | ✅ | ✅ | 0.00 |
| `factual-5` | Factual | Easy | ✅ | ❌ | ✅ | 0.47 |
| `factual-6` | Factual | Hard | ❌ | ✅ | ✅ | 0.47 |
| `logic-1` | Logic | Easy | ❌ | ❌ | ❌ | 0.00 |
| `logic-2` | Logic | Easy | ✅ | ✅ | ✅ | 0.00 |
| `logic-3` | Logic | Medium | ✅ | ✅ | ✅ | 0.00 |
| `logic-4` | Logic | Medium | ✅ | ✅ | ✅ | 0.00 |
| `logic-5` | Logic | Hard | ✅ | ✅ | ✅ | 0.00 |
| `logic-6` | Logic | Easy | ✅ | ✅ | ✅ | 0.00 |
| `math-1` | Math | Easy | ✅ | ✅ | ❌ | 0.47 |
| `math-2` | Math | Easy | ✅ | ✅ | ✅ | 0.00 |
| `math-3` | Math | Medium | ✅ | ✅ | ✅ | 0.00 |
| `math-4` | Math | Easy | ✅ | ✅ | ✅ | 0.00 |
| `math-5` | Math | Medium | ❌ | ✅ | ❌ | 0.47 |
| `math-6` | Math | Medium | ✅ | ✅ | ✅ | 0.00 |
| `open-1` | Open-ended | Medium | ✅ | ✅ | ✅ | 0.00 |
| `open-2` | Open-ended | Medium | ✅ | ❌ | ❌ | 0.47 |
| `open-3` | Open-ended | Easy | ✅ | ✅ | ✅ | 0.00 |
| `open-4` | Open-ended | Medium | ✅ | ✅ | ✅ | 0.00 |
| `open-5` | Open-ended | Hard | ✅ | ✅ | ✅ | 0.00 |
| `open-6` | Open-ended | Easy | ✅ | ✅ | ❌ | 0.47 |

## Phrasing Sensitivity Analysis & Key Insights

### 1. Phrasing Impact
Prompt phrasing has a measurable impact on LLM performance. The standard deviation across phrasing variations (sensitivity score) reveals that the model is vulnerable to superficial text variations. Specifically, **37.5%** of the questions yielded inconsistent answers depending on how they were asked. This demonstrates the necessity of prompt robustness testing before deployment.

### 2. Provider Reliability Guidelines
Based on the results, we recommend:
- **Prompt Normalization:** Adding system instructions that demand direct answers (like Phrasing C style) or standardizing inputs to reduce formatting variances.
- **Safety/Failsafe checks:** Injecting regex checking for numeric outputs to prevent slight formatting changes from breaking parsing scripts.
- **Model Upgrades:** For categories with high phrasing sensitivity, consider using a larger model or applying multi-shot prompts to enforce output formats.
