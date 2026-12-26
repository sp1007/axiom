# T651i report

## State (update after each step)
- Step 2a DONE: `tools/axtest.py` reads `tests/windows-only.list` on non-Windows hosts (`--windows-only-list`), SKIP `windows-only: <reason>`, line `WINDOWS-ONLY skipped n`. List still has no pattern. tests/README.md and .claude/agents/axiom-qa.md lines DONE.
- WSL clone ~/t651i (HEAD ff99b3ec + axtest.py, windows-only.list), compiler = unpacked seed build/axiomc2 (sha256 138d4af5...).
- Step 5 trial DONE (WSL ~/t651i-cycle, script `_workspaces/artifacts/T651i/cycle.sh setup|gate|accept`): snapshot (163 bundles, 40-56 s), taskgate (38 ids, 58 PASS, 5 FAIL: the smoke ids that fail on Linux, see below), accept (one commit in the scratch clone, snapshot removed). Logs gate-sample.log, accept-sample.log.
  - failing smoke ids so far: ffi/win64_abi_oracle (needs gcc), fmt/if_comptime (@link), link/lib/coff_lib, obj/determinism/string_symbols, tools/...
- Step 3 RUNNING: `_workspaces/artifacts/T651i/suite.sh` (copy ~/t651i/suite.sh), started with `Start-Process wsl.exe -ArgumentList '-d','Ubuntu-26.04','--exec','bash','/home/sp/t651i/suite.sh' -WindowStyle Hidden`; output `_workspaces/artifacts/T651i/out/` (progress.log, chunk-NNN.json/.err, pid). Restart the same command to continue; delete a chunk json to rerun it. 31 chunks of 150 ids.
- Next: sort failures of the chunk jsons (fix test side, or list in windows-only.list with reason, or propose a task), rerun failed chunks, Windows check in build-snap-T651i (tools/tests/axtest/run_selftests.py + sample).

STATUS: IN PROGRESS round=0
