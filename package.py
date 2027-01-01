from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
out = Path("dist")
plugin = out/"Skydive-TTS-Plugin.exe"
assets = [out/"Skydive-TTS.exe", out/"Skydive-TTS-Plugin.zip", out/"Skydive-TTS.mcpb"]
with ZipFile(assets[1], "w", ZIP_DEFLATED) as z:
    z.write(plugin, plugin.name)
    z.write("README.md")
    z.write("NOTICES.txt")
with ZipFile(assets[2], "w", ZIP_DEFLATED) as z:
    z.write(plugin, "server/"+plugin.name)
    z.write("manifest.json")
    z.write("NOTICES.txt")
(out/"SHA256SUMS.txt").write_text("".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name+"\n" for p in assets),encoding="ascii")
