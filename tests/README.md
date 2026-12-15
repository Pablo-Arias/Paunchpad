# Offline tests

Drive Paunchpad against Live's real framework (loaded from the Live app bundle)
with a mocked Live Set, and check Live state and LED output. 1113 checks:

```
cd tests
/opt/local/bin/python3.11 test_session.py     # session mode: 102
/opt/local/bin/python3.11 test_sequencer.py   # drum sequencer: 317
/opt/local/bin/python3.11 test_melodic.py     # melodic sequencer: 216
/opt/local/bin/python3.11 test_live_setup.py  # the five sequencers together: 88
/opt/local/bin/python3.11 test_config.py      # Config.py button layouts: 30
/opt/local/bin/python3.11 test_custom.py      # Custom mode: 78
/opt/local/bin/python3.11 test_lfo.py         # LFO mode: 72
/opt/local/bin/python3.11 test_generator.py   # generated patterns (Shift + pad): 114
/opt/local/bin/python3.11 test_note_mode.py   # Note mode: 34
/opt/local/bin/python3.11 test_track_buttons.py  # buttons below the pads open sequencers: 32
/opt/local/bin/python3.11 test_action_log.py  # actions written to Live's log: 30
```

Or all at once:

```
for t in test_*.py; do echo "== $t"; /opt/local/bin/python3.11 "$t" | grep -E "FAIL|^passed|violations"; done
```

Each file ends with `passed N/M`, the warnings/errors logged, and
`notification violations: 0` (changes Live would refuse from inside a
notification). See the main README's Testing section for what each file covers.

Needs Python 3.11 (Live 12 ships its scripts as 3.11 bytecode). Set `LIVE_APP`
if Live isn't at `/Applications/Ableton Live 12 Suite.app`. These don't replace
testing on the device: MIDI translation to tracks and real timing only happen in Live.
