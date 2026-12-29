-- DUMP OF THE NBA DATABASE VIEWS (2026-12-29, nba/dump_db_sql.py). The database is the running copy; this file is the
-- record (round-2 P3#16: critical-path SQL must be certifiable from source and recoverable from git).
-- Do not hand-edit: change the database (or the hand-maintained source files in this folder), then re-dump.

CREATE OR REPLACE VIEW nba_calendar.regular_season_games AS
 SELECT game_id,
    season,
    game_date,
    game_datetime_utc,
    home_team_id,
    home_team_tricode,
    away_team_id,
    away_team_tricode,
    arena_name,
    arena_city,
    game_status,
    game_status_text,
    game_label,
    source_key,
    raw_json,
    created_at,
    updated_at
   FROM nba_calendar.games
  WHERE (game_id ~~ '002%'::text);

CREATE OR REPLACE VIEW nba_calendar.slate_games AS
 SELECT game_id,
    season,
    game_date,
    game_datetime_utc,
    home_team_id,
    home_team_tricode,
    away_team_id,
    away_team_tricode,
    arena_name,
    arena_city,
    game_status,
    game_status_text,
    game_label,
    source_key,
    raw_json,
    created_at,
    updated_at
   FROM nba_calendar.games
  WHERE ((game_id ~~ '002%'::text) OR (game_id ~~ '004%'::text) OR (game_id ~~ '005%'::text));

CREATE OR REPLACE VIEW nba_market.leg_edge_map AS
 SELECT season,
    prop,
    kind,
    side,
    line_source,
        CASE
            WHEN ((((2)::numeric * factor) * model_p) < 1.0) THEN 'a <1.00'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.1) THEN 'b 1.00-1.10'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.2) THEN 'c 1.10-1.20'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.3) THEN 'd 1.20-1.30'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.4) THEN 'e 1.30-1.40'::text
            ELSE 'f >=1.40'::text
        END AS claimed_bucket,
    count(*) AS legs,
    round(avg(model_p), 4) AS model_p,
    round(avg((hit)::integer), 4) AS hit_rate,
    round(avg(factor), 4) AS avg_factor,
    round(avg((((2)::numeric * factor) * model_p)), 4) AS claimed_value,
    round(avg((((2)::numeric * factor) * ((hit)::integer)::numeric)), 4) AS realized_value,
    round((stddev_samp((((2)::numeric * factor) * ((hit)::integer)::numeric)) / sqrt((count(*))::numeric)), 4) AS se
   FROM nba_market.prop_universe
  WHERE ((phase = 'regular'::text) AND (flag IS NULL) AND (model_p IS NOT NULL) AND (result = ANY (ARRAY['hit'::text, 'miss'::text])))
  GROUP BY season, prop, kind, side, line_source,
        CASE
            WHEN ((((2)::numeric * factor) * model_p) < 1.0) THEN 'a <1.00'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.1) THEN 'b 1.00-1.10'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.2) THEN 'c 1.10-1.20'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.3) THEN 'd 1.20-1.30'::text
            WHEN ((((2)::numeric * factor) * model_p) < 1.4) THEN 'e 1.30-1.40'::text
            ELSE 'f >=1.40'::text
        END;

CREATE OR REPLACE VIEW nba_market.pp_flex_alt_segments AS
 WITH p AS (
         SELECT (n.key)::integer AS n,
            (m.key)::integer AS misses,
            ((e.v ->> 0))::double precision AS x,
            ((e.v ->> 1))::double precision AS y,
            e.i
           FROM nba_config.pp_slip_rules r,
            LATERAL jsonb_each((r.rule_json -> 'tiers'::text)) n(key, value),
            LATERAL jsonb_each(n.value) m(key, value),
            LATERAL ( SELECT t.v,
                    t.ordinality AS i
                   FROM jsonb_array_elements(m.value) WITH ORDINALITY t(v, ordinality)) e
          WHERE (r.rule_key = 'flex_alt_tiers'::text)
        ), s AS (
         SELECT p.n,
            p.misses,
            p.x AS x0,
            p.y AS y0,
            lead(p.x) OVER w AS x1,
            lead(p.y) OVER w AS y1,
            p.i,
            max(p.i) OVER (PARTITION BY p.n, p.misses) AS imax
           FROM p
          WINDOW w AS (PARTITION BY p.n, p.misses ORDER BY p.i)
        )
 SELECT s.n,
    s.misses,
    s.x0,
    s.y0,
    s.x1,
    s.y1
   FROM s
  WHERE (s.x1 IS NOT NULL)
