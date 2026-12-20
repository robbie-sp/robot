import pytest

from core.inbox import BareTaskNumber, reject_bare_task_number, task_name


def test_task_name_is_the_title_and_its_id():
    assert task_name("Plan it", 12) == "Plan it (#12)"


@pytest.mark.parametrize("text", ["Task 12", "task #12", "Do Task 3 first"])
def test_a_bare_task_number_is_rejected_naming_the_field_and_text(text):
    with pytest.raises(BareTaskNumber) as error:
        reject_bare_task_number(text, "summary")
    assert "summary" in str(error.value)
    assert text.split("Do ")[-1].split(" first")[0] in str(error.value)


@pytest.mark.parametrize("text", ["Plan it (#12)", "Tasks are listed", "Task force"])
def test_a_named_task_passes(text):
    reject_bare_task_number(text, "summary")
