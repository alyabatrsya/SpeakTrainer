from backend.evaluation import metrics_at, sweep


def _records(pairs):
    return [{"gop": g, "label": l} for g, l in pairs]


def test_metrics_counts_positive_class():
    records = _records([(1.0, 1), (2.0, 0), (5.0, 1), (6.0, 0)])
    m = metrics_at(records, 3.0)
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (1, 1, 1, 1)
    assert m["precision"] == 0.5 and m["recall"] == 0.5 and m["f1"] == 0.5


def test_threshold_direction():
    records = _records([(1.0, 1), (4.0, 0)])
    assert metrics_at(records, 0.0)["tp"] == 0
    assert metrics_at(records, 3.0)["tp"] == 1


def test_sweep_covers_grid():
    points = sweep(_records([(1.0, 1), (4.0, 0)]))
    assert len(points) > 10
    assert all(0.0 <= p["f1"] <= 1.0 for p in points)