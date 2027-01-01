alter table public.violation_events
  add column if not exists owner_id uuid references auth.users(id) on delete cascade;
alter table public.safety_alerts
  add column if not exists owner_id uuid references auth.users(id) on delete cascade;

create index if not exists violation_events_owner_id_idx
  on public.violation_events(owner_id);
create index if not exists safety_alerts_owner_id_idx
  on public.safety_alerts(owner_id);

drop policy if exists "violation_events_select_own" on public.violation_events;
drop policy if exists "violation_events_insert_own" on public.violation_events;
drop policy if exists "violation_events_update_own" on public.violation_events;
drop policy if exists "violation_events_delete_own" on public.violation_events;
create policy "violation_events_select_own" on public.violation_events
  for select to authenticated using (owner_id = (select auth.uid()));
create policy "violation_events_insert_own" on public.violation_events
  for insert to authenticated with check (owner_id = (select auth.uid()));
create policy "violation_events_update_own" on public.violation_events
  for update to authenticated using (owner_id = (select auth.uid()))
  with check (owner_id = (select auth.uid()));
create policy "violation_events_delete_own" on public.violation_events
  for delete to authenticated using (owner_id = (select auth.uid()));

drop policy if exists "safety_alerts_select_own" on public.safety_alerts;
drop policy if exists "safety_alerts_insert_own" on public.safety_alerts;
drop policy if exists "safety_alerts_update_own" on public.safety_alerts;
drop policy if exists "safety_alerts_delete_own" on public.safety_alerts;
create policy "safety_alerts_select_own" on public.safety_alerts
  for select to authenticated using (owner_id = (select auth.uid()));
create policy "safety_alerts_insert_own" on public.safety_alerts
  for insert to authenticated with check (owner_id = (select auth.uid()));
create policy "safety_alerts_update_own" on public.safety_alerts
  for update to authenticated using (owner_id = (select auth.uid()))
  with check (owner_id = (select auth.uid()));
create policy "safety_alerts_delete_own" on public.safety_alerts
  for delete to authenticated using (owner_id = (select auth.uid()));

drop policy if exists "safety_evidence_select_own" on storage.objects;
drop policy if exists "safety_evidence_insert_own" on storage.objects;
drop policy if exists "safety_evidence_update_own" on storage.objects;
drop policy if exists "safety_evidence_delete_own" on storage.objects;
create policy "safety_evidence_select_own" on storage.objects
  for select to authenticated
  using (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "safety_evidence_insert_own" on storage.objects
  for insert to authenticated
  with check (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "safety_evidence_update_own" on storage.objects
  for update to authenticated
  using (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text)
  with check (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "safety_evidence_delete_own" on storage.objects
  for delete to authenticated
  using (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);
