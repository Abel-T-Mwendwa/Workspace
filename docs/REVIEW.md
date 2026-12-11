# 1. Summary: the 10 most important findings, ranked

1. **L2: Same-day rider bookings can suggest stale morning slots.** Before 12:30 PM and before the 8:15 AM threshold, the page offers every 9 AM–4 PM slot without excluding slots that have already passed. This can book a request in the past.
2. **L7: The 24-hour limit depends on shared localStorage.** Opening a second tab or logging out in one tab can affect the limit/sign-out state for other tabs, and the implementation is not a server-enforced session policy.
3. **U2: Dialog feedback is hidden by the top-layer dialog.** The fixed toast root has z-index 5, while HTML dialogs are rendered in the browser top layer, so success/error toasts can be obscured during saves.
4. **L4: The status board silently caps core records at 1,000.** Delivery and profile reads use `.limit(1000)`, so large boards can omit records and replace missing salesperson names with fallbacks.
5. **L1: The “today” value is computed once at module load.** Date validation and some rider/delivery defaults can remain on yesterday's date after midnight until reload.
6. **L3: Date ranges accept a From date after the To date.** The delivery and status-board filters compare independently and do not reject or visibly correct inverted ranges.
7. **U1 / U8: Destructive and declined actions rely on native confirmation/prompt dialogs.** Native dialogs are harder to style, test, and keep consistent with keyboard/focus behavior.
8. **A2: Work-note dialogs discard unsaved text without a warning and do not explicitly restore focus.** Closing or switching tasks can lose input and may strand keyboard focus.
9. **P1: In-place navigation leaves page-specific cleanup incomplete in one shared refresh mechanism.** `startVisibleRefresh` listens only for `pagehide`, not the shell's `page:leave`, and module-level timer state prevents a later init from starting a new timer.
10. **RLS checklist: client-role restrictions need live-policy verification.** Page hiding is not authorization; raw tables/views and Edge Functions must have matching deployed RLS/grants.

# 2. Logic errors

L1 | Medium | certain | js/utils/dates.js:1 | Date-dependent fields stay on yesterday after an overnight session. | `export const today = new Intl.DateTimeFormat(...).format(new Date());`
Evidence stops at module initialization. | suggested fix: Recompute date keys for time-sensitive operations or refresh the cached date on visibility/day rollover.

L2 | High | certain | js/utils/rider-request-slots.js:31 | The rider form can offer an elapsed morning slot. | `const sameDayAfternoonOnly = current.minutes > sameDayCutoff && current.minutes < afternoonCutoff;`
The `availableSlots` branch before 8:15 returns every slot, even for a 10:00 AM request at 11:00 AM. | suggested fix: Apply the same-day cutoff to every slot, not only the 8:15–12:30 afternoon-only branch, and validate both date and time against Nairobi now.

L3 | Medium | certain | js/features/deliveries.js:3016 | An inverted date range produces an empty or unexpected result with no error. | `if (dateFrom && (!row.delivery_date || row.delivery_date < dateFrom)) return false;`
`if (dateTo && (!row.delivery_date || row.delivery_date > dateTo)) return false;` | suggested fix: Disable Apply/filter changes or show inline validation when From is later than To.

L4 | Medium | certain | js/pages/status-board.js:6196 | The status board can omit deliveries and names beyond the first 1,000. | `.order("created_at", { ascending: false }).limit(1000),`
`client.from("profiles").select("id,full_name").limit(1000)` | suggested fix: Paginate both queries with stable ordering or obtain the complete, filtered board dataset server-side.

L5 | Medium | certain | js/features/rider-jobs.js:4725 | Declining a request uses an unsafe text prompt and is not a clear in-app workflow. | `const reason = window.prompt("Why is this rider request being declined?");`
An empty or cancelled prompt is handled, but the prompt does not expose the saved reason in a native form control. | suggested fix: Replace the prompt with a labelled dialog containing a required reason field and explicit Confirm/Cancel actions.

L6 | Medium | certain | js/features/artwork.js:1081 | Artwork deletion relies on a browser confirmation and can be initiated from stale UI state. | `if (!confirm("Delete this saved artwork and its change history? This cannot be undone.")) return;`
The delete is not preceded by a second server-side/row-state check in this handler. | suggested fix: Use an accessible confirmation dialog and revalidate record ownership/status in the database action.

L7 | Medium | needs runtime check | js/core/session.js:20 | A 24-hour limit stored in shared localStorage can be changed or cleared by another tab. | `timestamp = Number(localStorage.getItem(LOGIN_AT_KEY));`
All tabs share the same login timestamp, but tab login/logout behavior and refresh timing need browser verification. | suggested fix: Use the server session's issued/expiry metadata as the authority and synchronize logout/expiry explicitly across tabs.