UNION ALL
 SELECT s.n,
    s.misses,
    0 AS x0,
    s.y0,
    s.x0 AS x1,
    s.y0 AS y1
   FROM s
  WHERE (s.i = 1)
UNION ALL
 SELECT s.n,
    s.misses,
    s.x0,
    s.y0,
    '1000000000'::numeric AS x1,
    s.y0 AS y1
   FROM s
  WHERE (s.i = s.imax);

CREATE OR REPLACE VIEW nba_market.pp_leg_price AS
 SELECT t.game_date,
    t.snapshot_label,
    t.player,
    t.nm,
    t.base_market,
    t.side,
    t.line,
    COALESCE(r.rescued_kind, t.kind) AS kind,
    COALESCE(t.anchor_line, r.rescued_anchor) AS anchor_line,
        CASE
            WHEN (r.rescue_tier IS NOT NULL) THEN ('rescued:'::text || r.rescue_tier)
            ELSE t.anchor_type
        END AS anchor_type,
    t.tier,
    t.position_vs_anchor,
    k.price_id,
    k.kind_position_mismatch,
    m.model_version,
    p.implied_p,
    p.factor,
    ((3)::numeric * p.factor) AS two_pick_vs_standard,
    p.source AS price_source,
        CASE
            WHEN (m.model_version IS NULL) THEN 'no_current_model'::text
            WHEN (k.price_id IS NULL) THEN 'no_price_key_yet'::text
            ELSE p.reason
        END AS price_reason
   FROM ((((nba_market.board_tiers_v2 t
     LEFT JOIN nba_market.pp_anchor_rescue r ON (((t.anchor_line IS NULL) AND r.flag_agrees AND (r.game_date = t.game_date) AND (r.snapshot_label = t.snapshot_label) AND (r.player = t.player) AND (r.base_market = t.base_market) AND (r.side = t.side) AND (r.line = t.line))))
     LEFT JOIN ( SELECT pp_pricing_model.model_version
           FROM nba_config.pp_pricing_model
          WHERE pp_pricing_model.is_current) m ON (true))
     LEFT JOIN nba_market.pp_price_key k ON (((k.base_market = t.base_market) AND (COALESCE(k.anchor_line, ('-1'::integer)::numeric) = COALESCE(t.anchor_line, r.rescued_anchor, ('-1'::integer)::numeric)) AND (k.line = t.line) AND (k.side = t.side) AND (k.kind = COALESCE(r.rescued_kind, t.kind)))))
     LEFT JOIN nba_market.pp_price p ON (((p.price_id = k.price_id) AND (p.model_version = m.model_version))))
  WHERE (t.bookmaker = 'prizepicks'::text);

CREATE OR REPLACE VIEW nba_market.pp_mined_vs_model AS
 SELECT ml.run_file,
    ml.quoted_at,
    ml.projection_id,
    ml.player,
    ml.pp_stat,
    ml.base_market,
    ml.std_line,
    ml.line,
    ml.kind,
    ml.two_pick_power AS two_pick_mined,
    k.price_id,
    m.model_version,
    p.source AS model_source,
    p.reason AS model_reason,
        CASE
            WHEN (p.factor IS NULL) THEN NULL::numeric
            WHEN (((3)::numeric * p.factor) <= ((c.rule_json ->> 'knee'::text))::numeric) THEN ((3)::numeric * p.factor)
            ELSE (((c.rule_json ->> 'knee'::text))::numeric * power((((3)::numeric * p.factor) / ((c.rule_json ->> 'knee'::text))::numeric), ((c.rule_json ->> 'exponent'::text))::numeric))
        END AS two_pick_model
   FROM ((((nba_market.pp_mined_leg ml
     LEFT JOIN ( SELECT pp_pricing_model.model_version
           FROM nba_config.pp_pricing_model
          WHERE pp_pricing_model.is_current) m ON (true))
     LEFT JOIN ( SELECT pp_slip_rules.rule_json
           FROM nba_config.pp_slip_rules
          WHERE (pp_slip_rules.rule_key = 'compression'::text)) c ON (true))
     LEFT JOIN nba_market.pp_price_key k ON (((k.base_market = ml.base_market) AND (k.anchor_line = ml.std_line) AND (k.line = ml.line) AND (k.side = ml.side) AND (k.kind = ml.kind))))
     LEFT JOIN nba_market.pp_price p ON (((p.price_id = k.price_id) AND (p.model_version = m.model_version))));

