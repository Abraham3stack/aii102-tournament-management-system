"""Expose the existing function-based tests to unittest discovery."""

import importlib
import inspect
from fnmatch import fnmatch, fnmatchcase
from pathlib import Path
import unittest


def discover_functions(loader, standard_tests, pattern, include_module_tests=False):
    """Wrap matching test functions, respecting unittest discovery filters."""
    for path in sorted(Path(__file__).parent.glob("*.py")):
        if (path.stem == "test_function_suites" or not path.stem.isidentifier()
                or not fnmatch(path.name, pattern or "test*.py")):
            continue
        module_name = f"tests.{path.stem}"
        module = importlib.import_module(module_name)
        if include_module_tests:
            standard_tests.addTests(loader.loadTestsFromModule(module, pattern=pattern))
        for name, function in inspect.getmembers(module, inspect.isfunction):
            if not name.startswith("test_") or function.__module__ != module.__name__:
                continue
            full_name = f"{module.__name__}.{name}"
            if loader.testNamePatterns and not any(
                fnmatchcase(full_name, selected) for selected in loader.testNamePatterns
            ):
                continue
            standard_tests.addTest(unittest.FunctionTestCase(function))
    return standard_tests


def load_tests(loader, standard_tests, pattern):
    """Support discovery started directly in the tests directory."""
    return discover_functions(loader, standard_tests, pattern)
