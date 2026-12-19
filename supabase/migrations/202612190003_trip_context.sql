-- Phase 10: Unified TripContext jsonb on trips + trip_context_history audit table

alter table public.trips
  add column if not exists context jsonb not null default '{}'::jsonb,
  add column if not exists title_custom boolean not null default false;

create table if not exists public.trip_context_history (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  field text not null,
  old_value jsonb,
  new_value jsonb,
  message_id uuid references public.messages(id) on delete set null,
  created_at timestamptz not null default now()
);

create index if not exists idx_trip_context_history_trip_id
  on public.trip_context_history(trip_id);

alter table public.trip_context_history enable row level security;

create policy "trip_context_history_own" on public.trip_context_history
  for all
  using (
    exists (
      select 1 from public.trips t
      where t.id = trip_id and t.user_id = auth.uid()
    )
  )
  with check (
    exists (
      select 1 from public.trips t
      where t.id = trip_id and t.user_id = auth.uid()
    )
  );

create or replace function public.save_trip_context_tx(
  p_trip_id uuid,
  p_user_id uuid,
  p_expected_version int,
  p_fields jsonb,
  p_changes jsonb,
  p_message_id uuid default null
)
returns public.trips
language plpgsql
as $$
declare
  v_trip public.trips;
  v_change jsonb;
begin
  update public.trips
  set
    context = p_fields->'context',
    destination = coalesce(p_fields->>'destination', destination),
    start_date = case when p_fields ? 'start_date' then (p_fields->>'start_date')::date else start_date end,
    end_date = case when p_fields ? 'end_date' then (p_fields->>'end_date')::date else end_date end,
    travellers = coalesce((p_fields->>'travellers')::int, travellers),
    budget_total = case when p_fields ? 'budget_total' then (p_fields->>'budget_total')::numeric else budget_total end,
    currency = coalesce(p_fields->>'currency', currency),
    title = coalesce(p_fields->>'title', title)
  where id = p_trip_id
    and user_id = p_user_id
    and coalesce((context->>'version')::int, 0) = p_expected_version
  returning * into v_trip;

  if not found then
    raise exception 'Stale trip context version or trip not found';
  end if;

  for v_change in select * from jsonb_array_elements(coalesce(p_changes, '[]'::jsonb)) loop
    insert into public.trip_context_history (trip_id, field, old_value, new_value, message_id)
    values (
      p_trip_id,
      v_change->>'field',
      v_change->'old',
      v_change->'new',
      p_message_id
    );
  end loop;

  return v_trip;
end;
$$;
