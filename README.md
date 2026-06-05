# LLM Evaluation Harness: Measuring Model Reliability

This repository implements a production-grade LLM Evaluation Harness designed to benchmark model consistency, robustness, and phrasing sensitivity. 

Production AI systems often struggle with non-determinism and phrasing sensitivity (i.e., a model giving a correct answer to a direct question but failing when the prompt is slightly reworded). This tool quantitatively measures these behaviors across multiple phrasing variants to identify model "flakiness" before shipping to users.

---

## 🛠️ Architecture & Features

```
┌──────────────┐      ┌────────────────────┐      ┌────────────┐      ┌─────────┐
│ dataset.json │ ───> │ Phrasing Generator │ ───> │ Target LLM │ ───> │ Scorer  │
└──────────────┘      │  (3 variants/item) │      └────────────┘      └────┬────┘
                      └────────────────────┘                           │
                                                                       ▼
┌────────────────┐      ┌─────────────────┐      ┌───────────┐      ┌───────────┐
│ summary_report │ <─── │   Analysis      │ <─── │ SQLite DB │ <─── │ Results   │
│ dashboard.html │      │   (analyze.py)  │      │   & CSV   │      │ Collector │
└────────────────┘      └─────────────────┘      └───────────┘      └───────────┘
```

1. **Curated Benchmark Dataset:** 24 unique questions across 4 categories (Math, Logic, Factual Recall, and Open-ended reasoning).
2. **Phrasing Sensitivity Testing:** Each base question features exactly 3 semantically identical but lexically diverse phrasings:
   - **Phrasing A (Direct):** Standard direct question.
   - **Phrasing B (Embedded):** Conversational framing.
   - **Phrasing C (Alternative):** Reversed or Multiple Choice framing.
3. **Dual-Engine Automated Scoring:**
   - **Exact Match Engine:** Normalizes whitespaces, lowercases text, strips punctuation, extracts numbers, and performs substring matching.
   - **LLM-as-Judge Engine:** Uses a powerful model to grade open-ended answers on a strict 1-5 rubric, returning JSON scores and reasoning.
4. **Mock Simulation Mode:** Built-in simulated provider that runs the entire pipeline end-to-end (including scoring and analysis) out-of-the-box without requiring API keys.
5. **Statistical Metrics:** Calculates phrasing sensitivity scores per question using the **population standard deviation** of accuracy scores across phrasing variants.
6. **Rich Visual Reporting:** Generates a clean markdown `summary_report.md` and a premium, fully interactive HTML `dashboard.html` with filters and dynamic charts (powered by Chart.js).

---

## 🚀 Setup & Execution

You can run the harness using **Docker** (recommended) or **locally via Python**.

### Environment Setup
Create a `.env` file in the root directory (based on `.env.example`):
```bash
# Target LLM Provider Configuration (mock, openai, groq, anthropic)
TARGET_PROVIDER=mock
TARGET_MODEL=mock-target

# LLM Judge Configuration (mock, openai, groq)
JUDGE_PROVIDER=mock
JUDGE_MODEL=mock-judge

# Database & Mock settings
DATABASE_PATH=eval_results.db
MOCK_ERROR_RATE=0.15

# API Keys (uncomment and supply if using real APIs)
# OPENAI_API_KEY=sk-...
# GROQ_API_KEY=gsk_...
# ANTHROPIC_API_KEY=ant-...
```

---

### Option A: Running with Docker (Recommended)

To build and run the evaluation container:
```bash
# Build the Docker image
docker-compose build

# Run the evaluation and analysis
docker-compose up
```
*This will run the evaluation loop, save results to `eval_results.db`, export `eval_results.csv`, and generate the Markdown and HTML reports.*

---

### Option B: Running Locally

Ensure you have Python 3.11+ installed.

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the evaluation runner:**
   ```bash
   python main.py
   ```
   *You can override provider and model settings using command line flags:*
   ```bash
   python main.py --provider mock --model mock-target --mock-error-rate 0.20
   ```

3. **Generate reports & dashboard:**
   ```bash
   python analyze.py
   ```

4. **Run Unit Tests:**
   ```bash
   python -m pytest
   ```

---

## 📊 Outputs & Reports

After running the evaluation, three main outputs are created:

1. **SQLite Database (`eval_results.db`):** Contains the structured schemas for `runs` and `results`.
2. **CSV Export (`eval_results.csv`):** Standard flat-file containing all model queries, responses, scores, and judge reasoning.
3. **Markdown Report (`summary_report.md`):** Complete evaluation summary including overall accuracy, category/difficulty breakdown, and phrasing sensitivity rankings.
4. **HTML Interactive Dashboard (`dashboard.html`):** A premium, self-contained interactive web page. Open this file directly in any browser to filter results by status/category, read raw prompts/responses, and see interactive charts!

---

## 🧠 Scoring & Metrics Explained

### Scoring Map
- **Exact Match:** Returns binary score `1.0` (Pass) or `0.0` (Fail).
- **LLM-as-Judge:** The judge model evaluates responses on a 1-5 scale. Scores of `4` or `5` are treated as **Pass (1.0)**, and scores `1`, `2`, or `3` are treated as **Fail (0.0)** for accuracy metrics.

### Phrasing Sensitivity Score
We measure sensitivity as the **population standard deviation** of accuracy scores across the three phrasings:
$$\sigma = \sqrt{\frac{1}{N} \sum_{i=1}^{N} (x_i - \mu)^2}$$
- **$\sigma = 0.00$ (Robust):** The model is unaffected by prompt framing (always passes or always fails).
- **$\sigma = 0.47$ (Sensitive):** The model is sensitive to phrasing (e.g. passes two phrasings but fails on one, or vice-versa).
