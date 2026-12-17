-- Initial schema for AI Travel Copilot

create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  preferences jsonb not null default '{}'::jsonb
);

create table if not exists public.trips (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  destination text not null,
  start_date date,
  end_date date,
  travellers int not null default 1 check (travellers > 0),
  budget_total numeric(12, 2),
  currency text not null default 'USD',
  status text not null default 'draft'
    check (status in ('draft', 'planned', 'booked', 'completed', 'cancelled'))
);

create table if not exists public.conversations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  trip_id uuid references public.trips(id) on delete set null,
  created_at timestamptz not null default now()
);

create table if not exists public.messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references public.conversations(id) on delete cascade,
  role text not null,
  content text not null,
  tool_calls jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.trip_items (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  type text not null check (type in ('flight', 'hotel', 'transfer', 'activity', 'place')),
  day_index int not null check (day_index >= 0),
  order_index int not null check (order_index >= 0),
  start_time timestamptz,
  end_time timestamptz,
  place_id text,
  lat double precision,
  lng double precision,
  cost numeric(12, 2),
  currency text not null default 'USD',
  source text not null check (source in ('google', 'simulated')),
  details jsonb not null default '{}'::jsonb,
  status text not null default 'proposed'
    check (status in ('proposed', 'confirmed', 'cancelled'))
);

create table if not exists public.bookings (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  item_id uuid references public.trip_items(id) on delete set null,
  provider text not null,
  provider_ref text not null,
  status text not null check (status in ('confirmed', 'cancelled', 'modified')),
  price numeric(12, 2) not null,
  currency text not null default 'USD',
  voucher jsonb not null default '{}'::jsonb,
  policy jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.pending_actions (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  kind text not null,
  summary text not null,
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'pending'
    check (status in ('pending', 'approved', 'rejected', 'expired', 'failed')),
  expires_at timestamptz not null,
  created_at timestamptz not null default now()
);

create table if not exists public.trip_events (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  kind text not null,
  detail jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_trips_user_id on public.trips(user_id);
create index if not exists idx_conversations_user_id on public.conversations(user_id);
create index if not exists idx_messages_conversation_id on public.messages(conversation_id);
create index if not exists idx_trip_items_trip_id on public.trip_items(trip_id);
create index if not exists idx_bookings_trip_id on public.bookings(trip_id);
create index if not exists idx_pending_actions_trip_id on public.pending_actions(trip_id);
create index if not exists idx_trip_events_trip_id on public.trip_events(trip_id);

create or replace function public.ensure_booking_item_same_trip()
returns trigger
language plpgsql
as $$
begin
  if new.item_id is not null and not exists (
    select 1 from public.trip_items ti
    where ti.id = new.item_id and ti.trip_id = new.trip_id
  ) then
    raise exception 'booking item_id % does not belong to trip_id %', new.item_id, new.trip_id;
  end if;
  return new;
end;
$$;

drop trigger if exists trg_bookings_same_trip on public.bookings;
create trigger trg_bookings_same_trip
  before insert or update on public.bookings
  for each row execute function public.ensure_booking_item_same_trip();