CREATE OR REPLACE VIEW nba_market.pp_price_drift AS
 SELECT projection_id,
    player,
    pp_stat,
    base_market,
    line,
    kind,
    count(DISTINCT run_file) AS times_quoted,
    min(quoted_at) AS first_quoted,
    max(quoted_at) AS last_quoted,
    (array_agg(two_pick_power ORDER BY quoted_at))[1] AS first_power,
    (array_agg(two_pick_power ORDER BY quoted_at DESC))[1] AS latest_power,
    min(two_pick_power) AS min_power,
    max(two_pick_power) AS max_power,
    (count(DISTINCT two_pick_power) > 1) AS repriced
   FROM nba_market.pp_mined_leg
  GROUP BY projection_id, player, pp_stat, base_market, line, kind;

CREATE OR REPLACE VIEW nba_score.final_hp_all AS
 SELECT f.season,
    f.game_date,
    f.game_id,
    f.player_id,
    f.prop,
    f.line,
    f.side,
    f.ladder_offset,
    f.anchor,
    f.baseline_hp,
    f.final_hp,
    f.cal_shift,
    f.score,
    f.confidence,
    f.conf_tier,
    f.c_exist,
    f.c_quality,
    f.c_market,
    f.prop_tier,
    f.band,
    f.phase,
    f.n_uncertain,
    f.built_at,
    f.edge,
    f.cal_chain,
    NULL::text AS derivation,
    NULL::numeric AS p_tie
   FROM nba_score.final_hp f
UNION ALL
 SELECT d.season,
    d.game_date,
    d.game_id,
    d.player_id,
    d.prop,
    d.line,
    d.side,
    d.ladder_offset,
    d.anchor,
    d.baseline_hp,
    d.final_hp,
    d.cal_shift,
    d.score,
    d.confidence,
    d.conf_tier,
    d.c_exist,
    d.c_quality,
    d.c_market,
    d.prop_tier,
    d.band,
    d.phase,
    d.n_uncertain,
    d.built_at,
    d.edge,
    d.cal_chain,
    d.derivation,
    d.p_tie
   FROM nba_score.final_hp_derived d;

CREATE OR REPLACE VIEW nba_score.final_hp_all_v2 AS
 SELECT f.season,
    f.game_date,
    f.game_id,
    f.player_id,
    f.prop,
    f.line,
    f.side,
    f.ladder_offset,
    f.anchor,
    f.baseline_hp,
    f.final_hp,
    f.cal_shift,
    f.score,
    f.confidence,
    f.conf_tier,
    f.c_exist,
    f.c_quality,
    f.c_market,
    f.prop_tier,
    f.band,
    f.phase,
    f.n_uncertain,
    f.built_at,
    f.edge,
    f.cal_chain,
    NULL::text AS derivation,
    NULL::numeric AS p_tie
   FROM nba_score.final_hp f
UNION ALL
 SELECT d.season,
    d.game_date,
    d.game_id,
    d.player_id,
    d.prop,
    d.line,
    d.side,
    d.ladder_offset,
    d.anchor,
    d.baseline_hp,
    d.final_hp,
    d.cal_shift,
    d.score,
    d.confidence,
    d.conf_tier,
    d.c_exist,
    d.c_quality,
    d.c_market,
    d.prop_tier,
    d.band,
    d.phase,
    d.n_uncertain,
    d.built_at,
    d.edge,
    d.cal_chain,
    d.derivation,
    d.p_tie
   FROM nba_score.final_hp_derived d;

