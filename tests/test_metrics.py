from iris_mlops.metrics import accuracy


def test_accuracy():
    assert accuracy(8, 10) == 0.8


def test_accuracy_zero():
    assert accuracy(0, 0) == 0.0
