from datetime import date

import pytest

from app.core.exceptions import InvalidInputError, NotFoundError
from app.repositories import users as user_repo
from app.services import tasks as task_service


@pytest.fixture()
def user_id(db):
    user = user_repo.add(db, "svc@example.com", "hash")
    db.commit()
    return user.id


def test_update_clears_due_date_only_when_present_in_changes(db, user_id):
    task = task_service.create_task(db, user_id, title=" A ", due_date=date(2030, 1, 1))
    assert task.title == "A"

    task_service.update_task(db, user_id, task.id, {"title": None, "status": "done"})
    assert (task.title, task.status, task.due_date) == ("A", "done", date(2030, 1, 1))

    task_service.update_task(db, user_id, task.id, {"due_date": None})
    assert task.due_date is None


def test_other_users_tasks_are_not_found(db, user_id):
    task = task_service.create_task(db, user_id, title="Private")

    with pytest.raises(NotFoundError):
        task_service.get_task(db, user_id + 1, task.id)
    assert task_service.delete_tasks(db, user_id + 1, [task.id]) == 0


def test_bulk_update_requires_a_selection(db, user_id):
    with pytest.raises(InvalidInputError):
        task_service.update_tasks(db, user_id, {"status": "done"})
