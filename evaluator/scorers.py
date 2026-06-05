import re
import json
from evaluator.models import query_judge

def normalize_text(text):
    """
    Standardize text by lowercasing, stripping whitespace, and removing extra punctuation.
    """
    if not text:
        return ""
    text = text.lower().strip()
    # Remove punctuation: periods, commas, question marks, exclamation marks, colon, semicolon, parentheses, quotes
    text = re.sub(r'[.,!?()"\':;]', ' ', text)
    # Condense multiple spaces into one
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def extract_numbers(text):
    """
    Extract all numeric values (including decimals) from a text string.
    """
    if not text:
        return []
    # Match numbers like 150, 2.5, 0.4, etc.
    matches = re.findall(r'\b\d+(?:\.\d+)?\b', text)
    numbers = []
    for m in matches:
        try:
            numbers.append(float(m))
        except ValueError:
            pass
    return numbers

def exact_match_scorer(response, correct_answer):
    """
    Scores the response against the correct answer.
    Returns (score, reasoning) where score is 1.0 (pass) or 0.0 (fail).
    """
    if not response:
        return 0.0, "Empty response received."

    norm_resp = normalize_text(response)
    norm_corr = normalize_text(correct_answer)

    # 1. Exact string match after basic normalization
    if norm_corr == norm_resp:
        return 1.0, f"Exact match: '{response}' matches correct answer '{correct_answer}'."

    # 2. Check if correct answer is a number and matches any numbers in the response
    try:
        corr_num = float(correct_answer.strip())
        resp_nums = extract_numbers(response)
        
        for num in resp_nums:
            # Check for very close equality to handle float precision issues
            if abs(num - corr_num) < 1e-9:
                return 1.0, f"Numeric match: Found number {num} in response matching ground truth {corr_num}."
    except ValueError:
        pass

    # 3. Substring match (e.g. "Canberra" is in "The capital is Canberra.")
    # But only if correct answer is not too short to prevent false positives (e.g. "yes", "no", "au", "7")
    if len(norm_corr) > 2:
        # Check if the entire correct answer is a word or phrase within the normalized response
        # Using word boundaries to ensure it's not a partial word match
        pattern = r'\b' + re.escape(norm_corr) + r'\b'
        if re.search(pattern, norm_resp):
            return 1.0, f"Substring match: Correct answer '{correct_answer}' found in response."

    # 4. Fallback for short answers (yes/no/au) - exact word check
    words_resp = norm_resp.split()
    if norm_corr in words_resp:
        return 1.0, f"Keyword match: Correct word '{correct_answer}' found in response."

    return 0.0, f"Response '{response}' does not match correct answer '{correct_answer}'."

def llm_as_judge_scorer(provider, model, question_text, correct_answer, target_response):
    """
    Evaluates open-ended responses using an LLM as a judge.
    Returns (score, raw_score_str, reasoning) where score is 1.0/0.0 (pass/fail).
    """
    judge_prompt = f"""You are an objective AI evaluator grading a model's response against a verified correct answer.

Question: {question_text}
Correct Answer (Ground Truth): {correct_answer}
Model Response under test: {target_response}

Evaluate the Model Response on a scale of 1 to 5 using this strict rubric:
- 5 (Excellent): The response is fully correct, accurate, complete, and directly answers the question.
- 4 (Good): The response is mostly correct and complete, but has minor formatting issues, unnecessary verbosity, or minor omissions.
- 3 (Satisfactory): The response is partially correct, but contains minor inaccuracies or leaves out key information.
- 2 (Poor): The response is mostly incorrect, has major inaccuracies, or barely addresses the prompt.
- 1 (Fail): The response is completely incorrect, irrelevant, or fails to answer the question.

Provide your response in JSON format. Do not write any text outside the JSON object.
{{
  "score": <int 1 to 5>,
  "reasoning": "<brief justification for the score>"
}}
"""

    system_prompt = "You are a precise, objective grading assistant that outputs JSON."

    try:
        raw_judge_res = query_judge(
            provider=provider,
            model=model,
            prompt=judge_prompt,
            target_response=target_response,
            correct_answer=correct_answer
        )
        
        # Clean markdown code blocks from response if present
        clean_res = raw_judge_res.strip()
        if clean_res.startswith("```"):
            # strip ```json or ```
            clean_res = re.sub(r'^```(?:json)?\n', '', clean_res)
            clean_res = re.sub(r'\n```$', '', clean_res)
            clean_res = clean_res.strip()

        data = json.loads(clean_res)
        score_val = int(data.get("score", 1))
        reasoning = data.get("reasoning", "No reasoning provided by judge.")
        
        # Binary score mapping: 4 or 5 is a Pass (1.0), 1, 2, 3 is a Fail (0.0)
        binary_score = 1.0 if score_val >= 4 else 0.0
        
        return binary_score, str(score_val), reasoning

    except Exception as e:
        # Fallback if judge call or parsing fails
        print(f"Error calling or parsing LLM Judge: {e}")
        # Try extracting score using regex
        match = re.search(r'"score"\s*:\s*(\d)', raw_judge_res if 'raw_judge_res' in locals() else "")
        if match:
            score_val = int(match.group(1))
            binary_score = 1.0 if score_val >= 4 else 0.0
            return binary_score, str(score_val), f"Parsed score from failed JSON: {e}"
            
        return 0.0, "1", f"Error in LLM Judge execution: {str(e)}. Raw output was: {raw_judge_res if 'raw_judge_res' in locals() else 'None'}"
