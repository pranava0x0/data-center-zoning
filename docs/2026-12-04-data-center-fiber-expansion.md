# Data center fiber and telecom provisions · December 4, 2026

This pass adds data-center-specific fiber and telecom provisions outside Virginia. The telecom collection previously held 6 data-center-specific requirements (VA 3, TX 2, OR 1). It now holds 30 across 20 states (21 published, 9 held). General street-opening, franchise and ROW permit rules for the new authorities were **not** reviewed; coverage rows for them say so.

## What was added (24 rows)

| Kind | Published | Held | Places |
|---|---|---|---|
| State tax provisions naming fiber, cabling, conduit or network equipment | 12 | 0 | IL, MN (2), IA, KS, MO, MI, LA, KY, NC, NV, ID |
| Adopted local ordinances | 5 | 0 | Habersham County GA, Summit Township PA, Susquehanna County PA, St. Louis MO, Nephi UT |
| Local drafts or unconfirmed texts | 0 | 7 | Franklin County IN (3), Posey County IN, South Fulton GA, Birmingham AL, Page AZ |

**Read these carefully.** The tax provisions define which equipment qualifies for an exemption or abatement; none grants a franchise, easement or right to work in a public right-of-way. Kansas and Louisiana are the strongest: both cover conduit and fiber cabling that connects distributed data center locations, including runs outside the building. Minnesota treats buildings "connected to each other by fiber" as one large-scale data center. Most local hits are permissive (fiber optic buildings as an accessory use; fiber as a listed site improvement) rather than mandates. The only local requirements that make a data center document or route fiber are drafts (Franklin County trunk-line access and no open-cut road crossings; Posey County telecom-operator consultation; South Fulton capacity certification), and they are held.

## Method

Three regional research passes (South/Mid-Atlantic, Midwest/Plains, West/Texas) searched official sources, plus a scan of ordinance text already in the evidence cache. Every row was archived with `telecom_fetch.py`, and each quote is checked against the committed extracted text by the collector. The scope check now treats "data storage center" (Missouri's statutory term) as a data center term.

## Not added, and why

- Medina MN City Code 833 (applicant must show fiber/internet capacity): the city server returned HTTP 403.
- South Carolina Code 12-36-2120 and S.867 (fiber connectivity in a state site assessment), and Upper Allen Township PA's draft: robots.txt disallows retrieval.
- Arizona A.R.S. 41-1519 (cabling, trays and conduit): the site's crawl delay (120 s) exceeds the fetcher's limit.
- Wyoming 39-15-101: uses "data processing services center", not data center.
- Tennessee revenue form (2017), Alabama SB265 substitute and Georgia HB 276: weak wording or enactment unconfirmed.

No adopted local ordinance found in these passes *requires* a data center to install underground fiber, build conduit or obtain a telecom ROW permit. That is a finding about the searched sources, not a national negative.
- Texas Tax Code § 151.359 (network connectivity equipment): only the 2013 enrolled bill could be retrieved (the statutes site is a JavaScript application), and the section has been amended since.
