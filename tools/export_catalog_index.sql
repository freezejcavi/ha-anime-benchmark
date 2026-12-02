-- Anime identity registry, independent of Affinity V2 scores.
WITH anime AS (
 SELECT f.franchise_id, f.canonical_title, f.aliases,
        COALESCE((SELECT jsonb_agg(DISTINCT (c.external_ids->>'anilist')::bigint)
          FROM tracker.content c WHERE c.franchise_id=f.franchise_id
            AND c.medium='animation' AND c.animation_origin IN ('anime','donghua')
            AND c.external_ids->>'anilist' ~ '^[1-9][0-9]{0,9}$'), '[]'::jsonb) AS anilist_ids
 FROM tracker.franchise f
 WHERE EXISTS (SELECT 1 FROM tracker.content c WHERE c.franchise_id=f.franchise_id
      AND c.medium='animation' AND c.animation_origin IN ('anime','donghua'))
), excluded AS (
 SELECT f.franchise_id,f.canonical_title,f.aliases FROM tracker.franchise f
 WHERE NOT EXISTS (SELECT 1 FROM anime a WHERE a.franchise_id=f.franchise_id)
)
SELECT jsonb_build_object('schema_version',1,'identity_schema_version',2,'generated_at',statement_timestamp(),
 'items',(SELECT jsonb_agg(to_jsonb(a) ORDER BY a.canonical_title,a.franchise_id) FROM anime a),
 'excluded',(SELECT jsonb_agg(to_jsonb(e) ORDER BY e.canonical_title,e.franchise_id) FROM excluded e)
) AS catalog_index;
