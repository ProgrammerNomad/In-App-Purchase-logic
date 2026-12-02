# 09 - One-Time Purchases and Consumable Ledgers

[Index](README.md) · [Previous](08-recovery-playbook.md) · [Next: Sources](10-official-references.md)

## 1. Different products need different delivery

| Product | Backend delivery | Store finalization |
| --- | --- | --- |
| Apple non-consumable | Permanent feature grant | Finish after delivery |
| Apple consumable | Ledger credit | Finish after delivery |
| Apple non-renewing subscription | Defined time-limited grant | Finish after delivery |
| Google non-consumable | Permanent feature grant | Acknowledge |
| Google consumable | Ledger credit | Consume, which also acknowledges |

Store restoration and history support differ by product. Google current-purchase queries do not provide a wallet of previously consumed purchases. Apple's server transaction history can include finished consumables, but history still does not describe app-side spending. Sources: [Google one-time lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time), [Apple transaction history](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-history).

## 2. Exactly-once business delivery

The network delivers messages at least once. Database constraints and atomic transactions provide an exactly-once **business effect** for each delivery identity.

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Store
    participant DB as Ledger database
    participant Worker
    Client->>API: Submit one-time purchase
    API->>Store: Verify product, state, quantity and account
    Store-->>API: Verified item
    API->>DB: Lock purchase and wallet
    alt Delivery key already exists
        DB-->>API: Existing delivery and current balance
    else New authorized delivery
        API->>DB: Insert fulfillment and credit atomically
        API->>DB: Insert finalization outbox action
        DB-->>API: Commit
    end
    API-->>Client: Delivered or already delivered
    Worker->>Store: Google consume or acknowledge
    Client->>Store: Apple finish after delivery
```

Apple keys derive from verified transaction/item identity. Google one-time keys derive from the token and verified item identity. Include app/environment; never derive a delivery key from a random client retry ID.

Read quantity from verified store data and your versioned catalog, not the request. If a verified purchase contains three units of `credits_100`, its credit is 300. Validate supported quantity limits. Keep historical catalog versions so changing a pack today does not change yesterday's replayed delivery.

## 3. Minimal ledger example

```text
Account: account_example
Asset: credits

business key        source                    delta   balance
purchase:item_A     verified purchase           +100      100
spend:operation_B   feature usage                -30       70
refund:item_A:v1    verified full revocation     -100      -30
adjustment:case_C   approved goodwill             +30        0
```

This example uses a deficit policy: after refunding already-spent credits, future spending is blocked until the deficit is resolved. Another product might cap clawback and record loss separately. Choose and disclose the policy; never erase the spend or repeatedly subtract the refund.

Use signed integers for indivisible credits, fixed precision for divisible assets, and explicit asset/currency identifiers. Do not use binary floats for financial arithmetic.

### Atomic spend

```text
begin transaction:
    lock account/asset balance
    if business operation exists:
        return its original result
    validate quantity and available spendable balance
    insert debit with unique business operation key
    update balance projection
commit
```

Enforce spend idempotency and sufficient funds in the same transaction. Two parallel requests must not both spend the same remaining balance.

## 4. Restore and cross-device balances

Permanent unlocks can be re-derived from verified purchases without issuing another product. Consumable balance is read from the backend ledger for the same authenticated account on any supported device. Do not add credits merely because a restore callback replays an old transaction.

Android-to-iOS and iOS-to-Android switching can preserve the same app's account balance when the product permits it. This does not authorize transferring virtual currency across unrelated apps or bypassing storefront rules.

For non-renewing time passes, define whether intervals overlap or stack and store that calculation once. Restoring an old pass must not start a fresh interval from today.

## 5. Refunds, partial quantities, and reversals

Link each verified adjustment to its original purchase item. For partial quantity refunds, track the cumulative verified reversed quantity and apply only the difference not already recorded. Never subtract the entire order on each partial notification.

Refund reversal can restore the affected credits or grant through a compensating ledger entry. Apply it once and preserve historical debit/refund entries. A monetary refund without access revocation can differ from a voided/revoked purchase; use the actual store semantics and documented product policy.

Query provider refund/void data as part of reconciliation; Google exposes voided purchases and quantity-based partial refunds. See [Voided Purchases API](https://developers.google.com/android-publisher/voided-purchases).

## 6. Failed consumption and unavailable accounts

Delivery committed but consumption failed: keep the credit, queue the finalization retry, and monitor deadline risk. If the store later reverses the purchase, apply a compensating adjustment. Never delete the delivery record to “retry from scratch”.

If ownership cannot be resolved, persist evidence and prioritize resolution without crediting an arbitrary account. For definitively rejected new purchases, use the supported refund/revocation path where available. Do not consume an unfulfilled purchase just to remove it from the queue.

## 7. Accounting boundaries

An entitlement record is not a tax invoice or complete revenue ledger. Track charge, refund, quantity, currency, store fees, taxes, and developer payouts in an accounting integration using appropriate store reports. A delay in developer settlement is not evidence that the customer failed to pay. Access decisions come from verified purchase state.
