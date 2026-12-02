# 03 - Backend Verification and Entitlements

[Index](README.md) · [Previous](02-ui-ux-and-frontend-flows.md) · [Next: Ownership](04-ownership-registry-and-transfers.md)

## 1. Trust boundary

The authenticated session identifies the caller. Server configuration identifies the app/package and allowed environments. Verified store evidence identifies the purchase, products, state, and any account binding. Do not trust client-supplied prices, expiry, quantity, package, environment, ownership, or `user_initiated` flags.

Validate request size and format, rate-limit by account and purchase fingerprint, redact proofs, and use a secret manager for server credentials. App attestation may provide an additional risk signal; it does not replace store verification or account authorization.

## 2. Suggested API

These are proposed contracts, not implemented endpoints.

| Method and path | Purpose |
| --- | --- |
| `GET /v1/iap/catalog` | Internal feature/product mapping and per-product purchase eligibility; actual checkout prices come from the store |
| `GET /v1/iap/account-binding` | Authenticated account's opaque Apple UUID / Google identifier |
| `POST /v1/iap/verify` | Verify evidence and durably fulfill or return a structured unresolved result |
| `GET /v1/iap/operations/{operation_id}` | Read caller-authorized progress after an asynchronous verification |
| `GET /v1/entitlements` | Combined account grants, source relationships, version, and freshness |
| `POST /v1/iap/transfer-requests` | Optional separate recovery workflow; never an implicit restore side effect |
| `POST /webhooks/apple` | Apple-authenticated notification ingress |
| `POST /webhooks/google` | Google Pub/Sub-authenticated notification ingress |

Use account authorization on operation reads too; an opaque ID alone is not authorization. Return `Cache-Control: private, no-store` for sensitive account responses unless an equivalent account-safe caching design is implemented.

### Verification requests

Apple example, with `Idempotency-Key: <opaque-operation-uuid>`:

```json
{
  "store": "apple",
  "transaction_id": "2000000000000000",
  "context": "purchase"
}
```

A signed transaction JWS can be accepted instead, through a separately validated field. The transaction ID above is fictional. Querying one historical transaction is not sufficient to determine current subscription access.

Google example:

```json
{
  "store": "google",
  "purchase_token": "<opaque-token-from-play>",
  "context": "restore"
}
```

Resolve package and product type using trusted configuration/catalog and verified responses. If multiple app variants share a backend, map an authenticated app context to an allowlist; never let the caller choose arbitrary package credentials. `context` is diagnostic and UX intent, not transfer permission.

### Successful response

```json
{
  "operation_id": "operation_example",
  "outcome": "delivered",
  "delivery_id": "delivery_example",
  "entitlement_version": 42,
  "verification_status": "verified",
  "verified_at": "2026-12-02T06:00:00Z",
  "grants": [
    {
      "feature": "premium_access",
      "access": "granted",
      "valid_until": "2027-01-02T06:00:00Z",
      "source_id": "source_example",
      "store": "google",
      "renewal_enabled": true,
      "billing_issue": null,
      "manage_store": "google_play"
    }
  ],
  "finalization": {
    "owner": "backend",
    "action": "acknowledge",
    "status": "queued"
  }
}
```

A replay returns `already_delivered` and the same delivery identity. On Apple, finalization can return `owner: client`, `action: finish`, `status: required` only once delivery is durably established and available to the authorized account. Permanent grants have `valid_until: null`; consumables return a ledger delivery and balance/version, not a subscription expiry.

### Error and pending contract

| HTTP | Code | Meaning / client behavior |
| --- | --- | --- |
| 200 | `delivered`, `already_delivered`, `verified_inactive` | Verified result; inactive does not mean payment failed |
| 202 | `verification_pending`, `ownership_resolution_pending` | Durably accepted operation; poll its authorized URL |
| 401 / 403 | `authentication_required`, `forbidden` | Reauthenticate / enforce policy |
| 409 | `ownership_conflict`, `idempotency_conflict` | Account recovery or new key for a different request |
| 422 | `invalid_purchase`, `unsupported_product` | Definitive validated rejection; do not grant |
| 429 | `rate_limited` | Backoff using Retry-After where provided |
| 503 | `provider_unavailable` | Outcome unresolved; retry with the same key |