L8 | Medium | likely | js/features/deliveries.js:3551 | Restored delivery filter state is parsed but has no schema validation beyond a few fields. | `const state = JSON.parse(saved);`
Malformed or stale sessionStorage values may cause inconsistent filter state or runtime assumptions. | suggested fix: Validate the full object shape and allowed enum values, then fall back to defaults.

L9 | Low | likely | js/features/artwork.js:532 | Artwork and admin detail JSON is parsed after hidden data attributes/forms; malformed values are not consistently isolated. | `const lines = linesFromValue(JSON.parse(data.get(name) || "[]"));`
Some handlers catch JSON errors through the outer save catch, but direct dialog parsing should remain guarded and consistent. | suggested fix: Centralize guarded JSON parsing and show a field-specific error rather than relying on outer catches.

L10 | Medium | likely | js/features/deliveries.js:3990 | Realtime patching depends on event IDs and can silently skip records without `id` or `new/old`. | `const id = event.new?.id || event.old?.id; if (!id) return;`
Unexpected realtime payload shapes leave the visible row stale until the next full refresh. | suggested fix: Ignore only known irrelevant payloads explicitly and schedule a scoped full refresh for unknown events.

L11 | Medium | likely | js/features/status-board.js:6375 | Status-board refresh storms are possible with visibility/realtime/fallback timers. | `statusBoardRefreshTimer = window.setInterval(..., 60 * 1000);`
The code guards some overlap, but repeated realtime and manual refresh paths should be browser-tested under a burst of events. | suggested fix: Add a shared refresh queue and stale-response token for status-board refreshes.

# 3. UI/UX problems

U1 | Medium | certain | js/features/rider-jobs.js:4725 | Declining a rider request uses a native prompt instead of an in-app dialog. | `const reason = window.prompt("Why is this rider request being declined?");`
The browser prompt cannot match app styling and offers poor mobile/accessibility behavior. | suggested fix: Add a labelled dialog with a required reason textarea and explicit Confirm/Cancel buttons.

U2 | Medium | certain | css/styles.css:149 | Toast feedback can be hidden by a modal/top-layer dialog. | `.toast-root{...z-index:5}`
`dialog` and modal backdrops are top-layer UI; a toast rendered below one cannot be seen. | suggested fix: Move dialog-save feedback into an in-dialog status region or render toasts through a top-layer-safe mechanism.

U3 | Low | certain | js/features/artwork.js:1081 | Several destructive actions use native `confirm`. | `if (!confirm(...)) return;`
Native confirmation is inconsistent, can be visually blocked, and has weaker action-context UX than app dialogs. | suggested fix: Replace native confirmations with accessible app dialogs and keep one destructive-action pattern across pages.

U4 | Medium | certain | js/features/artwork.js:2241 | Work-note, line-item, and delivery discard flows can lose unsaved text without a visible warning in every close path. | `if (!confirm("Discard unsaved item details?")) return;`
Backdrops or close buttons may bypass/behave differently from explicit discard controls. | suggested fix: Centralize unsaved-change handling across close, backdrop, Escape, and form reset actions.

U5 | Low | likely | admin.html:14 | Required fields are marked by HTML `required` but lack consistent visible asterisks or legend text. | `<label>Client<input name="client_name" required></label>`
Users cannot always distinguish required and optional fields before submit or validation. | suggested fix: Add a consistent required marker and an explanatory legend to all forms.

U6 | Low | likely | js/features/deliveries.js:3016 | Inverted date ranges are not explained and leave the list empty. | `if (dateFrom && row.delivery_date < dateFrom) return false;`
`if (dateTo && row.delivery_date > dateTo) return false;` | suggested fix: Validate the range and show “From must be on or before To” beside the fields.

U7 | Low | likely | js/features/status-board.js:5540 | Empty and loading states are not consistently distinguishable in all status-board panels. | `status-board-table-empty` renders `Nothing here`, but refresh failures may retain stale content. | suggested fix: Separate loading, empty, stale/error, and success states and keep an explicit retry action.

# 4. Accessibility

A1 | Low | likely | css/styles.css:745 | Focus styles exist for inputs, but some custom controls may rely only on browser focus or colour. | `input:focus, select:focus, textarea:focus{outline:3px solid ...}`
Custom popup chips and non-native controls need a keyboard/focus runtime check. | suggested fix: Verify all interactive custom controls have `:focus-visible` styles and a visible 3:1 focus contrast.

A2 | Medium | certain | js/features/artwork.js:253 | Work-note dialog closes/reset without an explicit focus-restoration step. | `document.querySelector(...).innerHTML = workNoteThreadMarkup(requestId);`
`dialog.close()` returns focus inconsistently when an element is recreated or removed. | suggested fix: Track the opening trigger and restore focus after close unless the user moved to another workflow.

A3 | Low | certain | css/styles.css:5833 | Icons and custom controls have some labels, but icon-only controls must remain nameable on all responsive states. | `button:focus-visible`
The stylesheet provides focus but does not prove every icon-only button has `aria-label` or hidden text. | suggested fix: Audit icon-only controls and add accessible names where missing.

