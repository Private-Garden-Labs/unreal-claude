[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Boot','Terrain','Sound','Village','People','River','Tour','Profile','Journey','Gallery','All','Pressure','OriginalSky','Fen','Spring','Gully','Spate','Chamber',
                 'Input','Cycling','Market','Weather','Scenery','Gorge','Household','Drowned','Riverbed','Authority','Flock','Swifts','Dry','Autumn','Belfry','Workers','Boughs','Layers','Miller','MillServer','Reply','Neighbours')]
    [string[]]$Group,
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Tag='',
    [ValidateRange(1,999999997)][int]$Series=(Get-Random -Minimum 1 -Maximum 999999997),
    [switch]$VerifyDefaults,
    [switch]$StopOnFailure,
    [switch]$Editor
)
# Default to the package in the stable firewall-approved directory.
# -Editor compares the current uncooked map before a new package exists.
# World tests use isolated series names. Publication discards the preview Saved tree.
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$project=(Get-Item -LiteralPath "$PSScriptRoot\..\..").FullName
$stage=Join-Path (Split-Path $project) 'Builds\Preview'
if ($Editor) {
    if ($VerifyDefaults) { throw 'Verify the player settings on a packaged preview.' }
    $build='Editor'
} else {
    $build=(Get-Content -LiteralPath "$stage\BuildId.txt" -Raw).Trim()
    if ($build -notmatch '^\d{8}-\d{6}-\d{3}$') { throw 'Preview build ID missing or invalid' }
}
$version=(Get-Content "$project\AsterVale.uproject" -Raw|ConvertFrom-Json).EngineAssociation
$python=Join-Path $env:USERPROFILE "Epic Games\UE_$version\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
$homeReview=Join-Path $project 'Saved\Vale\Review'
if (!$Tag) { $Tag='Win'+$build }
if ($Group -contains 'All') { $Group=@('Boot','Terrain','Tour','River','Dry','People','Miller','MillServer','Reply','Workers','Neighbours','Fen','Sound','Village','Gallery','Autumn','Flock','Swifts','Belfry','Journey','Spring','Spate','Chamber','Profile') }
$outcomes=[Collections.Generic.List[object]]::new()
$null=[IO.Directory]::CreateDirectory($homeReview)
$reportPath=Join-Path $homeReview "$Tag-$Series.json"
if (Test-Path -LiteralPath $reportPath) { throw "Proof $Tag-$Series already exists. Supply another -Tag." }

function Write-ValeProofReport {
    param([bool]$Complete=$false,[string]$Failure='',[string]$Current='')
    $snapshot=[ordered]@{build=$build;series=$Series;groups=$Group;complete=$Complete
        error=$Failure;current=$Current;results=$outcomes}
    # A status reader can run while the game is open. Do not expose a
    # partially serialized report or scan the session's active game log.
    $scratch="$reportPath.partial"
    $snapshot | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $scratch -Encoding UTF8
    if (Test-Path -LiteralPath $reportPath) {
        [IO.File]::Replace($scratch,$reportPath,[NullString]::Value)
    } else {
        [IO.File]::Move($scratch,$reportPath)
    }
}

