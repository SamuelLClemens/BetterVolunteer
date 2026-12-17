# Home copy and design (BV-HOME2, built 2026-12-17): the 2018 wording and what the page says now

Owner, 2026-12-17: "the copy is all wrong"; "Amplify Your Altruism", the crowd picture and the mascot and logo stay; take the wording from the first site as the Internet Archive kept it; use the design work already built. A council of five (architect, skeptic, security, cost, user) all chose the same way: keep the 2018 headlines, write the text under them new, plain and true today.

## The 2018 home page, word for word
Source: https://web.archive.org/web/20180809091508/http://bettervolunteer.org/ (2018-08-09). Hebrew: https://web.archive.org/web/20180902174446/http://bettervolunteer.org/homebrew/ (2018-09-02; its line is "טוב למען הטובים").
- "Amplify Your Altruism". Buttons: "Learn more", "Stay in Touch".
- "A Network of Volunteers, Nonprofits & Businesses Empowering Community Service".
- "A New Way To Volunteer": "Volunteers: Earn or Donate Rewards", "Nonprofits: Reach More Volunteers", "Businesses: Increase Customer Acquisition & Retention", "Communities: Stronger Neighborhoods".
- "Better Volunteer is a platform of volunteers, nonprofits, businesses creating stronger communities."
- Volunteers: "Get More Out Of Volunteering". Nonprofits: "Revolutionize Volunteering", "Post events, find more potential volunteers in your area, create more options in volunteering, strengthen communities & much more." Businesses: "Get More Customers By Doing More For The Community".
- "How Better Volunteer Works", "Revolutionize The Way You Volunteer", "Join The Revolution!".

## Not usable today (untrue, or a claim without three sources)
"Earn or Donate Rewards", the 5% discount, 8 hours a year for membership, gift cards, tax incentives, "Increase Customer Acquisition & Retention", "Get More Customers", "is a nonprofit organization" (`docs/ENTITY.md`), and the counts (1,600,000 volunteers, 45,000 nonprofits, 500,000 businesses in Israel). No hour gets a money value (item 554, `apps/profiles/tests/test_no_hour_value.py`).

## What the page says now (the owner read it on two screenshots and approved it, 2026-12-17, last block "Join the revolution")
- Headline: Amplify Your Altruism. Under it: "A network of volunteers, nonprofits and businesses building stronger communities". The place search stands here only when the market has days to find; until then "Tell me when days open near me" and "See how it works".
- A new way to volunteer, with the guide waving: "Better Volunteer brings together the people who give their time, the nonprofits who need them and the businesses next door." Three cards: "Get more out of volunteering", "Reach more volunteers", "Do more for the community".
- How Better Volunteer works: Volunteer, Get verified, Level up. Last block: "Join the revolution", one whole sentence for each country.
- The exact text is in `apps/pages/templates/pages/home.html` and `_how.html`; nine machine translations, native review is slice T2.

## How the page is built
- The crowd is the layered picture first built on `feat/hero-parallax` (`_hero_layer.html`, `hero-depth.css`, `scripts/make_hero_layers.py`). The wash is deep behind the words and light over the crowd (`home.css`).
- The guide: `{% mascot "wave" %}`, listed in `apps/mascot/tests/test_replaceable.py`. The country map is at most 40rem wide.

## Left for the next slice
- Nonprofit and business pages in the same voice (BV-HOME3 in `docs/PLAN.md`).
