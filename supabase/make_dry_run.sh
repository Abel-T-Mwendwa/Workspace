#!/bin/sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
output_file="$script_dir/dry_run.sql"
tmp_file=$(mktemp "$script_dir/.dry_run.sql.XXXXXX")
trap 'rm -f "$tmp_file"' 0 HUP INT TERM

{
  cat <<'SQL'
-- Safe only if no commit/rollback remains in this file; check with grep
begin;
create temp table pre_cutover on commit drop as
select id, sr, goods_status, production_status, dispatch_status, ready_at, dispatched_at, delivered_at
from public.deliveries;
SQL

  for source_file in partial_logic.sql cutover.sql; do
    awk 'tolower($0) !~ /^[[:space:]]*(begin|commit);([[:space:]]*--.*)?[[:space:]]*$/' \
      "$script_dir/$source_file"
  done

  cat <<'SQL'
DO $dry_run$
DECLARE
  goods_status_mismatches bigint;
  production_status_mismatches bigint;
  dispatch_status_mismatches bigint;
  ready_at_mismatches bigint;
  dispatched_at_mismatches bigint;
  delivered_at_mismatches bigint;
  goods_status_changes text;
  sample_details text;
BEGIN
  SELECT
    count(*) FILTER (WHERE before_state.id IS NULL OR after_state.id IS NULL OR after_state.goods_status IS DISTINCT FROM before_state.goods_status),
    count(*) FILTER (WHERE before_state.id IS NULL OR after_state.id IS NULL OR after_state.production_status IS DISTINCT FROM before_state.production_status),
    count(*) FILTER (WHERE before_state.id IS NULL OR after_state.id IS NULL OR after_state.dispatch_status IS DISTINCT FROM before_state.dispatch_status),
    count(*) FILTER (WHERE before_state.id IS NULL OR after_state.id IS NULL OR after_state.ready_at IS DISTINCT FROM before_state.ready_at),
    count(*) FILTER (WHERE before_state.id IS NULL OR after_state.id IS NULL OR after_state.dispatched_at IS DISTINCT FROM before_state.dispatched_at),
    count(*) FILTER (WHERE before_state.id IS NULL OR after_state.id IS NULL OR after_state.delivered_at IS DISTINCT FROM before_state.delivered_at)
  INTO
    goods_status_mismatches,
    production_status_mismatches,
    dispatch_status_mismatches,
    ready_at_mismatches,
    dispatched_at_mismatches,
    delivered_at_mismatches
  FROM pre_cutover AS before_state
  FULL OUTER JOIN public.deliveries AS after_state USING (id);

  SELECT string_agg(
    format('%s -> %s: %s',
      changes.old_goods_status,
      changes.new_goods_status,
      changes.change_count
    ),
    '; ' ORDER BY changes.old_goods_status, changes.new_goods_status
  )
  INTO goods_status_changes
  FROM (
    SELECT
      COALESCE(before_state.goods_status::text, 'NULL') AS old_goods_status,
      COALESCE(after_state.goods_status::text, 'NULL') AS new_goods_status,
      count(*) AS change_count
    FROM pre_cutover AS before_state
    FULL OUTER JOIN public.deliveries AS after_state USING (id)
    WHERE before_state.id IS NULL
      OR after_state.id IS NULL
      OR after_state.goods_status IS DISTINCT FROM before_state.goods_status
    GROUP BY
      COALESCE(before_state.goods_status::text, 'NULL'),
      COALESCE(after_state.goods_status::text, 'NULL')
  ) AS changes;

  SELECT string_agg(
    format(
      'id %s sr %s: %s -> %s',
      mismatches.id,
      COALESCE(mismatches.new_sr, mismatches.old_sr)::text,
      COALESCE(mismatches.old_goods_status::text, 'NULL'),
      COALESCE(mismatches.new_goods_status::text, 'NULL')
    ),
    '; ' ORDER BY mismatches.id
  )
  INTO sample_details
  FROM (
    SELECT
      COALESCE(before_state.id, after_state.id) AS id,
      before_state.sr AS old_sr,
      after_state.sr AS new_sr,
      before_state.goods_status AS old_goods_status,
      after_state.goods_status AS new_goods_status
    FROM pre_cutover AS before_state
    FULL OUTER JOIN public.deliveries AS after_state USING (id)
    WHERE before_state.id IS NULL
      OR after_state.id IS NULL
      OR after_state.goods_status IS DISTINCT FROM before_state.goods_status
      OR after_state.production_status IS DISTINCT FROM before_state.production_status
      OR after_state.dispatch_status IS DISTINCT FROM before_state.dispatch_status
      OR after_state.ready_at IS DISTINCT FROM before_state.ready_at
      OR after_state.dispatched_at IS DISTINCT FROM before_state.dispatched_at
      OR after_state.delivered_at IS DISTINCT FROM before_state.delivered_at
    ORDER BY COALESCE(before_state.id, after_state.id)
    LIMIT 10
  ) AS mismatches;

  RAISE EXCEPTION
    'DRY RUN RESULT: goods_status=%, goods_status_changes=%, production_status=%, dispatch_status=%, ready_at=%, dispatched_at=%, delivered_at=%, samples=%',
    goods_status_mismatches,
    COALESCE(goods_status_changes, 'none'),
    production_status_mismatches,
    dispatch_status_mismatches,
    ready_at_mismatches,
    dispatched_at_mismatches,
    delivered_at_mismatches,
    COALESCE(sample_details, 'none');
END;
$dry_run$;
SQL
} > "$tmp_file"

mv "$tmp_file" "$output_file"
trap - 0 HUP INT TERM
