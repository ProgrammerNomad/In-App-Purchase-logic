# 02 - UI/UX and Frontend Flows

[Index](README.md) · [Previous](01-architecture-and-flows.md) · [Next: Backend](03-backend-verification-and-entitlements.md)

## 1. Portable client structure

Use a purchase coordinator, platform adapters, backend repository, account-scoped entitlement store, and explicit screen states. These roles work with native clients or cross-platform wrappers without requiring a specific state-management framework.

Register listeners early and keep them alive outside the paywall. Serialize processing per purchase identity, with a separate lock for user-initiated payment sheets. Persist retriable work securely. In-memory deduplication cannot replace backend uniqueness.

## 2. Screen state

```mermaid
flowchart TD
    Open["Open purchase screen"] --> Known{"Usable account snapshot?"}
    Known -- No --> Loading["Checking purchases"]
    Known -- Yes --> Render["Render state with freshness"]
    Loading --> Refresh["Refresh backend and store evidence"]
    Render --> Refresh
    Refresh --> State{"Current result"}
    State -- Entitled --> Active["Access and management"]
    State -- Pending --> Waiting["Payment or verification pending"]
    State -- Conflict --> Ownership["Account recovery"]
    State -- Unavailable --> Retry["Retry and support"]
    State -- Ineligible --> Paywall["Plans and restore"]
```

An account can be entitled while another purchase is pending or conflicted. Render independent status cards rather than forcing every situation into one Boolean.

| Situation | Suggested copy | Action |
| --- | --- | --- |
| First load | “Checking your purchases…” | Bounded loading, then Retry |
| Active | “Your access is active.” | Manage in billing store |
| Renewal disabled | “Access ends on {date}.” | Manage |
| Grace | “Update your payment method to keep access.” | Payment recovery |
| Hold | “Access is paused while payment is resolved.” | Manage and Retry |
| Pending | “Waiting for payment or approval.” | Close safely; automatic recovery |
| Verification delayed | “Your purchase is being checked.” | Retry verification, avoid another checkout |
| Account conflict | “This purchase is linked to another app account.” | Sign in or support |
| Store unavailable | “Purchases are temporarily unavailable.” | Retry |
| Successful empty restore | “No eligible purchase was found for this store account.” | Check store account or support |
| Offline | “Showing your last verified access.” | Reconnect; show validity |

Only report “no purchase” after relevant queries and verification succeed. A timeout or missing callback is an unknown result.

## 3. Paywall and active-plan design

```text
+------------------------------------------------+
| Premium access                           Close |
| Clear explanation of included features         |
|                                                |
| ( ) Monthly   [localized store price / period]  |
| ( ) Yearly    [localized store price / period]  |
| Trial, eligibility, and later renewal price     |
|                                                |
| [ Continue with selected plan ]                |
| Restore purchases       Manage purchases       |
| Terms       Privacy       Help                 |
| Inline status / error / support reference      |
+------------------------------------------------+
```

Show the total billed amount and actual period, including introductory phases and subsequent pricing. Use localized store prices, not guessed exchange rates. Disable purchase while product details or eligibility remain unresolved. Support screen readers, dynamic text, accessible focus, and non-color status indicators.

Active-plan cards show product, access boundary, store, renewal setting, freshness, and management. Held or expired purchases may still be manageable; do not derive `can_manage` solely from active access.

Distinguish buying another feature, changing a plan, and topping up credits. Use per-product eligibility rather than `can_purchase = !is_premium`.

## 4. Coordinator pseudocode

```text
on purchase update:
    resolve initiating account and stable purchase identity
    if pending:
        show waiting; grant nothing new; keep listening
    else if canceled or terminal SDK error:
        release UI lock; perform only applicable SDK cleanup
    else if purchased or restored:
        persist verification work for initiating account
        submit evidence using stable operation key
        if delivered or already delivered:
            refresh the correct account's access
            finish Apple transaction after content is available
            coordinate Google completion with designated owner
            remove work once required steps are confirmed
        else if retryable or still processing:
            retain work; retry with backoff; show recovery status
        else:
            show ownership or rejection recovery
```

