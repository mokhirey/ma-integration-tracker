# M&A integration tracker

A Python tool that takes an acquired company's employee roster and maps it onto the acquirer's titles, benefits, and systems. It flags the gaps and writes a Day-1 readiness report.

The bundled deal is fictional. Cedar Robotics, Harbor Analytics, and the Project Willow codename are made up, and every person on the roster is fake. I have not run a post-close integration; this is a portfolio design built from the kinds of people, payroll-entity, and access questions that show up when two rosters have to become one.

## Problem

When a group of people joins by acquisition instead of a regular offer, the usual onboarding packet is not enough. Titles do not line up. Benefits change (Harbor's unlimited PTO is not Cedar's accrued bank). Tools have to move (GitLab to GitHub, BambooHR to Rippling). Someone is sitting in a state you are not registered in. Someone's visa needs a review before you can confirm a start date.

I wanted one place that could ingest a roster, apply a title crosswalk, and show me — person by person — what is still open before Day 1.

## What it does

A command that reads a folder of CSVs (target roster, acquirer title catalog, title and system crosswalks, benefits notes, registered payroll states, and current provisioning) and writes:

- A Day-1 readiness report (markdown)
- A mapped roster CSV
- A flags CSV, including program-level benefit differences

For each incoming employee it:

- Maps the Harbor title to a Cedar title (crosswalk first, then exact catalog match, then a cautious fuzzy match)
- Flags unmapped titles, offers that are not accepted, missing Cedar managers, work-authorization reviews, and states where Cedar is not registered
- Notes contractor-to-full-time decisions and outstanding target equity
- Compares current Harbor tools to Cedar's required systems and lists what is not provisioned yet
- Scores readiness as the share of seven checks that already pass — a demo score, not a legal sign-off

## How to run

Python 3.11+, no third-party packages.

```bash
cd ma-integration-tracker

# Bundled fictional deal, planned as of 2026-01-20, close / Day-1 2026-02-02
python3 -m ma_tracker demo

python3 -m ma_tracker run --data data --output output --as-of 2026-01-20 --close-date 2026-02-02

python3 -m unittest discover -s tests -v
```

Open `output/day1_readiness_report.md` first. If you ever point this at a real deal, keep those files out of git.

## Result

I ran the demo against twelve fictional Harbor Analytics employees. This is what the tool actually reported — not a metric from a real integration:

- Five people score 100% on the seven Day-1 checks. Elena Cho is the cleanest: title mapped to Software Engineer L4, offer accepted, manager assigned, California is a registered entity, work auth clear, laptop assigned, and every required Cedar system already provisioned. Hannah Ruiz is also clear. Naomi Frost and Owen Blake still have a medium-confidence title review, and Luis Ortega still needs a contractor-conversion decision — those are warnings, not blockers
- Devon Walsh's title, "Forward Deployed Wizard," has no catalog or crosswalk match, so it is a blocker
- Sofia Rahman is based in Florida, where Cedar is not registered for payroll in this dataset
- Kenji Mori's H-1B needs a work-authorization review, and no laptop has been assigned yet
- Amira Haddad has no Cedar manager of record
- Luis Ortega is a Harbor contractor, so the report asks for a convert-vs-keep decision
- Grace Lin and Marcus Bell have outstanding Harbor equity; Grace is also still missing QuickBooks and Causal, and Marcus is missing GitHub and Jira
- Samir Cole's offer is still pending, so Day 1 is not confirmed
- Naomi Frost and Owen Blake come through the crosswalk at medium confidence and are marked for a title / level review
- Program-level notes call out the PTO policy change (unlimited → accrued) and the fact that Harbor did not offer vision

The report also rolls up the tool migrations (BambooHR → Rippling, GitLab → GitHub, HubSpot → Salesforce, Expensify → Navan) so IT and People can see the work once, not only per person.
