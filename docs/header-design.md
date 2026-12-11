# Header design for slice BV-HDR1: language button, Settings button and where the country switch lives (2026-12-11)

Owner standing rule (2026-12-10): a large reputable humanitarian site is the model. Owner request (2026-12-11): a flag icon for language, beside a settings icon, top right; the Israel and USA transition in Settings and on the map.

Method and limit: plain public page reads on 2026-12-11 (no account, no form). The reader returns page text, not pictures or style sheets, so what an icon looks like, where a control sits at 375 px and the breakpoints are NOT confirmed from these reads and are marked "not determinable". Phone against wide screen differences were not measured on the leaders.

## What each leader does

| Leader | Language | Country or region | Settings | Flags | Source |
|---|---|---|---|---|---|
| ICRC | "Choose your language" list in the header and again in the phone menu; each language by its own name (English, Francais, Espanol, 中文, العربية, Русский, Deutsch) | none in the header; "ICRC Websites" is a site index link | none in the header; "Privacy Settings" only in the footer | none seen | https://www.icrc.org/en |
| MSF international | "Choose language" dropdown showing the name and the code ("English", "en"); the list holds English and Arabic by own name | a separate "MSF websites" control listing national sites (for example Brazil, USA) | none; header holds Search and Donate | none seen | https://www.msf.org/ |
| Doctors Without Borders USA | no language control in the page text | none in the header; "Offices Around the World" in the footer | none; header holds Search, Donate, Menu | none seen | https://www.doctorswithoutborders.org |
| World Central Kitchen | "English" and "Espanol" text list (in the footer part of the page text) | none | "Cookie Settings" only in the footer | none seen | https://www.wck.org |
| Amnesty International | a first-visit prompt "Which language would you like to use this site in?" plus a header "English" entry with a submenu; native names, including Chinese in two scripts | none as a selector; "Countries" is a navigation link to a page | none in the header | none seen | https://www.amnesty.org/en/ |

Reading across the five (all read on 2026-12-11): language is always a short control named in words, each language in its own script; no leader uses a flag; only MSF has both a language control and a country control and it keeps them as two separate controls; none puts a settings button beside the language control (settings are cookie or privacy links in the footer).

## What the accessibility and internationalization sources say about flags

Statement: a flag stands for a country, not a language; the guidance is to name each language in its own language and to use a flag only where a country is truly meant (for example a regional shop).

Sources that agree (4, so not ESTIMATED):
- W3C internationalization authoring technique (older working draft): flags represent countries, not languages (several countries share a language, many have more than one); name each language in its own language. Reached through the search summary, not read in full: https://www.w3.org/2007/Talks/1015-ishida-iuc31/slides/Slide0320.html
- W3C i18n mailing list, July 2024, noting the W3C Q&A on language links advises against flags: https://lists.w3.org/Archives/Public/public-i18n-archive/2024JulSep/0232.html
- 456 Berea Street, "Indicating language choice: flags, text, both, neither?": https://456bereastreet.com/archive/200604/indicating_language_choice_flags_text_both_neither
- Third and Grove, "Should you use flags for your country language selector menu": https://www.thirdandgrove.com/insights/should-you-use-flags-for-your-country-language-selector-menu/
- Also agreeing: https://simplelocalize.io/blog/posts/flags-as-language-in-language-selector/ and https://specification.website/spec/i18n/language-switcher.md

Counterpoint (a proposal, not adopted guidance): a 2024 GitHub issue in the W3C i18n-drafts repository asks for a language flags standard. Note: the direct W3C Q&A pages (qa-flags, qa-navigation-select-language) answered 404 on 2026-12-11; the W3C wording above comes through the sources listed, so verify the current W3C page before quoting it to a client.

Plain conclusion: the leaders and the accessibility sources do not use flags as language symbols. The owner asked for flags and decided on 2026-12-11, in the owner's words, "One per language". The build keeps that, with safeguards: a flag is never the only cue (the language code and a text accessible name always stay; the menu shows each language's own name beside its flag); only English (United States flag) and Hebrew (Israel flag) have a flag, because only those languages are live; any language with no entry shows the globe icon and its code, never a guess (a language spoken in many countries has no single flag, and that choice is the owner's). The flag does not change with the country site. The table is `apps/core/flags.py`.

## What we took
- Language names in their own script, languages only in the language menu (all five leaders).
- The short code beside the control, as MSF shows it ("en"): the code is the non-flag cue.
- Language and country as two separate controls (MSF): the country choice is no longer inside the language menu.
- Settings as its own control, not mixed into language (no leader mixes them).
- A native-script list that never sorts by country (ICRC, Amnesty).

## What we did not take and why
- No leader's lack of any header control for the country: the owner asked on 2026-12-11 that the other country show only on the map at the bottom of Settings (BV-CTRY1, which replaced the first placement in Settings and above the map rows), and the map-door design (docs/map-door-design.md) keeps a way between the two sites.
- A flag for every language: the owner chose it on 2026-12-11 (see the conclusion), with the safeguards above.
- Footer-only settings (WCK, ICRC): the owner asked for a settings icon in the header.
- A first-visit language prompt (Amnesty): it is a modal; the project avoids modals before content.
- Script-driven dropdowns (MSF): our menus are native popovers with no script.

## Build rules that follow
- Two buttons, each at least 44 by 44 CSS px, visible focus ring, accessible name; logical properties only so Hebrew mirrors them.
- The flag drawings are ours (plain geometry, no outside host, no licence issue); the table of which language shows which flag is one place (`apps/core/flags.py`).
- Country links: Settings and the map use the existing market switch; on a one-country site they link to the other country's own host (the project's map-door way).
