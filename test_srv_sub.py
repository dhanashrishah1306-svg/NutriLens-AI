import sys
sys.path.insert(0, 'nutrilense/backend')
from nutrilense import nip_parser

low = 'serving size "per 100g _ sorda"='
m100 = nip_parser._HEADER_100.search(low)
m_srv = nip_parser._HEADER_SERVE.search(low)
print("m100:", m100)
print("m_srv:", m_srv)
if m_srv:
    sub = low[max(0, m_srv.start() - 10):m_srv.end() + 10]
    print("sub around m_srv:", repr(sub))
    print("is 'serving size' in sub:", "serving size" in sub)
