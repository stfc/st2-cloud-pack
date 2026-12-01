from enum import Enum
from typing import Optional


class SeverityLevel(Enum):
    """
    CVE Severity levels
    """

    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    UNDEFINED = "-"

    @classmethod
    def from_string(cls, value: str) -> Optional["SeverityLevel"]:
        """
        Return the enum member matching the given severity level string,
        or None when the level is not tracked

        :param value: the severity level string
        :return: the matching SeverityLevel member, or None
        """
        value = value.casefold()
        for member in cls:
            if member.value.casefold() == value:
                return member
        return None