# 5. Page-navigation issues

P1 | Medium | likely | js/core/visible-refresh.js:2 | Shared refresh state can survive shell navigation and block reinitialization. | `let visibleRefreshTimer = null; if (visibleRefreshTimer !== null) return visibleRefreshTimer;`
It is also cleaned only on `pagehide`, not the shell's `page:leave`; if used on multiple pages, the old interval may persist. | suggested fix: Clean the interval on `page:leave` and reset module state by lifecycle, or key the timer by page.

P2 | Medium | needs runtime check | shell.js:1 | A stale async navigation can replace or initiate page state out of order. | `await activePageInit; if (requestId !== navigationId) return;`
The requestId guards are present, but fast tab switches and popstate must be browser-tested for late script execution. | suggested fix: Retain request tokens and cancellation for every page-init phase, and verify no stale init writes to the incoming page.

# 6. RLS checklist

- **Profiles:** deployed policies must restrict ordinary users to self/necessary directory fields; admin-only fields and inactive status must not be writable except through the admin Edge Function.
- **Artwork requests:** sales can read/edit only own Requested records; designers can read/claim assigned or visible work; admins alone can broad-edit/delete.
- **Artwork changes/history:** sales can add/read own changes; designers can update only visible open changes; completed artwork should reject reopening.
- **Artwork work notes:** only artwork participants and admins can read/add; author IDs/names must be server-derived.
- **Deliveries raw table:** operations roles should not be able to select masked contact fields from `deliveries`; verify deployed masking grants/policies and `deliveries_role_safe`.
- **Delivery writes:** sales can create own records and complete assigned handoffs; production can only mark Ready; dispatch can only pack/deliver eligible Ready records; production store can only manage own pending entries.
- **Rider jobs:** sales/request users create and read own jobs; route admins assign/decline; riders update only assigned active jobs; admins have only intended broad access.
- **Vehicles:** dispatch/admin manage and read vehicles; route/rider roles must not get CRUD access.
- **Portal notifications:** users read/update only own recipient rows.
- **Designer notifications:** designers read/update only their assignment notifications.
- **Status board:** the read-only admin page must have matching admin-only table/view grants; realtime subscriptions must not expose hidden tables to non-admin users.
- **Admin Edge Function:** verify `login` and `user-admin` enforce action allowlists, caller role, and service-role operations; direct table writes must not bypass role checks.

# 7. Needs runtime check

- **L1 midnight rollover:** Keep a page open across Nairobi midnight and submit/date-filter the page again without reload.
- **L2 rider cutoff:** Test at 8:14, 8:15, 12:29, 12:30 Nairobi time; verify same-day date minimum and elapsed 9–12 slots.
- **L3 date ranges:** Set From later than To on deliveries and status board; verify no silent empty state and check browser validation.
- **L7 24-hour/multi-tab:** Open two tabs, log in, clear/modify `loginAt` in one tab, log out in one tab, refresh both, and verify exact sign-out timing.
- **L10 realtime patches:** Change one delivery in a second tab, then burst multiple events and verify the visible row matches the database.
- **L11 refresh storms:** Trigger many realtime events while hidden/visible and inspect network counts and the newest-result race.
- **P2 navigation:** Rapidly switch tabs and use browser Back/Forward; verify scripts do not run twice and stale page init cannot overwrite the current page.
- **U2 dialog feedback:** Submit a save or delete inside a dialog and watch whether the toast is visible, especially on mobile.
- **A1/A3 keyboard/accessibility:** Tab through every custom control, open dialogs, Escape, and test focus return; run a screen reader/keyboard-only pass.
- **RLS:** For every role, try direct PostgREST reads/writes from DevTools for prohibited tables/actions and confirm live policy behavior.
- **Print layouts:** Print/Save as PDF delivery activity and status-board tables from desktop and mobile widths; verify headers, repeated rows, and page breaks.
- **Responsive:** Test at 320, 375, 479, 640, 768, 1024, and 1440 px for table/filter overflow and topbar overlap.

# 8. Areas not reviewed

- The required `docs/ARCHITECTURE.md` file does not exist in this checkout, so architecture context was unavailable.
- The requested `css/polish.css` does not exist; the repository has `css/styles.css` and `legacy/polish.css`, so only `css/styles.css` was reviewed for this report.
- Live Supabase policies, Edge Function deployment, migrations not in the local checkout, and browser/runtime behavior are not verified.
- The existing private-key/deployment and database migration concerns in `docs/AUDIT_REPORT.md` were not re-investigated.
- Already known and not re-investigated: TEMP-DEBUG lines in `js/core/auth.js` and `js/features/rider-jobs.js`; large feature files; polish.css being long and order-sensitive; the status-board warning for deliveries without a goods status.
