# Home copy and design (BV-HOME2): the brief for the next slice, with the 2018 wording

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

## Draft (English; the owner reads it on the screen before it merges)
- Headline: Amplify Your Altruism. Under it: "A network of volunteers, nonprofits and businesses building stronger communities."
- Doors: "Get told when days open near you." / "Reach more volunteers and confirm their hours." / "Thank the volunteers in your neighborhood."
- A New Way To Volunteer: "Get more out of volunteering. Your verified hours carry you up 20 levels, and local businesses thank you for showing up." / "Reach more volunteers. Post your days, and we confirm who came." / "Do more for your community. Thank the volunteers near you and be known as a neighbor who gives back."
- How it works: Volunteer, Get verified, Level up. Last block: "Join the revolution. Request an invitation."

## Faults seen on the page (375 and 1280 px, 2026-12-17)
1. The crowd is almost hidden by the dark layer over it.
2. The mascot is only the 40 px logo in the header. Place it with `{% load mascot %}{% mascot "wave" %}` beside "A New Way To Volunteer" and list the template in `apps/mascot/tests/test_replaceable.py`.
3. The country map is the largest block: make it smaller, or leave it at the foot.
4. "opens by invitation in United States" lacks "the": a whole sentence for each country, never a name dropped into one.
5. The thank-you idea comes four times. The search offers days while the Volunteers door says none are open yet.

## How to build it
- Stack on the local branch `feat/hero-parallax` (commit f30b4bb7, layered crowd with scroll movement): it changes `home.html`, `home.css` and `test_home.py`, has no pull request, and must not be lost.
- Nonprofit and business pages get the same voice in the same slice or the next one.
- Every changed string is translated into the nine languages in the same pull request: they are all in the menu now.
- Done: the owner has read the English on a screenshot; 375 and 1280 px, light and dark, en, he and de; 0 small taps, 0 contrast faults, 0 sideways px; guards green.
