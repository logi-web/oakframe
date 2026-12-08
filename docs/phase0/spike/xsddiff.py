import sys
from lxml import etree
XS = "{http://www.w3.org/2001/XMLSchema}"
def load(p):
    r = etree.parse(p).getroot()
    ct = {e.get("name"): e for e in r.iter(XS + "complexType") if e.get("name")}
    st = {e.get("name"): e for e in r.iter(XS + "simpleType") if e.get("name")}
    el = {e.get("name"): e for e in r if e.tag == XS + "element"}
    return ct, st, el
def simple(st, t, depth=0):
    if t is None: return "-"
    t = t.split(":")[-1]
    if t not in st or depth > 4: return t
    r = st[t].find(XS + "restriction")
    if r is None: return t
    base = simple(st, r.get("base"), depth + 1)
    facets = []
    for f in r:
        n = f.tag.replace(XS, "")
        if n == "enumeration": facets.append(f.get("value"))
        elif n in ("minInclusive", "maxInclusive", "minExclusive", "maxExclusive", "pattern", "maxLength"): facets.append(f"{n}={f.get('value')}")
    enum = [x for x in facets if "=" not in x]
    rng = [x for x in facets if "=" in x]
    s = base
    if enum: s += "{" + ",".join(enum) + "}"
    if rng: s += "[" + ",".join(rng) + "]"
    return f"{t}:{s}"
def fields(ct, st, name, seen=None):
    seen = seen or set()
    if name not in ct or name in seen: return [], []
    seen.add(name)
    node = ct[name]; elems, attrs = [], []
    ext = node.find(f".//{XS}extension")
    if ext is not None:
        e2, a2 = fields(ct, st, ext.get("base").split(":")[-1], seen); elems += e2; attrs += a2
    for e in node.iter(XS + "element"):
        t = e.get("type")
        if t is None:
            inner = e.find(f"{XS}simpleType/{XS}restriction")
            t = simple(st, inner.get("base")) + "(inline)" if inner is not None else "complex"
        else:
            t = simple(st, t)
        elems.append((e.get("name"), t, e.get("minOccurs", "1"), e.get("default", "")))
    for a in node.iter(XS + "attribute"):
        attrs.append((a.get("name"), simple(st, a.get("type")), a.get("use", "optional"), a.get("default", "")))
    return elems, attrs
A, B = load(sys.argv[1]), load(sys.argv[2])
for proc in sys.argv[3:]:
    ea, aa = fields(A[0], A[1], proc); eb, ab = fields(B[0], B[1], proc)
    print(f"\n######## {proc}")
    if not ea and not eb: print("  (type not found)"); continue
    if [x[0] for x in ea] != [x[0] for x in eb]:
        print("  ORDER/SET 2.0:", [x[0] for x in ea]); print("  ORDER/SET 2.4:", [x[0] for x in eb])
    da = {x[0]: x for x in ea}; db = {x[0]: x for x in eb}
    for k in list(da) + [k for k in db if k not in da]:
        if da.get(k) != db.get(k):
            print(f"  elem {k:24s} 2.0={da.get(k, '—')[1:] if k in da else '—'}\n  {'':29s} 2.4={db.get(k)[1:] if k in db else '—'}")
    sa = {x[0]: x for x in aa}; sb = {x[0]: x for x in ab}
    for k in list(sa) + [k for k in sb if k not in sa]:
        if sa.get(k) != sb.get(k):
            print(f"  attr {k:24s} 2.0={sa.get(k, '—')[1:] if k in sa else '—'}\n  {'':29s} 2.4={sb.get(k)[1:] if k in sb else '—'}")
