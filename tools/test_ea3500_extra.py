from ea3500_extra import HEADER, PROFILES, compare

rows = [','.join(HEADER)]+[f'{p},{i},{p}-{i},1,0,50,50,10,10' for p in PROFILES for i in range(1,6)]
assert all(x[-1] for x in compare(rows))
worse = rows[:11]+[r.replace(',1,0,50,50,10,10', ',2,1,40,40,9,9') for r in rows[11:]]
assert not any(x[-1] for x in compare(worse))
for invalid in (rows[:-1], rows+[rows[-1]], rows[:-1]+[rows[-1].replace(',50,',',nan,')]):
    try:
        list(compare(invalid))
    except ValueError:
        continue
    raise AssertionError('误收异常样本')
print('PASS: additional performance metrics (synthetic only)')
