import sys
from lxml import etree
spec = sys.argv[1]
for xsd in ("local_btlx_2_0_0.xsd", "local_btlx_2_1_0.xsd", "local_btlx_2_2_0.xsd", "local_btlx_2_3_0.xsd"):
    schema = etree.XMLSchema(etree.parse(f"{spec}/{xsd}", etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)))
    for f in sys.argv[2:]:
        doc = etree.parse(f, etree.XMLParser(no_network=True, resolve_entities=False))
        ok = schema.validate(doc)
        errs = [f"L{e.line}: {e.message[:150]}" for e in schema.error_log][:3]
        print(f"{xsd:16s} {f.split('/')[-1]:28s} {'VALID' if ok else 'INVALID'} {errs}")
