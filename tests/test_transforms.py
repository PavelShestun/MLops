"""Тесты преобразований: фикстура с общими данными и сравнение float через approx."""

import pytest

from iris_mlops.transforms import make_batches, standardize


@pytest.fixture
def dataset():
    # Фикстура: pytest вызывает её и передаёт результат в тест по имени параметра
    return [1, 2, 3, 4, 5]


def test_batches(dataset):
    assert make_batches(dataset, 2) == [[1, 2], [3, 4], [5]]


def test_batches_count(dataset):
    assert len(make_batches(dataset, 2)) == 3


def test_batch_bigger_than_data(dataset):
    assert make_batches(dataset, 10) == [dataset]


def test_batches_bad_size(dataset):
    with pytest.raises(ValueError):
        make_batches(dataset, 0)


def test_standardize():
    # 0.1 + 0.2 != 0.3 в float, поэтому сравниваем с допуском через pytest.approx
    assert standardize([2.0, 4.0, 6.0]) == pytest.approx([-1.2247449, 0.0, 1.2247449])


def test_standardize_mean_zero():
    result = standardize([5.1, 4.9, 6.3, 7.0])
    assert sum(result) == pytest.approx(0.0, abs=1e-12)


def test_standardize_constant():
    assert standardize([3.0, 3.0, 3.0]) == [0.0, 0.0, 0.0]
