# Offline tests

Drive Paunchpad against Live's real framework (loaded from the Live app bundle)
with a mocked Live Set, and check Live state and LED output.

```
cd tests
/opt/local/bin/python3.11 test_session.py
/opt/local/bin/python3.11 test_sequencer.py
```

Needs Python 3.11 (Live 12 ships its scripts as 3.11 bytecode). Set `LIVE_APP`
if Live isn't at `/Applications/Ableton Live 12 Suite.app`. These don't replace
testing on the device: MIDI translation to tracks and real timing only happen in Live.
