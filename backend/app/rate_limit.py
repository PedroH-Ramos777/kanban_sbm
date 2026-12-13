"""
================================================================================
rate_limit.py — Limitador de Requisições (SlowAPI)
================================================================================
Protege endpoints sensíveis (como `/api/auth/login`) contra força bruta.
================================================================================
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
