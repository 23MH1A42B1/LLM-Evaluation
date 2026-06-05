import json
import uuid
from datetime import datetime
from evaluator.config import config
from evaluator.models import query_model
from evaluator.scorers import exact_match_scorer, llm_as_judge_scorer
from evaluator.database import DatabaseManager

PHRASING_TYPES = ["direct", "embedded", "alternative"]

def run_evaluation():
    print("=" * 60)
    print("      STARTING LLM RELIABILITY EVALUATION HARNESS      ")
    print("=" * 60)
    print(f"Target Provider:  {config.TARGET_PROVIDER}")
    print(f"Target Model:     {config.TARGET_MODEL}")
    print(f"Judge Provider:   {config.JUDGE_PROVIDER}")
    print(f"Judge Model:      {config.JUDGE_MODEL}")
    print(f"Dataset:          {config.DATASET_PATH}")
    print(f"Database Path:    {config.DATABASE_PATH}")
    if config.TARGET_PROVIDER == "mock":
        print(f"Mock Error Rate:  {config.MOCK_ERROR_RATE}")
    print("-" * 60)

    # 1. Load Dataset
    try:
        with open(config.DATASET_PATH, "r", encoding="utf-8") as f:
            dataset = json.load(f)
    except FileNotFoundError:
        print(f"Error: Dataset file not found at {config.DATASET_PATH}")
        return
    except json.JSONDecodeError as e:
        print(f"Error: Dataset JSON format invalid: {e}")
        return

    num_questions = len(dataset)
    print(f"Loaded {num_questions} questions successfully.")

    # 2. Setup Database Run
    db = DatabaseManager(config.DATABASE_PATH)
    run_id = f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{str(uuid.uuid4())[:8]}"
    db.create_run(
        run_id=run_id,
        target_provider=config.TARGET_PROVIDER,
        target_model=config.TARGET_MODEL,
        judge_provider=config.JUDGE_PROVIDER,
        judge_model=config.JUDGE_MODEL
    )
    print(f"Initialized database run: {run_id}")
    print("-" * 60)

    # 3. Evaluation Loop
    total_queries = num_questions * 3
    query_count = 0
    passed_queries = 0

    for idx, item in enumerate(dataset):
        q_id = item["id"]
        category = item["category"]
        difficulty = item["difficulty"]
        scoring_type = item["scoring_type"]
        correct_answer = item["correct_answer"]
        phrasings = item["phrasings"]

        print(f"[{idx+1}/{num_questions}] Question: {q_id} ({category} | {difficulty})")

        # Each question has exactly 3 phrasings
        for p_idx, prompt in enumerate(phrasings):
            query_count += 1
            phrasing_type = PHRASING_TYPES[p_idx]
            
            print(f"  -> Phrasing {p_idx+1} ({phrasing_type}): ", end="", flush=True)

            try:
                # Query Target Model
                response = query_model(
                    provider=config.TARGET_PROVIDER,
                    model=config.TARGET_MODEL,
                    prompt=prompt,
                    question_id=q_id,
                    correct_answer=correct_answer,
                    category=category,
                    phrasing_idx=p_idx
                )
                
                # Score Response
                if scoring_type == "exact_match":
                    score, reasoning = exact_match_scorer(response, correct_answer)
                    raw_score = str(int(score))
                elif scoring_type == "llm_as_judge":
                    score, raw_score, reasoning = llm_as_judge_scorer(
                        provider=config.JUDGE_PROVIDER,
                        model=config.JUDGE_MODEL,
                        question_text=prompt,
                        correct_answer=correct_answer,
                        target_response=response
                    )
                else:
                    score, raw_score, reasoning = 0.0, "0", f"Unknown scoring type: {scoring_type}"

                if score == 1.0:
                    passed_queries += 1
                    status_str = "\033[92mPASS\033[0m" if not config.TARGET_PROVIDER == "mock" else "PASS"
                else:
                    status_str = "\033[91mFAIL\033[0m" if not config.TARGET_PROVIDER == "mock" else "FAIL"

                print(f"{status_str} (Score: {raw_score})")

                # Save to DB
                db.save_result(
                    run_id=run_id,
                    question_id=q_id,
                    category=category,
                    difficulty=difficulty,
                    phrasing_index=p_idx,
                    phrasing_type=phrasing_type,
                    prompt=prompt,
                    response=response,
                    score=score,
                    raw_score=raw_score,
                    reasoning=reasoning
                )

            except Exception as e:
                print(f"ERROR: {e}")
                db.save_result(
                    run_id=run_id,
                    question_id=q_id,
                    category=category,
                    difficulty=difficulty,
                    phrasing_index=p_idx,
                    phrasing_type=phrasing_type,
                    prompt=prompt,
                    response="ERROR",
                    score=0.0,
                    raw_score="0",
                    reasoning=f"Execution error: {str(e)}"
                )

    # 4. Calculate Run Metrics
    accuracy = passed_queries / total_queries if total_queries > 0 else 0.0
    db.update_run_accuracy(run_id, accuracy)
    
    # 5. Export to CSV
    db.export_run_to_csv(run_id)

    print("-" * 60)
    print("EVALUATION RUN COMPLETE")
    print(f"Run ID:            {run_id}")
    print(f"Total Queries:     {total_queries}")
    print(f"Passed Queries:    {passed_queries}")
    print(f"Overall Accuracy:  {accuracy * 100:.2f}%")
    print("=" * 60)
    
    return run_id
