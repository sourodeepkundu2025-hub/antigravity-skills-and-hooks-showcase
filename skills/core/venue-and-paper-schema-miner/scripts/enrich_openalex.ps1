param(
    [Parameter(Mandatory = $true)] [string]$InputJson,
    [Parameter(Mandatory = $true)] [string]$OutputCsv,
    [switch]$CorporateTlsNoRevocationCheck
)

$ErrorActionPreference = 'Stop'
if ($CorporateTlsNoRevocationCheck) {
    Write-Warning 'Certificate revocation checking is being disabled for this public OpenAlex request. Record the observed corporate-TLS failure, explicit approval, and target in the QA report.'
}
$records = Get-Content -Raw -LiteralPath (Resolve-Path -LiteralPath $InputJson) | ConvertFrom-Json
$retrievedAt = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ssK')
$rows = New-Object System.Collections.Generic.List[object]

foreach ($record in $records) {
    $doi = [string]$record.doi
    $url = 'https://api.openalex.org/works/' + [uri]::EscapeDataString("https://doi.org/$doi")
    $curlArgs = @('-sS', '-L', '--fail', '--max-time', '30')
    if ($CorporateTlsNoRevocationCheck) { $curlArgs += '--ssl-no-revoke' }
    $json = & curl.exe @curlArgs $url
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($json)) { throw "OpenAlex retrieval failed for $doi" }
    $meta = $json | ConvertFrom-Json -AsHashtable
    $venue = $meta.primary_location.source.display_name
    if ([string]::IsNullOrWhiteSpace($venue) -and $record.venue_override) { $venue = [string]$record.venue_override }

    $base = [ordered]@{}
    foreach ($property in $record.PSObject.Properties) { $base[$property.Name] = $property.Value }
    $base['authors'] = @($meta.authorships | ForEach-Object { $_.author.display_name }) -join '; '
    $base['year'] = $meta.publication_year
    $base['venue'] = $venue
    $base['openalex_oa_url'] = $meta.open_access.oa_url
    $base['google_scholar_query_url'] = 'https://scholar.google.com/scholar?q=' + [uri]::EscapeDataString('"' + $record.title + '"')
    $base['citation_proxy_source'] = "OpenAlex cited_by_count retrieved $retrievedAt"
    $base['citation_proxy_count'] = $meta.cited_by_count
    $base['openalex_id'] = $meta.id
    $base['is_retracted'] = $meta.is_retracted
    $rows.Add([pscustomobject]$base)
}

$rows | Export-Csv -LiteralPath $OutputCsv -NoTypeInformation -Encoding UTF8
Write-Output "Wrote $($rows.Count) records to $OutputCsv"
