$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new()
[Console]::OutputEncoding=[Text.UTF8Encoding]::new()
Add-Type -AssemblyName System.Speech
$v=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $config=[Console]::In.ReadToEnd() | ConvertFrom-Json
    $names=@($v.GetInstalledVoices() | Where-Object Enabled | ForEach-Object {$_.VoiceInfo.Name})
    if($config.list){
        [Console]::WriteLine((ConvertTo-Json -Compress -InputObject $names))
        return
    }
    if($config.name -and $names -contains $config.name){$v.SelectVoice($config.name)}
    $v.Rate=[Math]::Max(-10,[Math]::Min(10,[int]$config.rate))
    $v.SetOutputToWaveFile($config.wav)
    $v.Speak([string]$config.text)
} finally {
    $v.Dispose()
}
