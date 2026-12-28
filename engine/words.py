"""Understanding what somebody types in the kitchen: "3 uien", "500 g gehakt", "cherrytomaatjes", "brocoli"."""
import difflib
import re

from .matching import key

AMOUNT = re.compile(r'''^\s*(?:(?:\d+(?:[.,/]\d+)?\s*[½¼¾]?|[½¼¾]|half|halve|een|a|an|wat|some|few|paar)\s+|\d+(?=\s*[a-z]))*
                        (?:(?:g|gr|gram|grams|kg|kilo|ml|cl|dl|l|liter|litre|el|tl|x|stuks?|pak(?:jes?|ken)?|zak(?:jes?|ken)?|blik(?:jes?|ken)?|pot(?:jes?|ten)?|fles(?:jes?|sen)?|bos(?:jes?)?|teen|tenen|pack(?:s|et)?|cans?|tins?|jars?|bottles?|bunch|bags?|bakjes?|dozen|doos|doosjes?|kuipjes?|netjes?|kroppen|krop|schaaltjes?)\b\s*)?(?:of\s+|a\s+|an\s+|een\s+)?''', re.I | re.X)

BEHIND = re.compile(r'(?i)\s*\(.*?\)|\s+(?:x\s*)?\d+(?:[.,]\d+)?\s*(?:g|gr|gram|kg|kilo|ml|cl|dl|l|liter|x|stuks?)?\s*$')             # "kipfilet 400g", "melk 1L", "kaas (200 g)"
SHOP = re.compile(r'(?i)^\s*(?:ah|albert heijn|jumbo|lidl|aldi|plus|dirk|ekoplaza)\s+(?:biologische?\s+|terra\s+)?')      # the shop's own brand
DETAIL = re.compile(r'(?i)\b(?:volkoren|magere|halfvolle|volle|diepvries|bevroren|biologische?|verse?|gesneden|restjes?|rest|restant|rauwe|geraspte|kruimige|vastkokende|jong belegen|extra belegen|grote|kleine|rijpe|gekookte|gewone|frozen|leftover|fresh|organic)\b')      # only when the whole name is not known


FROZEN = re.compile(r'(?i)\b(?:diepvries|bevroren|ingevroren|frozen|(?:uit de |in de )?vriezer)\b')


def pieces(text):
    """What somebody typed or pasted, cut at commas and new lines. Not at the comma of "1,5 liter melk"."""
    return [p.strip() for p in re.split(r'(?<!\d),|,(?!\d)|[\n;]', text) if p.strip()]


def singles(word):
    """What a Dutch plural or small form can come from: uien -> ui, tomaatjes -> tomaat, boontjes -> boon"""
    out = [word]
    for end in ("'s", 'tjes', 'pjes', 'jes', 'etjes', 'tje', 'pje', 'je', 'eren', 'en', 'n', 's'):
        if word.endswith(end) and len(word) > len(end) + 1 and not (end in ('tjes', 'tje') and word.endswith('s' + end)) and not (end in ('pjes', 'pje') and not word.endswith('m' + end)):      # restjes comes from rest, not from "res"; reepjes from reep, not from ree (roe deer)
            out.append(word[:-len(end)])
    for w in filter(None, out[:]):
        if re.search(r'([bdfgklmnprst])\1$', w):                                       # kippen -> kip
            out.append(w[:-1])
        if w[-1] in 'vz':                                                              # druiv -> druif
            out.append(w[:-1] + {'v': 'f', 'z': 's'}[w[-1]])
        if m := re.fullmatch(r'(.*[^aeiou])([aeou])([bdfgklmnprstvz])', w):            # tomat -> tomaat, dijv -> dijf
            out.append(m[1] + m[2] * 2 + {'v': 'f', 'z': 's'}.get(m[3], m[3]))
    return list(dict.fromkeys(out))


class Words:
    def __init__(self, k):
        self.k = k
        self.every = sorted({n for n, _ in k.aliases})

    def _known(self, name):
        return self.k.aliases.get((name, 'nl')) or self.k.aliases.get((name, 'en'))

    def find(self, text):
        """-> the ingredient, or None"""
        if text in self.k.names and (key(text), 'nl') not in self.k.aliases:             # paprika: the vegetable in Dutch, the powder in English
            return text
        plain = AMOUNT.sub('', SHOP.sub('', BEHIND.sub('', text)), count=1)
        for t in dict.fromkeys((text, plain, DETAIL.sub('', plain).strip())):
            hit = self._known(key(t))
            if hit:
                return hit
            *before, last = t.lower().split() or ['']
            for w in singles(last):
                hit = self._known(key(' '.join([*before, w])))
                if hit:
                    return hit
        return None

    def guess(self, text):
        """'brocoli' -> 'broccoli': only to ask, never to fill in by itself"""
        near = difflib.get_close_matches(key(AMOUNT.sub('', text, count=1)), self.every, 1, .8)
        return self.k.names[self._known(near[0])] if near else None
