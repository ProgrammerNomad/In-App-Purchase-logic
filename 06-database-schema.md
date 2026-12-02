# 06 - Database Schema and Invariants

[Index](README.md) · [Previous](05-webhooks-jobs-and-reconciliation.md) · [Next: Setup and tests](07-setup-testing-and-checklist.md)

This is a logical schema, not a runnable migration. Use PostgreSQL, MySQL, or another database with suitable transactions and uniqueness guarantees. Columns below show critical fields; add timestamps, foreign keys, retention metadata, and indexes appropriate to the implementation.

## 1. Entity relationships

```mermaid
erDiagram
    accounts ||--o{ account_bindings : has
    accounts o|--o{ purchase_lineages : owns
    apps ||--o{ catalog_products : configures
    apps ||--o{ purchase_lineages : scopes
    purchase_lineages ||--o{ purchase_identifiers : identifies
    purchase_lineages ||--o{ store_transactions : records
    store_transactions ||--o{ purchase_items : contains
    purchase_items ||--o{ fulfillments : delivers
    fulfillments ||--o{ entitlement_grants : enables
    fulfillments ||--o{ wallet_entries : credits
    accounts ||--o{ entitlement_grants : receives
    accounts ||--o{ wallet_entries : holds
    purchase_lineages ||--o{ ownership_events : audits
    apps ||--o{ webhook_inbox : receives
    apps ||--o{ outbox_actions : dispatches

    purchase_lineages {
        uuid id PK
        uuid app_id FK
        string store
        string environment
        uuid owner_account_id FK "nullable while unresolved"
        string ownership_state
        bigint version
    }
    purchase_identifiers {
        uuid id PK
        uuid lineage_id FK
        string kind
        string lookup_hmac
        int lookup_key_version
        text identifier_ciphertext
        uuid predecessor_identifier_id FK
    }
    store_transactions {
        uuid id PK
        uuid lineage_id FK
        string transaction_key
        string raw_state
        datetime purchased_at_utc
        datetime observed_at_utc
    }
    purchase_items {
        uuid id PK
        uuid transaction_id FK
        string item_key
        string product_id
        int quantity
        datetime starts_at_utc
        datetime paid_until_utc
        datetime access_until_utc
        string access_state
    }
    fulfillments {
        uuid id PK
        uuid item_id FK
        string delivery_key UK
        string state
        datetime delivered_at_utc
    }
    entitlement_grants {
        uuid id PK
        uuid account_id FK
        uuid fulfillment_id FK
        string feature_key
        datetime valid_from_utc
        datetime valid_until_utc
        datetime revoked_at_utc
    }
    wallet_entries {
        uuid id PK
        uuid account_id FK
        uuid fulfillment_id FK "nullable for spending"
        string asset_key
        string business_key UK
        bigint quantity_delta
        uuid reverses_entry_id FK
    }
```

## 2. Table contract

| Table | Required meaning and fields |
| --- | --- |
| `apps` | Internal app namespace; allowed bundle/package IDs and environment policy; credentials referenced from secrets storage |
| `accounts` | App identity and deletion state; no independently authoritative premium flag |
| `account_bindings` | App/account/store, binding kind, opaque binding, lifecycle and replacement history |
| `catalog_products` | App/store/product/type, optional group/base-plan mapping, internal features or credit asset/quantity, enabled state |
| `purchase_lineages` | Stable purchase relationship, store/environment, owner or unresolved state, version, current verification status |
| `purchase_identifiers` | Encrypted token/original-ID aliases, lookup hashes, key versions, predecessor/successor association |
| `store_transactions` | Immutable transaction/order facts; verified provenance and snapshot reference |
| `purchase_observations` | Append-only verified state snapshots, provider timestamps, observation time and provenance; do not overwrite original transaction facts when state changes |
| `purchase_items` | Item identity, verified quantity, product/base-plan/offer, interval, renewal setting and revocation scope |
| `fulfillments` | Unique business delivery, original recipient, delivered quantity, state; separate from provider finalization |
| `entitlement_grants` | Feature/source/beneficiary, validity, revocation, ownership version; permanent grants allow null end |
| `wallet_entries` | Immutable credit/debit/reversal entries with asset, source, quantity, unique business key |
| `wallet_balances` | Optional account/asset projection updated under lock with entries |
| `ownership_events` | From/to pseudonymous account, authorization reference, actor, reason and timestamp |
| `account_blocks` | Explicit account/feature restrictions separate from store facts |
| `webhook_inbox` | Provider event key, encrypted payload reference, state, attempts, next attempt, lease, error and completion |
| `outbox_actions` | Unique action key, kind, encrypted arguments, attempts, due/deadline, completion and result |
| `verification_operations` | Caller/app-scoped idempotency key, request digest, operation result and retention |
| `reconciliation_checkpoints` | App/provider/query scope, cursor/window, durable progress and last success |
| `audit_events` | Append-only state changes, redacted metadata, policy version and support reference |