CREATE OR REPLACE VIEW nba_score.final_slips_screen AS
 WITH pm(prop, mkt) AS (
         VALUES ('points'::text,'player_points'::text), ('rebounds'::text,'player_rebounds'::text), ('assists'::text,'player_assists'::text), ('threes_made'::text,'player_threes'::text), ('steals'::text,'player_steals'::text), ('blocks'::text,'player_blocks'::text), ('stocks'::text,'player_blocks_steals'::text), ('pra'::text,'player_points_rebounds_assists'::text), ('pts_reb'::text,'player_points_rebounds'::text), ('pts_ast'::text,'player_points_assists'::text), ('reb_ast'::text,'player_rebounds_assists'::text), ('points_q1'::text,'player_points_q1'::text), ('rebounds_q1'::text,'player_rebounds_q1'::text), ('assists_q1'::text,'player_assists_q1'::text), ('points_h1'::text,'player_points_h1'::text), ('pra_h1'::text,'player_1h_pts_+_rebs_+_asts'::text), ('fantasy_score'::text,'player_fantasy_points'::text), ('double_double'::text,'player_to_record_a_double_double'::text), ('triple_double'::text,'player_to_record_a_triple_double'::text)
        ), base AS (
         SELECT f.game_date,
            f.app,
            f.cand,
            f.structure,
            f.legs,
            f.stake,
            f.payout_note,
            f.board_built_at,
            f.built_at,
            f.status,
            f.hits,
            f.voids,
            f.profit,
            f.graded_at,
            f.legs_orig,
            f.recheck,
            regexp_replace(f.cand, '_[0-9]+$'::text, ''::text) AS cand_base,
            COALESCE((NULLIF("substring"(f.cand, '_([0-9]+)$'::text), ''::text))::integer, 1) AS k
           FROM nba_score.final_slips f
        ), lg AS (
         SELECT b_1.game_date,
            b_1.app,
            b_1.cand,
            x.ord,
            x.leg,
            COALESCE(NULLIF((x.leg ->> 'player'::text), ''::text), np.full_name) AS pname,
            COALESCE((x.leg ->> 'line_type'::text), (x.leg ->> 'lt'::text)) AS ltype,
            fl.pr,
            fl.hd,
            gr.won,
            gr.voided
           FROM (((((base b_1
             CROSS JOIN LATERAL jsonb_array_elements(b_1.legs) WITH ORDINALITY x(leg, ord))
             LEFT JOIN nba_ref.players np ON (((np.nba_player_id)::text = (x.leg ->> 'pid'::text))))
             LEFT JOIN pm ON ((pm.prop = (x.leg ->> 'prop'::text))))
             LEFT JOIN LATERAL ( SELECT bool_or(COALESCE(u.prediction_market, false)) AS pr,
                    bool_or(COALESCE(u.hide, false)) AS hd
                   FROM nba_market.ud_line_flags u
                  WHERE ((b_1.app = ANY (ARRAY['underdog'::text, 'sleeper'::text, 'fliff'::text])) AND (u.game_date = b_1.game_date) AND (u.base_market = pm.mkt) AND (round(u.line, 2) = round(((x.leg ->> 'line'::text))::numeric, 2)) AND (nba_ref.norm_name(u.player) = nba_ref.norm_name(COALESCE(NULLIF((x.leg ->> 'player'::text), ''::text), np.full_name))) AND (u.fetched_at = ( SELECT max(u2.fetched_at) AS max
                           FROM nba_market.ud_line_flags u2
                          WHERE ((u2.game_date = u.game_date) AND (u2.base_market = u.base_market) AND (u2.line = u.line) AND (u2.player = u.player)))))) fl ON (true))
             LEFT JOIN LATERAL ( SELECT g.won,
                    g.voided
                   FROM nba_research.legs_graded_live g
                  WHERE ((b_1.status <> 'pending'::text) AND (g.game_date = b_1.game_date) AND (g.player_id = (x.leg ->> 'pid'::text)) AND (g.prop = (x.leg ->> 'prop'::text)) AND (g.side = (x.leg ->> 'side'::text)) AND (round(g.line, 2) = round(((x.leg ->> 'line'::text))::numeric, 2)) AND (g.app = ANY (ARRAY[b_1.app, 'underdog'::text])))
                  ORDER BY (g.app = b_1.app) DESC
                 LIMIT 1) gr ON (true))
        ), agg AS (
         SELECT l.game_date,
            l.app,
            l.cand,
            jsonb_agg((jsonb_build_object('player_id', (l.leg ->> 'pid'::text), 'player', l.pname, 'prop', (l.leg ->> 'prop'::text), 'side', (l.leg ->> 'side'::text), 'line', ((l.leg ->> 'line'::text))::numeric, 'tier',
                CASE
                    WHEN (l.app = 'betr'::text) THEN 'REGULAR'::text
                    ELSE 'R'::text
                END, 'factor',
                CASE
                    WHEN (l.app = ANY (ARRAY['sleeper'::text, 'fliff'::text])) THEN COALESCE(((l.leg ->> 'factor'::text))::numeric, ((l.leg ->> 'mult'::text))::numeric)
                    ELSE (1)::numeric
                END, 'cell', l.cand, 'p', ((l.leg ->> 'hre'::text))::numeric, 'p_hat', ((l.leg ->> 'hre'::text))::numeric, 'team', (l.leg ->> 'team'::text), 'event_id', (l.leg ->> 'event_id'::text), 'line_type', l.ltype, 'app_mult', ((l.leg ->> 'mult'::text))::numeric) ||
                CASE
                    WHEN ((l.won IS NOT NULL) AND (NOT COALESCE(l.voided, false))) THEN jsonb_build_object('hit', l.won)
                    ELSE '{}'::jsonb
                END) ORDER BY l.ord) AS legs_json,
            count(*) AS n,
            count(*) FILTER (WHERE ((l.pname IS NULL) OR ((l.leg ->> 'pid'::text) IS NULL) OR ((l.leg ->> 'prop'::text) IS NULL) OR ((l.leg ->> 'side'::text) IS NULL) OR ((l.leg ->> 'line'::text) IS NULL) OR (l.ltype IS NULL))) AS bad_fields,
            count(*) FILTER (WHERE ((l.app = ANY (ARRAY['sleeper'::text, 'fliff'::text])) AND (COALESCE(((l.leg ->> 'factor'::text))::numeric, ((l.leg ->> 'mult'::text))::numeric, (0)::numeric) <= (0)::numeric))) AS bad_factor,
            count(*) FILTER (WHERE ((l.app = 'prizepicks'::text) AND (l.ltype <> 'regular'::text))) AS pp_not_regular,
            count(*) FILTER (WHERE (l.ltype = ANY (ARRAY['goblin'::text, 'demon'::text]))) AS gob_dem,
            count(*) FILTER (WHERE COALESCE(l.hd, false)) AS ud_hidden,
            count(*) FILTER (WHERE COALESCE(l.pr, false)) AS ud_pred
           FROM lg l
          GROUP BY l.game_date, l.app, l.cand
        )
 SELECT b.game_date,
    b.app,
    ('FS_'::text || b.cand_base) AS strategy,
    b.cand,
    b.k,
    a.n AS size,
        CASE b.app
            WHEN 'underdog'::text THEN
            CASE
                WHEN ("left"(b.structure, 1) = 'F'::text) THEN 'flex'::text
                ELSE 'standard'::text
            END
            WHEN 'fliff'::text THEN 'max'::text
            WHEN 'betr'::text THEN
            CASE
                WHEN ("left"(b.structure, 1) = 'F'::text) THEN 'dynamic'::text
                ELSE 'perfect'::text
            END
            ELSE
            CASE
                WHEN ("left"(b.structure, 1) = 'F'::text) THEN 'flex'::text
                ELSE 'power'::text
            END
        END AS structure,
    a.legs_json,
    b.stake,
        CASE
            WHEN ((b.payout_note ~~ 'PRIMARY%'::text) AND (b.app = 'underdog'::text)) THEN 'PRIMARY'::text
            ELSE 'SHADOW'::text
        END AS role,
        CASE
            WHEN ((b.payout_note ~~ 'PRIMARY%'::text) AND (b.app = 'underdog'::text)) THEN 'live'::text
            ELSE 'shadow'::text
        END AS status,
    b.hits,
    b.voids,
    b.profit,
        CASE
            WHEN (b.profit IS NOT NULL) THEN (b.profit + (1)::double precision)
            ELSE NULL::double precision
        END AS payout,
    b.built_at,
    b.board_built_at,
    b.payout_note,
    ((((b.board_built_at AT TIME ZONE 'America/Los_Angeles'::text))::date = b.game_date) AND (((b.built_at AT TIME ZONE 'America/Los_Angeles'::text))::date = b.game_date) AND (b.payout_note !~~ 'BACKFILL%'::text) AND (b.payout_note !~~ '%/BACKFILL%'::text)) AS fresh
   FROM (base b
     JOIN agg a ON (((a.game_date = b.game_date) AND (a.app = b.app) AND (a.cand = b.cand))))
  WHERE ((a.n >= 2) AND (a.bad_fields = 0) AND (a.bad_factor = 0) AND (a.pp_not_regular = 0) AND (a.ud_hidden = 0) AND ((b.app = 'prizepicks'::text) OR (a.gob_dem = 0)) AND (NOT ((a.ud_pred > 0) AND ("left"(b.structure, 1) = 'F'::text))) AND (NOT ((b.app = 'underdog'::text) AND ("left"(b.structure, 1) = 'P'::text) AND (a.n > 2))));

