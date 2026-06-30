"""Block markers in a fact description.

A description is a list of *blocks*. Only a block's first line is marked:

  ``*``  -> a new block
  ``..`` -> a continued block (carried over from a previous fact)

Interior lines -- extension paragraphs, ``-``/bullet lists, scope headers --
carry no marker and belong to the block above them. A description with no
marker is a single implicit block whose first line is its first non-blank line.
Blank lines never open or close a block.

``mark_blocks_continued`` rewrites every block's first line to the continued
marker; it is an in-place line transform so interior lines and blank lines come
back byte-identical (round-tripping through a parser would lose blank lines and
normalize whitespace). stdlib only.
"""

_CONT = ".."


def _is_cont_marker(stripped):
    """True for the continued marker `..` (incl. `..text`), but not `...` ellipsis.

    The design allows a space-less `..Pimcore`, so we accept any `..` prefix
    except `...`, which is an ordinary interior line (ellipsis / "see above").
    """
    return stripped.startswith("..") and not stripped.startswith("...")


def _continued_first_line(line):
    """Rewrite one block-opening line to the continued (``..``) marker.

    Leading indentation is preserved; an existing ``*`` or ``..`` marker is
    replaced; an unmarked (implicit) opener gains the marker.
    """
    indent = line[:len(line) - len(line.lstrip())]
    text = line.lstrip()
    if _is_cont_marker(text):
        text = text[2:].lstrip()
    elif text.startswith("*"):
        text = text[1:].lstrip()
    return indent + _CONT + (" " + text if text else "")


def mark_blocks_continued(description):
    """Return ``description`` with every block's first line marked continued.

    Bullets, scope headers, extension lines and blank lines are left untouched.
    Idempotent. Returns falsy input (``""``/``None``) unchanged.
    """
    if not description:
        return description
    out = []
    block_open = False
    for line in description.split("\n"):
        if not line.strip():
            out.append(line)  # blank line: verbatim, does not change block state
            continue
        stripped = line.lstrip()
        if stripped.startswith("*") or _is_cont_marker(stripped):
            out.append(_continued_first_line(line))  # explicit opener
            block_open = True
        elif not block_open:
            out.append(_continued_first_line(line))  # implicit first opener
            block_open = True
        else:
            out.append(line)  # interior line: verbatim
    return "\n".join(out)


def should_mark_continued(source_day, clone_day):
    """Same-day policy gate: mark continued only when source and clone share a day.

    Across a day boundary a fresh day starts new blocks, so a clone of a
    previous day's fact is left unmarked.
    """
    return source_day == clone_day
