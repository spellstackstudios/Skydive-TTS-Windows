# Maistro Lite

## Standalone Windows x64 download

[Download Maistro-Lite.exe](https://github.com/spellstackstudios/Skydive-TTS-Windows/releases/download/maistro-lite-v1.0.0/Maistro-Lite.exe) and open it to show the orb. Click to compose, drag to move, or right-click to exit. Closing the panel hides it. Open the executable again to restore the orb.

The optional [Maistro-Lite-CLI.exe](https://github.com/spellstackstudios/Skydive-TTS-Windows/releases/download/maistro-lite-v1.0.0/Maistro-Lite-CLI.exe) runs independently and shares the desktop queue. Pass --mcp for MCP or --say "Hello" for speech. Use --shutdown to exit. Desktop builds store settings under %LOCALAPPDATA%\MaistroLite\Desktop, separately from Python development sessions.

Windows voices work out of the box. The unsigned executables include Python and Tk. For optional voices, keep Maistro AI.Me and its models installed for Zonos, or place the prepared skydive-local-tts directory alongside both executables for Kokoro.

## Build from source

With Python 3.12 x64, Tk and PyInstaller 6.22.3 on PATH, run BuildStandalone.cmd. Output is in dist.


Windows x64 floating orb, voice mixer and headless speech queue. The launchers expect Python 3.12 with Tk at %USERPROFILE%\Maistro\Runtime\python. For a standalone Python 3.12 installation use python server.py --panel or python server.py --say "Hello" from this folder.

1. Run BuildVoice.cmd with .NET Framework 4.x installed to compile the Windows speech helper.
2. Launch Control Panel.cmd. See [controls](Voices.md) and [headless usage](Start.md).
3. For MCP, set your client command to the absolute python.exe path and pass the absolute server.py path and --mcp as separate arguments. The client must explicitly invoke speak.

Zonos requires the separate Maistro AI.Me installation and ZONOS3 Mini models. No weights or compiled helpers are included.

## Optional Kokoro voices and Reader

From the repository root in PowerShell, with Python 3.10+ on PATH, run once on a fresh checkout. The build downloads and verifies the model and dependencies. The patch selects the CPU model for the updated upstream archive. Keep the Reader directory next to MaistroLite.

    git clone https://github.com/evanchakrin/skydive-local-tts.git
    git -C skydive-local-tts checkout 0272b97995c6d96408d38ef135a3862861328d6f
    git -C skydive-local-tts apply ../MaistroLite/kokoro.patch
    .\skydive-local-tts\Source\Build.ps1 -WithKokoro

Restart the server after installing voices. Run send.cmd --shutdown before switching between checkouts because the local queue is shared.
