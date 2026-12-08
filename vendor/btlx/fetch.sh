#!/usr/bin/env bash
# Fetch the BTLx schemas/manuals (design2machine publishes no licence, so they are
# not committed) and verify them against SHA256SUMS. Then build the local_*.xsd copies,
# whose includes point at local files so validation runs offline.
set -euo pipefail
cd "$(dirname "$0")"

D2M=https://www.design2machine.com/btlx
W3D=https://www.web3d.org/specifications
get() { [ -f "$2" ] || curl -fsSL --max-time 120 -o "$2" "$1"; }

for v in 2_0_0 2_1_0 2_2_0 2_3_0 2_4_0; do get "$D2M/BTLx_$v.xsd" "btlx_$v.xsd"; done
get "$D2M/BTLx_2_2_0.pdf" BTLx_2_2_0.pdf
get "$D2M/btlx_2_3_0.pdf" btlx_2_3_0.pdf
get "$D2M/BTLx_2_4_0.pdf" btlx_2_4_0.pdf
get "$W3D/x3d-3.3.xsd" x3d-3.3.orig.xsd
get "$W3D/x3d-3.3-Web3dExtensionsPublic.xsd" x3d-3.3-Web3dExtensionsPublic.xsd
get "$W3D/x3d-3.3-Web3dExtensionsPrivate.xsd" x3d-3.3-Web3dExtensionsPrivate.xsd
get http://www.w3.org/TR/2002/REC-xmldsig-core-20020212/xmldsig-core-schema.xsd xmldsig-core-schema.xsd

# Local copies: the only edit is the include/import location.
sed 's#http://www.w3.org/TR/2002/REC-xmldsig-core-20020212/xmldsig-core-schema.xsd#xmldsig-core-schema.xsd#' \
  x3d-3.3.orig.xsd > x3d-3.3.xsd
for v in 2_0_0 2_1_0 2_2_0 2_3_0 2_4_0; do
  sed 's#https://www.web3d.org/specifications/x3d-3.3.xsd#x3d-3.3.xsd#' "btlx_$v.xsd" > "local_btlx_$v.xsd"
done

sha256sum -c --quiet SHA256SUMS && echo "BTLx schema files verified."
