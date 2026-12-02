# 11 - Device Switching and Automatic Payment-Failure Handling

[Index](README.md) · [Client UI](02-ui-ux-and-frontend-flows.md) · [Backend](03-backend-verification-and-entitlements.md) · [Recovery](08-recovery-playbook.md)

## 1. Android to iOS and iOS to Android

**The app account owns access; the original store continues to own billing.** Moving to another phone or operating system must not require buying the same feature again. This assumes the customer signs into the same app account and the product is designed for cross-platform use.

| Original purchase | New device | Access source | Billing management |
| --- | --- | --- | --- |
| Google Play subscription | iPhone/iPad | Backend verified Google grant | Google Play subscription management |
| App Store subscription | Android | Backend verified Apple grant | App Store subscription management |
| Either store, permanent unlock | Other platform | Backend permanent grant | Original store's support/refund path |
| Either store, consumable balance | Other platform | Same account's backend ledger | Original purchase store for billing issues |

Signing in with Apple and signing in with Google may create different app accounts unless the app deliberately links them. Offer a secure account-linking flow using reauthentication; do not merge users solely because provider emails look alike. Explain “Use the same app account” during onboarding and restore.

```mermaid
sequenceDiagram
    actor Customer
    participant Old as Original store
    participant Backend
    participant New as New device
    Customer->>Old: Purchase subscription
    Old-->>Backend: Verified purchase and later updates
    Backend->>Backend: Bind to app account and feature
    Customer->>New: Sign into same app account
    New->>Backend: Read account entitlements
    Backend-->>New: Active feature, original store, validity and version
    New-->>Customer: Access continues, managed by original store
    Old-->>Backend: Renewal, payment failure or revocation
    Backend->>Backend: Recompute account access
    New->>Backend: Refresh on resume or invalidation
    Backend-->>New: Updated access and recovery actions
```

Do not require a local receipt from the new device for an already bound backend grant. An iPhone cannot use StoreKit restore to discover a Google purchase, and Android cannot use Play restore to discover an Apple purchase. A successful empty local query must not erase the other store's verified grant.

Use this refresh order: authenticate account, fetch backend grants, render current status, then query local store evidence to reconcile additional purchases. Keep original-store notifications and scheduled reconciliation running even if the customer never opens the old device again.

### Cross-platform UI details

Show a store label such as “Billed through Google Play” or “Billed through the App Store”, the paid/grace validity, and a management/help action. Attempt a supported original-store web/native destination where appropriate; if unavailable on the current device, explain how to use the original store account or supported device. Never open the current platform's checkout as a substitute for management.

While that feature is covered, suppress a second subscription checkout for the same benefit and offer management instead. Other independent products can remain purchasable. If the customer already has two subscriptions, display both and their separate billing relationships.

If the customer wants to change billing stores, treat it as a separate migration: cancel renewal in the original store, retain paid access to its actual end, then offer a new-store purchase after verified expiry. Do not promise automatic transfer of billing, remaining time, price, offer eligibility, or refunds. Handle any intentional overlap with clear customer consent and separate records.

## 2. What “payment not received” means

Access decisions use **verified customer purchase state**, not whether a developer payout has reached a bank account.

| Situation | Automatic backend behavior | UI |
| --- | --- | --- |
| Initial payment pending | No new grant; keep recovery work | “Waiting for payment or approval” |
| Initial payment definitively declined/canceled | No new grant; resolve pending operation | “Payment wasn't completed” |
| Renewal failed but store grants grace | Retain access through verified grace boundary | “Update payment in {store} to keep access” |
| Google account hold | Suspend affected source access | “Payment needs attention; access is paused” |
| Apple retry after paid/grace access ends | Suspend affected source access while retry remains possible | “Access is paused until payment is resolved” |
| Store confirms expiry without recovery | End affected source grant | “Subscription ended” |
| Store confirms revocation | Revoke affected access/quantity | “This purchase is no longer active” |
| Payment recovers and state becomes eligible | Restore access automatically | “Payment resolved; access restored” |
| Provider/API unavailable | Unknown; retry and apply bounded stale policy | “We couldn't refresh your subscription” |
| Developer payout/settlement delayed | No customer entitlement change | No customer payment-failure message |

A valid free trial or promotional grant can provide access without an immediate charge. A non-renewing plan also has no next renewal charge. Do not classify either as nonpayment.

