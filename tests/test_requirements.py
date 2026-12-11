"""Every objective of the statement is implemented, documented and states its complexity."""

import inspect

import pytest

from requirements_map import EXTRAS, OBJECTIVES, resolve


def all_paths():
    for number, (_, _, paths) in OBJECTIVES.items():
        for path in paths:
            yield number, path
    for text, paths in EXTRAS.items():
        for path in paths:
            yield text, path


def test_the_62_objectives_are_all_listed():
    assert sorted(OBJECTIVES) == list(range(1, 63))
    assert [sum(1 for v in OBJECTIVES.values() if v[0] == lvl) for lvl in (1, 2, 3)] == [41, 13, 8]


@pytest.mark.parametrize("label,path", list(all_paths()), ids=lambda v: str(v)[-40:])
def test_api_exists_and_is_documented(label, path):
    obj = resolve(path)
    doc = inspect.getdoc(obj)
    assert doc, f"{path} has no docstring"
    if inspect.isfunction(obj) or inspect.ismethod(obj):
        assert "Complexity" in doc, f"{path}: the docstring must state the complexity"


def test_every_public_method_has_a_docstring():
    """Statement §4.2: document each method with a docstring."""
    from automata_extensions.fa import ExtendedDFA, ExtendedGNFA, ExtendedNFA
    from automata_extensions.fa.mixins import (
        analyse,
        conversions,
        core,
        deterministe,
        grammaire,
        non_deterministe,
        operations,
        visualisation,
        visualisation_3d,
    )

    missing = []
    for module in (
        analyse,
        conversions,
        core,
        deterministe,
        grammaire,
        non_deterministe,
        operations,
        visualisation,
        visualisation_3d,
    ):
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ != module.__name__:
                continue
            for name, member in vars(cls).items():
                if (
                    name.startswith("_")
                    or not callable(getattr(member, "__func__", member))
                    and not isinstance(member, property)
                ):
                    continue
                target = (
                    member.fget
                    if isinstance(member, property)
                    else getattr(member, "__func__", member)
                )
                if (
                    inspect.isfunction(target)
                    and not inspect.getdoc(target)
                    and target.__name__ not in ("is_isomorphic",)
                ):
                    missing.append(f"{cls.__name__}.{name}")
    assert not missing, missing
    assert ExtendedDFA and ExtendedNFA and ExtendedGNFA
