-- Phase 15: trip_shortlist, expenses, and confirmed_by_user booking status

create table if not exists public.trip_shortlist (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  kind text not null,
  snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.expenses (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  category text not null check (category in ('transport', 'stay', 'food', 'activity', 'other')),
  amount numeric(12, 2) not null check (amount >= 0),
  currency text not null default 'INR',
  note text not null default '',
  date date,
  kind text not null check (kind in ('planned', 'spent')),
  created_at timestamptz not null default now()
);

create index if not exists idx_trip_shortlist_trip_id on public.trip_shortlist(trip_id);
create index if not exists idx_expenses_trip_id on public.expenses(trip_id);

alter table public.bookings drop constraint if exists bookings_status_check;
alter table public.bookings
  add constraint bookings_status_check
  check (status in ('confirmed', 'cancelled', 'modified', 'confirmed_by_user'));

alter table public.trip_shortlist enable row level security;
alter table public.expenses enable row level security;

create policy "trip_shortlist_own" on public.trip_shortlist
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

create policy "expenses_own" on public.expenses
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
