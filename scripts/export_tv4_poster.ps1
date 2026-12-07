$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$outPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'docs\tv4_poster.png'
$bitmap = New-Object System.Drawing.Bitmap(1080, 1350)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$graphics.Clear([System.Drawing.Color]::FromArgb(246, 248, 244))

$white = [System.Drawing.Color]::White
$ink = [System.Drawing.Color]::FromArgb(25, 52, 39)
$muted = [System.Drawing.Color]::FromArgb(112, 127, 117)
$green = [System.Drawing.Color]::FromArgb(22, 101, 71)
$fontRegular = New-Object System.Drawing.Font('Segoe UI', 18, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$fontSmall = New-Object System.Drawing.Font('Segoe UI', 14, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$fontBold = New-Object System.Drawing.Font('Segoe UI', 22, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$fontTitle = New-Object System.Drawing.Font('Segoe UI', 57, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$fontMetric = New-Object System.Drawing.Font('Segoe UI', 54, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$brushInk = New-Object System.Drawing.SolidBrush($ink)
$brushMuted = New-Object System.Drawing.SolidBrush($muted)
$brushWhite = New-Object System.Drawing.SolidBrush($white)
$brushMint = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(232, 243, 235))
$brushAmber = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(221, 151, 72))
$penWhite = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(190, 224, 202), 5)

$hero = New-Object System.Drawing.Rectangle(0, 0, 1080, 650)
$heroBrush = New-Object System.Drawing.Drawing2D.LinearGradientBrush($hero, [System.Drawing.Color]::FromArgb(15, 57, 42), [System.Drawing.Color]::FromArgb(30, 113, 78), 35)
$graphics.FillRectangle($heroBrush, $hero)
$graphics.DrawString('SCEMS', $fontBold, $brushWhite, 135, 70)
$graphics.DrawString('SMART CAMPUS ENERGY', $fontSmall, $brushWhite, 137, 101)
$graphics.FillRectangle($brushMint, 72, 66, 46, 46)
$graphics.DrawString('S', $fontBold, (New-Object System.Drawing.SolidBrush($green)), 84, 75)
$graphics.DrawString('CSE3051 · CK05', $fontBold, (New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(169, 218, 187))), 72, 190)
$graphics.DrawString('SMART CAMPUS', $fontTitle, $brushWhite, 72, 248)
$graphics.DrawString('ENERGY', $fontTitle, $brushWhite, 72, 319)
$graphics.DrawString('MANAGEMENT', $fontTitle, $brushWhite, 72, 390)
$graphics.DrawString('Giao diện giám sát năng lượng campus', $fontRegular, $brushWhite, 76, 474)
$graphics.FillRectangle((New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(50, 255, 255, 255))), 72, 545, 490, 50)
$graphics.FillEllipse($brushAmber, 93, 565, 10, 10)
$graphics.DrawString('FRONTEND PROTOTYPE · CHƯA KẾT NỐI API', $fontSmall, $brushWhite, 114, 559)

# Campus block illustration, intentionally decorative and not a data visualization.
$graphics.DrawEllipse($penWhite, 798, 100, 270, 270)
$graphics.DrawRectangle($penWhite, 830, 210, 93, 170)
$graphics.DrawPolygon($penWhite, [System.Drawing.Point[]]@([System.Drawing.Point]::new(818, 210), [System.Drawing.Point]::new(876, 164), [System.Drawing.Point]::new(935, 210)))
$graphics.DrawRectangle($penWhite, 944, 174, 103, 206)
$graphics.DrawPolygon($penWhite, [System.Drawing.Point[]]@([System.Drawing.Point]::new(932, 174), [System.Drawing.Point]::new(995, 126), [System.Drawing.Point]::new(1058, 174)))
foreach ($x in @(850, 890, 964, 1008)) { $graphics.DrawRectangle($penWhite, $x, 240, 18, 22); $graphics.DrawRectangle($penWhite, $x, 286, 18, 22) }

$graphics.DrawString('DATASET V1.0 · DỮ LIỆU MÔ PHỎNG', $fontBold, $brushMuted, 72, 704)
$graphics.DrawString('3', $fontMetric, $brushInk, 72, 748)
$graphics.DrawString('tòa nhà', $fontRegular, $brushMuted, 77, 811)
$graphics.DrawString('30', $fontMetric, $brushInk, 350, 748)
$graphics.DrawString('phòng học', $fontRegular, $brushMuted, 355, 811)
$graphics.DrawString('8 tuần', (New-Object System.Drawing.Font('Segoe UI', 45, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)), $brushInk, 680, 758)
$graphics.DrawString('chu kỳ 5 phút', $fontRegular, $brushMuted, 683, 811)
$graphics.DrawLine((New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(220, 228, 220), 2)), 72, 880, 1008, 880)
$graphics.DrawString('MỘT GIAO DIỆN, CÁC LUỒNG GIÁM SÁT', $fontBold, $brushInk, 72, 918)
$graphics.DrawString('01     Tổng quan · Tòa nhà · Phòng học', $fontRegular, $brushInk, 72, 978)
$graphics.DrawString('02     Chuỗi năng lượng · Cảnh báo', $fontRegular, $brushInk, 72, 1031)
$graphics.DrawString('03     AI Assistant · Báo cáo tuần · ROI', $fontRegular, $brushInk, 72, 1084)
$graphics.FillRectangle((New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(248, 240, 224))), 72, 1142, 936, 111)
$graphics.FillEllipse($brushAmber, 95, 1169, 15, 15)
$graphics.DrawString('TRẠNG THÁI MINH BẠCH', $fontBold, $brushInk, 122, 1161)
$graphics.DrawString('Chưa có chuỗi sensor, detection, RAG hay ROI thực tế được xác nhận.', $fontSmall, $brushMuted, 96, 1204)
$graphics.DrawString('Thông số thiết bị/sức chứa là giả định dataset · Nguồn: docs/data_card.md · poster prototype', $fontSmall, $brushMuted, 72, 1295)

$bitmap.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose(); $bitmap.Dispose(); $heroBrush.Dispose()
Write-Output "Poster exported to $outPath"
