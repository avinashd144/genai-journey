"""Text helpers for NHTSA complaint narratives."""


def clean_text(s: str) -> str:
    """Lower-case the text, turn symbols into spaces and collapse repeated spaces.

    >>> clean_text(' The BRAKES failed!! ')
    'the brakes failed'
    """
    chars = []
    for c in s.strip().lower():
        if c.isalnum() or c.isspace():
            chars.append(c)
        else:
            chars.append(' ')
    return ' '.join(''.join(chars).split())