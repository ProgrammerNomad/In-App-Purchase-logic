# 10 - Official References and Maintenance

[Index](README.md) · [Previous](09-one-time-purchases-and-ledgers.md) · [Next: Device switches and failed payments](11-device-switching-and-payment-failures.md)

Reviewed on **2026-12-02**. These primary sources support platform claims. The repository's architecture, database layout, API names, schedules, and business policies are original reference designs, not vendor mandates. Check current documentation and supported SDK versions before implementation or release.

## Apple

| Source | Use |
| --- | --- |
| [StoreKit transactions](https://developer.apple.com/documentation/storekit/transaction) | Current entitlements, updates, unfinished transactions, finishing |
| [Explicit App Store sync](https://developer.apple.com/documentation/storekit/appstore/sync()) | User-initiated restore synchronization |
| [Manage subscriptions](https://developer.apple.com/documentation/storekit/appstore/showmanagesubscriptions(in:)) | Supported management sheet |
| [App Store Server API](https://developer.apple.com/documentation/appstoreserverapi) | Server verification and current subscription state |
| [Official server library](https://github.com/apple/app-store-server-library-node) | API client and signed-data verification example |
| [Notification types](https://developer.apple.com/documentation/appstoreservernotifications/notificationtype) | Lifecycle, refunds, revocations, refund reversal |
| [Responding to notifications](https://developer.apple.com/documentation/appstoreservernotifications/responding-to-app-store-server-notifications) | Delivery responses and outage recovery |
| [Notification history](https://developer.apple.com/documentation/appstoreserverapi/get-notification-history) | Paginated bounded replay |
| [Transaction history](https://developer.apple.com/documentation/appstoreserverapi/get-transaction-history) | Missing transaction recovery |
| [Set App Account Token](https://developer.apple.com/documentation/appstoreserverapi/set-app-account-token) | Supported association updates |
| [Family Sharing](https://developer.apple.com/documentation/storekit/supporting-family-sharing-in-your-app) | Shared purchases and revocation |
| [Sandbox testing](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox) | TestFlight, test accounts, simulated lifecycle |
| [Billing Grace Period configuration](https://developer.apple.com/help/app-store-connect/manage-subscriptions/enable-billing-grace-period-for-auto-renewable-subscriptions) | Billing recovery configuration |
| [Auto-renewable subscriptions](https://developer.apple.com/app-store/subscriptions/) | Subscription service and recovery overview |
| [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) | Purchase, account, and storefront policy |

## Google

| Source | Use |
| --- | --- |
| [Play Billing integration](https://developer.android.com/google/play/billing/integrate) | Pending purchases, listeners, queries, finalization |
| [Purchase security](https://developer.android.com/google/play/billing/security) | Verification, bindings, rejection, and backend processing |
| [Subscription lifecycle](https://developer.android.com/google/play/billing/lifecycle/subscriptions) | Cancellation, grace, hold, recovery, expiry |
| [Subscription features](https://developer.android.com/google/play/billing/subscriptions) | Base plans, offers, replacements, prepaid deadlines |
| [SubscriptionPurchaseV2](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2) | Resource state, line items, account identifiers |
| [One-time purchase lifecycle](https://developer.android.com/google/play/billing/lifecycle/one-time) | One-time notifications and state |
| [Product purchase v2 API](https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.productsv2/getproductpurchasev2) | One-time server verification |
| [RTDN reference](https://developer.android.com/google/play/billing/rtdn-reference) | Notification envelopes and types |
| [Billing and RTDN setup](https://developer.android.com/google/play/billing/getting-ready) | APIs, permissions, Pub/Sub |
| [Authenticated Pub/Sub push](https://cloud.google.com/pubsub/docs/authenticate-push-subscriptions) | JWT audience and push identity validation |
| [Voided Purchases API](https://developers.google.com/android-publisher/voided-purchases) | Voids, partial quantity refunds, retention limits |
| [Testing billing](https://developer.android.com/google/play/billing/test) | License testers, sideloading, tracks, Billing Lab |
| [Payments policy](https://support.google.com/googleplay/android-developer/answer/9858738) | Digital goods and regional/program rules |

## Wrappers and reuse

- [Flutter in_app_purchase](https://pub.dev/packages/in_app_purchase): wrapper behavior and platform-specific adaptation.
- [MIT License definition](https://opensource.org/license/mit): reuse terms applied to the repository's original material.

## Maintenance checklist

When a store or SDK changes, review state mappings, verification fields, finalization deadlines, product/offer models, notification types, API retention, test behavior, supported OS versions, and payment policy. Record the source and review date with substantive corrections.

Keep deprecated APIs in explicitly labeled migration sections. Avoid version numbers described as “latest” without a date. Test newly supported product types before including them in the base model. Unknown states should remain observable and recoverable rather than silently granting access.

Diagrams use portable Mermaid syntax. Update diagrams, contracts, schema, UI states, and acceptance tests together whenever an invariant changes.
