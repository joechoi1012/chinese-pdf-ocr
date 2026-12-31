param([string]$Manifest)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.StorageFile,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.IRandomAccessStream,Windows.Foundation,ContentType=WindowsRuntime]
$asTask=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'} | Select-Object -First 1)
function Await-Operation($op,$type) {
 $task=$asTask.MakeGenericMethod($type).Invoke($null,@($op))
 try {$task.Wait()} catch {throw $task.Exception.InnerException}
 return $task.Result
}
$config=Get-Content -LiteralPath $Manifest -Raw -Encoding UTF8 | ConvertFrom-Json
$lang=New-Object Windows.Globalization.Language($config.language)
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if (-not $engine) {throw "OCR language unavailable: $($config.language). Install the requested Windows language OCR component; do not silently use another language."}
$i=0
foreach($job in $config.jobs) {
 $i++
 if(Test-Path -LiteralPath $job.output) {continue}
 $file=Await-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync($job.image)) ([Windows.Storage.StorageFile])
 $stream=Await-Operation ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
 $bitmap=$null
 try {
  $decoder=Await-Operation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bitmap=Await-Operation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  if($bitmap.PixelWidth -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension -or $bitmap.PixelHeight -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension) {throw 'Image exceeds Windows OCR limit'}
  $result=Await-Operation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
  $lines=@(foreach($line in $result.Lines) {
   $words=@(foreach($word in $line.Words) { $b=$word.BoundingRect; @{text=$word.Text; x=$b.X; y=$b.Y; width=$b.Width; height=$b.Height} })
   @{text=$line.Text; words=$words}
  })
  @{language=$config.language; page=$job.page; width=$bitmap.PixelWidth; height=$bitmap.PixelHeight; angle=$result.TextAngle; lines=$lines; confidenceAvailable=$false} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $job.output -Encoding UTF8
 } finally {if($bitmap){$bitmap.Dispose()}; $stream.Dispose()}
 Write-Output "Windows OCR $i/$($config.jobs.Count): page $($job.page)"
}
