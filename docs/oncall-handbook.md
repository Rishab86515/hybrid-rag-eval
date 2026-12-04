# On-Call Handbook

Kestrel Ridge Logistics (fictional company). Owner: Engineering Operations. Applies to engineers in the platform, integrations and data rotations.

## Rotation and handover

On-call shifts last one week, Monday 10:00 to Monday 10:00 CET. Handover happens in a 15-minute call where the outgoing engineer walks through open incidents and noisy alerts. Swaps must be recorded in PagerDuty before the shift starts.

## Response times

Acknowledge a page within 5 minutes and start working on it within 15 minutes. If you do not acknowledge, the page escalates automatically to the secondary on-call after 10 minutes, then to the engineering manager.

## Compensation

On-call engineers receive a weekly stipend of €350. Being paged outside working hours for more than 2 hours in a day also earns time off in lieu, as described in the HR leave policy.

## Incident commander

For Sev-1 and Sev-2 incidents an incident commander (IC) is assigned from the IC rota. The IC coordinates the response, makes rollback and failover decisions, and owns communication, so engineers can focus on the fix. The IC opens an incident channel named #inc-YYYYMMDD-short-name.
