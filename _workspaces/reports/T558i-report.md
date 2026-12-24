# T558i — A closure that moves a captured value is called once

## Design (written before the code)

**One source: the MIR of the closure body, read by the visitor of the ownership check.** Typeck still picks a first
capture mode from the syntax. After typeck, and before anything reads a mode, `own_decide_captures`
(`compiler/own/unsafe.ax`) builds the MIR of each closure body that holds a non-`Copy` capture by view and walks it with
`own_visit_bb`, the function that the ownership check itself runs. Where that visitor moves a value whose path goes through
a view (it ignored those until now, which was the hole), it notes the capture. A noted capture becomes `CAP_MOVE`. No list of
syntax forms takes part: any operand that is not a known `Copy` type is a move, a place of unknown type included.

Two uses are not moves, and each is proven on the MIR:
- the drop of the old value directly before the store into the same place (`x = new` on a captured `x`);
- a copy into a temporary of which only the variant, `Copy` parts and read-only views are used (`match mode { .. }`).

**How the fact reaches each place.** Only through the capture mode:

| Place | What reads the mode |
|---|---|
| call of a closure value, also in a field, element or loop | `own_callee_use`: a closure that owns a capture is consumed |
| call through a view | the same function: error, the owner would keep the closure |
| closure captured by a closure | the outer body's MIR calls it, so the outer closure moves its capture (inner closures are decided first) |
| copying a closure value | `type_copy_facts`: no closure with an owned capture is `Copy` |
| passing to `F: Fn` / `F: FnMut` | `once_check_use`: `AX_TRAIT_UNSATISFIED_BOUND` |
| passing to `F: FnOnce` / `F: Callable` | `own_param_called_once`: the ownership check of the called function's body, with calls of `F` counted as consuming; also when it passes `F` on |
| a function calls its own `F: FnOnce` parameter inside a closure | the call is a move of the capture |
| drop, layout, MIR of the closure | the mode, as before |

**Message.** It names the captured value and says what to write: read through `view(w)`, give away `w.clone()`, or write
the closure where it is called. No new syntax and no annotation.
