# 07 - Setup, Testing, and Adoption Checklist

[Index](README.md) · [Previous](06-database-schema.md) · [Next: Recovery](08-recovery-playbook.md)

## 1. Adoption order

1. Choose supported product types, identity model, transfer/sharing policy, and feature mapping.
2. Configure test catalogs and environment isolation.
3. Build verification adapters and durable purchase/fulfillment storage.
4. Implement account binding, access computation, and protected backend feature checks.
5. Add the client listener, purchase UI, restore, and delayed-delivery recovery.
6. Add authenticated notifications, outbox actions, reconciliation, and alerts.
7. Execute the acceptance matrix in isolated tests and real store test environments.
8. Rehearse backup/replay and support recovery before production rollout.

Do not present these steps as evidence that this repository contains working SDKs or migrations. The contracts and pseudocode require implementation.

## 2. Configuration example

These names are illustrative; secrets are references, not values to commit.

```dotenv
IAP_APP_ID=example_app
APPLE_BUNDLE_ID=com.example.app
APPLE_APP_ID=<numeric-app-id-for-production-verification>
APPLE_KEY_ID=<key-id>
APPLE_ISSUER_ID=<issuer-uuid>
APPLE_PRIVATE_KEY_SECRET=<secret-manager-reference>
APPLE_ALLOWED_ENVIRONMENTS=production
GOOGLE_PLAY_PACKAGE_NAME=com.example.app
GOOGLE_CREDENTIALS_SECRET=<secret-or-workload-identity-reference>
GOOGLE_PUBSUB_AUDIENCE=https://api.example.com/webhooks/google
GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT=<configured-push-identity>
IAP_ENCRYPTION_KEY_SECRET=<versioned-key-reference>
IAP_LOOKUP_KEY_SECRET=<separate-versioned-hmac-key-reference>
```

Production, sandbox/review, and local StoreKit fixture paths need explicit boundaries. Google test purchases use the Play API but are identified by verified test metadata; do not invent a separate Google sandbox API host. Queue workers, scheduler, clock synchronization, backups, and dashboards are part of the deployment.

## 3. Apple setup

