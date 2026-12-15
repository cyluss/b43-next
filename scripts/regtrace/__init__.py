"""#96 register trace analysis (regtrace).

One package for the questions the scripts/i96 one-off tools answered:
which registers differ from macOS, in which phase, and where they first
diverge. No register value is ever printed; rows carry only classes and
op numbers.

Stage 1 (this file set): ops parsing with per-core RAD folding, phase
split, and the invariant chip-read state compare. The state compare calls
test/phy_ac/equiv.py, so its counts are the check_run.sh counts by
construction.
"""
