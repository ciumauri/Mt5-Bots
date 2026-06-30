-- SaaS Quant Platform — schema inicial (Supabase PostgreSQL)
-- Rodar via Supabase SQL Editor ou supabase db push

-- ---------------------------------------------------------------------------
-- Planos comerciais
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.planos (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    bots_permitidos TEXT[] NOT NULL DEFAULT '{}',
    risco_max_pct NUMERIC(4, 2) NOT NULL DEFAULT 1.00,
    preco_mensal NUMERIC(10, 2) NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Catálogo de bots (fonte única da frota locked)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.bot_catalog (
    slug TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    profile_name TEXT NOT NULL,
    symbol_default TEXT NOT NULL,
    magic_base INT NOT NULL,
    risk_default_pct NUMERIC(4, 2) NOT NULL DEFAULT 1.00,
    tier_minimo TEXT NOT NULL DEFAULT 'MONITOR',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Perfis de usuário (espelha auth.users)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT UNIQUE NOT NULL,
    status_assinatura TEXT NOT NULL DEFAULT 'inativo'
        CHECK (status_assinatura IN ('ativo', 'inativo', 'atrasado', 'cancelado')),
    plano_id TEXT REFERENCES public.planos(id) ON DELETE SET NULL,
    billing_customer_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Contas MT5 via MetaApi (sem senha)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.contas_mt5 (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    num_conta BIGINT NOT NULL,
    corretora TEXT NOT NULL,
    broker_server TEXT NOT NULL,
    tipo_conta TEXT NOT NULL CHECK (tipo_conta IN ('demo', 'real')),
    metaapi_account_id TEXT UNIQUE,
    metaapi_region TEXT DEFAULT 'new-york',
    connection_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (connection_status IN ('pending', 'connected', 'disconnected', 'error')),
    symbol_map JSONB NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, num_conta)
);

-- ---------------------------------------------------------------------------
-- Configuração de portfólio por conta
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.config_portfolio (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conta_id UUID NOT NULL REFERENCES public.contas_mt5(id) ON DELETE CASCADE,
    bot_slug TEXT NOT NULL REFERENCES public.bot_catalog(slug) ON DELETE CASCADE,
    is_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    risco_custom_pct NUMERIC(4, 2),
    max_drawdown_trava NUMERIC(4, 2) NOT NULL DEFAULT 10.00,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (conta_id, bot_slug)
);

-- ---------------------------------------------------------------------------
-- Trades live (dashboard + governança)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.registro_trades_live (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conta_id UUID NOT NULL REFERENCES public.contas_mt5(id) ON DELETE CASCADE,
    ticket_mt5 BIGINT NOT NULL,
    bot_slug TEXT NOT NULL,
    ativo TEXT NOT NULL,
    direcao TEXT NOT NULL CHECK (direcao IN ('BUY', 'SELL')),
    magic_number INT NOT NULL,
    volume NUMERIC(12, 4) NOT NULL DEFAULT 0,
    pnl_financeiro NUMERIC(12, 2) NOT NULL,
    pnl_percentual NUMERIC(8, 4) NOT NULL,
    exit_type TEXT NOT NULL DEFAULT 'OTHER',
    tempo_fechamento TIMESTAMPTZ NOT NULL,
    tenant_sync_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (conta_id, ticket_mt5)
);

-- ---------------------------------------------------------------------------
-- Billing (Fase 4 — webhooks Stripe/Asaas)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.billing_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    provider TEXT NOT NULL CHECK (provider IN ('stripe', 'asaas', 'manual')),
    external_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    payload_json JSONB NOT NULL DEFAULT '{}',
    processed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider, external_id)
);

-- ---------------------------------------------------------------------------
-- Índices
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_contas_mt5_user ON public.contas_mt5(user_id);
CREATE INDEX IF NOT EXISTS idx_contas_mt5_active ON public.contas_mt5(is_active) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_config_portfolio_conta ON public.config_portfolio(conta_id);
CREATE INDEX IF NOT EXISTS idx_trades_conta_time ON public.registro_trades_live(conta_id, tempo_fechamento DESC);
CREATE INDEX IF NOT EXISTS idx_billing_unprocessed ON public.billing_events(processed_at) WHERE processed_at IS NULL;

