# Maistro Lite voices

Open Maistro Lite.cmd, click the orb and select a voice. Preview replaces any queued speech. Save default stores the current sliders for this voice and makes it the startup voice for new sessions. Reset restores the factory sliders. Save again to keep the reset. Switching voices discards unsaved slider changes.

Speech rate adjusts synthesis. Pitch shifts playback by semitones and also changes speed. Volume above 100% may clip. Zonos seed changes delivery. Speaker strength 10 means 1.0×. Higher values may slow synthesis. The first phrase can take several seconds on CPU.

From PowerShell in this folder run

    .\lite.cmd --voices
    .\lite.cmd --voice Sakura --say "Hello" --rate 2 --pitch 1 --volume 85
    .\lite.cmd --voice Morgana --say "Good evening" --seed 73 --strength 11

Use --mcp for a hidden stdio server. The speak tool accepts the same settings. Omit voice to use your saved default. Windows voices ignore seed and strength. Keep the local Maistro runtime, AI.Me and Models folders installed.
