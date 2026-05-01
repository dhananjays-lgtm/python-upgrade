# Event Auto Logout Cron API — Documentation

## Purpose

When a student checks in to an event but forgets to check out (or checks out after the event ends),
this cron API automatically fixes the checkout time and recalculates the duration.

---

## API Endpoint

```
POST /api/events/cron/auto-logout/
```

No authentication required (called by scheduler/cron job).

---

## Database Tables Used

### 1. `checkinCheckoutTimestamps`
Stores every student check-in and check-out record.

| Column | Description |
|---|---|
| `id` | Primary key |
| `checkinTime` | When student scanned QR to check in |
| `checkoutTime` | When student scanned QR to check out (NULL if forgot) |
| `duration` | Total time spent (HH:MM:SS) |
| `sevakendraID` | Links to `apts_event_locations.id` |
| `status` | 1 = active record |

### 2. `apts_event_locations`
Stores event location details including event timing.

| Column | Description |
|---|---|
| `id` | Primary key (matched by `sevakendraID`) |
| `startDate` | Event start date & time |
| `endDate` | Event end date & time |

---

## Main Condition (Most Important)

> **The cron only processes records where the event has fully ended.**

```
IF current time (now) <= event endDate  →  SKIP (event still running)
IF current time (now) >  event endDate  →  PROCESS (event is over)
```

This means: if a student is attending an event today and it hasn't ended yet,
their record will NOT be touched. Only after the event ends will the cron fix it.

---

## Rule 1 — Student Checked Out AFTER Event End Time

**Scenario:**
- Event runs: 08-Apr-2026 09:00 → 08-Apr-2026 17:00
- Student checked in: 09:00, checked out: 19:00 (2 hours after event ended)

**Action:**
- Cap `checkoutTime` to event `endDate` → 17:00
- Recalculate `duration` = 17:00 - 09:00 = **08:00:00**

---

## Rule 2 — Student Forgot to Check Out (checkoutTime IS NULL)

**Scenario:**
- Event runs: 08-Apr-2026 09:00 → 08-Apr-2026 17:00
- Student checked in: 09:00, never scanned checkout QR

**Action:**
- Set `checkoutTime` = `startDate + 2 hours` → 11:00
- Recalculate `duration` = 11:00 - 09:00 = **02:00:00**

> The 2-hour rule is a fixed policy: if a student forgets to check out,
> we assume they stayed for 2 hours from the event start time.

---

## Multi-Day Event Example

**Scenario:**
- Event runs: 08-Apr-2026 09:00 → 10-Apr-2026 17:00
- Student checked in: 08-Apr 09:00, checked out: 08-Apr 19:00

**Action (Rule 1):**
- `checkoutTime` (19:00 Apr 8) is NOT after `endDate` (17:00 Apr 10)
- So no change — record is valid

**Scenario 2:**
- Same event, student checked out: 11-Apr 10:00 (after event ended)

**Action:**
- Cap to `endDate` → 10-Apr 17:00
- Duration recalculated accordingly

---

## Processing Flow (Step by Step)

```
1. Cron runs (e.g. every night at 11:00 PM)

2. Query all records where:
   - status = 1 (active)
   - AND (checkoutTime IS NULL OR checkoutTime > event endDate)

3. For each record:
   a. Get event startDate and endDate from apts_event_locations
      (matched via sevakendraID = apts_event_locations.id)

   b. If event endDate is missing → SKIP

   c. If now <= event endDate → SKIP (event still running today)

   d. If checkoutTime IS NULL:
      → new checkoutTime = startDate + 2 hours
      → duration = new checkoutTime - checkinTime

   e. If checkoutTime > endDate:
      → new checkoutTime = endDate
      → duration = endDate - checkinTime

4. UPDATE checkinCheckoutTimestamps SET checkoutTime, duration WHERE id = ?

5. Return summary: how many updated, how many skipped
```

---

## API Response Example

```json
{
  "status": "success",
  "message": "Auto logout cron completed",
  "updated_capped_checkout": 3,
  "updated_forgot_checkout": 7,
  "skipped": 12,
  "total_processed": 22
}
```

| Field | Meaning |
|---|---|
| `updated_capped_checkout` | Records where checkout was after event end → capped to endDate |
| `updated_forgot_checkout` | Records where checkout was NULL → set to startDate + 2hrs |
| `skipped` | Records skipped (event still running, or missing dates) |
| `total_processed` | Total records fetched from DB |

---

## Recommended Cron Schedule

Call this API once daily after midnight (e.g. 11:30 PM or 12:00 AM):

```
POST https://your-domain.com/api/events/cron/auto-logout/
```

Or use a task scheduler like **Celery Beat** or a simple **crontab**:

```bash
# Run every day at 11:30 PM
30 23 * * * curl -X POST https://your-domain.com/api/events/cron/auto-logout/
```