Google defines grace, hold, and recovery in its [subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions). Apple describes grace configuration and recovery in [Billing Grace Period](https://developer.apple.com/help/app-store-connect/manage-subscriptions/enable-billing-grace-period-for-auto-renewable-subscriptions) and [subscription guidance](https://developer.apple.com/app-store/subscriptions/).

## 3. Automatic suspension and recovery

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Verified completed purchase
    Pending --> NoGrant: Declined or canceled
    Active --> Grace: Failed renewal with verified grace
    Active --> Suspended: Payment failure after valid access ends
    Grace --> Active: Payment recovers
    Grace --> Suspended: Grace ends without recovery
    Suspended --> Active: Verified billing recovery
    Suspended --> Expired: Store ends subscription
    Active --> Expired: Valid interval ends without renewal
    Active --> Revoked: Verified revocation
    Grace --> Revoked: Verified revocation
    Suspended --> Revoked: Verified revocation
    Revoked --> Active: Verified eligible refund reversal
    Expired --> Active: Verified new eligible purchase
```

This is a simplified **access** state machine for ordinary individual subscriptions, not a replacement for raw provider states. Cancellation of auto-renew is a separate flag: it does not immediately transition a still-paid Active grant to Expired. Scheduled pauses take effect at the store's effective time. Specialized commitment plans need additional rules.

Implementation sequence:

1. Receive an authenticated notification or schedule a refresh near a known validity boundary.
2. Verify current provider state; preserve unresolved status on transport failure.
3. Update the affected source and recompute all of the account's features in a transaction.
4. Increment entitlement version and invalidate access caches; protected backend routes enforce the new state immediately after the committed change.
5. Notify connected clients to refresh; also refresh on launch/resume. Offline clients follow the bounded offline policy.
6. Queue a deduplicated service notice if configured, with original-store recovery instructions.
7. Keep reconciling recoverable held/retry purchases and restore their eligible access when payment succeeds.

At a known access boundary, server authorization must evaluate the timestamp even if an expiry job or webhook is late. A previously verified interval does not grow indefinitely because no new event arrived. Any outage allowance must be separately configured, bounded, and visible to operations.

**Suspend app access automatically; let the store manage its billing retry/cancellation lifecycle.** Do not issue a developer cancellation merely because a renewal failed: that can prevent normal recovery. Only perform a separate supported cancellation/refund action for an authorized customer request or defined rejection policy. Local “suspended” is not a claim that store billing was canceled.

## 4. UX during failure on the other platform

Example: a Google subscriber now using iOS enters account hold. The iOS app displays “Your Google Play payment needs attention”, pauses only affected features, provides original-store recovery guidance, and offers Retry status. It does not prompt the user to buy an Apple subscription while Google recovery is pending.

The reverse flow is the same for an Apple subscriber now using Android. Once the original store confirms recovery, backend grants reactivate and the new device refreshes them without requiring a local restore or second purchase.

Keep account settings, help, billing management, and non-premium features accessible while paid features are suspended. Preserve user data during billing recovery. Avoid repeated dialogs: use a persistent status card and contextual explanation when a gated feature is selected.

## 5. Additional acceptance cases

| ID | Test | Expected result |
| --- | --- | --- |
| X01 | Buy Google subscription, sign into iOS with same app account | Access without Apple receipt or new checkout |
| X02 | Buy Apple subscription, sign into Android with same app account | Access without Google token on that device |
| X03 | Local store returns no purchases after device switch | Original-store backend grant survives |
| X04 | Original device never opens again; renewal happens | Notification/reconciliation extends access on new platform |
| X05 | Google payment fails while customer uses iOS | Grace honored, hold suspends, original-store recovery shown |
| X06 | Apple payment fails while customer uses Android | Verified grace honored, retry without access suspends |
| X07 | Payment recovers on original store | Access returns on new platform without repurchase |
| X08 | Unpaid renewal and notification lost at validity boundary | No unlimited access; reconciliation and boundary checks apply |
| X09 | Developer payout delayed | Verified subscriber keeps access |
| X10 | Different sign-in providers created two app accounts | Explain account recovery; no silent merge or transfer |
| X11 | Subscription suspended but independent lifetime grant valid | Covered feature remains available from lifetime source |
| X12 | User requests billing-store migration | Original validity honored; new purchase is separate and explicit |
| X13 | Cached entitlement on offline new phone | Expiring offline policy; no promise of instant remote revocation |
| X14 | Current provider lookup fails during switch | Honest pending/stale UI; no duplicate checkout or false cancellation |
