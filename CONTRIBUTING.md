# Contributing

Help keep this reference accurate, portable, and usable by anyone.

## Propose a correction

Explain the affected scenario, the incorrect behavior, and the intended outcome. Link current official platform documentation for store-specific claims and include the date reviewed. Distinguish a platform requirement from a suggested business policy.

Use fictional app names, products, accounts, domains, and transaction examples. Never submit customer receipts, purchase tokens, private keys, service-account credentials, private repository names, or production logs. Describe sensitive problems with redacted examples in public; follow the host repository's available private reporting channel for exploitable security issues.

## Keep the guides consistent

Update the flow, backend contract, schema, UI recovery state, and acceptance matrix together when changing an invariant. Preserve account isolation, purchase uniqueness, durable fulfillment, targeted revocation, and platform-specific finalization. Include both Android-to-iOS and iOS-to-Android effects when relevant.

Do not claim universal recovery or production validation without evidence. Label pseudocode and example schedules clearly. Avoid tying general guidance to a particular framework, dependency version, or managed provider. Add optional adapters as explicitly scoped examples.

## Review a documentation change

- Run `python scripts/check_docs.py` from the repository root for local links, JSON examples, code fences, document structure, and basic hygiene.
- Preview Mermaid diagrams in a compatible renderer; the Python check does not parse or render Mermaid.
- Check official source links and platform behavior for the changed sections.
- Review examples for privacy and accidental application-specific references.
- Keep the documentation map current when adding a guide.

The repository's original contributions are distributed under [MIT](LICENSE). Contribute only material you have the right to share. External documentation and libraries retain their respective licenses; link to them instead of copying their guides.
