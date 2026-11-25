"""A fork's TC variant, applied to the factory's dev module at build and run time (src/factory/ is unchanged), as the
study did for H4-H6: the variant's node_modules replaces vendor/'s as the tc compactor and is added read-only to the
dev's sandbox, at its own path.

  TC-noguidance (H4)  vendor-tc-noguidance/node_modules
  TC-noreason (H5, H6)  /opt/vendor/node_modules (TC_NOREASON in pcc/install_compactors.sh)
"""
from __future__ import annotations

from pathlib import Path

from factory import config, dev

VARIANTS = {"tc-noguidance": config.ROOT / "vendor-tc-noguidance/node_modules", "tc-noreason": Path("/opt/vendor/node_modules")}


def apply(tc_node_modules: str | None) -> None:
    if not tc_node_modules:
        return
    nm = Path(tc_node_modules)
    pkg = nm / "@foliox" / "transparent-compact-pi"
    assert (pkg / "package.json").exists(), f"no TC variant at {pkg}: run pcc/install_compactors.sh"
    dev.TC_PACKAGE = dev.COMPACTORS["tc"] = pkg
    if nm not in dev.HOST_RO_DIRS:
        dev.HOST_RO_DIRS.append(nm)
