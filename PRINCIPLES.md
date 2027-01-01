# Principles
Checked: 2026-12-31

One page for the next person who changes this site, and for anyone asked to explain it.

## Product principles
- It shows what was built and found, with a way to check it: a source, a program to run, or an entry in the OEIS.
- What did not work stands beside what did: predictions that failed, matches that were level, proofs that would not close. The
  home page has a section for it, and every line there says what came next.
- A result counts as accepted only when somebody else has published it. A count from outside carries the day on which it
  was read.
- No trackers, no cookies, no JavaScript on the pages of the menu. The letters come from this site, not from a font
  service.
- Left out on purpose: a visitor counter, a contact form, and a news page that would need somebody to keep it alive.

## Design principles
- The pages are plain HTML and one style sheet, `style.css`. There is no build step between the file and the visitor.
- The strongest evidence comes first: the certificate and four facts open the home page, before any screenshot.
- A drawing is the evidence itself. The coloured strip on the front page is the published certificate, and
  `tools/verify_certificate.py` reads it out of the page.
- The map of the flood hour is drawn from the readings by `tools/extract_flood_hour.py`, and a test holds it to them.
- A figure from a study is not typed. It is marked in the page and compared with a copy of the study's own output,
  `tests/quoted.py`.
- A table that has a source is written by a program, which stops when its two sources disagree,
  `tools/build_vdw_page.py`.
- A write-up about security says how a level was solved, never its password, `tools/build_security_page.py`.

## Threat model
Worth protecting: that every sentence is true on the day it is read, because the site speaks for its author. Then the
visitor, who was told that nobody watches. Then the author: a page or a file should say no more than was meant. Left out
on purpose: what GitHub sees, which serves the site and learns the address of every visitor.

| What could go wrong | What stops it | Proof |
| :-- | :-- | :-- |
| The coloured strip does not prove what the text beside it claims | A program reads the strip from the page on every push and looks for evenly spaced cells of one colour. One cell in another colour turned it red | `.github/workflows/ci.yml::python3 tools/verify_certificate.py`, `tests/test_verify_certificate.py::test_navy_three_term_progression_is_rejected` |
| A result in a note is not the one the study found | Marked figures are compared with the study's output, and a percentage typed by hand is refused. 93 % for 91 % turned the test red | `tests/test_injection_note.py::test_every_quoted_figure_matches_the_study`, `tests/test_injection_note.py::test_no_percentage_is_typed_by_hand` |
| The table of van der Waerden numbers says something else than the OEIS or our own list of values | The program that writes the table compares the two, value by value, and stops when they differ. Without that rule the test turned red | `tests/test_build_vdw_page.py::test_value_disagreement_is_refused`, `tests/test_build_vdw_page.py::test_missing_certificate_is_refused` |
| A security write-up gives away the password of a level | The page is not written when a line looks like a password, a key or a long secret. Without that rule the test turned red. A password in the middle of a sentence is not noticed | `tests/test_build_security_page.py::test_password`, `tests/test_build_security_page.py::test_long_token` |
| The same count says two things in two places: the OEIS terms at the top of the page, in the list under it and in the project notes, or the merged pull requests and their links | The places are compared, and the list has to add up to the count. 208 for 207 in any one place turned it red | `tests/test_counts_agree.py::test_the_list_adds_up_to_the_count`, `tests/test_counts_agree.py::test_the_top_of_the_page_and_the_notes_repeat_it`, `tests/test_counts_agree.py::test_the_projects_add_up_to_the_count` |
| A number that was typed is not true any more, or never was, in every place at once. Two counts of tests that named no day had grown old unseen; they were taken out on 25 Dec 2026 | Every Wednesday, and for every pull request that changes the home page or the vdW reference, the OEIS count, the very terms that the home page names for 14 of the 21 sequences, all 93 values of the vdW tables, the merged pull requests and their author, and the links that lead outside are compared with the OEIS's own export, GitHub and the servers themselves. A server that does not answer in three tries turns it red as well. The counts that stand beside the terms are held to them by a test. Not read: addresses that a server closes to programs (`robots.txt`, also behind a redirect; the log counts them), a page that answers with another error than "not found" (the log names it), which of the seven bishop sequences a term stands in, a new sequence that the list in the tool lacks, counts written as words, and the few other numbers that name their day | `.github/workflows/still-true.yml`, `tests/test_check_live.py::test_another_value_and_a_new_one_in_the_vdw_table`, `tests/test_check_live.py::test_a_term_in_the_wrong_sequence_although_the_total_is_right`, `tests/test_check_live.py::test_nobody_answers`, `tests/test_counts_agree.py::test_a_count_beside_terms_is_the_number_of_these_terms` |
| A page loads a letter, a picture or a script from another server, which then learns who visits | Every file that the HTML or the CSS of a page names for loading has to be in this repository. A picture, a style sheet and a script from outside, put in as trials, each turned it red. What a script loads is not seen; the pages of the menu have none | `tests/test_only_own_files.py::test_every_file_a_page_loads_is_in_this_repository` |
| A picture carries hidden notes, such as the place and time where it was taken, or a link leads nowhere | A picture may hold only the parts that are needed to draw it, so a new kind of note is refused too: chunks in a PNG or WebP, elements, attributes and their values in an SVG; every other format is refused whole. What the picture shows is for a person to look at. Every link inside the site has to lead to a page, and to a place that is on it | `tests/test_pictures_and_links.py::test_no_picture_carries_a_note`, `tests/test_pictures_and_links.py::test_a_drawing_may_only_draw`, `tests/test_pictures_and_links.py::test_every_link_inside_the_site_leads_somewhere` |
| A mistake is seen by the tests, but the page is already public, because every push to `main` is published at once | GitHub refuses a commit on `main` whose tests and secret scan have not passed. Nobody is exempt, the author included | The rule `green before public` of this repository: `gh api repos/Leo-Y-Zhang/PersonalWebsite/rules/branches/main` |
