---
name: meeting-planner
description: Find a meeting time that works across several time zones and show it in each attendee's local time. Use when someone needs to schedule a call with people in different cities or countries.
allowed-tools: world_time calculate
---

# Meeting planner

## Steps

1. Map each attendee's city to an IANA zone (Hyderabad is `Asia/Kolkata`,
   London is `Europe/London`, New York is `America/New_York`).
2. Call `world_time` with all zones and a proposed instant (`at`). If the user
   gave no time, start from 09:00 in the organiser's zone on the next weekday.
3. Look at `working_hours` for every zone. If any zone is outside 09:00 to 18:00:
   - step the proposal in 30-minute increments and call `world_time` again,
   - stop at the first slot where every zone is inside working hours,
   - if none exists that day, pick the slot that keeps everyone between
     08:00 and 20:00 and say who is stretched.
4. Use `calculate` only if you need the meeting's end time from a duration.

## Output

One line per attendee: `<city>: <weekday> <HH:MM> (<utc_offset>)`, then one
line saying who is outside normal hours, or that everyone is inside them.
