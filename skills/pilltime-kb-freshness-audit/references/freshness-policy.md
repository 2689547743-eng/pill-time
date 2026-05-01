# Freshness Policy

Default tiers (tune if project policy changes):

- `fresh`: age <= 90 days
- `review_soon`: 91 to 180 days
- `stale`: > 180 days
- `unknown`: no timestamp present

Age uses:
- `last_verified` for FAQ records when available
- otherwise `modified_time`

Treat `unknown` as critical until manually reviewed.