Include `retryable`, `support_reference`, and a safe message. Never turn all provider errors into “invalid receipt”, or claim success when nothing was persisted. A status endpoint can fail; returning an empty grant list on a database outage would falsely revoke access.

## 3. Apple verification adapter

1. Use App Store Server API credentials on the backend; never ship private keys in a client.
2. Validate signed transaction, renewal, and notification data with a maintained verifier, trusted Apple roots, and appropriate certificate checks. Check expected bundle ID, environment, and production app Apple ID where required.
3. Validate product/type against your catalog; read transaction identity, original transaction identity, account token, purchase/expiry timestamps, ownership type, revocation, and upgrade fields.
4. For subscriptions, obtain current status/renewal information for the relevant subscription group and lineage. Use transaction history pagination when needed for missing deliveries or renewals. Do not choose a transaction solely because it has the greatest expiry.
5. Evaluate grace, revocation, replacement, and current ownership before computing access.

Apple's [official server library](https://github.com/apple/app-store-server-library-node) demonstrates API clients and signed-data verification. The [App Store Server API](https://developer.apple.com/documentation/appstoreserverapi) exposes transaction, subscription, history, and notification-recovery endpoints.

Select the endpoint from verified environment information when available. If only an ID is supplied, a documented transaction-not-found response may justify a bounded lookup in the other allowed environment. Never use fallback for invalid signatures or authorization failures. A sandbox result stays isolated from live customer entitlements; review/TestFlight routing must be explicitly supported for those sessions. Local StoreKit testing is a separate fixture path, not production proof.

## 4. Google verification adapter

Use `purchases.subscriptionsv2.get` for subscriptions and `purchases.productsv2.getproductpurchasev2` for one-time products. Check the configured package, known products, purchase state, account identifiers, test status, and delivery/finalization state. Sources: [subscription API](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2), [one-time API](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2/getproductpurchasev2).

For subscriptions, map **each** relevant line item, its actual expiry, plan, offer, and renewal setting. Handle predecessor tokens and deferred changes without double-granting. A canceled but still valid interval may retain access. Do not infer `autoRenewEnabled` from an ACTIVE status, or grant access during account hold. Preserve unknown fields for diagnosis without guessing their entitlement meaning.

