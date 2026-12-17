# Variant C working files (not shipped, not referenced by any page)

Held on 17 Dec 2026 at the user's instruction: he said no to the reading that put the
site name inside the small avatar square, and Main is getting a voice note or a picture
of the shape he wants. Variant A is the live mark.

What is here:
- channel-mark.png, the orange magnifier taken out of assets/channel-avatar.jpg as RGBA,
  cut to its bounding box (100x100 from a 200x200 source), anti-aliased alpha.
- colours sampled from the avatar: navy #0A101C, orange #FAC13E (brightest pixel;
  the mark's average body colour is nearer #FDA50D).

Layout I had prepared for a square tile of side S, nothing built yet:
- tile: rounded rect S x S, rx 0.26S, fill #0A101C
- mark: width 0.46S, centred, top edge at 0.085S
- name: Inter 800 outlines, white, two lines "FreePlan" / "Lab", font size about
  0.148S, first baseline at 0.59S plus the cap height, second line one cap plus 0.30 of
  the font size below it
- at the real header sizes this gives a 4.4px name at 30px and a 5.0px name at 34px,
  which is the legibility question the user would have to answer with his eyes
