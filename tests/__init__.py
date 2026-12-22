"""Tournament system tests."""


def load_tests(loader, standard_tests, pattern):
    """Discover function-based tests in files matching the requested pattern."""
    from .test_function_suites import discover_functions

    return discover_functions(loader, standard_tests, pattern, include_module_tests=True)