A UI timeout releases loading; it does not cancel a store payment or permit finishing an undelivered transaction. Query again on resume. Never drain all Apple transactions to fix a spinner. Finish a duplicate only after confirming its original delivery.

## 5. Apple adapter

Use StoreKit 2 where supported. Observe `Transaction.updates`, query `Transaction.currentEntitlements`, and recover unfinished transactions. Handle verified success, unverified evidence, pending approval, and user cancellation separately. Supply a backend-issued UUID as `appAccountToken`. See [StoreKit transactions](https://developer.apple.com/documentation/storekit/transaction).

Use explicit restore for `AppStore.sync()` when needed. Open supported subscription management UI; never start a purchase to open management. Use sandbox account controls for testing and verified environment information. An unknown environment must not trigger a purchase workaround. Sources: [sync](https://developer.apple.com/documentation/storekit/appstore/sync()), [management](https://developer.apple.com/documentation/storekit/appstore/showmanagesubscriptions(in:)), [sandbox](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox).

If supporting StoreKit 1 deliberately, implement its transaction-state cleanup separately. Do not mix queue manipulation with StoreKit 2 assumptions.

## 6. Google adapter

Connect BillingClient, enable pending purchases for supported product types, and query purchases on reconnect/resume as well as listening for updates. Select eligible product/base-plan/offer details freshly. Pass an opaque account identifier, never an email. Recover already-owned responses by querying and reconciling. See [Play Billing integration](https://developer.android.com/google/play/billing/integrate).

Prefer backend acknowledgement/consumption where supported. Coordinate wrapper completion with that owner. Pending purchases grant nothing new and are not acknowledged.

Installer-package detection is diagnostic, not a universal purchase gate or authenticity proof. Configured license testers can use sideloaded debug builds. See [Google testing](https://developer.android.com/google/play/billing/test).

## 7. Wrapper adaptation

For Flutter `in_app_purchase`, subscribe to `purchaseStream`, handle `pendingCompletePurchase`, and complete after verification and delivery. Inspect Android auto-consumption: configure explicit consumption when the backend owns the ledger. Confirm account identifiers, StoreKit mode, replacement parameters, and completion semantics in your chosen version. See the [official Flutter package guide](https://pub.dev/packages/in_app_purchase).

For any wrapper or managed SDK, document tested native versions and finalization ownership. Avoid two systems independently consuming the same purchase.

## 8. Cache and account changes

Cache `{app_id, user_id, environment, entitlement_version, grants, verified_at, offline_until}`. Clear displayed grants and account-specific messages on logout. Retain undelivered evidence securely under its initiating account. Reject late responses from an earlier login generation and ignore older entitlement versions.

A preference Boolean is a rendering hint. Optional offline content can use a server-signed, short-lived grant bound to the user and app. Bound validity by verified access and a configured allowance; reject locally known revocations and handle clock rollback conservatively. Backend APIs enforce current access. Offline devices cannot learn new refunds immediately.

Refresh failure must not silently fall back to an unrelated profile flag. Keep an unresolved paid purchase visible instead of inviting another payment.

## 9. Diagnostics

Track events such as `purchase_started`, `purchase_pending`, `verification_deferred`, `fulfillment_completed`, `restore_completed`, and `ownership_conflict`. Include public catalog key, store, app version, reason code, and opaque support reference. Exclude tokens, receipts, binding values, emails, and transaction proofs from analytics. Deduplicate revenue events independently of UI events.

## 10. Switching platforms and payment recovery

On a new platform, fetch backend access before deciding whether to show a paywall. Show the original billing store even when it differs from the current device. Preserve access during verified grace; show a persistent recovery card when payment needs attention, and suspend only affected features when the verified access boundary ends or the source enters hold. Keep settings, management, help, and user data available. Refresh automatically when billing recovers.

Use the explicit copy, management fallbacks, and both-direction examples in [Device switching and payment failures](11-device-switching-and-payment-failures.md). A failed local restore on the new platform does not cancel the original-store subscription.
