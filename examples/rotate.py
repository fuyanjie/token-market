"""Round-robin public shops, for invoice stress testing."""
from itertools import count

turn = count()

def choose(view):
    return 'D9'

def shop(view):
    offers = sorted(view['offers'], key=lambda offer: offer['shop'])
    return offers[next(turn) % len(offers)]['shop']
