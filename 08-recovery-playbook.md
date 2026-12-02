# 08 - Recovery Playbook

[Index](README.md) · [Previous](07-setup-testing-and-checklist.md) · [Next: One-time purchases](09-one-time-purchases-and-ledgers.md)

Recovery means restoring the correct verified state, not automatically granting access. Use the same production verification/fulfillment engine for every retry. The [device-switch and payment guide](11-device-switching-and-payment-failures.md) covers those customer journeys in detail.

## 1. Triage decision chart

```mermaid
flowchart TD
    Issue["Customer reports missing purchase"] --> Identity["Confirm app account, store and environment"]
    Identity --> Evidence{"Purchase evidence available?"}
    Evidence -- No --> Discover["Store query, explicit restore or retained events"]
    Discover --> Found{"Evidence recovered?"}
    Found -- Yes --> Verify
    Found -- No --> Review["Support review and recovery limits"]
    Evidence -- Yes --> Verify["Verify with store"]
    Verify --> Result{"Result"}
    Result -- Temporary failure --> Retry["Durable retry and visible pending state"]
    Result -- Ownership conflict --> Recover["Authorized account recovery"]
    Result -- Valid --> Delivery{"Already delivered?"}
    Delivery -- No --> Fulfill["Atomic fulfillment"]
    Delivery -- Yes --> Refresh["Recompute grants or read wallet"]
    Fulfill --> Finalize["Retry required store finalization"]
    Refresh --> Finalize
    Result -- Inactive --> Explain["Explain store state and recovery action"]
```

If discovery has exhausted available evidence, stop automatic retries and move to support review. Never ask the customer for a store password, full payment-card details, or a receipt/token pasted into a public issue.

## 2. Common failures

| Failure | Automatic recovery | Customer experience |
| --- | --- | --- |
| Payment succeeds, app closes before verify | Early listener and store query replay proof | “Checking your purchase” |
| Backend commits, response disappears | Same operation key returns existing delivery | No second payment required |
| Apple delivered but not finished | Unfinished transaction replay confirms delivery, then finishes | Access remains available |
| Google acknowledged/consumed response lost | Query action state and retry safely; ledger remains authoritative | No duplicate credit |
| Pending payment completes with app closed | Notification and resume query invoke verification | Access after confirmation |
| Notification arrives before client request | Binding resolves owner or stores unresolved purchase | Client retry joins same delivery |
| User signs into different app account | Preserve original binding; block reassignment | Original-account sign-in or support |
| User switches operating system | Load backend grants for same app account | Access continues with original-store management |
| Store API unavailable | Backoff, preserve evidence, bounded stale policy | Honest temporary status |
| Unknown/expired provider token | Retained history and authenticated restore; reviewed recovery | Do not claim “never purchased” |
| Finalization deadline missed and refunded | Verify actual refund/revocation, adjust grant/ledger | Explain outcome; new purchase only after resolution |
| Product retired but already owned | Honor historical verified product mapping | Restore still works |
| Duplicate subscriptions across stores | Preserve valid records and expose both management paths | Explain separate billing; support refund requests as appropriate |

Store history cannot reliably reconstruct the amount of already-spent consumables. Wallet recovery requires your ledger and backups.

## 3. Notification outage runbook

1. Record incident interval, affected apps/environments, and last successful checkpoints.
2. Restore ingress authentication, database durability, workers, and queue permissions.
3. Replay retained events through normal deduplication. Recover Apple notification history and configured Google Pub/Sub replay where available.
4. Reconcile affected known purchases, including pending, held, paused, and recently expired records.
5. Import relevant refund/void records; apply targeted adjustments.
6. Compare sample customer state against provider evidence and check projection versions.
7. Confirm queue age, deadline risk, and unresolved-owner counts return to agreed limits.

Apple notification history is bounded: currently 180 days for production and 30 days for sandbox. Its historical payloads may differ from current purchase state. See [Get Notification History](https://developer.apple.com/documentation/appstoreserverapi/get-notification-history). Use current-state verification after replay; do not apply history as if it were today's entitlement.

## 4. Database or ledger recovery

Pause purchase mutations when correctness cannot be maintained. Restore a known backup and required keys to an isolated environment, replay retained transaction logs/outbox/inbox within your recovery point, and rebuild projections. Reconcile store facts before resuming new delivery.

A store may have consumed a purchase after the restored backup's cutoff. Re-crediting all historical consumables would create free balances. Recover delivery/spend facts from durable logs; if they are missing, require reviewed adjustments with explicit provenance. Test this scenario before launch.

Check uniqueness, wallet arithmetic, owner mappings, finalization state, and all checkpoints. Advance checkpoints only after effects are durable. Preserve incident evidence; never repair a ledger by silently editing balances.

## 5. Account recovery and support

Use an opaque support reference to locate facts. Confirm app login identity, affected product, billing store, and approximate purchase date. Store order details can help an authorized investigation but are not sufficient ownership proof alone.

Show support the difference between store verified, owner unresolved, delivered, and finalization pending. Transfer only with the policy and audit described in [Ownership](04-ownership-registry-and-transfers.md). Do not solve a support case by globally expiring all purchases for the previous owner.

Goodwill access or credits require their own source, operator, reason, and expiry/adjustment entry. They must not be recorded as a verified store payment.

## 6. Credentials and signing failures

Widespread 401/403 or signature failures should trigger an operational incident, not mass access revocation. Check key rotation, app identity, audience, environment, clock skew, trusted certificate updates, and service-account permissions. Restore trust configuration, then replay pending work. Do not disable signature validation to unblock purchases.

## 7. Exit criteria

A recovered incident has no unexplained delivery duplicates, ownership changes, wallet differences, or overdue finalization. Provider evidence and app/backend access agree for sampled affected accounts. Queues are draining, checkpoint gaps are resolved or documented, and customers with unresolved evidence have a support path.

Do not promise recovery where proofs, ownership mappings, or consumed-balance records are irretrievably lost. Retention, backups, and early binding reduce those gaps.
