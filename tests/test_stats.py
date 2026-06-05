import pytest
from analyze import calculate_std_dev

def test_phrasing_sensitivity_calculation():
    # Test population standard deviation calculations
    
    # 1. High sensitivity [1, 1, 0] -> should be approx 0.47
    std_1 = calculate_std_dev([1, 1, 0])
    assert round(std_1, 2) == 0.47
    
    # 2. High sensitivity [0, 0, 1] -> should be approx 0.47
    std_2 = calculate_std_dev([0, 0, 1])
    assert round(std_2, 2) == 0.47

    # 3. Robust Pass [1, 1, 1] -> should be 0.00
    std_3 = calculate_std_dev([1, 1, 1])
    assert std_3 == 0.0

    # 4. Robust Fail [0, 0, 0] -> should be 0.00
    std_4 = calculate_std_dev([0, 0, 0])
    assert std_4 == 0.0
    
    # 5. Empty list -> should handle gracefully and return 0.0
    assert calculate_std_dev([]) == 0.0