function Invoke-ValeProofCase {
    param([string]$Name,[string]$Test,[hashtable]$Options=@{},[string[]]$Patterns=@())
    $label=$Tag+$Name
    $dir=Join-Path $homeReview $label
    if (Test-Path -LiteralPath "$dir\Run.json") { throw "Session $label already exists. Supply another -Tag." }
    if (!$Editor -and (Get-Content -LiteralPath "$stage\BuildId.txt" -Raw).Trim() -ne $build) { throw 'The preview build changed during these tests' }
    if ($Editor -and $Test -match 'ValeSeries=') { $Options.SeriesHome="$Tag-$Series" }
    Write-ValeProofReport -Current $Name
    $begin=Get-Date
    try {
        & "$PSScriptRoot\Review.ps1" -Preview:(!$Editor) -Label $label -Test $Test @Options
        $log=& "$PSScriptRoot\Check-Review.ps1" -Session $dir -PassThru
        foreach ($expect in $Patterns) {
            if ($log -notmatch $expect) { throw "Missing $expect in $label" }
        }
        if ($Test -match '(^| )-ValeCheck( |$)') {
            $samples=[regex]::Matches($log,'VALE_GAIT actual ([\d.]+) target ([\d.]+)')
            $speeds=@($samples | ForEach-Object { $_.Groups[1].Value })
            $targets=@($samples | ForEach-Object { $_.Groups[2].Value })
            if (($targets -join ' ') -ne '200.0 700.0 200.0' -or
                [regex]::Matches($log,'VALE_CHECK Gait PASS').Count -ne 3) { throw 'Walk, sprint and release sequence incomplete' }
            Write-Output "Greenbank gait in cm/s $($speeds -join ' ')"
        }
        if ($Options.ContainsKey('Bounce')) {
            & $python -B "$PSScriptRoot\listen.py" $label
            if ($LASTEXITCODE) { throw "Mixer check failed in $label" }
        }
        if ($Test -match 'RoofAudit' -and ($log -match 'VALE_SHELTER eye' -or $Test -match '-ValeMarket=2')) {
            & $python -B "$PSScriptRoot\roof.py" $label
            if ($LASTEXITCODE) { throw "Rain height check failed in $label" }
        }
        if ($Test -match 'ValeProfile') {
            $params=@($label,'--profile')
            if ($VerifyDefaults) { $params+='--check-defaults' }
            & $python -B "$PSScriptRoot\frames.py" @params
            if ($LASTEXITCODE) { throw "Profile check failed in $label" }
        }
        if ($Test -match 'ValeShelter') {
            & $python -B "$PSScriptRoot\layers.py" $label
            if ($LASTEXITCODE) { throw "Layer comparison failed in $label" }
        }
        if ($Test -match 'ValeRiverCheck') {
            & $python -B "$PSScriptRoot\Water\check_river.py" $dir
            if ($LASTEXITCODE) { throw "River check failed in $label" }
        }
        if ($Test -match 'ValeWeather' -and $Test -match 'ValeWaterAudit') {
            & $python -B "$PSScriptRoot\Water\check_rain.py" "$dir\Game.log" --silt --report "$dir\Rain.json"
            if ($LASTEXITCODE) { throw "Rain or sediment response failed in $label" }
        }
        if ($Test -match 'ValeWaterPixels') {
            $params=@($dir,'--lakes')
            if ($Test -notmatch 'ValeRiverCheck') { $params+='--surface-only' }
            & $python -B "$PSScriptRoot\Water\check_reaches.py" @params
            if ($LASTEXITCODE) { throw "WaterInfo connectivity check failed in $label" }
        }
        $entry=[ordered]@{label=$label;ok=$true}
    } catch {
        $entry=[ordered]@{label=$label;ok=$false;error=$_.Exception.Message}
        Write-Warning $_.Exception.Message
    }
    $entry.seconds=[math]::Round(((Get-Date)-$begin).TotalSeconds,1)
    $outcomes.Add([pscustomobject]$entry)
    Write-ValeProofReport
    if ($StopOnFailure -and !$entry.ok) { throw "$label failed. $($entry.error)" }
}

function Invoke-ValeAuthorityCase {
    $saved="$stage\AsterVale\Saved"
    $link=Join-Path $saved 'ValeProbe.link'
    if (Test-Path -LiteralPath $link) { throw 'A local test server link is already present.' }
    & $python -B "$PSScriptRoot\Life\build_kernel.py"
    if ($LASTEXITCODE) { throw 'Unable to build the local authority kernel' }
    $job=Start-Job -ScriptBlock {
        param($Exe,$Probe,$Directory)
        & $Exe -B $Probe --saved $Directory --timeout 300
        if ($LASTEXITCODE) { throw 'The isolated server probe failed' }
    } -ArgumentList $python,"$PSScriptRoot\Life\probe.py",$saved
    try {
        for ($i=0; $i -lt 50 -and !(Test-Path -LiteralPath $link); ++$i) {
            if ($job.State -in 'Completed','Stopped','Failed') { break }
            $null=Wait-Job -Job $job -Timeout 1
        }
        if (!(Test-Path -LiteralPath $link)) { throw 'The isolated server did not become ready.' }
        Invoke-ValeProofCase 'Controls' '-ValeCheck -ValeFootfalls -ValeLifeCheck -ValeServerCheck' @{Native=$true;Audio=$true} @(
            'ValeLife check PASS','ValeServer check PASS','VALE_CHECK CharacterOriginal PASS')
    } finally {
        # The probe uses a finally block to withdraw its own one-time link.
        $null=Wait-Job -Job $job -Timeout 315
        $lines=@(Receive-Job -Job $job)
        if ($job.State -ne 'Completed' -or !($lines -match 'Probe PASS') -or (Test-Path -LiteralPath $link)) {
            throw "Check the local probe output and $link"
        }
        $lines | Set-Content -LiteralPath "$homeReview\$($Tag)Controls\Probe.log" -Encoding UTF8
        Remove-Job -Job $job
    }
}

