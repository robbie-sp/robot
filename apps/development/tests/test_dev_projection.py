from manager_support import REPO, execute_done, validate_done

from development.models import DevProjectRow, DevTaskRow


def dev_task_fields(dev, task_id):
    row = dev.get(DevTaskRow, task_id)
    return {
        "branch": row.branch,
        "pr_number": row.pr_number,
        "pr_url": row.pr_url,
        "pr_state": row.pr_state,
        "plan_commit": row.plan_commit,
        "validate_failures": row.validate_failures,
    }


def test_project_and_task_rows_follow_the_log(dev):
    task_id = dev.task_at_task_plan_gate()
    project_id = dev.task(task_id).project_id
    project = dev.get(DevProjectRow, project_id)
    assert (project.repo, project.base_branch, project.slug) == (
        REPO,
        "main",
        "add-widgets",
    )
    created = {
        "branch": None,
        "pr_number": None,
        "pr_url": None,
        "pr_state": None,
        "plan_commit": None,
        "validate_failures": 0,
    }
    assert dev_task_fields(dev, dev.cleanup_task(project_id).id) == created

    branch = "dev/add-widgets/1-one"
    assert dev_task_fields(dev, task_id) == created | {"branch": branch}

    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()
    accepted = created | {"branch": branch, "plan_commit": "abc123"}
    assert dev_task_fields(dev, task_id) == accepted

    number = dev.open_pr(task_id, {"docs/one.md": "one\n"})
    assert dev_task_fields(dev, task_id) == accepted

    dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
    dev.drive()
    pr_open = accepted | {
        "pr_number": number,
        "pr_url": f"https://github.com/{REPO}/pull/{number}",
        "pr_state": "open",
    }
    assert dev_task_fields(dev, task_id) == pr_open
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", ["bad"]))
    dev.drive()
    assert dev_task_fields(dev, task_id) == pr_open | {"validate_failures": 1}

    dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
    dev.drive()
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()
    assert dev_task_fields(dev, task_id) == pr_open


def test_merge_request_resets_validate_failures(dev):
    task_id, number = dev.task_validating()
    for _ in range(3):
        dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", ["bad"]))
        dev.drive()
        if dev.latest_step(task_id).kind == "execute":
            dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
            dev.drive()

    assert dev.payloads("PrMergeRequested")
    assert dev.get(DevTaskRow, task_id).validate_failures == 0


def test_pr_state_follows_merge(dev):
    t = dev.task_at_merge_gate()

    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")
    dev.drive()

    assert dev.get(DevTaskRow, t.id).pr_state == "merged"


def test_pr_state_follows_close_on_github(dev):
    t = dev.task_at_merge_gate()

    dev.github.close_on_github(t.repo, t.pr_number)
    dev.sweep()
    dev.drive()

    assert dev.get(DevTaskRow, t.id).pr_state == "closed"
