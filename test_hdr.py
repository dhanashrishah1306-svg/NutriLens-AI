import re

_HEADER_100 = re.compile(r"per\s*100\s*(?:g|ml)?", re.I)
_HEADER_SERVE = re.compile(r"per\s*(?:serve|serving|portion|pack)", re.I)

s1 = 'Serving Size "Per 100g _ Sorda"='
print("s1 _HEADER_100:", _HEADER_100.search(s1))
print("s1 _HEADER_SERVE:", _HEADER_SERVE.search(s1))

s2 = 'PER 1OOml PER SERVE'
print("s2 _HEADER_100:", _HEADER_100.search(s2))
print("s2 _HEADER_SERVE:", _HEADER_SERVE.search(s2))
