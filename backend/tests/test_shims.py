"""C41 canaries: each fails once upstream fixes its defect, so the shim gets removed."""
from oakframe.kernel.shims import mortise_start_depth, tenon_trim


def test_tenon_trim_bug_still_upstream():
    assert tenon_trim.upstream_has_bug()


def test_mortise_start_depth_bug_still_upstream():
    assert mortise_start_depth.upstream_has_bug()
