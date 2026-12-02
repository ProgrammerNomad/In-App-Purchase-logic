# In-App Purchase Logic Reference

A framework-independent blueprint for Android, iOS, and backend in-app purchases. Use it to design subscriptions, permanent unlocks, consumable balances, purchase restoration, account ownership, and operational recovery in a new project.

This repository contains **documentation, diagrams, contracts, and pseudocode**, not a working billing SDK or a tested production application. Examples use fictional identifiers such as `com.example.app`. Store requirements were reviewed against the linked official documentation on **2026-12-02**. Recheck the sources before each release; no design can guarantee recovery from every outage or lost record.

## Start here

1. Choose product types and account policies in [Architecture](01-architecture-and-flows.md).
2. Design the [client experience](02-ui-ux-and-frontend-flows.md) and implement the [backend contract](03-backend-verification-and-entitlements.md).
3. Add [ownership protection](04-ownership-registry-and-transfers.md), [notification processing](05-webhooks-jobs-and-reconciliation.md), and [durable storage](06-database-schema.md).
4. Complete the [setup and test matrix](07-setup-testing-and-checklist.md), then rehearse the [recovery runbooks](08-recovery-playbook.md).
5. For credits or permanent purchases, implement the [one-time purchase ledger](09-one-time-purchases-and-ledgers.md). Consult [official references](10-official-references.md) when adapting platform behavior.
6. Follow [device switching and payment failures](11-device-switching-and-payment-failures.md) for Android ↔ iOS continuity, automatic suspension, and billing recovery UX.

## Documentation map

| Guide | What it answers |
| --- | --- |
| [01 - Architecture and flows](01-architecture-and-flows.md) | Responsibilities, lifecycle, purchase, restore, and plan changes |
| [02 - UI/UX and frontend flows](02-ui-ux-and-frontend-flows.md) | Payment, approval, outages, caching, and account conflicts |
| [03 - Backend verification and entitlements](03-backend-verification-and-entitlements.md) | Store adapters, API contracts, access computation, and finalization |
| [04 - Ownership and transfers](04-ownership-registry-and-transfers.md) | Account binding, deletion, sharing, and authorized transfers |
| [05 - Webhooks and reconciliation](05-webhooks-jobs-and-reconciliation.md) | Authentication, duplication, ordering, queues, and operational recovery |
| [06 - Database schema](06-database-schema.md) | Durable records, keys, relationships, and atomic operations |
| [07 - Setup and testing](07-setup-testing-and-checklist.md) | Configuration and release acceptance matrix |
| [08 - Recovery playbook](08-recovery-playbook.md) | Customer support and incident runbooks |
| [09 - One-time purchases](09-one-time-purchases-and-ledgers.md) | Consumables, permanent unlocks, refunds, and ledger delivery |
| [10 - Official references](10-official-references.md) | Platform sources and maintenance guidance |
| [11 - Device switches and payment failures](11-device-switching-and-payment-failures.md) | Android ↔ iOS access, original-store billing, automatic suspension and recovery |
| [Contributing](CONTRIBUTING.md) | Improving this public reference |

## System overview

```mermaid
flowchart LR
    Customer["Customer"] --> App["Android or iOS app"]
    App <--> SDK["StoreKit or Play Billing"]
    SDK <--> Store["App Store or Google Play"]
    App --> API["Authenticated purchase API"]
    API --> Verify["Store verification adapters"]
    Verify <--> Store
    Verify --> Domain["Ownership and entitlement engine"]
    Store --> Inbox["Authenticated notification inbox"]
    Inbox --> Workers["Workers and reconciliation"]
    Workers --> Verify
    Domain --> DB[("Purchase records and ledger")]
    Domain --> Outbox["Durable actions and cache invalidation"]
    App --> Status["Account entitlement API"]
    Status --> DB
    Protected["Protected backend features"] --> Domain
```

## Rules that should survive every implementation

- **Separate payment, ownership, delivery, and access.** A paid transaction can be undelivered; a canceled subscription can still provide access; a store timeout is not proof of expiry.
- **Verify before granting.** Bind trusted evidence to the configured app, environment, catalog, and authorized account. Client flags are hints.
- **Make repeated processing safe.** Client callbacks, notifications, retries, and recovery jobs converge on durable purchase and fulfillment keys.
- **Preserve recovery evidence.** Deliver durably before finalization. A UI timeout must not discard a purchase.
- **Restore is not automatic account transfer.** Moving another account's purchase needs a separate authorization decision.
- **Compute access per feature and source.** An expired purchase must not erase unrelated valid purchases. Consumable spending uses an atomic ledger.
- **Keep uncertainty visible.** Bound offline or outage allowances. A cached Boolean is not backend authorization.
- **Separate store actions.** Apple finishing, Google acknowledgement, Google consumption, and HTTP webhook acknowledgement are different operations.

These are reference design choices. Platform behavior is linked in the relevant chapters; schedules, timeouts, and business policies are suggested starting points.

## Supported approaches

| Approach | Adaptation |
| --- | --- |
| Native Swift and Kotlin | Connect StoreKit and Play Billing to the backend contracts |
| Flutter, React Native, or another wrapper | Verify native versions and finishing/consumption semantics; preserve platform adapters |
| Any backend framework | Implement transactional persistence, verification, workers, and feature authorization |
| Managed purchase service | Map verified events into the same account and idempotency model; define one finalization owner and an export/recovery path |
| Web purchases alongside IAP | Add a separately verified payment source; review storefront rules before exposing external payment flows |

The base design covers individual subscriptions and one-time products. Rentals, installment commitments, subscription add-ons, organization seats, and group subscriptions need additional models and tests; do not flatten them into one premium flag.

## Free reuse

Original documentation, diagrams, and examples are available under the [MIT License](LICENSE), including commercial reuse and modification. Retain the license notice when redistributing substantial portions. Linked third-party documentation and SDKs retain their own licenses. Store accounts, hosting, and third-party services can have separate costs.
