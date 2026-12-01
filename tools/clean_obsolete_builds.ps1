param([switch]$Apply)
$ErrorActionPreference='Stop'
$workspace=[IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
$build=Join-Path $workspace 'build'
$current=Get-Content -LiteralPath (Join-Path $build 'worker-package-latest.json') -Raw | ConvertFrom-Json
$rollback=Get-Content -LiteralPath (Join-Path $build 'pre-native-turn-clock-candidate.json') -Raw | ConvertFrom-Json
$keepVersions=@($current.version,$rollback.version)
$keepDist=@('dist-native-turn-clock','dist-native-turn-worker','dist-tribal-village-trial')
$candidates=@()
foreach($item in Get-ChildItem -LiteralPath $build -Directory){
    if($item.Name -match '^worker-package-(\d{8}T\d{6}Z)$' -and $Matches[1] -notin $keepVersions){
        $candidates+= [pscustomobject]@{Path=$item.FullName;Kind='obsolete_package'}
    } elseif($item.Name -match '(-freeze|-pyinstaller)$'){
        $contents=@(Get-ChildItem -LiteralPath $item.FullName -Recurse -File -Force)
        # Only recognized compiler output, never probes or source snapshots.
        if(@($contents | Where-Object Extension -eq '.toc').Count -gt 0 -and
           @($contents | Where-Object { $_.Extension -in @('.py','.json','.png','.sve','.map','.bin') }).Count -eq 0){
            $candidates+= [pscustomobject]@{Path=$item.FullName;Kind='compiler_cache'}
        }
    }
}
foreach($item in Get-ChildItem -LiteralPath $build -File -Filter 'CivAutoPlayer-Windows-*.zip'){
    if($item.Name -match '^CivAutoPlayer-Windows-(\d{8}T\d{6}Z)\.zip$' -and $Matches[1] -notin $keepVersions){
        $candidates+= [pscustomobject]@{Path=$item.FullName;Kind='obsolete_zip'}
    }
}
foreach($item in Get-ChildItem -LiteralPath $workspace -Directory -Filter 'dist*'){
    if($item.Name -in $keepDist){continue}
    $files=@(Get-ChildItem -LiteralPath $item.FullName -Recurse -File -Force)
    if($files.Count -eq 1 -and $files[0].Extension -eq '.exe'){
        $candidates+= [pscustomobject]@{Path=$item.FullName;Kind='obsolete_executable'}
    }
}
$live=if($Apply){@(Get-CimInstance Win32_Process)}else{@()}
$rows=foreach($target in $candidates){
    $absolute=[IO.Path]::GetFullPath((Resolve-Path -LiteralPath $target.Path).Path)
    if(-not $absolute.StartsWith($workspace+'\',[StringComparison]::OrdinalIgnoreCase)){throw "Outside workspace: $absolute"}
    $item=Get-Item -LiteralPath $absolute -Force
    $descendants=if($item.PSIsContainer){@(Get-ChildItem -LiteralPath $absolute -Recurse -Force)}else{@()}
    if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or @($descendants | Where-Object {$_.Attributes -band [IO.FileAttributes]::ReparsePoint}).Count){throw "Reparse point in $absolute"}
    foreach($process in $live){
        if(($process.ExecutablePath -and $process.ExecutablePath.StartsWith($absolute+'\',[StringComparison]::OrdinalIgnoreCase)) -or
           ($process.CommandLine -and $process.CommandLine.IndexOf($absolute,[StringComparison]::OrdinalIgnoreCase) -ge 0)){throw "Live process references $absolute"}
    }
    $files=if($item.PSIsContainer){@($descendants | Where-Object {-not $_.PSIsContainer})}else{@($item)}
    [pscustomobject]@{Path=$absolute;Kind=$target.Kind;Bytes=($files | Measure-Object Length -Sum).Sum;Files=$files.Count}
}
$receiptDir=Join-Path $build ('cleanup-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $receiptDir | Out-Null
$rows | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $receiptDir 'plan.json')
if($Apply){
    # Preserve historical manifests and worker source before removing package duplicates.
    foreach($row in $rows | Where-Object Kind -eq 'obsolete_package'){
        $destination=Join-Path $receiptDir (Split-Path $row.Path -Leaf)
        New-Item -ItemType Directory -Path $destination | Out-Null
        $manifest=Join-Path $row.Path 'CivAutoPlayer/package-manifest.json'
        if(Test-Path -LiteralPath $manifest){Copy-Item -LiteralPath $manifest -Destination $destination}
        $sources=Join-Path $row.Path 'CivAutoPlayer/worker-source'
        if(Test-Path -LiteralPath $sources){Copy-Item -LiteralPath $sources -Destination $destination -Recurse}
    }
    foreach($row in $rows){
        # All resolved absolute targets were verified above within this workspace.
        Remove-Item -LiteralPath $row.Path -Recurse -Force
        Add-Content -LiteralPath (Join-Path $receiptDir 'removed.jsonl') -Value ($row | ConvertTo-Json -Compress)
    }
}
[pscustomobject]@{Applied=[bool]$Apply;Targets=@($rows).Count;GiB=[math]::Round(($rows | Measure-Object Bytes -Sum).Sum/1GB,2);Receipt=$receiptDir;KeptVersions=$keepVersions} | ConvertTo-Json
