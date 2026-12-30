-- Owner-scoped remote CCTV frame status and private frame bucket.
create table if not exists public.camera_live_status (
    camera_id uuid primary key references public.camera_devices(id) on delete cascade,
    owner_id uuid not null references auth.users(id) on delete cascade default auth.uid(),
    object_path text not null,
    status text not null default 'offline' check (status in ('online','offline','error')),
    active_violations text[] not null default '{}',
    frames_published bigint not null default 0 check (frames_published >= 0),
    last_seen_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists camera_live_status_owner_seen_idx
  on public.camera_live_status(owner_id, last_seen_at desc);
alter table public.camera_live_status enable row level security;
drop policy if exists camera_live_status_select_own on public.camera_live_status;
create policy camera_live_status_select_own on public.camera_live_status
 for select to authenticated using ((select auth.uid()) = owner_id);
drop policy if exists camera_live_status_insert_own on public.camera_live_status;
create policy camera_live_status_insert_own on public.camera_live_status
 for insert to authenticated with check ((select auth.uid()) = owner_id);
drop policy if exists camera_live_status_update_own on public.camera_live_status;
create policy camera_live_status_update_own on public.camera_live_status
 for update to authenticated using ((select auth.uid()) = owner_id)
 with check ((select auth.uid()) = owner_id);
grant select, insert, update on public.camera_live_status to authenticated;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('camera-live-frames', 'camera-live-frames', false, 2097152, array['image/jpeg'])
on conflict (id) do update set public=false, file_size_limit=2097152, allowed_mime_types=array['image/jpeg'];

drop policy if exists camera_live_frames_select_own on storage.objects;
create policy camera_live_frames_select_own on storage.objects
 for select to authenticated
 using (bucket_id = 'camera-live-frames' and (storage.foldername(name))[1] = (select auth.uid())::text);
drop policy if exists camera_live_frames_insert_own on storage.objects;
create policy camera_live_frames_insert_own on storage.objects
 for insert to authenticated
 with check (bucket_id = 'camera-live-frames' and (storage.foldername(name))[1] = (select auth.uid())::text);
drop policy if exists camera_live_frames_update_own on storage.objects;
create policy camera_live_frames_update_own on storage.objects
 for update to authenticated
 using (bucket_id = 'camera-live-frames' and (storage.foldername(name))[1] = (select auth.uid())::text)
 with check (bucket_id = 'camera-live-frames' and (storage.foldername(name))[1] = (select auth.uid())::text);
drop policy if exists camera_live_frames_delete_own on storage.objects;
create policy camera_live_frames_delete_own on storage.objects
 for delete to authenticated
 using (bucket_id = 'camera-live-frames' and (storage.foldername(name))[1] = (select auth.uid())::text);
