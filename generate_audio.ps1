$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
Add-Type -AssemblyName System.Speech
$queries = Get-Content queries.json -Raw | ConvertFrom-Json
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo 16000, Sixteen, Mono
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    foreach ($voice in @('Microsoft Hazel Desktop', 'Microsoft Zira Desktop')) {
        $speaker.SelectVoice($voice)
        $folder = Join-Path $PSScriptRoot "audio/$($voice.Split(' ')[1].ToLowerInvariant())"
        New-Item -ItemType Directory -Force $folder | Out-Null
        foreach ($query in $queries) {
            $speaker.SetOutputToWaveFile((Join-Path $folder "$($query.id).wav"), $format)
            $speaker.Speak($query.text)
            $speaker.SetOutputToNull()
        }
    }
} finally {
    $speaker.Dispose()
}
