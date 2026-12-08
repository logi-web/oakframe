"""Read a BTLx file back into parts and processings, from the XML alone (C72).

Part frame (BTLx spec p.5): X along length, Y along height, Z along width, Z = X x Y.
Reference sides: RS1 is Y=0, RS2 Z=0, RS3 Y=height, RS4 Z=width, RS5 the start end, RS6 the far end.
"""
from dataclasses import dataclass

from lxml import etree

NS = {"b": "https://www.design2machine.com"}
LOCAL_NORMAL = {1: (0, -1, 0), 2: (0, 0, -1), 3: (0, 1, 0), 4: (0, 0, 1), 5: (-1, 0, 0), 6: (1, 0, 0)}


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


@dataclass(frozen=True)
class Processing:
    name: str
    ref_plane_id: int
    start_x: float
    params: dict  # child element name -> text, e.g. {"Depth": "100.000"}


@dataclass(frozen=True)
class Part:
    length: float
    height: float
    width: float
    origin: tuple
    x: tuple
    y: tuple
    processings: tuple

    @property
    def z(self):
        return _cross(self.x, self.y)

    def to_world(self, v):
        return tuple(v[0] * self.x[i] + v[1] * self.y[i] + v[2] * self.z[i] for i in range(3))

    def normal(self, ref_plane_id):
        return self.to_world(LOCAL_NORMAL[ref_plane_id])

    def end_toward(self, start_x):
        """World direction of the end a processing at start_x sits nearer to."""
        return self.to_world((-1, 0, 0) if start_x < self.length / 2 else (1, 0, 0))

    def axis_point(self):
        """A point on the part's centreline."""
        local = self.to_world((0, self.height / 2, self.width / 2))
        return tuple(self.origin[i] + local[i] for i in range(3))


def _xyz(el):
    return tuple(float(el.get(k)) for k in "XYZ")


def _unit(v):
    n = sum(c * c for c in v) ** 0.5  # BTLx writes vectors to 3 decimals, e.g. 0.707
    return tuple(c / n for c in v)


def _start_x(e):
    v = e.findtext("b:StartX", None, NS)
    if v is None:  # a missing StartX would silently read as the far end
        raise ValueError(f"{etree.QName(e).localname} has no StartX")
    return float(v)


def read(xml):
    root = etree.fromstring(xml.encode() if isinstance(xml, str) else xml, etree.XMLParser(no_network=True, resolve_entities=False))
    parts = []
    for p in root.iterfind(".//b:Part", NS):
        pos = p.find("b:Transformations/b:Transformation/b:Position", NS)
        procs = tuple(
            Processing(etree.QName(e).localname, int(e.get("ReferencePlaneID")), _start_x(e),
                       {etree.QName(c).localname: c.text for c in e if isinstance(c.tag, str)})
            for e in p.iterfind("b:Processings/*", NS)  # a part with no cuts has no Processings element
            if isinstance(e.tag, str))
        parts.append(Part(float(p.get("Length")), float(p.get("Height")), float(p.get("Width")),
                          _xyz(pos.find("b:ReferencePoint", NS)), _unit(_xyz(pos.find("b:XVector", NS))), _unit(_xyz(pos.find("b:YVector", NS))), procs))
    return parts