CREATE OR REPLACE VIEW nba_score.paper_results AS
 WITH s AS (
         SELECT paper_picks.strategy,
            paper_picks.game_date,
            paper_picks.slip_no,
            count(*) AS legs,
            count(*) FILTER (WHERE (paper_picks.result = 'void'::text)) AS n_void,
            count(*) FILTER (WHERE (paper_picks.result = 'hit'::text)) AS n_hit,
            count(*) FILTER (WHERE (paper_picks.result IS NULL)) AS n_pending,
            min(paper_picks.logged_at) AS logged_at
           FROM nba_score.paper_picks
          GROUP BY paper_picks.strategy, paper_picks.game_date, paper_picks.slip_no
        ), p AS (
         SELECT s.strategy,
            s.game_date,
            s.slip_no,
            s.legs,
            s.n_void,
            s.n_hit,
            s.n_pending,
            s.logged_at,
                CASE
                    WHEN (s.n_pending > 0) THEN NULL::numeric
                    WHEN ((s.legs - s.n_void) < 2) THEN 1.0
                    WHEN (s.n_hit = (s.legs - s.n_void)) THEN
                    CASE (s.legs - s.n_void)
                        WHEN 3 THEN 6.0
                        WHEN 2 THEN 3.0
                        ELSE NULL::numeric
                    END
                    ELSE 0.0
                END AS payout
           FROM s
          WHERE (s.legs = 3)
        ), n AS (
         SELECT p.strategy,
            p.game_date,
            min(p.logged_at) AS logged_at,
            count(*) AS slips,
            count(p.payout) AS graded_slips,
            (sum(p.payout) - (count(p.payout))::numeric) AS profit_units
           FROM p
          GROUP BY p.strategy, p.game_date
        )
 SELECT strategy,
    game_date,
    logged_at,
    slips,
    graded_slips,
    profit_units,
        CASE
            WHEN (graded_slips > 0) THEN round((profit_units / (graded_slips)::numeric), 4)
            ELSE NULL::numeric
        END AS roi,
    sum(profit_units) OVER (PARTITION BY strategy ORDER BY game_date) AS cumulative_profit_units,
    sum(graded_slips) OVER (PARTITION BY strategy ORDER BY game_date) AS cumulative_graded_slips
   FROM n;

