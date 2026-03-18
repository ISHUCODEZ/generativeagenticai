# Talent-Acquisition-UI Dynamic Sidebar & Backend Sync

## Overview
I have updated the `Talent-Acquisition-UI` from a static dashboard layout into a dynamic Single Page Application (SPA). The sidebar links are now fully clickable and switch between different dashboard views, pulling real-time data directly from your Python backend endpoints.

## Changes Made

### 1. `index.html` (Structure & Layout)
- Refactored the `<main class="main-content">` to encapsulate the content into individual **views**:
  - `view-dashboard` (The original stats and pipeline module)
  - `view-candidates` (Newly added)
  - `view-calendar` (Newly added for Interviews)
  - `view-analytics` (Newly added)
  - `view-settings` (Newly added)
- Linked the sidebar navigation `<a>` tags to these views using `data-view="view-name"`.

### 2. `styles.css` (Aesthetics & Animations)
- Added CSS `.view-section` and `.active` classes to handle smooth fading transitions between the tabs.
- Brought in premium "glassmorphism" table styles (`.data-table`, `.status-badge`) to beautifully display the rows of data from your databases.

### 3. `app.js` (Logic & Backend Sync)
- **Tab Switching Logic**: Implemented click listeners on the sidebar to hide the existing view and fade in the newly selected one smoothly.
- **Backend Syncing (`fetch` API)**:
  - **Dashboard**: Now fetches from `http://localhost:5000/api/agent0/status` to get the real count of "Active Pipelines", "Sourced Candidates", and "Scheduled Interviews", replacing the old hard-coded numbers (12, 148, 24).
  - **Candidates Tab**: Fetches the top 20 candidates directly from `/api/db/candidate` and builds an interactive table.
  - **Interviews Tab**: Fetches the top 20 responders from `/api/db/responder` to show who is ready for the technical assessment phase.
  - **Analytics Tab**: Fetches up to 30 recent execution logs from the master database (`/api/db/master`) to display a live pipeline trace.

## Validation / Manual Verification
1. **Refresh the page:** Open the `Talent-Acquisition-UI` in your browser.
2. **Dashboard Load**: You will now see the dashboard stats populated natively from the Python Flask backend data structures. If the database is empty or running fresh, they will reflect `0`.
3. **Tab Switching**: Click through "Candidates", "Interviews", and "Analytics" on the left sidebar. The screen will smoothly update with live tables synced from the backend!
