# T558i — A closure that moves a captured value is called once

## Design

**One source: the MIR of the closure body, read by the visitor of the ownership check.** Typeck still picks a first capture mode
from the syntax. After typeck and before anything uses a mode, `own_decide_captures` (`compiler/own/unsafe.ax`) builds the MIR of
each closure body that holds a non-`Copy` capture by view and walks it with `own_visit_bb`, the function the ownership check itself
runs. That visitor ignored moves whose place goes through a view: this was the hole. It now notes them, and a noted capture becomes
`CAP_MOVE`. No list of syntax forms takes part. An operand counts as a move unless its type is known to be `Copy`; a place of unknown
type, an element, and anything past the limit of 64 tracked places count as moves.

Not moves, each shown on the MIR:
- the implicit drop directly before the store into the same place (`x = new`);
- a value moved out and stored again on every way to the end of the body, not read in between (`let old = x; x = None; old`), by a
  forward analysis over the blocks. These programs are right today and stay accepted;
- a copy into a temporary of which only the variant, `Copy` parts and read-only views are used (`match mode { .. }`).

**Where the fact is used.** Always through the capture mode:

| Place | What reads it |
|---|---|
| call of a closure, also in a field, an element, a loop | `own_callee_use` (shared by the fast and the exact ownership pass): a closure that owns a capture is used up |
| call through a view | the same function: error, the owner still has the closure |
| closure captured by a closure | the outer body calls it, so the outer closure owns it; inner closures are decided first |
| copying a closure | `type_copy_facts`: a closure that owns a capture is not `Copy` |
| `F: Fn`, `F: FnMut` | `once_check_use`: `AX_TRAIT_UNSATISFIED_BOUND` |
| `F: FnOnce`, `F: Callable` | `own_param_called_once`: the ownership check of the called function, with calls of `F` using it up; also when it passes `F` on or lends it to a closure |
| a closure that calls an outer parameter whose only bound is `FnOnce` | the call is a move of the capture |
| `async fn` | `al_local_init_at`: a called closure that needs drop is no longer saved in the state |

**Message.** `this closure is used up: a call gives away the captured `w``, with the place of the first use, and what to write:
`view(w)`, `w.clone()`, or the closure where it is called. No new syntax, no annotation, no new diagnostic code.
