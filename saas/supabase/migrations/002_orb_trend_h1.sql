-- ORB live: us30_locked (sem filtro H1) -> us30_trend_h1
UPDATE public.bot_catalog
SET profile_name = 'us30_trend_h1'
WHERE slug = 'orb_us30' AND profile_name = 'us30_locked';
