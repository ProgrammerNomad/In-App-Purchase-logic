# 05 - Webhooks, Jobs, and Reconciliation

[Index](README.md) · [Previous](04-ownership-registry-and-transfers.md) · [Next: Database](06-database-schema.md)

## 1. Authenticate before accepting evidence

**Apple:** verify the outer signed payload and relevant nested signed transaction/renewal data with a trusted verifier. Validate app identity and environment. Extract `notificationUUID` only after verification. A base64-decoded JWS is not a verified signature. See the [Apple server library](https://github.com/apple/app-store-server-library-node).

**Google Pub/Sub push:** verify the signed bearer JWT, issuer, expiry, intended audience, verified service-account email, and expected push identity using maintained Google auth libraries. Validate the configured subscription/topic context and decoded package allowlist. Only then decode and validate `message.data`; base64 is not authentication. Protect the publisher topic with IAM as well. See [authenticated push subscriptions](https://cloud.google.com/pubsub/docs/authenticate-push-subscriptions).

Keep store webhook authentication separate from end-user session authentication. Enforce HTTPS, request size limits, and safe parsing. Never expose a public replay endpoint that bypasses verification.

## 2. Durable inbox and outbox

```mermaid
flowchart TD
    Receive["Receive notification"] --> Auth{"Authentic and intended app?"}
    Auth -- No --> Reject["Reject and record safe diagnostics"]
    Auth -- Yes --> Save["Insert unique inbox event and outbox work"]
    Save --> Durable{"Database commit succeeded?"}
    Durable -- No --> Retry["Return failure for provider retry"]
    Durable -- Yes --> Committed["Committed inbox and outbox"]
    Committed --> Ack["Return accepted HTTP response"]
    Committed --> Dispatch["Outbox dispatcher"]
    Dispatch --> Worker["Claim inbox event with lease"]
    Worker --> Verify["Fetch and validate current purchase"]
    Verify --> Apply["Apply shared ownership and delivery logic"]
    Apply --> Finish["Mark processed after commit"]
    Verify --> Failure["Retry or quarantine with reason"]
    Failure --> Worker
```

Return success only after durable acceptance, not after merely placing an event in process memory. Use a database outbox or a transactional queue integration so a crash between event insertion and queue publishing cannot lose work. A duplicate unique insert returns success once the existing event is durable; pending events remain recoverable by workers.

Suggested event uniqueness: Apple `(app, environment, notificationUUID)`; Google `(app, configured_pubsub_subscription, messageId)`. Google's verified test flag may only become known after its API query. Event deduplication is separate from purchase/ledger deduplication because equivalent purchase facts can arrive in different messages.

Use explicit processing states: `received`, `processing`, `retry`, `awaiting_owner`, `processed`, `ignored`, `quarantined`, and `dead_letter`. Record attempts, next attempt, lease expiry, and a safe error code. Mark processed only when durable effects are committed. Unknown ownership is unresolved, not a successful grant or permanently discarded event.

Apple describes response and recovery behavior in [Responding to notifications](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications). Do not rely on production retry timing in sandbox.

## 3. Notifications trigger reconciliation

| Signal | Handler intent |
| --- | --- |
| New purchase or renewal | Verify, bind only if authorized, fulfill missing items, update grants |
| Renewal preference or cancellation | Refresh renewal/effective plan fields without assuming access ended |
| Billing failure, grace, hold, pause | Refresh current access boundary and payment-recovery state |
| Expiry | Remove only expired source grants after applying authoritative evidence |
| Refund / revocation | Apply affected transaction/item revocation and recompute access |
| Refund reversed | Re-evaluate and restore eligible affected delivery/access without duplicating credits |
| Consumption information request | Send the supported store response through a dedicated consent-aware handler; this is not a refund |
| Test notification | Record connectivity result; create no purchase |
| Unknown type | Preserve and alert; do not invent a grant |

Google RTDN is a change signal, not a complete receipt. Query the Developer API for subscription or one-time state and handle voided-purchase signals. See [RTDN reference](https://developer.android.com/google/play/billing/rtdn-reference). Apple event types include refund reversal and revocations; use the [notification type reference](https://developer.apple.com/documentation/appstoreservernotifications/notificationtype).

Do not reduce all money refunds to full account revocation. Read the affected transaction/item, revocation scope, and actual access state. Partial quantity refunds, revoked family access, and unrelated purchases need separate treatment.

## 4. Ordering and concurrency

A delayed renewal must not resurrect a revoked grant; an old expiry must not remove a later renewal. Store event arrival time, event time, transaction time, signed time, and observation time separately. They are not interchangeable ordering keys.

Serialize reconciliation per purchase/lineage, using leases and database constraints. Re-fetch current state on conflicting observations. For historical financial facts, append missing transactions rather than overwriting them. For access projections, apply relevant current evidence and revocation scope. Do not use `max(expires_at)` as a state resolver.

A later verified refund reversal or legitimate new purchase may restore access. That is a new authoritative transition, not a reason to ignore revocation evidence in general. Preserve both events.

## 5. Reconciliation priorities

The schedule below is a tunable design example, not a platform requirement. Use measured lag, API quota, and billing deadlines.

| Priority / example cadence | Work |
| --- | --- |
| Continuous | Inbox, client verification, delivery outbox, finalization retries |
| Every minute | Expired worker leases and acknowledgement deadlines nearing risk |
| Every 5–15 minutes | Pending delivery, uncertain state, recent expiries, grace/hold recovery |
| Hourly | Missed-event windows, unresolved owners, drift sampling |
| Daily, distributed with jitter | Known active purchases, recent inactive purchases, refund/void coverage |
| After an outage or deployment | Cursor-based replay, dead-letter recovery, projection consistency checks |

Do not sweep only active rows: held, paused, pending, and recently expired purchases can recover. Stop blindly querying tokens beyond provider retention; preserve local audit and route exceptional cases to recovery. Google subscription tokens are queryable until 60 days after expiration according to its [lifecycle guidance](https://developer.android.com/google/play/billing/lifecycle/subscriptions).

Coalesce status-read refresh requests to avoid provider calls on every protected API request. Separate interactive verification, finalization, and bulk reconciliation queues so a daily sweep cannot starve a purchase's deadline.

## 6. Missed notifications and data gaps

**Apple:** use notification history with persisted pagination/checkpoints, then reconcile transaction history and subscription statuses for known lineages. Process all pages. History recovery complements current-state verification. See [Apple outage recovery](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications).

**Google:** configure Pub/Sub retention/replay and dead-lettering before incidents. Reconcile known tokens and periodically import voided purchases with overlapping time windows and deduplication. The Voided Purchases API has a 30-day lookback and omits refunds without revocation; it is not a complete accounting report. See [Voided Purchases API](https://developers.google.com/android-publisher/voided-purchases).

Persist cursors only after the corresponding page's work is durable. Keep a bounded overlap for late records. Do not assume either provider offers a permanent, complete lookup of every unknown customer's purchase by email. If no token, binding, client history, or retained event exists, automated recovery may be impossible.

## 7. Operations and support tools

Provide read-only inspection by opaque support reference, showing app/environment, product, owner mapping, verified facts, delivery state, finalization state, and event history. Restrict raw-token access. Mutation tools require operator identity, reason, authorization scope, and audit.

Useful actions: reverify one purchase, replay a specific inbox event, retry an outbox action, resolve an approved transfer, or rebuild a projection. A manual goodwill grant is a separate expiring source; it must not falsify store records. Removing a fraud block re-evaluates store access instead of setting active unconditionally.

## 8. Monitoring

Alert on oldest unprocessed event, finalization deadline risk, queue age, provider auth failures, signature failures, repeated ownership conflicts, unowned purchases, projection drift, and dead-letter growth. Track verification latency and success per store/environment without logging purchase proofs. A quiet webhook stream alone is not proof of failure; combine expected traffic, test notifications, and reconciliation differences.

Define on-call ownership, a pause switch for new checkout during serious incidents, backup restore procedures, and recovery acceptance criteria in the [playbook](08-recovery-playbook.md).