-- ---------------------------------------------------------------------------
-- Trigger: updated_at
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER contas_mt5_updated_at
    BEFORE UPDATE ON public.contas_mt5
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER config_portfolio_updated_at
    BEFORE UPDATE ON public.config_portfolio
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ---------------------------------------------------------------------------
-- Auto-criar profile ao registrar usuário
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, email, status_assinatura, plano_id)
    VALUES (NEW.id, NEW.email, 'ativo', 'basic')
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ---------------------------------------------------------------------------
-- RLS
-- ---------------------------------------------------------------------------
ALTER TABLE public.planos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bot_catalog ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contas_mt5 ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.config_portfolio ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.registro_trades_live ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.billing_events ENABLE ROW LEVEL SECURITY;

-- Planos e catálogo: leitura pública
CREATE POLICY planos_read ON public.planos FOR SELECT USING (TRUE);
CREATE POLICY bot_catalog_read ON public.bot_catalog FOR SELECT USING (TRUE);

-- Profiles: próprio usuário
CREATE POLICY profiles_select_own ON public.profiles
    FOR SELECT USING (auth.uid() = id);
CREATE POLICY profiles_update_own ON public.profiles
    FOR UPDATE USING (auth.uid() = id);

-- Contas MT5
CREATE POLICY contas_select_own ON public.contas_mt5
    FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY contas_insert_own ON public.contas_mt5
    FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY contas_update_own ON public.contas_mt5
    FOR UPDATE USING (auth.uid() = user_id);
CREATE POLICY contas_delete_own ON public.contas_mt5
    FOR DELETE USING (auth.uid() = user_id);

-- Config portfolio (via conta do usuário)
CREATE POLICY config_select_own ON public.config_portfolio
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM public.contas_mt5 c
            WHERE c.id = config_portfolio.conta_id AND c.user_id = auth.uid()
        )
    );
CREATE POLICY config_insert_own ON public.config_portfolio
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.contas_mt5 c
            WHERE c.id = config_portfolio.conta_id AND c.user_id = auth.uid()
        )
    );
CREATE POLICY config_update_own ON public.config_portfolio
    FOR UPDATE USING (
        EXISTS (
            SELECT 1 FROM public.contas_mt5 c
            WHERE c.id = config_portfolio.conta_id AND c.user_id = auth.uid()
        )
    );

-- Trades live
CREATE POLICY trades_select_own ON public.registro_trades_live
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM public.contas_mt5 c
            WHERE c.id = registro_trades_live.conta_id AND c.user_id = auth.uid()
        )
    );

-- Billing: sem acesso direto do cliente (service role only)
CREATE POLICY billing_deny_all ON public.billing_events
    FOR ALL USING (FALSE);

-- ---------------------------------------------------------------------------
-- Seed: planos
-- ---------------------------------------------------------------------------
INSERT INTO public.planos (id, nome, bots_permitidos, risco_max_pct, preco_mensal) VALUES
    ('basic', 'Basic — 3 Snipers', ARRAY['breakout_gold', 'orb_us30', 'smc_usdjpy'], 1.00, 97.00),
    ('pro', 'Pro — Frota Completa', ARRAY['didi_eurusd', 'didi_audusd', 'breakout_gold', 'orb_us30', 'smc_usdjpy'], 1.00, 197.00)
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Seed: bot catalog (frota locked)
-- ---------------------------------------------------------------------------
INSERT INTO public.bot_catalog (slug, kind, profile_name, symbol_default, magic_base, risk_default_pct, tier_minimo) VALUES
    ('didi_eurusd', 'didi', 'eurusd_v14_strict', 'EURUSD', 90002, 1.00, 'LAB'),
    ('didi_audusd', 'didi', 'audusd_v14_strict', 'AUDUSD', 90003, 1.00, 'LAB'),
    ('breakout_gold', 'breakout', 'gold_locked', 'GOLD', 90004, 1.00, 'FULL'),
    ('orb_us30', 'orb', 'us30_trend_h1', 'US30Cash', 90005, 1.00, 'MONITOR'),
    ('smc_usdjpy', 'smc', 'usdjpy_locked', 'USDJPY', 90011, 0.50, 'MONITOR')
ON CONFLICT (slug) DO NOTHING;
