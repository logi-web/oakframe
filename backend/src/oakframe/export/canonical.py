"""C33: replace what changes between identical exports (time, machine, GUIDs) with fixed values that are
still XSD-valid, so BTLx can be compared byte for byte and the canonical file is itself a valid export."""
import itertools
import re

_FIXED = {"Date": "2000-01-01", "Time": "00:00:00", "ProgramVersion": "", "ComputerName": "", "UserName": ""}


def canonicalise(xml):
    for a, v in _FIXED.items():
        xml = re.sub(rf'\b{a}="[^"]*"', f'{a}="{v}"', xml)
    n = itertools.count(1)  # numbered in file order: still unique, and stable for identical models
    xml = re.sub(r'\bGUID="[^"]*"', lambda m: 'GUID="{00000000-0000-0000-0000-%012d}"' % next(n), xml)
    m = itertools.count(1)
    xml = re.sub(r'\bElementNumber="[^"]*"', lambda _: f'ElementNumber="{next(m)}"', xml)
    return re.sub(r"(?<![\d.])-(0\.0+)(?![\d])", r"\1", xml)  # "-0.000" -> "0.000"
