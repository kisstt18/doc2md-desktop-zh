$ErrorActionPreference='Stop'
Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName WindowsBase
$asset=[System.IO.File]::ReadAllText((Join-Path $PSScriptRoot "src\Mark.xaml"))
$icon=[IO.BinaryWriter]::new([IO.File]::Create((Join-Path $PSScriptRoot "src\Mark.ico")))
$sizes=16,24,32,48,64,128,256
$icon.Write([uint16]0)
$icon.Write([uint16]1)
$icon.Write([uint16]$sizes.Length)
$offset=6+16*$sizes.Length
$frames=@()
foreach($size in $sizes){
    $image=[Windows.Markup.XamlReader]::Parse($asset)
    $image.Measure([Windows.Size]::new($size,$size))
    $image.Arrange([Windows.Rect]::new(0,0,$size,$size))
    $image.UpdateLayout()
    $bitmap=[Windows.Media.Imaging.RenderTargetBitmap]::new($size,$size,96,96,[Windows.Media.PixelFormats]::Pbgra32)
    $bitmap.Render($image)
    $png=[Windows.Media.Imaging.PngBitmapEncoder]::new()
    $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
    $stream=[IO.MemoryStream]::new()
    $png.Save($stream)
    $data=$stream.ToArray()
    $frames+=,$data
    $stream.Dispose()
    $icon.Write([byte]($size%256))
    $icon.Write([byte]($size%256))
    $icon.Write([uint16]0)
    $icon.Write([uint16]1)
    $icon.Write([uint16]32)
    $icon.Write([uint32]$data.Length)
    $icon.Write([uint32]$offset)
    $offset+=$data.Length
}
foreach($data in $frames){$icon.Write([byte[]]$data)}
$icon.Close()
