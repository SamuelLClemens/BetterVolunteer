# Partner feed shape (OF3, Israel slot)

A partner organisation that has agreed in writing to be listed publishes one JSON document at an address the agreement names. Better Volunteer reads it once a week (`provider_refresh_hours`) and shows each day as "From <partner>" with a link back. Nothing is read from the partner except the fields below.

```json
{
  "events": [
    {
      "id": "stable-id-of-the-day",
      "title": "Garden clean-up",
      "start": "2030-03-02T09:00:00+02:00",
      "end": "2030-03-02T12:00:00+02:00",
      "place": "Park name or street",
      "city": "Haifa",
      "url": "https://partner.example/days/stable-id-of-the-day"
    }
  ]
}
```

- `id`, `title` and `start` are required. `start` and `end` carry a UTC offset; a time without one is skipped.
- `url` is the partner's own page for the day (https). A day without one links to our home page.
- Never send a description, a contact name, an email, a phone number or a registration form: they are not read.
- At most 500 events, 1 MB, https only; the same network guard as every feed (`apps/external/netguard.py`).

## To switch a partner on (owner and counsel steps)

1. The partner's written approval to list its days (title, date, time, city, link) is in hand; counsel (Omer Hanegbi or Omri Siri) has seen it.
2. A pull request cites the approval in `docs/opportunity-sources.md`, sets `verdict="PERMITTED"` and the partner's label on the `partner_il` provider, sets `partner_il_url` and `partner_il_enabled` in `data/external_feeds.json`.
3. `manage.py refresh_external_feeds --dry-run partner_il` shows the counts first; nothing is written by a dry run.

Oneday.org.il stays OFF: its terms bar reuse without written approval (`docs/opportunity-sources.md`). A named source is a separate `Provider` entry and a separate pull request.
