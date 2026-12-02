"""GUI modules of BootMediaKit, split out of app.py (T2).

app.py stays the entry point. Modules here never import app.py or the
worker; app.py imports them as modules and calls them qualified
(devices.human_size(...)), so a test patch at the definition reaches every
caller.
"""
