# ARGUS Core V1.8.1 — Selective Journal Delete

This patch improves the Signal Journal cleanup workflow.

## New Journal Controls

- Tick one or more journal entries using the checkbox in the Select column.
- Click **Delete Selected** to remove only those selected entries.
- Use **Select All** or **Unselect All** for faster cleanup.
- The old **Delete** button still removes one entry at a time.
- **Clear All Journal Test Data** is still available, but should only be used for full testing resets.

## Why This Matters

During testing, you may journal many sample signals. Selective delete lets you remove bad/test entries without wiping useful tracking data.
