import re

# s1 in 0846203004878:
# 'Serving Size "Per 100g _ Sorda"='
# Here 'Sorda' is an OCR misread of '% RDA'!
# '_HEADER_RDA = re.compile(r"%\s*(?:rda|daily|dv|nrv|ri)\b|rda\s*%|%\s*per\s*serv", re.I)'
# And in line 1: 'About 9 servings per pack 3 Bakarwadi (28 g)'

# In s2: 'PER 1OOml PER SERVE' -> OCR read 1OOml with letter O!
_HEADER_100 = re.compile(r"per\s*[1I][0Ool]{2}\s*(?:g|ml)?", re.I)
_HEADER_SERVE = re.compile(r"per\s*(?:serve|serving|portion|pack)", re.I)
_HEADER_RDA = re.compile(r"(?:%\s*(?:rda|daily|dv|nrv|ri|sorda)|rda\s*%|%\s*per\s*serv|sorda)", re.I)

s2 = 'PER 1OOml PER SERVE'
print("s2 _HEADER_100:", _HEADER_100.search(s2))
print("s2 _HEADER_SERVE:", _HEADER_SERVE.search(s2))
