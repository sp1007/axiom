#!/usr/bin/env python3
"""QA (T549 gate) extra corruptions for `optir_verify_contract`, on top of optir_verify_bounds_probe.ax.in.

Reuses the engineer's oracle (bundle assembly, --interp UB-04 detector, native -O0/-O1 exact stdout) but splices
additional cases into the probe before the final "restored body is valid" check:
  F  succ_count == bb_count + 1 on the last block
  G  pred_count = 2^32 (huge) on bb1
  H  an out-of-range block id inside a succ list (bb0.succs[0] = 9999)
  I  an out-of-range block id inside a pred list (bb3.preds[1] = 77)
  K  edge asymmetry with in-range ids (bb1.succs[0] = bb2, bb2.preds lacks bb1)
  L  succ_count == bb_count (max allowed count) on the last block with a null list is rejected as well
Every case must be rejected (return false) without an AX_UNSAFE_INTERP_UB, and the body must verify again afterwards.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ovb_oracle", HERE / "optir_verify_bounds_oracle.py")
ovb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ovb)

MARK = "    // The restored body is valid again.\n"
USE_MARK = "use compiler.opt.optir.opt_block_at\n"

EXTRA = r"""
    // QA F: succ_count == bb_count + 1 on the last block.
    let bbf = unsafe { opt_block_at((*obody).blocks, n - 1) };
    let saved_f = unsafe { (*bbf).succ_count };
    unsafe { (*bbf).succ_count = n + 1; }
    let rf = optir_verify_contract(unsafe { view(*obody) });
    unsafe { (*bbf).succ_count = saved_f; }
    if rf {
        opt_free_minimal_thir(thir_ptr);
        return 70;
    }

    // QA G: a huge pred_count.
    let saved_g = unsafe { (*bb1).pred_count };
    unsafe { (*bb1).pred_count = 4294967296; }
    let rg = optir_verify_contract(unsafe { view(*obody) });
    unsafe { (*bb1).pred_count = saved_g; }
    if rg {
        opt_free_minimal_thir(thir_ptr);
        return 80;
    }

    // QA H: out-of-range id inside bb0's succ list.
    let succs0 = unsafe { (*bb0).succs };
    let saved_h = unsafe { (*opt_bbid_at(succs0, 0)).v };
    unsafe { (*opt_bbid_at(succs0, 0)).v = 9999u32; }
    let rh = optir_verify_contract(unsafe { view(*obody) });
    unsafe { (*opt_bbid_at(succs0, 0)).v = saved_h; }
    if rh {
        opt_free_minimal_thir(thir_ptr);
        return 90;
    }

    // QA I: out-of-range id inside bb3's pred list.
    let preds3 = unsafe { (*bb3).preds };
    let saved_i = unsafe { (*opt_bbid_at(preds3, 1)).v };
    unsafe { (*opt_bbid_at(preds3, 1)).v = 77u32; }
    let ri = optir_verify_contract(unsafe { view(*obody) });
    unsafe { (*opt_bbid_at(preds3, 1)).v = saved_i; }
    if ri {
        opt_free_minimal_thir(thir_ptr);
        return 100;
    }

    // QA K: in-range but asymmetric edge: bb1 -> bb2 although bb2.preds does not contain bb1.
    let succs1 = unsafe { (*bb1).succs };
    let saved_k = unsafe { (*opt_bbid_at(succs1, 0)).v };
    unsafe { (*opt_bbid_at(succs1, 0)).v = 2u32; }
    let rk = optir_verify_contract(unsafe { view(*obody) });
    unsafe { (*opt_bbid_at(succs1, 0)).v = saved_k; }
    if rk {
        opt_free_minimal_thir(thir_ptr);
        return 110;
    }

    // QA L: succ_count == bb_count with a null list on the last block.
    let saved_ls = unsafe { (*bbf).succs };
    let saved_lc = unsafe { (*bbf).succ_count };
    unsafe {
        (*bbf).succs = 0 as *mut OptBbId;
        (*bbf).succ_count = n;
    }
    let rl = optir_verify_contract(unsafe { view(*obody) });
    unsafe {
        (*bbf).succs = saved_ls;
        (*bbf).succ_count = saved_lc;
    }
    if rl {
        opt_free_minimal_thir(thir_ptr);
        return 120;
    }

"""

_orig = ovb.assemble_probe


def assemble_probe(root: str) -> str:
    src = _orig(root)
    assert src.count(MARK) == 1, src.count(MARK)
    src = src.replace(MARK, EXTRA + MARK)
    # the probe's own `use` block is the last one in the bundle (prelude + modules + main source)
    k = src.rfind(USE_MARK)
    assert k > src.rfind("module main") >= 0, "use block not found in main source"
    src = src[:k] + USE_MARK + "use compiler.opt.optir.opt_bbid_at\n" + src[k + len(USE_MARK):]
    return src


ovb.assemble_probe = assemble_probe

if __name__ == "__main__":
    raise SystemExit(ovb.main())
