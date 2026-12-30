#!/usr/bin/env python3
"""Strip comments and collapse whitespace in a stylesheet, without touching a single value.

Nothing is merged and nothing is reordered: the cascade stays byte-for-byte the same rule order, so
the page looks identical. Strings, url() contents and calc() spacing are left alone.

Run: python3 _build/minify_css.py assets/style.css assets/design-v2.css assets/design-preview.css
"""
import re
import sys


def minify(css):
    out = []
    i, n = 0, len(css)
    while i < n:
        c = css[i]
        if c in "\"'":
            j = i + 1
            while j < n:
                if css[j] == "\\":
                    j += 2
                    continue
                if css[j] == c:
                    j += 1
                    break
                j += 1
            out.append(css[i:j])
            i = j
            continue
        if css.startswith("/*", i):
            j = css.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in " \t\r\n":
            j = i
            while j < n and css[j] in " \t\r\n":
                j += 1
            # a run of whitespace becomes one space, and only disappears next to punctuation that
            # cannot be a token separator. Collapsing "header.site .wrap" to "header.site.wrap"
            # would change which element the rule matches, so the space stays unless the brace,
            # semicolon or comma on one side already ends the token.
            prev = out[-1][-1] if out and out[-1] else ""
            nxt = css[j] if j < n else ""
            if prev in "{};," or nxt in "{};,":
                pass
            elif prev or nxt:
                out.append(" ")
            i = j
            continue
        out.append(c)
        i += 1
    text = "".join(out)
    return re.sub(r";}", "}", text).strip() + "\n"


if __name__ == "__main__":
    for path in sys.argv[1:]:
        src = open(path, encoding="utf-8").read()
        small = minify(src)
        open(path, "w", encoding="utf-8").write(small)
        print("%-32s %6.1fKB -> %6.1fKB" % (path, len(src) / 1024, len(small) / 1024))