Prefer backend verification and fulfillment, and compare verified external account identifiers against your binding registry. Apply authorization before mutations. See [Google purchase security](https://developer.android.com/google/play/billing/security).

## 5. Durable processing and concurrency

```text
verify(request, session):
    authenticate and validate request
    reserve idempotency key scoped to app and caller
    reject key reuse with a different canonical request digest
    obtain verified provider snapshot outside database transaction
    normalize evidence; reject disallowed app/environment/product

    acquire per-purchase serialization lease
    recheck snapshot freshness or refetch if another operation advanced it
    begin database transaction:
        lock purchase lineage, ownership, affected grants and wallet if needed
        authorize claimant using binding and approved recovery policy
        insert immutable transaction/item facts with unique purchase keys
        apply only relevant, sufficiently fresh state observations
        fulfill once using a unique fulfillment key
        recompute affected account features from all valid sources
        enqueue required finalization and side effects in outbox
        persist operation result and audit
    commit
    release lease
    return durable result
```

External store calls should not hold long database transactions. A simple “fetch then upsert” can still regress state if two workers complete out of order. Use one serialized refresh per purchase or compare-and-swap with a refetch on conflict; timestamps alone are not a universal provider sequence number. Immediate verified revocation evidence must not be undone by an older active snapshot.

Request idempotency and purchase uniqueness solve different problems. A new request key must not redeliver the same transaction. A Google subscription token spans multiple renewals; it is not a unique renewal transaction key. An Apple original transaction ID is a lineage key, not a renewal key.

## 6. Entitlement resolution

```mermaid
flowchart TD
    Request["Protected feature request"] --> Auth{"Authenticated?"}
    Auth -- No --> Unauthorized["401"]
    Auth -- Yes --> Block{"Applicable account or feature block?"}
    Block -- Yes --> Deny["403 with reason"]
    Block -- No --> Grants["Load grants for this feature and account"]
    Grants --> Valid{"Any authorized valid source?"}
    Valid -- Yes --> Allow["Allow and return version"]
    Valid -- No --> Unknown{"Unresolved verification?"}
    Unknown -- Yes --> Policy["Bounded outage policy or retryable error"]
    Unknown -- No --> Required["403 entitlement required"]
```

For time-based grants use half-open intervals `starts_at <= now < access_until` and store/server UTC. Parse Apple epoch milliseconds without treating them as seconds; parse Google timestamps with offsets and normalize to UTC. Convert only for display.

Store `access_until` separately from paid expiry when verified grace extends access. A permanent grant can have no expiry but still be revoked. Combine valid sources per feature; do not clear all account access because one purchase expires. Keep admin suspensions separate from store state so a renewal cannot undo a security block. Removing a block recomputes access; it does not invent payment.

Materialized grant tables and caches are projections. Version them, invalidate after changes, and retain sufficient source records to rebuild them. A `premium_until` convenience field must never become an independent fallback that resurrects a revoked source.

## 7. Finalization and retries

| Platform / type | Action after delivery | Recovery owner |
| --- | --- | --- |
| Apple | Client finishes the transaction | Client replay/unfinished transaction processing |
| Google subscription / permanent unlock | Acknowledge if needed | Prefer backend durable action |
| Google consumable | Consume if needed; this also acknowledges | Prefer backend durable action |

For ordinary Google purchases, the acknowledgement window is three days after PURCHASED, not while pending; subscription renewals do not each need fresh acknowledgement. Prepaid purchases/top-ups have additional deadlines: plans shorter than a week require acknowledgement within half the duration; longer plans use three days. Test deadlines can be shorter. Prioritize action queues by the applicable deadline. Sources: [Google processing](https://developer.android.com/google/play/billing/integrate), [prepaid plans](https://developer.android.com/google/play/billing/subscriptions).

Before retrying an ambiguous action, inspect its store state; an already completed action is success. Retry transient transport failures, 429, and appropriate 5xx with exponential backoff and jitter; cap attempts per execution and retain work for later recovery. Do not retry bad credentials forever without an alert.

A transient failure needs recovery, not refund. For a **definitively rejected new Google purchase**, use an authorized explicit revoke/refund workflow rather than intentionally waiting for automatic refund. A hostile replay against someone else's already delivered purchase is not grounds to refund that owner's purchase. See [Google security guidance](https://developer.android.com/google/play/billing/security).

## 8. Availability policy

Separate `verification_status: unknown/stale` from known inactive access. During outages, preserve evidence and apply a documented, bounded allowance only to previously verified eligible sources. Never grant a new unverified purchase as a retry convenience. Financial or high-abuse features may require online verification; downloaded content may permit a short offline grant. Alert on stale grants and record any discretionary allowance as its own expiring source.

## 9. Device-independent status and failed payments

`GET /v1/entitlements` resolves by app account and feature, independent of the device platform. Return original-store metadata and manageable purchase relationships even when their grants are currently suspended. A Google purchase must remain queryable from the iOS client's account status, and an Apple purchase from Android, without uploading a receipt from the other platform.

Normalize payment issues into stable UI reasons such as `payment_pending`, `payment_action_required`, `payment_suspended`, and `expired`, separately from raw provider states. Verify notification-triggered changes, recompute grants, and publish a new entitlement version automatically. Recovery removes the billing suspension when current evidence supports access; it must not remove an independent admin block. Enforce known validity boundaries during authorization even if scheduled processing is late.

The detailed rules and acceptance cases are in [Device switching and payment failures](11-device-switching-and-payment-failures.md). Developer payout settlement is an accounting concern, not an entitlement-state input.
