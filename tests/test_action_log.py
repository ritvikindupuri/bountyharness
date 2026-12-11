from pathlib import Path

from bountyharness.log.action_log import ActionLog, ActionRecord


def test_append_only(tmp_path: Path):
    log_path = tmp_path / "actions.jsonl"
    log = ActionLog(log_path)
    log.append(ActionRecord(action_type="test", allowed=True, url="http://a/"))
    log.append(ActionRecord(action_type="test2", allowed=False))
    lines = log_path.read_text().strip().splitlines()
    assert len(lines) == 2
    assert ActionLog(log_path).read_all()[1].allowed is False