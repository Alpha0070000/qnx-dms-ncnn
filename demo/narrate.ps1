param([string]$SegmentsJson, [string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speaker.SelectVoice('Microsoft Zira Desktop')
$speaker.Rate = 0
$segments = Get-Content -LiteralPath $SegmentsJson -Raw -Encoding UTF8 | ConvertFrom-Json
for ($i = 0; $i -lt $segments.Count; $i++) {
    $speaker.SetOutputToWaveFile((Join-Path $OutputDirectory "voice-$i.wav"))
    $speaker.Speak($segments[$i].narration)
    $speaker.SetOutputToNull()
}
$speaker.Dispose()
