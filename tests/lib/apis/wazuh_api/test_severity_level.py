from apis.wazuh_api.enums.severity_level import SeverityLevel


def test_severity_level_values_match_strings():
    """
    Tests the strings match the values
    """
    assert SeverityLevel.CRITICAL.value == "Critical"
    assert SeverityLevel.HIGH.value == "High"
    assert SeverityLevel.MEDIUM.value == "Medium"
    assert SeverityLevel.LOW.value == "Low"
    assert SeverityLevel.UNDEFINED.value == "-"


def test_severity_level_from_str_is_case_insensitive():
    """
    Tests that from_string matches tracked levels case-insensitively
    and returns None for levels that are not tracked
    """
    assert SeverityLevel.from_string("critical") is SeverityLevel.CRITICAL
    assert SeverityLevel.from_string("high") is SeverityLevel.HIGH
    assert SeverityLevel.from_string("medium") is SeverityLevel.MEDIUM
    assert SeverityLevel.from_string("low") is SeverityLevel.LOW
    assert SeverityLevel.from_string("-") is SeverityLevel.UNDEFINED
    assert SeverityLevel.from_string("foo") is None
