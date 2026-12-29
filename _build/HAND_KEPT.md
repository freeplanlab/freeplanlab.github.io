# Pages the build does not regenerate

These seven tool pages are kept by hand. `_build/render.py` leaves them alone: either the page is
longer than the one its record would produce (it keeps the longer page and says so), or the record
carries `existing_page`, which means the build only injects blocks into the page. A record change for
one of these does **not** reach the page by itself, so every one of them has to be checked by hand
whenever its record moves. `python3 _build/check_hand_kept.py` does that check and fails on a date
mismatch.

| page | why it is kept by hand |
| --- | --- |
| `tools/runway.html` | Longer than its generated page. Carries the 29 December re-read and the video note that names the 3 January comparison episode, which the generator cannot express. |
| `tools/murf.html` | Longer than its generated page; its own copy of the free-plan facts. |
| `tools/lovable.html` | Longer than its generated page; its own copy of the free-plan facts. |
| `tools/grammarly.html` | Longer than its generated page; the record also marks it `existing_page`. |
| `tools/veed.html` | Record marks it `existing_page`, so the build only injects blocks. Its commercial line was added by hand on 29 December, and the page now also sits in the longer-than-generated set. |
| `tools/flux.html` | Longer than its generated page. Its commercial box was written by hand on 29 December. |
| `tools/synthesia.html` | Longer than its generated page. It states the ad restriction as a free-plan fact; the record's longer commercial clause is deliberately not printed (Main, 29 December). |

When a record for one of these moves, read the record, open the page, and change the page by hand in
the same pass. Then run the check again.