The ERD focuses on purchase/entitlement relationships; operational tables in this contract are also required by their respective workflows. Shared beneficiaries, promotional grants, and web sources may use separate source tables or an explicit typed source relationship.

## 3. Critical keys and constraints

| Record | Constraint |
| --- | --- |
| Catalog product | Unique app/store/product; base plans/offers can be child mappings, not accidental duplicate products |
| Account binding | Unique app/store/binding; document whether multiple historical bindings per account are supported |
| Purchase alias | Unique app/store/environment/identifier-kind/fingerprint; key rotation must preserve logical uniqueness |
| Apple transaction | Unique app/environment/transactionId; originalTransactionId is **not** unique per renewal |
| Google purchase token | Unique app/package/token alias; it is **not** unique per renewal order |
| Google renewal/order item | Unique app/environment/verified order or transaction identity/item identity where available |
| Fulfillment | Unique canonical purchase-item-delivery key independent of HTTP request ID |
| Entitlement grant | Unique source/feature/beneficiary; multiple independent sources may coexist |
| Wallet operation | Unique app/account/asset/business-operation key; credit source also globally unique per delivery |
| Inbox | Unique provider transport event key in its configured app/delivery scope |
| Outbox | Unique purchase/action/version key, so retries cannot create a new business action |
| Idempotency | Unique app/caller/key plus request digest validation |

Use the actual stable verified order/item identity exposed for the supported product type. If a historical record has no usable identifier, quarantine financial delivery reconstruction rather than fabricate a charge from an expiry timestamp. Current access can still be reconciled independently.

Do not impose uniqueness on nullable owner IDs or original transaction IDs that would prevent unrelated rows. For fingerprints, use binary-safe fixed-length hashes. Store opaque raw tokens encrypted in variable-length text; never truncate to an assumed 255/512-character maximum. Index the hash, not a long token.

## 4. Atomic boundaries

- Initial fulfillment commits the verified item, ownership decision, delivery record, wallet credit or grant, entitlement version, and outbox actions together.
- Consumable spending commits the idempotent business operation, debit, and wallet balance update together under account/asset locking.
- A transfer locks the lineage and affected accounts in deterministic order, records authorization consumption, and recomputes only affected grants.
- A refund/reversal appends adjustment records and changes only affected access/quantity; it does not delete delivery history.
- Inbox completion and its database effects commit together. External API calls cannot participate in the same transaction; use retryable outbox actions.
- Unique-constraint races resolve by re-reading the winning record and checking ownership; do not blindly overwrite it.

Use constraints as the final defense even when workers also hold locks. Implement cross-table invariants explicitly; nullable foreign keys and ORM upserts alone do not enforce them.

## 5. State and time

Keep fields for provider/raw state, normalized access state, ownership state, fulfillment state, finalization state, and verification freshness. Do not encode retries in event-type strings or maintain two ambiguous subscription-status columns.

Persist all instants in UTC with sufficient precision; include milliseconds where relevant. Set database sessions and application timestamps consistently. Preserve original provider timestamps as evidence when useful. Use UTC for scheduling, with the actual chosen timezone explicit. Never compare a naive local timestamp to a UTC expiry.

## 6. Rebuild, retention, and migration

Keep verified snapshots encrypted with restricted access and a defined retention period. Audit and accounting retention can differ from raw proof retention. Avoid personal data in metadata blobs. Use pseudonymous account tombstones where justified; avoid copying deleted profiles into an indefinite archive.

Back up purchases, ledger, ownership, inbox/outbox, and required encryption keys. Test restoration, not merely backup creation. Rebuild entitlement/balance projections from retained sources, then reconcile provider state before reopening mutations.

For an existing integration: inventory verified identities; import in batches; detect ownership collisions; backfill environment and app scope; compare old/new grants in shadow mode; enable constraints; switch reads gradually. Unknown historical ownership requires resolution, not a bulk “assign to latest login” migration.
