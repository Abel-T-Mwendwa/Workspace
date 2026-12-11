-- Roll back only the cutover triggers:
-- - partial_sync_release_log, partial_sync_receipt_log, partial_sync_trip,
--   partial_sync_trip_item, partial_sync_delivery: stop syncing legacy status
--   columns from the newer release, receipt, and trip records.
-- - deliveries_partial_prepare_items: stop assigning item_key values on
--   deliveries.items.
-- - deliveries_partial_guard_close: stop enforcing the cutover quantity rule
--   when closing a delivery.
-- Afterward, legacy status columns retain their current values and are no
-- longer updated by these sync triggers; the old app can manage them as before.
BEGIN;

DO $$
DECLARE
  trigger_row record;
BEGIN
  FOR trigger_row IN
    SELECT namespace.nspname, relation.relname, trigger.tgname
    FROM pg_trigger AS trigger
    JOIN pg_class AS relation ON relation.oid = trigger.tgrelid
    JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
    WHERE namespace.nspname = 'public'
      AND NOT trigger.tgisinternal
      AND trigger.tgname = ANY (ARRAY[
        'partial_sync_release_log',
        'partial_sync_receipt_log',
        'partial_sync_trip',
        'partial_sync_trip_item',
        'partial_sync_delivery',
        'deliveries_partial_prepare_items',
        'deliveries_partial_guard_close'
      ])
  LOOP
    EXECUTE format(
      'DROP TRIGGER IF EXISTS %I ON %I.%I',
      trigger_row.tgname,
      trigger_row.nspname,
      trigger_row.relname
    );
  END LOOP;
END;
$$;

COMMIT;
