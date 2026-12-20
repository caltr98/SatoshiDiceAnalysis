"""Exact checks for transaction allocations and global net ratios."""
from fractions import Fraction
from itertools import product


def possibilities(total, payout, category, fee):
    for amount in range(min(payout,category)+1):
        for charged in range(min(payout-amount,fee)+1):
            other = payout-amount-charged
            if other <= total-category-fee:
                yield amount,other


def extrema(total, payout, category, fee):
    low = max(0,payout-total+category),min(payout,total-fee-category)
    high = min(payout,category),max(0,payout-category-fee)
    return low, high


def ratio(a,b):
    num = a[0]+b[0]
    return Fraction(num,num+a[1]+b[1])


for total in range(1,9):
    for payout in range(1,total+1):
        for category in range(total+1):
            for fee in range(total-category+1):
                low,high = extrema(total,payout,category,fee)
                options = list(possibilities(total,payout,category,fee))
                assert low in options and high in options
                assert all(low[0]<=x<=high[0] and high[1]<=y<=low[1] for x,y in options)
# Every pair here includes nonzero net outputs, with some categories absent.
cases = [(4,2,2,1),(3,2,0,1),(3,2,3,0),(3,3,1,1),(5,4,0,0)]
for a,b in product(cases,repeat=2):
    ratios = [ratio(x,y) for x,y in product(possibilities(*a),possibilities(*b))]
    assert min(ratios)==ratio(extrema(*a)[0],extrema(*b)[0])
    assert max(ratios)==ratio(extrema(*a)[1],extrema(*b)[1])
print("Integer allocations and paired net shares PASS")
