param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("lint", "test", "dry-publish", "portal")]
    [string]$Task
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

switch ($Task) {
    "lint" {
        python -m compileall -q Workspace tests
        python -m pyflakes Workspace tests
        ruff check Workspace tests --select E,F,W,I --ignore E501
    }
    "test" {
        pytest tests -v
    }
    "dry-publish" {
        python Workspace/publish_social.py --publish mariana_bedroom --langs en,hi,te --platforms youtube,instagram --dry-run
    }
    "portal" {
        python Workspace/phone_portal.py
    }
}