function Invoke-ValeLinkedCase {
    param([string]$Name,[string]$Test,[string[]]$Patterns,[string]$ScriptFile,
          [string[]]$ProbeArguments,[string]$Link,[string]$StopFile)
    if (Test-Path -LiteralPath $Link) { throw 'A local review link already exists.' }
    if ($ProbeArguments -contains '--live-codex') { throw 'Release checks use only local fixtures.' }
    $job=Start-Job -ScriptBlock {
        param($Exe,$Probe,$Arguments)
        & $Exe -B $Probe @Arguments
        if ($LASTEXITCODE) { throw 'The local conversation fixture did not finish' }
    } -ArgumentList $python,$ScriptFile,$ProbeArguments
    try {
        for ($i=0; $i -lt 35 -and !(Test-Path -LiteralPath $Link); ++$i) {
            if ($job.State -in 'Completed','Stopped','Failed') { break }
            $null=Wait-Job -Job $job -Timeout 1
        }
        if (!(Test-Path -LiteralPath $Link)) { throw "Local server did not start for $Name" }
        Invoke-ValeProofCase $Name $Test @{} $Patterns
        if (!$outcomes[-1].ok) { return }
        $null=Wait-Job -Job $job -Timeout 8
        if ($job.State -ne 'Completed' -or (Test-Path -LiteralPath $Link)) {
            throw "Local server failed to close for $Name"
        }
        Receive-Job -Job $job
    } finally {
        if ($job.State -eq 'Running' -and (Test-Path -LiteralPath $Link)) {
            Set-Content -LiteralPath $StopFile -Value 'Review stopped'
            $null=Wait-Job -Job $job -Timeout 6
        }
        if ($job.State -eq 'Failed') { Receive-Job -Job $job -ErrorAction Continue }
        Remove-Job -Job $job -Force
    }
}

function Invoke-ValeMillVisits {
    param([switch]$Linked)
    $scriptFile=Join-Path $PSScriptRoot 'Life\mill_visit.py'
    $options=@()
    if ($Editor) { $options+='--editor' }
    $saved=if ($Editor) { "$project\Saved\Vale\Series\$Tag-$Series\Saved" } else { "$stage\AsterVale\Saved" }
    $mode=if ($Linked) { 'linked' } else { 'offline' }
    & $python -B "$PSScriptRoot\Life\build_kernel.py"
    if ($LASTEXITCODE) { throw 'Unable to build the local authority kernel' }
    foreach ($day in 1,2) {
        $test="-ValeMiller=$day -ValeSeries=$Series"
        $expected=if ($day -eq 1) { 'MillNoImplicitTrade' } else { 'MillRemembered' }
        $checks=@("VALE_CHECK $expected PASS",'VALE_CHECK MillVisible PASS')
        if ($Linked) {
            $link=Join-Path $saved "ValeChecks\Miller$Series.link"
            $stopFile="$project\Saved\ValeLife\Mill\$Tag-$Series\Visit.stop$day"
            $params=@($Tag,$Series,'--serve',$day)+$options
            Invoke-ValeLinkedCase "Link$day" "$test -ValeAI" $checks $scriptFile $params $link $stopFile
        } else {
            Invoke-ValeProofCase "Mill$day" $test @{} $checks
        }
        if (!$outcomes[-1].ok) { return }
    }
    & $python -B $scriptFile $Tag $Series --check $mode @options
    if ($LASTEXITCODE) { throw "Mill $mode state, reply or screenshot check failed" }
}

function Invoke-ValeAnswerFixture {
    $label=$Tag+'Answer'
    $scriptFile=Join-Path $PSScriptRoot 'Life\answer_probe.py'
    $saved=if ($Editor) { "$homeReview\$label\Saved" } else { "$stage\AsterVale\Saved" }
    $link=Join-Path $saved 'ValeAnswerProbe.link'
    $stopFile="$project\Saved\ValeLife\Answers\$label\Answer.stop"
    & $python -B "$PSScriptRoot\Life\build_kernel.py"
    if ($LASTEXITCODE) { throw 'Unable to build the local authority kernel' }
    $params=@($label,'--saved',$saved,'--fixture')
    Invoke-ValeLinkedCase 'Answer' '-ValeAI -ValeAnswerCheck' @('VALE_CHECK AnswerVisible PASS') $scriptFile $params $link $stopFile
    if (!$outcomes[-1].ok) { return }
    & $python -B $scriptFile $label --check
    if ($LASTEXITCODE) { throw 'Local riverbank reply did not match the saved decision.' }
}

