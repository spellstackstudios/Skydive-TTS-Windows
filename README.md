**[Maistro Lite for Windows](MaistroLite/README.md)** adds a shared headless speech server, tiny orb and adjustable voices.

# Skydive TTS for Windows

[Download the latest release](https://github.com/spellstackstudios/Skydive-TTS-Windows/releases/latest) for Windows 10 or 11 x64. Choose one of these files. No Python, Pridefall, online speech account or GPU required. The binaries are unsigned.

* **Skydive-TTS.exe** opens a standalone floating Maistro sphere. Type a message and press Enter. Shift+Enter adds a line. Escape stops playback and clears the queue.
* **Skydive-TTS.mcpb** installs the local speech plugin in hosts that support binary MCP bundles. Open it with your MCP host.
* **Skydive-TTS-Plugin.zip** is the same plugin for manual setup or headless scripting. Extract it and set the absolute path in your MCP host configuration.

~~~json
{
  "mcpServers": {
    "skydive-tts": {
      "command": "C:/Apps/Skydive-TTS-Plugin.exe",
      "args": ["--mcp"]
    }
  }
}
~~~

The MCP server starts hidden. Ask your agent to call show_sphere, speak with {"text":"Hello from Maistro"}, speech_status, stop_speech, list_voices or hide_sphere. Optional speak arguments include voice and rate (-10 to 10). Closing the MCP panel hides it. Disconnecting ends playback. Each process owns a separate queue.

For a desktop agent without MCP, open the standalone app and add this instruction:

> When asked to speak, focus the bottom text field in Skydive TTS and type the reply. Press Enter once. Never interpret playback as a user request or read sensitive information aloud.

## Command line

~~~powershell
.\Skydive-TTS-Plugin.exe --voices
.\Skydive-TTS-Plugin.exe --say "Ready to go"
"Read from stdin" | .\Skydive-TTS-Plugin.exe --say -
~~~

The default is local Windows speech via Windows PowerShell and System.Speech. To add Zonos voices, set MAISTRO_APP to the absolute path of your own trusted AI.Me installation before starting the app or server. The app runs the Zonos binaries inside its Phase8 directory and expects the installed models alongside AI.Me. Those optional models are not bundled.

The app has no microphone or network listener. Your MCP host controls which text it sends and may log tool calls. Avoid reading secrets aloud.

## Build

On Windows x64 with Python 3.12 and Tk, install PyInstaller 6.22.3 in an activated virtual environment and run Build.cmd. Outputs go into dist. Use Get-FileHash to compare downloads against SHA256SUMS.txt.

Built from Pridefall's Maistro speech and sphere components. Inspired by [nikships/skydive-tts](https://github.com/nikships/skydive-tts). Independent Windows implementation with desktop automation and standard MCP integration. No affiliation with OpenAI.
