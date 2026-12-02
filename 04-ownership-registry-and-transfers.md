# 04 - Ownership, Account Recovery, and Transfers

[Index](README.md) · [Previous](03-backend-verification-and-entitlements.md) · [Next: Notifications](05-webhooks-jobs-and-reconciliation.md)

## 1. Store account is not app account

A device can share an Apple/Google account while users sign into different app accounts. Possession of a valid token, tapping Restore, or submitting `intent=purchase` does not establish permission to take another account's grant.

Default policy: one owner for each individually purchased lineage, multiple devices for that owner, no automatic transfer. Document exceptions before selling. Family/shared access needs its own beneficiary model.

## 2. Account bindings

Issue an opaque stable Apple UUID per app account and a pseudonymous Google account identifier, using the platform-supported fields. Store their mappings before checkout. Do not send sequential user IDs or email addresses as identifiers. When evidence includes a binding, compare it to the authoritative registry and initiating account. Google recommends validating these account mappings in [purchase verification](https://developer.android.com/google/play/billing/security).

Bindings are correlation and anti-abuse evidence, not authentication secrets. Some external, legacy, or shared purchases may lack them. Missing binding is a separate recovery case rather than permission for any claimant to acquire the purchase.

If guest purchasing is required, design a durable guest identity and an authenticated guest-to-account merge before enabling it. Preserve the purchase and finalization deadline during the merge; don't acknowledge an undelivered purchase merely because the guest session ended.

## 3. Ownership decision table

| Evidence and existing mapping | Decision |
| --- | --- |
| Valid binding to caller; no conflicting owner | Bind atomically and fulfill |
| Existing owner is caller | Reconcile and deliver any missing item once |
| Purchase already belongs to another account | Conflict; suggest original-account sign-in or separate recovery |
| Client claims user-initiated restore or fresh purchase | Same ownership checks; no special transfer authority |
| No binding and no owner | Apply documented first-claim policy with evidence/risk checks, or queue manual resolution |
| Verified binding conflicts with registry | Quarantine and investigate migration, stale mapping, or abuse |
| Existing owner deleted | Tombstone remains; require authorized recovery rather than email matching |
| Renewal notification | Update registered owner/beneficiaries; never reassign from webhook data alone |
| Verified replacement links to prior Google token | Carry established ownership forward; resolve conflicts before delivery |
| Expired purchase later reactivated | Preserve lineage ownership unless a separately authorized change exists |

A first-claim policy is a business tradeoff with replay risk. If allowed, use a fresh authenticated store query, account reauthentication where appropriate, unique reservation, rate limits, and support review for suspicious claims. Clearly distinguish this policy from store verification.

## 4. Registry and privacy

Use encrypted raw identifiers for provider calls and keyed hashes for deterministic lookup:

```text
fingerprint = HMAC-SHA256(
    dedicated_lookup_key,
    length_prefixed(app_id, store, environment, identifier_kind, identifier)
)
```

Length-prefix the fields or use an unambiguous canonical encoding. Keep encryption and lookup keys separate, version them, and include app/store/environment in uniqueness. Never index ciphertext as if it were deterministic plaintext. Do not log token prefixes; use an unrelated support reference or internal fingerprint.

Retain all Google token aliases in a separate table so notifications for predecessors still resolve. Record successor relationships and superseded grants; do not overwrite the only copy of the old token. An original Apple transaction ID identifies a subscription lineage; individual transaction IDs identify deliveries and renewals.

For key rotation, maintain old/new lookup mappings during migration, backfill from encrypted identifiers, detect collisions/conflicting ownership, and switch atomically. Key version must not allow duplicate logical owners. Test backup recovery for both data and encryption keys.

## 5. Approved transfer workflow

A transfer is an app entitlement reassignment. It does not move the customer's Apple/Google billing account or payment method. Existing charges remain managed by the original store account.

```mermaid
sequenceDiagram
    actor Customer
    participant API as Recovery API
    participant Review as Authorization policy
    participant Store
    participant DB
    participant Outbox
    Customer->>API: Request account recovery
    API->>Review: Verify old/new account control or support evidence
    Review-->>API: Approved one-use transfer authorization
    API->>Store: Recheck purchase and eligibility
    Store-->>API: Current verified facts
    API->>DB: Lock lineage, owner and both account grants
    API->>DB: Consume authorization and move affected ownership
    API->>DB: Recompute both accounts and append audit
    API->>Outbox: Persist notices and cache invalidation
    DB-->>API: Commit
    API-->>Customer: Transfer completed
```

Require reauthentication and proof appropriate to the case: control of both app accounts or a reviewed recovery process. Bind approval to the exact lineage, source/target accounts, expiry, and single-use nonce. Rate-limit and audit support actions. A confirmation checkbox alone is not authorization.

Move only grants from that lineage. Preserve the old account's unrelated subscriptions, lifetime unlocks, and wallet. Recompute both accounts atomically and invalidate sessions' entitlement caches. Deliver notices through an outbox after commit; retry mail failures without rolling back ownership.

Historical billing and delivery records stay immutable. Record the transfer as a separate event. Future verified renewals resolve through the new registry owner. Where supported, update provider account association only after authorization and handle it as a separately retriable action; never treat a stale provider binding as authority to reverse the transfer. Apple's [Set App Account Token](https://developer.apple.com/documentation/appstoreserverapi/set-app-account-token) can update supported transaction associations, but does not itself authorize an app-account transfer.

## 6. Account deletion and re-registration

Before deletion, explain that deleting the app account does not automatically cancel store billing, and provide management/help. Revoke app sessions and access, anonymize/delete personal data according to the adopted retention policy, and preserve only justified purchase/ownership evidence needed for recovery and records.

Use a pseudonymous tombstone; retaining the entire old profile and real email indefinitely is not a recovery requirement. Re-registering with the same email is not proof of former account ownership. Recovery follows the approved workflow. Notifications for deleted accounts update store facts without silently recreating an account or granting access.

If business policy offers a refund or cancellation during deletion, implement an explicit supported store action with a durable result. Never mark billing canceled merely because local deletion succeeded.

## 7. Family Sharing

Make a deliberate catalog and entitlement decision before enabling Apple Family Sharing. Supported shared purchases require purchaser and beneficiary relationships, and beneficiary-specific revocation; they must not trigger transfer of the purchaser's ownership to each family member. See [Apple Family Sharing](https://developer.apple.com/documentation/storekit/supporting-family-sharing-in-your-app).

Each family member receives their own transaction evidence. Bind that verified beneficiary evidence to the authorized app account; do not require or invent a purchaser account identity that the store does not expose. Keep any known purchaser relationship optional and separate from the beneficiary's grant.

A product sold with sharing enabled should honor its advertised sharing behavior. If the app does not implement it, configure eligible products accordingly and do not advertise sharing. An unexpected shared transaction needs a recoverable unsupported-policy response, not an accusation of fraud. Test membership removal, refund, account switching, and multiple recipients.

Do not assume Google subscription sharing follows Apple semantics. Implement only the store/product sharing capabilities you explicitly support. Organization seats and group subscriptions require a separate seat/assignment design beyond this individual-ownership model.
