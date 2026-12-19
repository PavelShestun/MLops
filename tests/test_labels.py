"""Тесты меток классов: обнаружение тестов, parametrize, проверка исключений."""

import pytest

from iris_mlops.labels import CLASS_NAMES, class_index, class_name


def test_three_classes():
    assert CLASS_NAMES == ("setosa", "versicolor", "virginica")


# parametrize: один тест — три запуска с разными данными
@pytest.mark.parametrize(("index", "name"), [(0, "setosa"), (1, "versicolor"), (2, "virginica")])
def test_class_name(index, name):
    assert class_name(index) == name


@pytest.mark.parametrize("bad_index", [-1, 3, 100])
def test_class_name_out_of_range(bad_index):
    # pytest.raises: тест проходит, только если внутри блока возникло исключение
    with pytest.raises(ValueError, match="от 0 до 2"):
        class_name(bad_index)


@pytest.mark.parametrize("raw", ["versicolor", "Versicolor", "  VERSICOLOR "])
def test_class_index_ignores_case_and_spaces(raw):
    assert class_index(raw) == 1


def test_class_index_unknown():
    with pytest.raises(ValueError, match="Неизвестный сорт"):
        class_index("rose")


def test_name_and_index_are_inverse():
    for i in range(len(CLASS_NAMES)):
        assert class_index(class_name(i)) == i
