"""Deliberately fictional inputs; never load or publish application/user data."""
from datetime import date, timedelta


def synthetic_ratings():
    return [dict(date=(date(2001, 1, 8)+timedelta(days=i)).isoformat(), stress=4+i,
                 energy=7-i, mood=6-i, burnout=3+i, sleep=8-i,
                 time_spent=2.+i, break_day=False) for i in range(3)]
