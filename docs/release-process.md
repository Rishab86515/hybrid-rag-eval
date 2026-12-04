# Release and Change Management

Kestrel Ridge Logistics (fictional company). Owner: Engineering Operations.

## Deploy windows

Production deploys are allowed Monday to Thursday, 09:00 to 16:00 CET. No deploys on Fridays, on public holidays, or during the peak-season freeze (15 November to 5 January) unless approved as an emergency change.

## Emergency changes

An emergency change fixes an active Sev-1 or Sev-2 incident. It needs approval from the incident commander only, can be deployed outside deploy windows, and must be documented in the change log within 24 hours.

## Review and approval

Every pull request needs one approving review; changes to payments, authentication or database schemas need two reviewers, one of them from the owning team. CI must be green before merging.

## Feature flags

New customer-facing features ship behind a feature flag (Flagpole) and are enabled gradually: 5%, 25%, 100%. Flags must be removed within 60 days of reaching 100%.