CREATE OR REPLACE VIEW nba_score.player_pf20 AS
 SELECT (nba_player_id)::text AS pid,
    game_date,
    avg(pf) OVER (PARTITION BY nba_player_id ORDER BY game_date ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) AS pf20
   FROM nba_stats.player_game_log;

CREATE OR REPLACE VIEW nba_score.sim_results AS
 WITH nightly AS (
         SELECT sim_slip.strategy,
            sim_slip.season,
            sim_slip.game_date,
            count(*) AS slips,
            sum(sim_slip.profit) AS profit,
            sum(sim_slip.payout) AS returned,
            sum(sim_slip.hits) AS hits,
            sum((sim_slip.hits + sim_slip.misses)) AS graded_legs,
            sum(sim_slip.voids) AS voids,
            avg(sim_slip.model_ev) AS claimed,
            avg(sim_slip.payout_full) AS full_pay
           FROM nba_score.sim_slip
          GROUP BY sim_slip.strategy, sim_slip.season, sim_slip.game_date
        )
 SELECT strategy,
    COALESCE(season, 'BOTH'::text) AS season,
    count(*) AS nights,
    sum(slips) AS slips,
    round((sum(profit) / sum(slips)), 4) AS roi,
    round((stddev_samp((profit / (slips)::numeric)) / sqrt((count(*))::numeric)), 4) AS se_by_night,
    round(((sum(profit) / sum(slips)) / NULLIF((stddev_samp((profit / (slips)::numeric)) / sqrt((count(*))::numeric)), (0)::numeric)), 2) AS t_stat,
    round((sum(hits) / NULLIF(sum(graded_legs), (0)::numeric)), 4) AS leg_hit_rate,
    sum(voids) AS void_legs,
    round(avg(full_pay), 3) AS avg_full_payout,
    round((sum((claimed * (slips)::numeric)) / sum(slips)), 3) AS claimed_payout_per_unit,
    round((sum(returned) / sum(slips)), 3) AS realized_payout_per_unit
   FROM nightly
  GROUP BY strategy, ROLLUP(season);

