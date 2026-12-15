create or replace function public.partial_run_legacy_backfill(target_delivery_id uuid default null)
returns void
language plpgsql
security definer
set search_path to ''
as $function$
declare
  previous_cutover_setting text := current_setting('workspace.partial_cutover', true);
  eligible_delivery_ids uuid[];
begin
  perform pg_catalog.set_config('workspace.partial_cutover', 'on', true);

  select coalesce(pg_catalog.array_agg(d.id), '{}'::uuid[])
  into eligible_delivery_ids
  from public.deliveries d
  where (target_delivery_id is null or d.id = target_delivery_id)
    and not exists (
      select 1 from public.store_release_logs r where r.delivery_id = d.id
    )
    and not exists (
      select 1 from public.dispatch_receipt_logs r where r.delivery_id = d.id
    )
    and not exists (
      select 1 from public.dispatch_trips t where t.delivery_id = d.id
    );

  insert into public.store_release_logs
    (id, delivery_id, item_key, qty, done_on, user_id, note)
  select
    md5('partial-cutover-release:' || item.delivery_id::text || ':' || item.item_key)::uuid,
    item.delivery_id,
    item.item_key,
    (item.job_card_total - coalesce(active.qty, 0))::integer,
    coalesce(d.ready_at::date, d.created_at::date, current_date),
    coalesce(d.salesperson_id, d.created_by),
    '[CUTOVER] Legacy release'
  from public.delivery_items_expanded item
  join public.deliveries d on d.id = item.delivery_id
  left join lateral (
    select sum(r.qty) as qty from public.store_release_logs r
    where r.delivery_id = item.delivery_id and r.item_key = item.item_key
      and r.voided_at is null
  ) active on true
  where item.delivery_id = any(eligible_delivery_ids)
    and item.job_card_total > coalesce(active.qty, 0)
    and (
      d.production_status = 'Ready'
      or d.dispatched_at is not null
      or d.dispatch_status = 'Delivered'
      or d.delivered_at is not null
      or exists (
        select 1
        from pg_catalog.jsonb_array_elements(d.items) with ordinality as old_line(item, ordinality)
        where old_line.ordinality = item.ordinality
          and old_line.item ->> 'goods_status' = 'ready'
      )
    )
  on conflict (id) do nothing;

  insert into public.dispatch_receipt_logs
    (id, delivery_id, item_key, qty, done_on, user_id, note)
  select
    md5('partial-cutover-receipt:' || item.delivery_id::text || ':' || item.item_key)::uuid,
    item.delivery_id,
    item.item_key,
    (item.job_card_total - coalesce(active.qty, 0))::integer,
    coalesce(d.ready_at::date, d.created_at::date, current_date),
    coalesce(d.salesperson_id, d.created_by),
    '[CUTOVER] Legacy receipt'
  from public.delivery_items_expanded item
  join public.deliveries d on d.id = item.delivery_id
  left join lateral (
    select sum(r.qty) as qty from public.dispatch_receipt_logs r
    where r.delivery_id = item.delivery_id and r.item_key = item.item_key
      and r.voided_at is null
  ) active on true
  where item.delivery_id = any(eligible_delivery_ids)
    and item.job_card_total > coalesce(active.qty, 0)
    and (
      d.production_status = 'Ready'
      or d.dispatched_at is not null
      or d.dispatch_status = 'Delivered'
      or d.delivered_at is not null
    )
  on conflict (id) do nothing;

  insert into public.dispatch_trips
    (id, delivery_id, vehicle, status, delivered_on, delivery_address, note)
  select
    public.partial_legacy_item_key(d.id, 0)::uuid,
    d.id,
    coalesce(nullif(v.registration_number, ''), nullif(d.transport, ''), 'Legacy'),
    case when d.dispatch_status = 'Delivered' or d.delivered_at is not null
      then 'Delivered' else 'Packed' end,
    case when d.dispatch_status = 'Delivered' or d.delivered_at is not null
      then coalesce(d.delivered_at::date, d.delivery_date, d.created_at::date) else null end,
    coalesce(addresses.address, ''),
    '[CUTOVER] Legacy trip'
  from public.deliveries d
  left join public.vehicles v on v.id = d.vehicle_id
  left join lateral (
    select string_agg(distinct nullif(btrim(line.item ->> 'address'), ''), ' · ') as address
    from pg_catalog.jsonb_array_elements(d.items) as line(item)
  ) addresses on true
  where d.id = any(eligible_delivery_ids)
    and (d.dispatched_at is not null
      or d.dispatch_status = 'Delivered' or d.delivered_at is not null)
    and exists (
      select 1 from public.delivery_item_progress p
      where p.delivery_id = d.id
        and (p.job_card_total > p.packed or (
          (d.dispatch_status = 'Delivered' or d.delivered_at is not null)
          and p.job_card_total > p.delivered
        ))
    )
  on conflict (id) do nothing;

  insert into public.dispatch_trip_items
    (id, trip_id, delivery_id, item_key, qty_packed, qty_delivered)
  select
    md5('partial-cutover-trip-item:' || item.delivery_id::text || ':' || item.item_key)::uuid,
    public.partial_legacy_item_key(item.delivery_id, 0)::uuid,
    item.delivery_id,
    item.item_key,
    greatest(
      item.job_card_total - coalesce(item.packed, 0),
      case when d.dispatch_status = 'Delivered' or d.delivered_at is not null
        then item.job_card_total - coalesce(item.delivered, 0) else 0 end
    )::integer,
    case when d.dispatch_status = 'Delivered' or d.delivered_at is not null
      then greatest(item.job_card_total - coalesce(item.delivered, 0), 0)::integer
      else 0 end
  from (
    select p.delivery_id, p.item_key, p.job_card_total, p.packed, p.delivered
    from public.delivery_item_progress p
  ) item
  join public.deliveries d on d.id = item.delivery_id
  join public.dispatch_trips t
    on t.id = public.partial_legacy_item_key(item.delivery_id, 0)::uuid
  where d.id = any(eligible_delivery_ids)
    and (d.dispatched_at is not null
      or d.dispatch_status = 'Delivered' or d.delivered_at is not null)
    and greatest(
      item.job_card_total - coalesce(item.packed, 0),
      case when d.dispatch_status = 'Delivered' or d.delivered_at is not null
        then item.job_card_total - coalesce(item.delivered, 0) else 0 end
    ) > 0
  on conflict (trip_id, item_key) do nothing;

  perform pg_catalog.set_config(
    'workspace.partial_cutover',
    coalesce(previous_cutover_setting, ''),
    true
  );
end
$function$;