try {
foreach ($selected in $Group) {
    switch ($selected) {
        Boot {
            if ($Editor) {
                Invoke-ValeProofCase 'Controls' '-ValeCheck -ValeFootfalls -ValeLifeCheck' @{Audio=$true}
                break
            }
            & $python -B "$PSScriptRoot\package_audit.py" --preview
            if ($LASTEXITCODE) { throw 'Review the actual IoStore export list before testing.' }
            Invoke-ValeAuthorityCase
        }
        Terrain { Invoke-ValeProofCase 'Paths' '-ValePaths' }
        Miller { Invoke-ValeMillVisits }
        MillServer { Invoke-ValeMillVisits -Linked }
        Reply { Invoke-ValeAnswerFixture }
        Authority {
            # Repeat an interrupted controls/server run without overwriting
            # the audit of the files at the moment of staging.
            if ($Editor) { throw 'Authority requires a staged game.' }
            Invoke-ValeAuthorityCase
        }
        Input { Invoke-ValeProofCase 'Controls' '-ValeCheck -ValeFootfalls -ValeLifeCheck' @{Audio=$true} }
        Layers { Invoke-ValeProofCase 'Layers' '-ValeShelter=5' @{Native=$true;Audio=$true} }
        Boughs { Invoke-ValeProofCase 'Boughs' '-ValeShelter=5 -MeasureBoughs' @{Native=$true;Audio=$true} }
        Cycling { Invoke-ValeProofCase 'Cycling' '-ValeBicycle' }
        Weather { Invoke-ValeProofCase 'Rain' '-ValeWeather -ValeWaterAudit -RoofAudit' }
        Scenery { Invoke-ValeProofCase 'Hills' '-ValeScenery' }
        Gorge { Invoke-ValeProofCase 'Gorge' '-ValeScenery -SurveyGorge' }
        Household { Invoke-ValeProofCase 'Town' '-ValeStory' }
        Drowned { Invoke-ValeProofCase 'Bed' '-ValeDrowned' }
        Flock { Invoke-ValeProofCase 'Herd' '-ValeFlock -ValePressure' @{Bounce=$true} }
        Swifts { Invoke-ValeProofCase 'Wings' '-ValeSwifts' @{Audio=$true} }
        Belfry { Invoke-ValeProofCase 'Bells' '-ValeBelfry' @{Audio=$true} @('VALE_CHECK BellPull PASS','VALE_CHECK WeatherVane PASS') }
        Workers {
            Invoke-ValeProofCase 'Workers' '-ValeWorkers' @{Rain=.11} @('VALE_CHECK Workers PASS')
            Invoke-ValeProofCase 'Sleep' '-ValeWorkers' @{Hour=1.5} @('VALE_CHECK Sleep PASS')
        }
        Neighbours { Invoke-ValeProofCase 'Neighbours' '-ValeVillage=1' @{Hour=8} @('VALE_CHECK VillageRoutes PASS','VALE_CHECK VillageShelter PASS','VALE_CHECK VillageNight PASS') }
        Dry { Invoke-ValeProofCase 'Dry' '-ValeDay=10 -ValeAerial -ValeWaterAudit -ValeWaterPixels' @{Hour=16} }
        Autumn { Invoke-ValeProofCase 'Autumn' '-ValeDay=52 -ValeTour' @{Hour=9.43} }
        Riverbed { Invoke-ValeProofCase 'Water' '-ValeRiverCheck -ValeWaterPixels -ValeSiltCheck -ValeSunBudget' }
        Market {
            foreach ($chapter in 1..2) {
                Invoke-ValeProofCase "Market$chapter" "-ValeMarket=$chapter -RoofAudit -ValePressure"
            }
        }
        Tour { Invoke-ValeProofCase 'Tour' '-ValeTour' @{Native=$true;Audio=$true} }
        Gallery {
            Invoke-ValeProofCase 'Hills' '-ValeScenery'
            Invoke-ValeProofCase 'Gorge' '-ValeScenery -SurveyGorge'
            Invoke-ValeProofCase 'Above' '-ValeAerial -ValeWaterAudit'
            Invoke-ValeProofCase 'Frost' '-ValeTour -ValeDay=84' @{Hour=7.65}
            Invoke-ValeProofCase 'Dusk' '-ValeTour' @{Hour=19.5}
        }
        Sound {
            Invoke-ValeProofCase 'Listen' '-ValeTour' @{Bounce=$true}
            Invoke-ValeProofCase 'Rain' '-ValeWeather -ValeWaterAudit -RoofAudit' @{Bounce=$true}
        }
        Village {
            Invoke-ValeProofCase 'Town' '-ValeStory'
            Invoke-ValeProofCase 'Cycling' '-ValeBicycle'
        }
        River {
            Invoke-ValeProofCase 'Water' '-ValeRiverCheck -ValeWaterPixels -ValeSiltCheck -ValeSunBudget' @{Bounce=$true}
            Invoke-ValeProofCase 'Ruins' '-ValeHeritage'
            Invoke-ValeProofCase 'Bed' '-ValeDrowned'
        }
        Fen {
            # Never reuse the authority, market or lantern history. A test
            # series may outlive this process but cannot reach a player slot.
            foreach ($chapter in 1..2) {
                Invoke-ValeProofCase "Fen$chapter" "-ValeFen=$chapter -ValeSeries=$($Series+2)" @{} @("VALE_CHECK Fen$chapter PASS")
            }
        }
        People {
            foreach ($chapter in 1..3) {
                $flags="-ValeSocial=$chapter -ValeSeries=$Series"
                if ($chapter -eq 1) { $flags+=' -ValeConversationCheck' }
                Invoke-ValeProofCase "Talk$chapter" $flags
            }
            foreach ($chapter in 1..2) {
                Invoke-ValeProofCase "Lamps$chapter" "-ValeBridge=$chapter -ValeSeries=$($Series+1)"
            }
            foreach ($chapter in 1..2) {
                Invoke-ValeProofCase "Market$chapter" "-ValeMarket=$chapter -RoofAudit -ValePressure"
            }
        }
        Journey { Invoke-ValeProofCase 'Walk' '-ValeHike -ValeFootfalls -ValePressure' @{Audio=$true} }
        Chamber { Invoke-ValeProofCase 'Room' '-ValeChamber -RoofAudit' @{Rain=.65;Hour=13.22;Bounce=$true} @('VALE_CHECK ChamberResponse PASS') }
        Gully { Invoke-ValeProofCase 'Banks' '-ValePaths -Greywash' }
        Spring { Invoke-ValeProofCase 'Spring' '-ValeHike -Greywash -ValePaths -ValeFootfalls' @{Audio=$true} @('VALE_CHECK Passages PASS','VALE_CHECK Walk PASS','VALE_CHECK SpringArrival PASS') }
        Spate { Invoke-ValeProofCase 'Spate' '-ValeHike -Greywash -RoofAudit' @{Rain=.96;Hour=13.22;Audio=$true;HighBridge=$true} @('VALE_STOCK .*ford 1','VALE_CHECK Walk PASS','VALE_CHECK SpringArrival PASS','VALE_SHELTER') }
        Profile { Invoke-ValeProofCase 'Cost' '-ValeProfile' @{Native=$true;Audio=$true} }
        OriginalSky {
            Invoke-ValeProofCase 'Uncached' '-ValeProfile -DynamicLeafShadows' @{Native=$true;Audio=$true} @('VALE_CROWNS cache 0')
        }
        Pressure {
            if (!$Editor) { throw 'The derived contact materials are for editor comparisons only.' }
            $contactChecks=@('VALE_PRESSURE_STUDY groups=[1-9]','VALE_PRESSURE frames=[1-9]')
            Invoke-ValeProofCase 'PressHerd' '-ValeFlock -ValePressureStudy' @{Audio=$true} $contactChecks
            Invoke-ValeProofCase 'PressWalk' '-ValeCheck -ValePressureStudy' @{Audio=$true} $contactChecks
            Invoke-ValeProofCase 'PressControl' '-ValeProfile -ValePressure' @{Native=$true;Audio=$true} @('VALE_PRESSURE frames=[1-9]')
            Invoke-ValeProofCase 'PressCost' '-ValeProfile -ValePressureStudy' @{Native=$true;Audio=$true} $contactChecks
        }
    }
}
    if (!$outcomes.Count) { throw 'No gameplay cases ran.' }
    Write-ValeProofReport -Complete $true
} catch {
    # A server or a replay audit can fail after all game processes exit
    # cleanly. Never summarize such a run as a completed release suite.
    Write-ValeProofReport -Failure $_.Exception.Message
    throw
}
$outcomes | Format-Table -AutoSize
if ($outcomes | Where-Object { !$_.ok }) { throw "Review failed cases in $homeReview\$Tag-$Series.json" }