CREATE OR REPLACE VIEW nba_score.v_legs_honest AS
 SELECT l.app,
    l.season,
    l.game_date,
    l.player_id,
    l.prop,
    l.side,
    (lower("left"(l.side, 1)) <> ALL (ARRAY['o'::text, 'm'::text, 'h'::text])) AS is_under,
    l.line,
        CASE
            WHEN (l.kind = ANY (ARRAY['standard'::text, 'R'::text, 'main'::text])) THEN 'regular'::text
            WHEN (l.kind = ANY (ARRAY['goblin'::text, 'F'::text])) THEN 'goblin'::text
            WHEN (l.kind = ANY (ARRAY['demon'::text, 'B'::text])) THEN 'demon'::text
            ELSE 'alt'::text
        END AS kind,
    l.tier,
        CASE
            WHEN ((l.app = 'prizepicks'::text) AND (l.kind = ANY (ARRAY['goblin'::text, 'demon'::text]))) THEN 'modelled'::text
            ELSE l.src
        END AS price_source,
        CASE
            WHEN (l.app = 'prizepicks'::text) THEN (l.m / (0.542)::double precision)
            ELSE l.m
        END AS multiplier,
    ((1.0)::double precision /
        CASE
            WHEN (l.app = 'prizepicks'::text) THEN (l.m / (0.542)::double precision)
            ELSE l.m
        END) AS break_even,
    l.hit,
    l.ph AS p_honest_baseline,
    p.p_blend,
    p.p_gbm_s AS p_small_gbm,
    p.p_gbm,
    ((p.p_blend *
        CASE
            WHEN (l.app = 'prizepicks'::text) THEN (l.m / (0.542)::double precision)
            ELSE l.m
        END) - (1)::double precision) AS predicted_return,
    (((l.hit)::double precision *
        CASE
            WHEN (l.app = 'prizepicks'::text) THEN (l.m / (0.542)::double precision)
            ELSE l.m
        END) - (1)::double precision) AS realised_return
   FROM (nba_score._lr_legs_h l
     LEFT JOIN nba_score._lr_legs_hp p ON (((p.app = l.app) AND (p.game_date = l.game_date) AND (p.player_id = l.player_id) AND (p.prop = l.prop) AND (p.side = l.side) AND (p.line = l.line) AND (p.kind = l.kind) AND (NOT (p.tier IS DISTINCT FROM l.tier)))))
  WHERE ((l.hit IS NOT NULL) AND (l.m > (0)::double precision) AND (NOT ((l.app = 'prizepicks'::text) AND (l.tier ~~ '%-u'::text))));
