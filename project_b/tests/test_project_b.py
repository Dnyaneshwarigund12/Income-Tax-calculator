from project_b.detectors import detect_rules, detect_stats, learn_pairs
from project_b.inject import inject


def _row(key: str, **overrides):
    row = {
        "unique_key": key,
        "created_date": "12/20/2026 10:00:00 AM",
        "closed_date": "12/21/2026 10:00:00 AM",
        "agency": "DOT",
        "complaint_type": "Street Condition",
        "descriptor": "Pothole",
        "status": "Closed",
        "resolution_description": "The Department of Transportation repaired the condition.",
        "incident_zip": "10001",
        "incident_address": "1 MAIN STREET",
        "borough": "MANHATTAN",
        "latitude": "40.75",
        "longitude": "-73.99",
    }
    row.update(overrides)
    from project_b.dates import parse_datetime

    row["created_dt"] = parse_datetime(row["created_date"])
    row["closed_dt"] = parse_datetime(row["closed_date"])
    return row


HEADERS = [
    "unique_key",
    "created_date",
    "closed_date",
    "agency",
    "complaint_type",
    "descriptor",
    "status",
    "resolution_description",
    "incident_zip",
    "incident_address",
    "borough",
    "latitude",
    "longitude",
]


def _batch():
    rows = []
    for index in range(20):
        rows.append(
            _row(
                str(index),
                descriptor="Pothole" if index % 2 == 0 else "Cave-in",
                created_date=f"12/20/2026 10:{index:02d}:00 AM",
            )
        )
    for index in range(20, 30):
        rows.append(_row(str(index), complaint_type="Noise", descriptor="Loud Music", agency="NYPD", incident_zip="11201", borough="BROOKLYN"))
    return rows


def test_swapped_coordinates_are_detected():
    rows = _batch()
    injected = inject(rows, "d", seed=1, rate=0.2)
    found = detect_rules(injected["rows"], headers=HEADERS, allowed_pairs=learn_pairs(rows))
    assert set(injected["labeled_ids"]) <= set(found["d"]["row_ids"])


def test_closed_before_created_is_detected():
    rows = _batch()
    injected = inject(rows, "h", seed=1, rate=0.2)
    found = detect_rules(injected["rows"], headers=HEADERS, allowed_pairs=learn_pairs(rows))
    assert set(injected["labeled_ids"]) <= set(found["h"]["row_ids"])


def test_null_spike_is_detected_by_stats():
    rows = _batch()
    injected = inject(rows, "g", seed=1, rate=0.2)
    found = detect_stats(injected["rows"])
    assert found["g"]["batch"] is True


def test_near_duplicate_injection_is_detected():
    rows = _batch()
    injected = inject(rows, "f", seed=1, rate=0.2)
    found = detect_stats(injected["rows"])
    assert set(injected["labeled_ids"]) <= set(found["f"]["row_ids"])


def test_clean_batch_does_not_flag_swapped_coordinates():
    rows = _batch()
    found = detect_rules(rows, headers=HEADERS, allowed_pairs=learn_pairs(rows))
    assert found["d"]["row_ids"] == []
    assert found["h"]["row_ids"] == []


def test_issue_page_lists_the_closed_before_created_request(monkeypatch):
    from project_b.web import issues

    bad = _row("1", closed_date="12/19/2026 10:00:00 AM")
    good = _row("2")
    monkeypatch.setattr(issues, "load_rows", lambda: [bad, good])
    page = issues.issue_page("closed_before_created")
    assert page["total"] == 1
    assert page["items"][0]["unique_key"] == "1"
    assert "before it was created" in page["items"][0]["why"]
