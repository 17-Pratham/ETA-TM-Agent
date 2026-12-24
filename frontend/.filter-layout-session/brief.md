# Shipment filter row correction

## Objective
Fix the filter row shown in the user's screenshot on the Active Shipments page.

## Diagnosis
The React controls mark descriptive label spans with `sr-only`, but the shipments stylesheet no longer defines that utility. These labels therefore render as normal text and squeeze the controls.

## Required changes
- Add a standard visually-hidden `.sr-only` utility to `frontend/src/features/shipments/shipments.css`, preserving screen-reader access.
- Change the visible search placeholder to exactly `Search shipment ID`.
- Give the status and mode controls concise, self-identifying first options: `Arrival: All` and `Mode: All`.
- Keep accessible names descriptive (`Filter by arrival status`, `Filter by transport mode`; search label may say `Search shipment ID`).
- Preserve existing search/filter behavior, selected values, responsive layout, and font sizes; only adjust filter text sizing if necessary to prevent wrapping.

## Output
Update only `ShipmentsPage.tsx` and `shipments.css` as needed in the existing React application. Do not edit the attached screenshot or unrelated files. Verify the smallest relevant build/lint check if command execution is available.
