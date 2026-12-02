# Site audit of 2026-12-02 (live bettervolunteer.org, release d7bc7b80bc; fixes branch from main 39aed42a)

Method: two read-only reviews of the live public site (visitor experience and content at 375 and 1280 px; technical checks with about 120 ordinary GET requests), then a check of the key claims in this session. Nothing was submitted, joined or logged in. Measured values are given where they exist; "unknown" means not measured.

## Overall rating: 5.9 out of 10

Weighting: what a visitor sees and believes (clarity, path, trust, content, design, mobile, copy) counts 60%; engineering quality (speed, security, search, accessibility, robustness) counts 40%. The engineering is well above average; the visitor experience is not, and a visitor rates the site by the second group.

| Area | Score | Why |
|---|---|---|
| Clarity of the offer | 4 | The h1 is a slogan; verified hours, levels and rewards appear only in the third "How it works" card. |
| Path to action | 4 | Three equal doors plus "Request an invitation" twice and "Log in" twice; no single primary action. |
| Trust | 3 | No About, Contact or Terms (all 404); the footer names no one; the Impact page says the organisation is not yet registered. |
| Content and empty states | 3 | Find shows 0 opportunities under a full filter panel; Impact is six "Fewer than 10"; Jobs shows 0 openings. |
| Visual design | 6 | Clean, consistent, good hero; text-heavy below the fold; the levels ladder (the most distinctive idea) is not on the home page. |
| Mobile (375 px) | 7 | No horizontal overflow (measured scrollWidth 375); tap targets not measured. |
| Copy | 5.5 | Mostly plain, but announcement headings, internal phrasing and three names for one page (Explore, Find volunteering, Volunteer opportunities). |
| Performance | 8 | Time to first byte about 270 ms; HTML 3.3 KB gzip; immutable hashed assets; hero with srcset and preload. No AVIF or WebP; 11 render-blocking stylesheets; /en/find/ at 610 ms. |
| Security | 8.5 | Strict CSP without unsafe-inline, HSTS one year, nosniff, frame DENY, COOP, Secure cookies. No security.txt, no CSP reporting. |
| Search | 6.5 | Unique titles, canonical links, valid sitemap (14 URLs, all 200), Open Graph card. No structured data; home description 52 characters. |
| Accessibility (HTML) | 8 | One h1 per page, ordered headings, skip link, landmarks, labelled inputs, alt on every image, focus-visible outline. Contrast not measured. |
| Robustness | 8 | All 44 internal links resolve; real 404 page. One avoidable redirect in the navigation (Calendar, 301). |

## Weaknesses, most serious first

1. **The offer is hidden.** "Amplify Your Altruism" (kept: brand rule) and "Volunteer near you. Get thanked by local businesses." never say *how*: verified hours, 20 levels, rewards. A first-time visitor cannot state the product after five seconds.
2. **The largest number on the home page is not about Better Volunteer.** "1,477,678, listed from the official registers", then "Better Volunteer has not checked these entries". It sits above "How it works" and reads as scale, then disclaims itself.
3. **No one stands behind the site.** About, Contact, Terms and FAQ all answer 404; the footer says "Made for volunteers everywhere." with only a Privacy link. The site asks for email and business details.
4. **Empty rooms on the main paths.** /en/find/ shows a filter panel of zero counts and "No opportunities are listed yet"; /en/impact/ shows six "Fewer than 10" and a Donate section that cannot take donations; /en/jobs/ shows 0 openings and sits in the main navigation.
5. **Competing calls to action.** Header: Log in plus Request an invitation; hero: three doors; band: Request an invitation plus Log in again. The home page also sends volunteers away ("Want to volunteer now? See other places to look") above the product explanation, in a left-aligned pill on a centred page.
6. **The closing heading is an announcement, not an invitation.** "Opening in Israel and the United States" appears on home, nonprofits and businesses alike, and never says that joining is by invitation or why.
7. **The log-in page promises open sign-up.** "New here? Join Better Volunteer" while joining is invite-only.
8. **Naming drift.** Explore (header), Find volunteering (page), Volunteer opportunities (footer); For businesses (navigation) versus Founding partners (/en/plans/, a near-duplicate page).
9. **Technical gaps.** No JSON-LD; short meta descriptions (home 52 characters); /favicon.ico and /.well-known/security.txt answer 404; Calendar in the navigation costs a 301; no AVIF or WebP hero; 11 stylesheets per page.

## Not defects (intended; leave as they are)
- The footer version line and the update banner: the owner's rule that every install shows its version and updates.
- "Fewer than 10": the privacy floor. A replacement must never derive or show a number below it.
- "Better Volunteer has not checked these entries", the "Sample screens ... made up" label and the tax wording: deliberate disclaimers. They may move; they are not reworded or removed.
- The h1 "Amplify Your Altruism" and the crowd hero: brand rule.
- HSTS without preload: a recorded decision in `config/settings/prod.py`.

## Suggestions
- Lead with the mechanism under the slogan; put "How it works" before the register total; show the 20-level fruit ladder on the home page.
- One primary action per page: "Request an invitation" for visitors, with "Log in" demoted to the header link only.
- Per-audience closing headings that say joining is by invitation.
- When Find has no opportunities, hide the filters and lead with "Tell me when one appears".
- When every Impact total is under the floor, show one "We are just getting started" line instead of six floor labels; hide Donate while it is OFF.
- Keep Jobs out of the main navigation until it has openings.
- Publish About, Contact and Terms (content from the owner), security.txt with a real contact, Organization and WebSite JSON-LD, longer descriptions, an AVIF hero, and fewer stylesheets.

## Fixed in the pull request of this audit (feat/site-audit-fixes)
- Weakness 1: a line under the tagline names the mechanism ("Every verified hour moves you up 20 levels and unlocks rewards from businesses near you."); the home description is now 166 characters (was 52).
- Weakness 2: "How it works" comes before the register total.
- Weakness 4: Find with nothing listed in the visitor's country hides the filter panel and leads with the next steps; Impact shows one "just starting" line (and hides the partner counts) while every total is under the floor, and the Donate section is absent while its switch is OFF. The floor is unchanged: no number under 10 is printed in either state (tested by a sweep that crosses the floor).
- Weakness 5: the "other places to look" link sits centred under How it works.
- Weakness 6: closing headings that invite ("Be among the first volunteers", "Bring your nonprofit in early", "Become one of the first local partners") and one sentence on joining by invitation on the home page.
- Weakness 7: the log-in page offers "Request an invitation" while joining is by invitation.
- Weakness 9 (part): /favicon.ico is sent on to the logo; site-wide Organization and WebSite JSON-LD is built OFF behind `data/seo.json` `structured_data` (row in `docs/SWITCHES.md`).

Not fixed here: weakness 3 (owner content), weakness 8 (naming), Jobs content (owner: "we need to get this all populated"), security.txt, the Calendar redirect, AVIF and the stylesheet count.

## Owner actions (not done by a session)
- About, Contact, Terms: `data/about.json` needs a mission line, a named person and an address (legal item 42).
- security.txt: a public contact address.
- Jobs in the navigation and the Donate block while OFF: owner decisions (Jobs is ON by the decision of 2026-11-14).
- Site-wide structured data: whether it falls under the caution of legal item 137.
