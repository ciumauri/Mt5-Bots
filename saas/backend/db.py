"""Cliente Supabase — anon (API com JWT) e service role (worker)."""

from functools import lru_cache

from supabase import Client, create_client

from backend.config import get_settings


@lru_cache
def get_supabase_anon() -> Client:
    s = get_settings()
    if not s.supabase_url or not s.supabase_anon_key:
        raise RuntimeError("SUPABASE_URL e SUPABASE_ANON_KEY obrigatórios")
    return create_client(s.supabase_url, s.supabase_anon_key)


@lru_cache
def get_supabase_admin() -> Client:
    s = get_settings()
    if not s.supabase_url or not s.supabase_service_role_key:
        raise RuntimeError("SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY obrigatórios")
    return create_client(s.supabase_url, s.supabase_service_role_key)
