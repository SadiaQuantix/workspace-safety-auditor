-- Per-account CCTV/NVR metadata only. Never store RTSP URLs or credentials.
create table if not exists public.camera_devices (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null references auth.users(id) on delete cascade default auth.uid(),
    name text not null check (char_length(btrim(name)) between 1 and 100),
    site_label text not null default '' check (char_length(site_label) <= 120),
    source_kind text not null default 'ip_camera'
      check (source_kind in ('ip_camera', 'nvr_dvr')),
    protocol text not null default 'rtsp'
      check (protocol in ('rtsp', 'rtsps')),
    endpoint_host text not null default '' check (char_length(endpoint_host) <= 255),
    channel_label text not null default '' check (char_length(channel_label) <= 100),
    enabled boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint camera_devices_owner_name_unique unique (owner_id, name)
);
create index if not exists camera_devices_owner_updated_idx
  on public.camera_devices (owner_id, updated_at desc);
alter table public.camera_devices enable row level security;
drop policy if exists camera_devices_select_own on public.camera_devices;
create policy camera_devices_select_own on public.camera_devices
  for select to authenticated using ((select auth.uid()) = owner_id);
drop policy if exists camera_devices_insert_own on public.camera_devices;
create policy camera_devices_insert_own on public.camera_devices
  for insert to authenticated with check ((select auth.uid()) = owner_id);
drop policy if exists camera_devices_update_own on public.camera_devices;
create policy camera_devices_update_own on public.camera_devices
  for update to authenticated using ((select auth.uid()) = owner_id)
  with check ((select auth.uid()) = owner_id);
drop policy if exists camera_devices_delete_own on public.camera_devices;
create policy camera_devices_delete_own on public.camera_devices
  for delete to authenticated using ((select auth.uid()) = owner_id);
grant select, insert, update, delete on public.camera_devices to authenticated;
