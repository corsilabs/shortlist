"""Discovery: polling public job boards for postings (M2).

Greenhouse, Lever and Ashby publish each company's open roles as public JSON
(D20). This package turns one board's payload into postings, fetches politely
with conditional requests, and works out what is new, edited or closed. It
holds no database or AWS code; the M2 Lambda wraps it.
"""
