# 01 - Architecture and End-to-End Flows

[Index](README.md) · [Next: Client flows](02-ui-ux-and-frontend-flows.md)

## 1. Define the product first

| Type | Example | Access model | Recovery model |
| --- | --- | --- | --- |
| Auto-renewing subscription | `premium_monthly` | Verified interval and separate renewal settings | Store state, registry, notifications, reconciliation |
| Non-renewing or prepaid access | `access_pass` | Paid interval without assumed renewal | Store evidence and backend interval history |
| Non-consumable | `lifetime_unlock` | Durable grant until verified revocation | Store restore and backend record |
| Consumable | `credits_100` | Quantity credited once, spent atomically | Backend ledger; restore does not reconstruct a spent balance |

An internal feature key such as `premium_access` is separate from store product IDs. Apple products may share a subscription group; a Google subscription product may have multiple base plans and offers. Matching IDs across stores are optional. See [Google's subscription model](https://developer.android.com/google/play/billing/subscriptions).

Decide before coding: required login or guest purchases, feature scope, transfer policy, sharing, offline allowance, overlapping plans, consumable refunds, and finalization ownership. This reference defaults to login before purchase, one app account per individually owned purchase, and no automatic transfer.

## 2. Responsibilities

| Component | Owns | Must not assume |
| --- | --- | --- |
| Client coordinator | Store UI, listeners, pending work, account-scoped display | A payment callback authorizes backend access |
| Store adapter | Evidence validation and state normalization | Apple and Google fields have identical meanings |
| Ownership service | Authorized mapping and transfer history | A claimant owns the receipt they submit |
| Entitlement service | Feature grants from all valid sources | One premium Boolean describes every product |
| Fulfillment service | Permanent unlock or atomic credit delivery | A notification ID is a purchase ID |
| Workers | Finalization retries, refresh, recovery | Webhooks arrive once and in order |
| Support tools | Audited investigation and corrections | Manual activation proves payment or cancels billing |

Persist **store state**, **ownership state**, **delivery state**, and **verification freshness** separately. StoreKit 2, App Store Server API, and App Store Server Notifications V2 are distinct names. Google's `purchases.subscriptionsv2` is a resource within Android Publisher **v3**, not an API named AndroidPublisher v2.

## 3. Purchase and fulfillment

```mermaid
sequenceDiagram
    actor Customer
    participant App
    participant Store
    participant API as Backend
    participant DB as Database
    participant Worker
    Customer->>App: Choose product
    App->>API: Get account binding and catalog
    API-->>App: Opaque binding and product mapping
    App->>Store: Open purchase sheet
    alt Payment pending or approval required
        Store-->>App: Pending
        App-->>Customer: Waiting for payment or approval
    else Completed purchase
        Store-->>App: Transaction evidence
        App->>API: Verify with idempotency key
        API->>Store: Validate authoritative state
        Store-->>API: Verified facts
        API->>DB: Atomically bind, record, deliver, enqueue actions
        DB-->>API: Committed
        API-->>App: Delivery and entitlement version
        App-->>Customer: Content is available
        App->>Store: Finish Apple transaction after delivery
        Worker->>Store: Acknowledge or consume Google purchase
        Worker->>DB: Record action result
    end
```

The finalization branches are platform-specific. Google consumables are consumed; non-consumables and initial subscription purchases are acknowledged after fulfillment. Consumption also acknowledges. Apple transactions are finished after delivery. A queue entry alone is not delivery. Sources: [Apple transactions](https://developer.apple.com/documentation/storekit/transaction), [Google processing](https://developer.android.com/google/play/billing/integrate).

If a response is lost after commit, retry the same operation or query delivery status. Return prior delivery without repeating credits. If the login changes during payment, retain the initiating account binding rather than assigning the callback to the current login.

## 4. Restore and new devices

```mermaid
flowchart TD
    Login["Login or resume"] --> Account["Read backend grants for this account"]
    Account --> Query["Query current store purchases"]
    Query --> Verify["Verify each relevant purchase"]
    Restore["Customer taps Restore"] --> Sync["Platform restore or explicit sync"]
    Sync --> Verify
    Verify --> Owner{"Authorized ownership?"}
    Owner -- Yes --> Refresh["Recompute grants and resume delivery"]
    Owner -- Conflict --> Recovery["Original account sign-in or support"]
    Owner -- Unresolved --> Pending["Persist evidence for resolution"]
    Refresh --> Done["Display combined account access"]
```

Never collapse a restore batch to its last callback. It may contain different products, groups, or permanent purchases. Deduplicate by purchase identity and process every relevant record. An empty device query does not remove backend grants from another device or store.

StoreKit provides current entitlements and updates. Explicit `AppStore.sync()` can prompt for authentication and belongs behind user action; routine launch recovery should not force it repeatedly. See [Apple sync](https://developer.apple.com/documentation/storekit/appstore/sync()).

## 5. Lifecycle normalization

Preserve raw store state and reasons alongside these normalized decisions.

| Verified condition | Access | UI / renewal |
| --- | --- | --- |
| Active paid or trial interval | Until verified boundary | Actual renewal setting |
| Renewal disabled, interval valid | Continue | “Ends on”, not “Renews on” |
| Apple billing grace | Until `gracePeriodExpiresDate` | Payment recovery |
| Apple billing retry without grace | Only remaining paid interval | Retry does not extend access |
| Google `IN_GRACE_PERIOD` | Continue per verified state and validity | Payment recovery |
| Google `CANCELED`, future expiry | Continue unless revoked or replaced | Cancellation alone is not revocation |
| Google `ON_HOLD` or effective `PAUSED` | No access from this source | Payment recovery or resume |
| Pending / Ask to Buy | No new grant | Keep independent valid grants |
| Expired | No access from this interval | Offer renewal when known |
| Revoked transaction or item | Remove affected grant | Preserve unrelated sources |
| Provider outage | Unknown; retain evidence | Explicit bounded availability policy |

Google notification numbers are event types, not subscription states. Parse resource states and line items; do not infer renewal settings from an event name. Sources: [Google lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions), [Google resource](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2), [Apple server API](https://developer.apple.com/documentation/appstoreserverapi).

## 6. Changes, offers, and multiple sources

- **Apple changes:** use configured subscription groups and verified effective transactions. A renewal preference can describe a future plan. Consider `isUpgraded` before retaining an older grant.
- **Google replacements:** submit the appropriate replacement parameters, keep token aliases, and follow verified `linkedPurchaseToken` relationships. Respect deferred effective times; do not activate a future replacement early or double-grant its predecessor.
- **Trials/offers:** use current eligibility, offer terms, and store prices. A database badge does not establish eligibility.
- **Cross-platform access:** map purchases to the same account feature when intended. Billing stays with the original store. Record and explain both management paths if two valid purchases exist; disabling a button cannot guarantee no duplicate billing.
- **Web/promotional access:** use independent sources with their own evidence and expiry. Removing an IAP source must not remove them.

Review [Apple guidelines](https://developer.apple.com/app-store/review/guidelines/) and [Google payments policy](https://support.google.com/googleplay/android-developer/answer/9858738) before exposing external payment navigation. Account-wide access is not blanket permission to advertise external checkout.

## 7. Recovery layers

Client replay, notifications, scheduled reconciliation, and support recovery invoke the same verification and delivery logic. None is guaranteed alone: customers may never reopen an app, notifications may be missed, and provider history is bounded. See the [recovery playbook](08-recovery-playbook.md).

For the complete Android-to-iOS and iOS-to-Android journey, including automatic payment-failure suspension on the new device, see [Device switching and payment failures](11-device-switching-and-payment-failures.md).
