from enum import Enum


class Platform(Enum):
    """
    Class of platforms, using IDs from netbox
    https://netbox.esc.rl.ac.uk/dcim/platforms/
    """

    ROCKY_8 = 14
    ROCKY_9 = 15
    ROCKY_10 = 36
    UNKNOWN = 0  # 0 is an invalid platform in netbox, so we can use it to for unknown platforms

    @classmethod
    def _missing_(cls, value):
        """
        Return UNKNOWN if platform not found in class
        """
        return cls.UNKNOWN
