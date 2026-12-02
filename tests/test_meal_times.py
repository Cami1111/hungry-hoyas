from datetime import datetime
from app.meal_times import current_meal

def test_breakfast():
    result=current_meal(datetime(2026,12,3,8,0))
    assert result["meal"] == "Breakfast"
    assert result["is_open"] == True

def test_before_lunch():
    result=current_meal(datetime(2026,12,3,10,45))
    assert result["meal"] == "Lunch"
    assert result["is_open"] == False

def test_lunch():
    result=current_meal(datetime(2026,12,3,12,40))
    assert result["meal"] == "Lunch"
    assert result["is_open"] == True
    assert result ["meals_left"] == 2

def test_after_dinner():
    result=current_meal(datetime(2026,12,3,21,0))
    assert result["meal"] == "Breakfast"
    assert result["is_open"] == False
    assert result ["meals_left"] == 0