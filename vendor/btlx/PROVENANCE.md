# BTLx schema and spec: provenance

Fetched 2026-12-08 through the session proxy. Hashes are in `SHA256SUMS`.

| File | Source URL |
|---|---|
| btlx_2_0_0.xsd | https://www.design2machine.com/btlx/BTLx_2_0_0.xsd |
| btlx_2_1_0.xsd | https://www.design2machine.com/btlx/BTLx_2_1_0.xsd |
| btlx_2_2_0.xsd | https://www.design2machine.com/btlx/BTLx_2_2_0.xsd |
| btlx_2_3_0.xsd | https://www.design2machine.com/btlx/BTLx_2_3_0.xsd |
| btlx_2_3_0.pdf | https://www.design2machine.com/btlx/btlx_2_3_0.pdf |
| BTLx_2_2_0.pdf | https://www.design2machine.com/btlx/BTLx_2_2_0.pdf |
| btlx_2_4_0.xsd | https://www.design2machine.com/btlx/BTLx_2_4_0.xsd |
| btlx_2_4_0.pdf | https://www.design2machine.com/btlx/BTLx_2_4_0.pdf |
| x3d-3.3.orig.xsd | https://www.web3d.org/specifications/x3d-3.3.xsd (included by every BTLx XSD) |
| x3d-3.3-Web3dExtensions{Public,Private}.xsd | https://www.web3d.org/specifications/ |
| xmldsig-core-schema.xsd | http://www.w3.org/TR/2002/REC-xmldsig-core-20020212/xmldsig-core-schema.xsd |

The generated schema docs (https://design2machine.com/btlx/documentation2/BTLx_2_0_0.html,
https://design2machine.com/btlx/documentation24/BTLx_2_4_0.html, about 25 MB each) are not
vendored. They are renderings of the XSDs above.

## Local copies (edited)

These were edited only so that validation runs offline:
- `local_btlx_*.xsd` = the original with the X3D `include` pointing at `x3d-3.3.xsd`.
- `x3d-3.3.xsd` = the original (`x3d-3.3.orig.xsd`) with the xmldsig import pointing at the local file.

Nothing else was changed.

## Open questions

- The redistribution licence for the design2machine XSD and PDF is **not verified**. Decide this before committing these files to a public repository.
- Which BTLx version the Hundegger controller/import software accepts is **unknown**.
