# Footflow architecture decisions

1. **Single factory:** the MVP models one manufacturing facility.
2. **Buyer isolation:** buyer-facing reads and writes must be scoped to the authenticated buyer.
3. **Individual-pair traceability:** each physical pair receives an immutable unique pair code and QR label.
4. **Event history:** production updates are append-only events; corrections must preserve the original event and record a correction.
5. **Batch operations:** bulk component operations may be recorded at batch level and associated with pair units.
6. **Mobile access:** responsive web/PWA first; native apps are not required for the MVP.
7. **Delivery commitments:** requested and committed delivery dates are separate.
8. **Production routing:** stage sequence is configurable by product or product variant.
