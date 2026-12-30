# Plan for adding decision-makers to Signals (srosenlund/relewise-radar#5)

Before implementing the technical changes (the new `people` table and UI columns), we need to establish the rules for handling PII. The existing hub intentionally skips contact data on import. Adding contact data represents a major compliance and architectural shift.

I propose the following rules for your approval:

## 1. Source
Where will this data come from?
- **Proposal:** We support importing a `people.csv` file, similar to `companies.csv`, to maintain the script-based hub generation flow without adding external API dependencies right now. (Alternatively, we could use an enrichment API like Apollo/Clearbit).

## 2. Roles & Qualification
Which roles qualify as decision-makers?
- **Proposal:** The import logic will strictly filter contacts based on relevant titles (e.g., head of e-commerce, CDO, CTO, or their common variations) to avoid storing irrelevant PII in the hub.

## 3. Storage & PII Isolation
Where and how is the data stored?
- **Proposal:** We add a `people` table to `hub/hub.sqlite`, linked to `companies` via `cvr` or `domain`.
- **Fields:** We store Name, Title, and LinkedIn URL. We omit email/phone numbers for now to minimize PII exposure, unless you explicitly require them for the UI. The `signals.json` blob will include this data, remaining protected by the `SIGNALS_PASSWORD`.

## 4. Consent & Compliance
How do we track consent for outreach?
- **Proposal:** We add a `consent_status` column to the `people` table.
- The UI will display the contact's name, role, and a clear indicator if they can be contacted, respecting both the person's consent status and the company's existing `advertising_protected` flag.

## Next Steps
Once these rules are decided:
1. Update `scripts/hub.py` to create the `people` table and handle the chosen import source.
2. Update the export logic to include people in `signals.json`.
3. Update `lib/signals.ts` and the Signals UI (`app/signals/`) to display the decision-makers per prospect.
