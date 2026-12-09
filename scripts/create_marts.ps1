# Run from repository root after notebook 02 has loaded core.
$ErrorActionPreference='Stop'
foreach($name in @('07_customer_behavior.sql','08_rfm_segmentation.sql',
                  '09_dashboard_marts.sql','10_superset_access.sql',
                  '12_yearly_purchase_summary.sql','13_purchases_by_payment.sql',
                  '14_purchase_amount_distribution.sql','15_purchase_amount_summary.sql',
                  '16_purchase_activity.sql','17_dashboard_marts.sql','18_top_buyers.sql')) {
    Write-Output "Applying $name"
    Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot "../sql/$name") |
        docker compose exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
    if($LASTEXITCODE -ne 0) { throw "SQL failed: $name" }
}
