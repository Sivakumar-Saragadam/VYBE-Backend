"""Stops offensive words in text that other people will see."""
import re
import unicodedata
from typing import Annotated

from pydantic import AfterValidator
from pydantic_core import PydanticCustomError


# Whole words only, so names and places that contain one are not blocked.
# Leave out words with an everyday meaning (for example "cock"), names
# (Randi, Kike) and Indian English uses ("dinner cum party", SPIC MACAY).
_BLOCKED_WORDS = frozenset(
    """
    arsehole asshole assholes bastard bastards bitch bitches blowjob blowjobs
    bullshit cocksucker cumshot cunt cunts deepthroat dickhead dildo
    faggot faggots fuck fucked fucker fuckers fuckin fucking fucks gangbang
    handjob jizz milf motherfucker motherfuckers motherfucking
    nigga niggas nigger niggers nude nudes orgy paki pakis porn porno
    pornography pussy retard retarded retards shemale shit
    shits shitty slut sluts tits titties tranny trannies twat wank
    wanker wetback whore whores xxx
    bhenchod behenchod bhosdike bhosadike chutiya chutiye gaandu gandu harami
    haramkhor lauda lavda madarchod maderchod
    dengu lanja lanjakodaka modda puku
    """.split()
)

_LOOKALIKES = str.maketrans("013457@$!", "oieastasi")
_WORD = re.compile(r"[^\W\d_]+")


def contains_blocked_word(value: str) -> bool:
    decomposed = unicodedata.normalize("NFKD", value.lower())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))

    for text in (plain, plain.translate(_LOOKALIKES)):
        if any(word in _BLOCKED_WORDS for word in _WORD.findall(text)):
            return True

    return False


def _reject_blocked_words(value: str) -> str:
    if contains_blocked_word(value):
        raise PydanticCustomError(
            "offensive_text",
            "Please remove offensive words and try again.",
        )

    return value


PublicText = Annotated[str, AfterValidator(_reject_blocked_words)]
