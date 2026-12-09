Add-Type -AssemblyName System.Drawing

$specDir = Join-Path $PSScriptRoot "..\.rag\diagram_specs"
$outDir = Join-Path $PSScriptRoot "..\diagrams\rendered"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

function Parse-Color([string]$hex) {
    return [System.Drawing.ColorTranslator]::FromHtml($hex)
}

function New-RoundedRectPath([float]$x, [float]$y, [float]$w, [float]$h, [float]$r) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = [Math]::Min($r * 2, [Math]::Min($w, $h))
    if ($d -le 0) {
        $path.AddRectangle([System.Drawing.RectangleF]::new($x, $y, $w, $h))
        return $path
    }
    $path.AddArc($x, $y, $d, $d, 180, 90)
    $path.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $path.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $path.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $path.CloseFigure()
    return $path
}

function Get-Anchor($node, [string]$side) {
    $cx = [float]$node.x + [float]$node.w / 2.0
    $cy = [float]$node.y + [float]$node.h / 2.0
    switch ($side) {
        "top"    { return @($cx, [float]$node.y) }
        "bottom" { return @($cx, ([float]$node.y + [float]$node.h)) }
        "left"   { return @([float]$node.x, $cy) }
        "right"  { return @(([float]$node.x + [float]$node.w), $cy) }
        default  { return @($cx, $cy) }
    }
}

$scale = 2.0
$specs = Get-ChildItem -Path $specDir -Filter "*.json" | Sort-Object Name

