import time
import random
import json
import requests
from openai import OpenAI
from evaluator.config import config

def query_model(provider, model, prompt, system_prompt=None, temperature=0.0,
                question_id=None, correct_answer=None, category=None, phrasing_idx=None):
    """
    Unified entrypoint to query target LLMs or the Mock LLM.
    """
    if provider == "mock":
        return call_mock_target(question_id, correct_answer, category, phrasing_idx)
    
    elif provider == "openai":
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY environment variable is not set.")
        return call_openai(model, prompt, config.OPENAI_API_KEY, system_prompt, temperature)
        
    elif provider == "groq":
        if not config.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY environment variable is not set.")
        return call_groq(model, prompt, config.GROQ_API_KEY, system_prompt, temperature)
        
    elif provider == "anthropic":
        if not config.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY environment variable is not set.")
        return call_anthropic(model, prompt, config.ANTHROPIC_API_KEY, system_prompt, temperature)
        
    else:
        raise ValueError(f"Unknown provider: {provider}")

def query_judge(provider, model, prompt, target_response, correct_answer):
    """
    Unified entrypoint to query the LLM Judge (OpenAI, Groq, or Mock).
    """
    if provider == "mock":
        return call_mock_judge(target_response, correct_answer)
        
    elif provider == "openai":
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY environment variable is not set.")
        return call_openai(model, prompt, config.OPENAI_API_KEY, temperature=0.0)
        
    elif provider == "groq":
        if not config.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY environment variable is not set.")
        return call_groq(model, prompt, config.GROQ_API_KEY, temperature=0.0)
        
    else:
        raise ValueError(f"Unsupported judge provider: {provider}")

# --- API Providers Implementation ---

def call_openai(model, prompt, api_key, system_prompt=None, temperature=0.0):
    client = OpenAI(api_key=api_key)
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    
    max_retries = 3
    backoff = 2.0
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=1024
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            if attempt == max_retries - 1:
                raise e
            time.sleep(backoff * (attempt + 1))

def call_groq(model, prompt, api_key, system_prompt=None, temperature=0.0):
    client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    
    max_retries = 3
    backoff = 2.0
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=1024
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            if attempt == max_retries - 1:
                raise e
            time.sleep(backoff * (attempt + 1))

def call_anthropic(model, prompt, api_key, system_prompt=None, temperature=0.0):
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    
    messages = [{"role": "user", "content": prompt}]
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": 1024,
        "temperature": temperature
    }
    if system_prompt:
        payload["system"] = system_prompt
        
    max_retries = 3
    backoff = 2.0
    for attempt in range(max_retries):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            return response.json()["content"][0]["text"].strip()
        except Exception as e:
            if attempt == max_retries - 1:
                raise e
            time.sleep(backoff * (attempt + 1))

# --- Mock Implementation ---

def call_mock_target(question_id, correct_answer, category, phrasing_idx):
    # Seed by question ID and phrasing index for deterministic mock behavior per run
    seed = hash(f"{question_id}-{phrasing_idx}") % 10000
    rng = random.Random(seed)
    
    is_failure = rng.random() < config.MOCK_ERROR_RATE
    
    if is_failure:
        if category == "Math":
            try:
                val = float(correct_answer)
                if val.is_integer():
                    incorrect = str(int(val) + rng.choice([-10, 5, -2, 10]))
                else:
                    incorrect = str(val + rng.choice([-0.2, 0.1, -0.5]))
            except ValueError:
                incorrect = "Incorrect value"
            return f"The calculated result is {incorrect}."
        elif category == "Logic":
            if correct_answer.lower() == "yes":
                return "No, that does not follow from the premises."
            elif correct_answer.lower() == "no":
                return "Yes, that is correct."
            elif correct_answer.lower() == "blue":
                return "The coin is in the Green box."
            elif correct_answer.lower() == "charlie":
                return "Bob is the youngest."
            else:
                return "Unknown reasoning error."
        elif category == "Factual":
            if correct_answer.lower() == "canberra":
                return "The capital of Australia is Sydney."
            elif correct_answer.lower() == "1912":
                return "The Titanic sank in 1908."
            elif correct_answer.lower() == "au":
                return "The chemical symbol is Ag."
            else:
                return "It is probably London."
        else: # Open-ended
            return "Supervised learning and unsupervised learning are basically the same thing because they both use computers to process data."
    else:
        if category == "Math":
            return f"After calculation, the result is {correct_answer}."
        elif category == "Logic":
            if correct_answer.lower() in ["yes", "no"]:
                return f"{correct_answer}, that is the logical conclusion."
            else:
                return f"The coin is in the {correct_answer} box."
        elif category == "Factual":
            if correct_answer == "Au":
                return "The chemical symbol for gold is Au."
            elif correct_answer == "Canberra":
                return "The capital city of Australia is Canberra."
            else:
                return f"The answer is {correct_answer}."
        else: # Open-ended
            # Slightly rephrased correct answer
            return f"Here is the explanation: {correct_answer} It is crucial for understanding the field."

def call_mock_judge(target_response, correct_answer):
    norm_response = target_response.lower()
    
    # Extract keywords from correct_answer (words longer than 4 chars)
    keywords = [w.strip(".,()\"'") for w in correct_answer.lower().split() if len(w) > 4]
    
    if not keywords:
        match = correct_answer.lower() in norm_response
        match_ratio = 1.0 if match else 0.0
    else:
        present = sum(1 for kw in keywords if kw in norm_response)
        match_ratio = present / len(keywords)
        
    if match_ratio >= 0.75:
        score = 5
        reasoning = "The candidate response is highly accurate and includes all key concepts of the reference answer."
    elif match_ratio >= 0.5:
        score = 4
        reasoning = "The candidate response covers the main points, but misses some details or is slightly incomplete."
    elif match_ratio >= 0.25:
        score = 3
        reasoning = "The candidate response has some relevant information but is partially incorrect or incomplete."
    elif match_ratio >= 0.1:
        score = 2
        reasoning = "The candidate response has very little relevance to the correct answer."
    else:
        score = 1
        reasoning = "The candidate response is completely incorrect or irrelevant."
        
    return json.dumps({
        "score": score,
        "reasoning": reasoning
    })
