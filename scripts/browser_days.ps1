param([string]$Page, [int]$From = 1, [int]$To = 14, [int]$Quantity = 20, [string]$Evidence = 'evidence/browser-steps.jsonl')
$ErrorActionPreference = 'Stop'
$cli = 'C:\Users\feng\AppData\Local\Programs\orca\resources\bin\orca.exe'
for ($day = $From; $day -le $To; $day++) {
    # Allow the previous screen's native smooth scroll to settle before targeting controls.
    & $cli wait --page $Page --timeout 650 --json | Out-Null
    $qty = if ($day -ge 13) { 0 } else { $Quantity }
    $filled = & $cli fill --page $Page --selector '#quantity' --value $qty --json | ConvertFrom-Json
    if (-not $filled.ok) { throw ($filled | ConvertTo-Json -Depth 15) }
    $clicked = & $cli click --page $Page --selector '#order-form button[type=submit]' --json | ConvertFrom-Json
    if (-not $clicked.ok) { throw ($clicked | ConvertTo-Json -Depth 15) }
    $readySelector = "#app[data-submitted='$day']"
    $ready = & $cli wait --page $Page --selector $readySelector --json | ConvertFrom-Json
    if (-not $ready.ok) { throw ($ready | ConvertTo-Json -Depth 15) }
    $clicked | ConvertTo-Json -Depth 25 -Compress | Add-Content -Encoding UTF8 $Evidence
    if ($day -lt 14) {
        $continued = & $cli click --page $Page --selector '#continue-day' --json | ConvertFrom-Json
        if (-not $continued.ok) { throw ($continued | ConvertTo-Json -Depth 15) }
        $orderReady = & $cli wait --page $Page --selector '#order-form' --json | ConvertFrom-Json
        if (-not $orderReady.ok) { throw ($orderReady | ConvertTo-Json -Depth 15) }
    }
    Write-Output "Browser submitted day $day quantity $qty"
}
