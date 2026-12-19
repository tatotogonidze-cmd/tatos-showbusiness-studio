<#
.SYNOPSIS
  Tato's Showbusiness Studio — RTX 4070 Scene-Aware RIFE v4.6 (60 FPS) + 2K QHD Mastering Script
.DESCRIPTION
  Takes a raw Suno assembled MP4 (30fps container holding 24fps telecined frames) and a list of scene cuts,
  removes 1-in-5 duplicate frames (decimate=cycle=5 -> exact 24.000 fps), interpolates each scene independently
  to 60.000 fps via RIFE v4.6 Vulkan (preventing cross-scene morphing), upscales to 2560x1440 (2K QHD) with
  Contrast Adaptive Sharpening (CAS) for YouTube VP9, and muxes original 48 kHz stereo audio with +faststart.
#>
param(
  [Parameter(Mandatory=$true)][string]$InputMp4,
  [Parameter(Mandatory=$true)][string]$OutputMp4,
  [Parameter(Mandatory=$true)][string]$RifeExePath,
  [Parameter(Mandatory=$true)][string]$RifeModelDir,
  [array]$Segments = @(
    @{ idx = 1;  start = 0;   dur = 15 },
    @{ idx = 2;  start = 15;  dur = 15 },
    @{ idx = 3;  start = 30;  dur = 10 },
    @{ idx = 4;  start = 40;  dur = 15 },
    @{ idx = 5;  start = 55;  dur = 15 },
    @{ idx = 6;  start = 70;  dur = 11 },
    @{ idx = 7;  start = 81;  dur = 15 },
    @{ idx = 8;  start = 96;  dur = 15 },
    @{ idx = 9;  start = 111; dur = 5  },
    @{ idx = 10; start = 116; dur = 10 },
    @{ idx = 11; start = 126; dur = 6  }
  )
)

$ErrorActionPreference = "Continue"
$ff = (Get-Command ffmpeg).Source
$workDir = Join-Path ([System.IO.Path]::GetTempPath()) ("tato_rife_work_" + [guid]::NewGuid().ToString("N").Substring(0,8))
New-Item -ItemType Directory -Force -Path $workDir | Out-Null

$concatLines = @()
$vf2k = "scale=2560:1440:flags=lanczos,cas=0.55,unsharp=3:3:0.35:3:3:0.0,eq=contrast=1.04:saturation=1.05"

foreach ($seg in $Segments) {
  $i = $seg.idx; $st = $seg.start; $d = $seg.dur
  $inFrames = 24 * $d; $outFrames = 60 * $d
  Write-Host ("[{0}/{1}] Scene {2}s..{3}s ({4}s: {5} -> {6} AI frames)..." -f $i, $Segments.Count, $st, ($st+$d), $d, $inFrames, $outFrames)

  $inDir = Join-Path $workDir ("in_{0:D2}" -f $i)
  $outDir = Join-Path $workDir ("out_{0:D2}" -f $i)
  $segMp4 = Join-Path $workDir ("seg_{0:D2}.mp4" -f $i)
  New-Item -ItemType Directory -Force -Path $inDir, $outDir | Out-Null

  & $ff -y -loglevel error -ss $st -t ($d + 0.25) -i $InputMp4 -vf "decimate=cycle=5" -frames:v $inFrames -q:v 1 "$inDir\%08d.jpg"
  if ($LASTEXITCODE -ne 0) { Write-Error "Extract failed on scene $i"; exit 1 }

  cmd /c "`"$RifeExePath`" -i `"$inDir`" -o `"$outDir`" -m `"$RifeModelDir`" -n $outFrames -f `"%08d.jpg`" -j 4:4:4 >nul 2>&1"
  if ($LASTEXITCODE -ne 0) { Write-Error "RIFE failed on scene $i"; exit 1 }

  & $ff -y -loglevel error -framerate 60 -i "$outDir\%08d.jpg" -vf $vf2k -c:v h264_nvenc -preset p7 -tune hq -rc vbr -cq 16 -b:v 28M -maxrate 40M -bufsize 80M -profile:v high -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -frames:v $outFrames $segMp4
  if ($LASTEXITCODE -ne 0) { Write-Error "Encode failed on scene $i"; exit 1 }

  $concatLines += ("file '{0}'" -f ($segMp4 -replace "'", "'\''"))
  Remove-Item -Recurse -Force $inDir, $outDir -ErrorAction SilentlyContinue
}

$concatFile = Join-Path $workDir "concat.txt"
[System.IO.File]::WriteAllLines($concatFile, $concatLines, (New-Object System.Text.UTF8Encoding($false)))

& $ff -y -loglevel error -f concat -safe 0 -i $concatFile -i $InputMp4 -map 0:v:0 -map 1:a:0 -c:v copy -c:a copy -shortest -movflags +faststart $OutputMp4
if ($LASTEXITCODE -ne 0) { Write-Error "Final mux failed"; exit 1 }

Remove-Item -Recurse -Force $workDir -ErrorAction SilentlyContinue
Write-Host "Successfully created 2K 60FPS AI master: $OutputMp4"
