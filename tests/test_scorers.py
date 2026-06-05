from evaluator.scorers import exact_match_scorer, normalize_text, extract_numbers

def test_normalize_text():
    assert normalize_text("Hello World!") == "hello world"
    assert normalize_text("  The answer, is 'Canberra'.  ") == "the answer is canberra"
    assert normalize_text(None) == ""

def test_extract_numbers():
    assert extract_numbers("The train traveled 150 miles at 60 mph for 2.5 hours.") == [150.0, 60.0, 2.5]
    assert extract_numbers("No numbers here.") == []

def test_exact_match_scorer():
    # 1. Exact matches
    score, reason = exact_match_scorer("Canberra", "Canberra")
    assert score == 1.0
    assert "Exact match" in reason

    # 2. Case and whitespace normalization matches
    score, reason = exact_match_scorer("  canberra.  ", "Canberra")
    assert score == 1.0

    # 3. Numeric extraction matches
    score, reason = exact_match_scorer("The distance covered is 150 miles.", "150")
    assert score == 1.0
    assert "Numeric match" in reason

    # 4. Decimal numeric matches
    score, reason = exact_match_scorer("The probability is 0.4.", "0.4")
    assert score == 1.0

    # 5. Substring matches
    score, reason = exact_match_scorer("The capital of Australia is Canberra.", "Canberra")
    assert score == 1.0
    assert "Substring match" in reason

    # 6. Short text fallback matches
    score, reason = exact_match_scorer("Yes, that is correct.", "Yes")
    assert score == 1.0

    # 7. Failing matches
    score, reason = exact_match_scorer("Sydney is the capital.", "Canberra")
    assert score == 0.0
    assert "does not match" in reason
