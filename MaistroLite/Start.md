# Maistro Lite for Windows

Open Control Panel.cmd for the voice mixer or Maistro Lite.cmd for the tiny orb. Both connect to one local Python server. Close or hide the panel to continue in the background. Reader opens the separate Skydive Reader with pause, resume and replay. Its playback queue is independent.

## Send without switching windows

Run these in PowerShell in this folder.

    .\send.cmd --say "Hello" --voice Sakura
    .\send.cmd --say "Next message" --voice Morgana
    "A third message" | .\send.cmd --say - --voice Maple
    .\send.cmd --status
    .\send.cmd --stop
    .\send.cmd --shutdown

The first request starts the server. A successful send means queued. Use --status for playback errors. Shutdown stops audio and exits. Use --panel, --orb or --hide for visibility. Use --voices for the full list. The older lite.cmd runs a separate process and waits for completion.

## Skydive and Codex

Configure the skydive-tts MCP entry to run server.py --mcp. Reload the host to pick up the changed command. For a client with tool access, try this instruction

> When I ask you to speak, call skydive-tts speak with the reply as text. Leave the sphere hidden and continue working. If it fails, report the exact tool error.

No automatic chat scraping or clipboard monitoring. A client without MCP or command access can type into the panel and press Enter. The listener accepts authenticated JSON only on Windows loopback. Keep the endpoint file in LocalAppData private.

