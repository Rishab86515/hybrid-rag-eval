# Runbook: Public Tracking API Outage

Kestrel Ridge Logistics (fictional company). Runbook RB-12. Service: tracking-api (customer-facing shipment tracking). Owner: Integrations team.

## Symptoms

Synthetic check `tracking-api-health` fails from two or more regions, or the 5xx error rate is above 5% for 5 minutes. Customers report "tracking unavailable" and support tickets spike.

## Triage

Check the most recent deploy in the #deploys channel; most outages in 2025 were caused by a bad release. Check the upstream carrier gateway (CarrierHub), because tracking-api depends on it. Check the Redis cache hit rate; a cold cache can overload the database.

## Rollback

If the outage started within 30 minutes of a deploy, roll back first and investigate later: `helm rollback tracking-api` to the previous revision. Rollback needs no extra approval during an active Sev-1 or Sev-2 incident.

## Customer communication

For Sev-1 incidents, post on the public status page within 15 minutes and update it every 30 minutes. Support leads send the prepared "tracking delay" macro to affected enterprise customers. Never share root-cause details publicly before the post-incident review.

## Severity levels

Sev-1: tracking unavailable for all customers. Sev-2: degraded for a region or a major customer. Sev-3: minor degradation with a workaround. Sev-1 and Sev-2 page the on-call engineer and the incident commander immediately.