Configure bundle ID, capabilities, agreements, tax/banking requirements, products, subscription groups, and localization in App Store Connect. Create suitable server API credentials, configure Notifications V2 production/sandbox URLs, and verify a test notification reaches durable storage. Decide Family Sharing before enabling it; Apple states that enabling it for a product cannot be undone. See [Family Sharing](https://developer.apple.com/documentation/storekit/supporting-family-sharing-in-your-app).

Test local StoreKit fixtures separately from App Store sandbox integration. TestFlight purchases use sandbox. Exercise device transactions, server verification, notifications, restore, Ask to Buy, and the actual management sheet. Use [Apple sandbox guidance](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox); accelerated renewal behavior is not production timing.

## 4. Google setup

Create the package, signed builds, subscription products/base plans/offers and one-time products you support. Enable the Android Publisher API and grant the server identity the least required Play permissions. Configure Pub/Sub with the Play notification publisher, authenticated push or an authenticated pull consumer, retention, and dead-letter recovery. Enable one-time notifications if you sell them. See [RTDN setup](https://developer.android.com/google/play/billing/getting-ready).

Set up test-track access and license testers separately. Test-track membership alone does not guarantee free test payments. License testers can use supported sideloaded debug builds with matching package/account configuration. Exercise Play Billing Lab when useful. See [Google testing](https://developer.android.com/google/play/billing/test).

## 5. Acceptance matrix

Run applicable scenarios on both platforms. “N/A” requires a reason and the corresponding feature disabled. Capture redacted evidence of backend rows, store status, client result, and retries.

Also run [X01–X14: device switching and payment recovery](11-device-switching-and-payment-failures.md), including both directions and payment failures that occur after the original device is abandoned.

| ID | Scenario | Required outcome |
| --- | --- | --- |
| P01 | Successful subscription purchase | Correct owner and feature interval; one delivery; finalization completes |
| P02 | Permanent unlock | Durable non-expiring grant; restored without redelivery |
| P03 | Consumable purchase | Verified quantity credited exactly once |
| P04 | User cancels sheet | No new grant, clean UI, no automatic repurchase |
| P05 | Pending / Ask to Buy | No new access until completion; restart and later approval work |
| P06 | Payment declines | No delivery; actionable error without losing earlier access |
| P07 | Already owned | Query and verify existing purchase; avoid repeat checkout |
| R01 | Crash before sending proof | Listener/query recovers purchase |
| R02 | Crash after server commit before response | Replay returns same delivery; no duplicate credits |
| R03 | Crash before Apple finish / Google acknowledgement | Delivery preserved; finalization retry succeeds |
| R04 | Empty successful restore | Helpful result; other-store backend grants remain |
| R05 | Restore multiple products/groups | All relevant items processed, no “last callback wins” |
| R06 | Reinstall / new device | Same account recovers verified grants and wallet |
| R07 | Same app account on other platform | Intended features available; correct billing-store guidance |
| R08 | App account switches during payment | Late callback cannot grant to new login |
| R09 | Client timeout followed by success | Pending work recovers without second payment |
| O01 | Other app account submits valid proof | Conflict without transfer or refunding original owner's purchase |
| O02 | Forged restore/user-initiated flag | No ownership privilege |
| O03 | Approved transfer | Only selected lineage moves; both caches refresh; audit persists |
| O04 | Concurrent competing claims | One authorized owner; uniqueness survives race |
| O05 | Deleted account / same-email registration | No automatic reacquisition; recovery policy enforced |
| O06 | Missing binding / external purchase | Durable unresolved or authorized first claim; no lost purchase |
| O07 | Sharing enabled / beneficiary revoked | Correct beneficiary grants and targeted revocation |
| L01 | Renewal while app is closed | Backend access updates through notification/reconciliation |
| L02 | Cancellation before expiry | Access continues through paid validity |
| L03 | Apple grace then retry/expiry | Correct grace boundary; no indefinite billing-retry access |
| L04 | Google grace, hold, recovery | Access follows verified state, including resumed access |
| L05 | Google scheduled pause then effective pause | No early revoke; effective pause denies affected access |
| L06 | Immediate upgrade / deferred downgrade | Verified effective plan; old token/transaction cannot double-grant |
| L07 | Prepaid purchase/top-up | New validity and applicable acknowledgement deadline |
| L08 | Offer/trial eligibility changes | Fresh terms; no hardcoded discount or guessed price |
| L09 | Two valid store purchases | Both recorded; no blanket overwrite; management explains both |
| L10 | Refund / revoke / refund reversal | Correct source and quantity adjustment; unrelated access preserved |
| L11 | Partial quantity refund after spending | One compensating adjustment under documented deficit policy |
| L12 | Unknown state or unsupported product | No invented access; safe resolution and diagnostics |
| S01 | Invalid Apple signature/app/environment | No grant or accepted untrusted event |
| S02 | Invalid Google JWT/audience/push identity | Rejected before event processing |
| S03 | Wrong package/product/test evidence in live context | No live grant |
| S04 | Expired access with stale profile/cache | Protected backend feature remains denied |
| S05 | Admin restriction and later renewal | Restriction survives renewal; unblocking recomputes access |
| S06 | Secret/token inspection of logs and analytics | No raw proofs or identifiers leaked |
| D01 | Duplicate and concurrent client/webhook processing | One financial delivery; monotonic projection version |
| D02 | Delayed renewal after refund / old expiry after renewal | No state regression |
| D03 | DB failure at inbox acceptance | No success acknowledgement before durability |
| D04 | Commit succeeds, queue publish crashes | Outbox dispatcher recovers |
| D05 | Worker dies while leased | Work becomes eligible after lease expiry |
| D06 | Store timeout, 429, 5xx | Backoff and bounded stale policy; no fabricated expiry |
| D07 | Store credentials revoked | Alert and recover; no bulk customer revocation |
| D08 | Missed notifications / replay all pages | Checkpoints safe; reconciliation converges |
| D09 | Deadline at risk / consumed response lost | Alert; state query and idempotent retry |
| D10 | Backup restored and projection rebuilt | No double credits, missing owners, or stale grants |
| D11 | UTC boundary, milliseconds, clock rollback | Correct expiry and conservative offline behavior |
| D12 | Two concurrent wallet spends | No unauthorized overspend |
| D13 | Idempotency key reused with changed body | Conflict, no changed delivery |
| D14 | Entitlement responses arrive out of order | Older version cannot replace newer access |
| U01 | Screen reader / large text / locale prices | Terms, focus and actions remain usable |
| U02 | Store management, offline, and support paths | Honest state, bounded loading, safe support reference |

## 6. Testing layers

- Unit tests: state normalization, validity boundaries, authorization decisions, catalog mapping, and wallet adjustment arithmetic.
- Database integration: uniqueness, concurrent claims/spends, rollback, outbox recovery, and idempotency conflicts.
- Adapter contract tests: valid and invalid signed fixtures, provider errors, pagination, unknown fields, and sandbox separation.
- End-to-end store tests: real SDK and test accounts on devices; fixtures alone cannot establish payment-sheet or notification behavior.
- Failure drills: terminate at each durable boundary, disable queues/network, rotate credentials, replay duplicates, and restore backups.

Pin actual SDK/library versions in the implementation and record the test date. Recheck current billing version requirements before release rather than copying old version numbers from a reference.

## 7. Release gate

- [ ] Product, account, transfer, sharing, refund, and offline policies documented.
- [ ] Actual store SDK versions and supported platform versions recorded.
- [ ] Applicable matrix rows pass with evidence.
- [ ] Backend feature authorization cannot be bypassed by client flags.
- [ ] Finalization deadlines, retries, and alerts demonstrated.
- [ ] Sandbox and test transactions cannot unlock live customer features.
- [ ] Backups and recovery drills pass.
- [ ] Privacy/terms/support and store-specific management links work.
- [ ] Current storefront payment rules reviewed for target regions.
- [ ] License notice retained for reused reference material.

These are implementation acceptance criteria; they are not tests already executed against an application in this repository.
