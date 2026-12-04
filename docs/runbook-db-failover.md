# Runbook: Primary Database Failover

Kestrel Ridge Logistics (fictional company). Runbook RB-07. Service: orders-db (PostgreSQL 16, primary in eu-west-1a, streaming replica in eu-west-1b). Owner: Platform team.

## Symptoms

Alerts `OrdersDBPrimaryDown` or `OrdersDBReplicationLagHigh` fire. The order API returns errors with code ERR-DB-503 and write latency exceeds 2 seconds. Dashboard: Grafana "orders-db overview".

## Initial checks

1. Confirm the primary is unreachable from two different hosts (`pg_isready -h orders-db-primary`).
2. Check replication lag on the replica (`SELECT now() - pg_last_xact_replay_timestamp();`).
3. Check the AWS status page for an eu-west-1 incident.

Do not fail over if lag is above 60 seconds without approval from the incident commander, because recent orders may be lost.

## Performing the failover

Promote the replica with `patronictl failover orders-db --candidate orders-db-replica`. Patroni updates the `orders-db-primary` DNS record automatically; verify with `dig orders-db-primary.internal`. Restart the order-api pods (`kubectl rollout restart deploy/order-api -n orders`) so connection pools reconnect.

## After the failover

Rebuild a new replica from the latest snapshot within 4 hours so the cluster is redundant again. Update the status page every 30 minutes until resolved. Write a post-incident review within 3 working days using the PIR template.
