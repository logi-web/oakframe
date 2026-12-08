import sys, glob, os
from lxml import etree
spec = sys.argv[1]
xsds = sorted(glob.glob(f"{spec}/local_btlx_*.xsd"))
if not xsds:
    sys.exit(f"no local_btlx_*.xsd in {spec}: run vendor/btlx/fetch.sh")
for path in xsds:
    xsd = os.path.basename(path)
    schema = etree.XMLSchema(etree.parse(path, etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)))
    for f in sys.argv[2:]:
        doc = etree.parse(f, etree.XMLParser(no_network=True, resolve_entities=False))
        ok = schema.validate(doc)
        errs = [f"L{e.line}: {e.message[:150]}" for e in schema.error_log][:3]
        print(f"{xsd:16s} {f.split('/')[-1]:28s} {'VALID' if ok else 'INVALID'} {errs}")