foreach ($sf in $specs) {
    $d = Get-Content -Path $sf.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
    $canvasW = [int]([Math]::Round($d.width * $scale))
    $canvasH = [int]([Math]::Round($d.height * $scale))

    $bmp = New-Object System.Drawing.Bitmap($canvasW, $canvasH)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.ScaleTransform($scale, $scale)
    $g.Clear([System.Drawing.Color]::White)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit

    # Fonts
    $fTitle = New-Object System.Drawing.Font("Microsoft YaHei", 15, [System.Drawing.FontStyle]::Bold)
    $fGroup = New-Object System.Drawing.Font("Microsoft YaHei", 10.5, [System.Drawing.FontStyle]::Bold)
    $fNodeBold = New-Object System.Drawing.Font("Microsoft YaHei", 9.5, [System.Drawing.FontStyle]::Bold)
    $fNodeReg = New-Object System.Drawing.Font("Microsoft YaHei", 8.8, [System.Drawing.FontStyle]::Regular)
    $fEdge = New-Object System.Drawing.Font("Microsoft YaHei", 8.2, [System.Drawing.FontStyle]::Regular)

    $sfCenter = New-Object System.Drawing.StringFormat
    $sfCenter.Alignment = [System.Drawing.StringAlignment]::Center
    $sfCenter.LineAlignment = [System.Drawing.StringAlignment]::Center

    $sfLeftTop = New-Object System.Drawing.StringFormat
    $sfLeftTop.Alignment = [System.Drawing.StringAlignment]::Near
    $sfLeftTop.LineAlignment = [System.Drawing.StringAlignment]::Near

    # Draw title
    $titleRect = [System.Drawing.RectangleF]::new(20, 12, ($d.width - 40), 36)
    $titleBrush = New-Object System.Drawing.SolidBrush((Parse-Color "#0F172A"))
    $g.DrawString($d.title, $fTitle, $titleBrush, $titleRect, $sfCenter)
    $titleBrush.Dispose()

    # Draw groups / swimlanes
    foreach ($gr in $d.groups) {
        $p = New-RoundedRectPath $gr.x $gr.y $gr.w $gr.h 8
        $bg = New-Object System.Drawing.SolidBrush((Parse-Color $gr.fill))
        $pen = New-Object System.Drawing.Pen((Parse-Color $gr.stroke), 1.4)
        $g.FillPath($bg, $p)
        $g.DrawPath($pen, $p)
        $tb = New-Object System.Drawing.SolidBrush((Parse-Color $gr.text))
        $lr = [System.Drawing.RectangleF]::new(($gr.x + 12), ($gr.y + 8), ($gr.w - 24), 24)
        $g.DrawString($gr.label, $fGroup, $tb, $lr, $sfLeftTop)
        $tb.Dispose(); $bg.Dispose(); $pen.Dispose(); $p.Dispose()
    }

    # Build node map
    $nodeMap = @{}
    foreach ($n in $d.nodes) { $nodeMap[$n.id] = $n }

    # Draw edges UNDER nodes' borders (or cleanly between anchors)
    $arrowCap = New-Object System.Drawing.Drawing2D.AdjustableArrowCap(4.5, 5.5, $true)
    foreach ($e in $d.edges) {
        $src = $nodeMap[$e.src]
        $dst = $nodeMap[$e.dst]
        if (-not $src -or -not $dst) { continue }
        $p1 = Get-Anchor $src $e.src_side
        $p2 = Get-Anchor $dst $e.dst_side

        $pts = New-Object System.Collections.Generic.List[System.Drawing.PointF]
        $pts.Add([System.Drawing.PointF]::new($p1[0], $p1[1]))

        if ($e.waypoints -and $e.waypoints.Count -gt 0) {
            foreach ($wp in $e.waypoints) {
                $pts.Add([System.Drawing.PointF]::new([float]$wp[0], [float]$wp[1]))
            }
        } else {
            # Clean orthogonal midpoint routing
            if (($e.src_side -eq "bottom" -and $e.dst_side -eq "top") -or ($e.src_side -eq "top" -and $e.dst_side -eq "bottom")) {
                if ([Math]::Abs($p1[0] - $p2[0]) -gt 2) {
                    $my = ($p1[1] + $p2[1]) / 2.0
                    $pts.Add([System.Drawing.PointF]::new($p1[0], $my))
                    $pts.Add([System.Drawing.PointF]::new($p2[0], $my))
                }
            } elseif (($e.src_side -eq "right" -and $e.dst_side -eq "left") -or ($e.src_side -eq "left" -and $e.dst_side -eq "right")) {
                if ([Math]::Abs($p1[1] - $p2[1]) -gt 2) {
                    $mx = ($p1[0] + $p2[0]) / 2.0
                    $pts.Add([System.Drawing.PointF]::new($mx, $p1[1]))
                    $pts.Add([System.Drawing.PointF]::new($mx, $p2[1]))
                }
            } else {
                # L-bend
                if ($e.src_side -in @("left", "right")) {
                    $pts.Add([System.Drawing.PointF]::new($p2[0], $p1[1]))
                } else {
                    $pts.Add([System.Drawing.PointF]::new($p1[0], $p2[1]))
                }
            }
        }
        $pts.Add([System.Drawing.PointF]::new($p2[0], $p2[1]))

        $ecolor = if ($e.color) { $e.color } else { "#475569" }
        $pen = New-Object System.Drawing.Pen((Parse-Color $ecolor), 1.5)
        $pen.CustomEndCap = $arrowCap
        if ($e.dashed) { $pen.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash }
        $g.DrawLines($pen, $pts.ToArray())
        $pen.Dispose()

        if ($e.label) {
            # Put label at middle segment midpoint with white pill background
            $midIdx = [Math]::Floor($pts.Count / 2)
            $pa = $pts[$midIdx - 1]
            $pb = $pts[$midIdx]
            $lx = ($pa.X + $pb.X) / 2.0
            $ly = ($pa.Y + $pb.Y) / 2.0
            $sz = $g.MeasureString($e.label, $fEdge)
            $bgRect = [System.Drawing.RectangleF]::new(($lx - $sz.Width / 2 - 3), ($ly - $sz.Height / 2 - 1), ($sz.Width + 6), ($sz.Height + 2))
            $wb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(240, 255, 255, 255))
            $g.FillRectangle($wb, $bgRect)
            $eb = New-Object System.Drawing.SolidBrush((Parse-Color "#334155"))
            $g.DrawString($e.label, $fEdge, $eb, $bgRect, $sfCenter)
            $wb.Dispose(); $eb.Dispose()
        }
    }
    $arrowCap.Dispose()

    # Draw nodes
    foreach ($n in $d.nodes) {
        $stName = if ($n.style) { $n.style } else { "primary" }
        $st = $d.styles.$stName
        $fillB = New-Object System.Drawing.SolidBrush((Parse-Color $st.fill))
        $strokeP = New-Object System.Drawing.Pen((Parse-Color $st.stroke), 1.6)
        $txtB = New-Object System.Drawing.SolidBrush((Parse-Color $st.text))
        $x = [float]$n.x; $y = [float]$n.y; $w = [float]$n.w; $h = [float]$n.h

        if ($st.shape -eq "diamond") {
            $poly = @(
                [System.Drawing.PointF]::new($x + $w / 2, $y),
                [System.Drawing.PointF]::new($x + $w, $y + $h / 2),
                [System.Drawing.PointF]::new($x + $w / 2, $y + $h),
                [System.Drawing.PointF]::new($x, $y + $h / 2)
            )
            $g.FillPolygon($fillB, $poly)
            $g.DrawPolygon($strokeP, $poly)
            $rect = [System.Drawing.RectangleF]::new($x + 12, $y + 8, $w - 24, $h - 16)
            $g.DrawString($n.label, $fNodeBold, $txtB, $rect, $sfCenter)
        } elseif ($st.shape -eq "cylinder") {
            $ry = 9.0
            $g.FillRectangle($fillB, $x, ($y + $ry), $w, ($h - $ry * 2))
            $g.FillEllipse($fillB, $x, ($y + $h - $ry * 2), $w, ($ry * 2))
            $g.FillEllipse($fillB, $x, $y, $w, ($ry * 2))
            $g.DrawLine($strokeP, $x, ($y + $ry), $x, ($y + $h - $ry))
            $g.DrawLine($strokeP, ($x + $w), ($y + $ry), ($x + $w), ($y + $h - $ry))
            $g.DrawArc($strokeP, $x, ($y + $h - $ry * 2), $w, ($ry * 2), 0, 180)
            $g.DrawEllipse($strokeP, $x, $y, $w, ($ry * 2))
            $rect = [System.Drawing.RectangleF]::new($x + 6, $y + $ry * 2, $w - 12, $h - $ry * 2.5)
            $g.DrawString($n.label, $fNodeBold, $txtB, $rect, $sfCenter)
        } elseif ($st.shape -eq "table") {
            $p = New-RoundedRectPath $x $y $w $h 6
            $g.FillPath($fillB, $p)
            $g.DrawPath($strokeP, $p)
            # Header bar for first line of table
            $lines = $n.label -split "`n"
            $hdrH = 24.0
            $hdrP = New-RoundedRectPath $x $y $w $hdrH 6
            $hdrB = New-Object System.Drawing.SolidBrush((Parse-Color "#DBEAFE"))
            $g.FillPath($hdrB, $hdrP)
            $g.DrawLine($strokeP, $x, ($y + $hdrH), ($x + $w), ($y + $hdrH))
            $hdrTb = New-Object System.Drawing.SolidBrush((Parse-Color "#1E3A8A"))
            $g.DrawString($lines[0], $fNodeBold, $hdrTb, [System.Drawing.RectangleF]::new($x + 6, $y + 2, $w - 12, $hdrH - 2), $sfCenter)
            if ($lines.Count -gt 1) {
                $bodyTxt = ($lines[1..($lines.Count - 1)] -join "`n")
                $g.DrawString($bodyTxt, $fNodeReg, $txtB, [System.Drawing.RectangleF]::new($x + 8, $y + $hdrH + 5, $w - 14, $h - $hdrH - 8), $sfLeftTop)
            }
            $hdrB.Dispose(); $hdrTb.Dispose(); $hdrP.Dispose(); $p.Dispose()
        } else {
            $rad = if ($st.shape -eq "pill") { $h / 2.0 } elseif ($st.shape -eq "rect") { 0.0 } else { 8.0 }
            $p = New-RoundedRectPath $x $y $w $h $rad
            $g.FillPath($fillB, $p)
            $g.DrawPath($strokeP, $p)
            $p.Dispose()
            $useF = if ($st.bold) { $fNodeBold } else { $fNodeReg }
            $useFmt = if ($stName -eq "neutral") { $sfLeftTop } else { $sfCenter }
            $padX = if ($stName -eq "neutral") { 12.0 } else { 8.0 }
            $padY = if ($stName -eq "neutral") { 10.0 } else { 4.0 }
            $rect = [System.Drawing.RectangleF]::new($x + $padX, $y + $padY, $w - $padX * 2, $h - $padY * 2)
            $g.DrawString($n.label, $useF, $txtB, $rect, $useFmt)
        }

        $fillB.Dispose(); $strokeP.Dispose(); $txtB.Dispose()
    }

    $outPath = Join-Path $outDir ($d.id + ".png")
    $bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)

    $fTitle.Dispose(); $fGroup.Dispose(); $fNodeBold.Dispose(); $fNodeReg.Dispose(); $fEdge.Dispose()
    $sfCenter.Dispose(); $sfLeftTop.Dispose()
    $g.Dispose(); $bmp.Dispose()
    Write-Output "Rendered PNG: diagrams/rendered/$($d.id).png (${canvasW}x${canvasH})"
}
