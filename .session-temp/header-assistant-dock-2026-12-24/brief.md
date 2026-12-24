Objective: Make only the header-triggered SBD AI Assistant open as a right-side panel inside the dashboard, with the shipment dashboard remaining visible on the left and shrinking to the available width.

Existing behavior to preserve: The bottom-right floating AI launcher must continue to open the existing centered floating chat. Keep the same assistant UI, conversations, suggestions, data, API calls, prompt submission, and close behavior. Investigation-triggered assistant opening should retain its existing floating behavior unless it is explicitly opened from the header.

Header behavior: Clicking the header AI Assistant opens the same assistant in docked/right-panel presentation. The dashboard content uses a two-column layout while docked. The panel close button and header close control close it and restore the dashboard's full width. If the header control is clicked while a floating assistant is open, it should switch to the docked presentation rather than leave a centered popup.

Visual direction: Keep the current assistant design unchanged. The docked panel should fill the right grid column, align with dashboard content, remain internally scrollable, and feel integrated rather than floating. Use a sensible responsive fallback at narrow widths that keeps the assistant anchored to the right and does not render a centered popup.

Scope: Restrict changes to AssistantPanel presentation prop/class, ShipmentsPage assistant-open source/state/layout class, and assistant-related CSS in frontend/src/features/shipments. Do not edit shipment data/API logic, chart or list content, sidebar/header styling beyond its existing assistant button behavior, or any unrelated dashboard component.

Validation: Test header opens docked at the right, dashboard width shrinks, close restores full width, bottom-right launcher still opens the centered floating panel, and assistant content/interactions remain unchanged. Do not run a production build unless separately allowed.
