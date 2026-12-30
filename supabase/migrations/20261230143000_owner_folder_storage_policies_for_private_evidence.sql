-- Enforce owner-folder access for private evidence uploads and downloads.
drop policy if exists safety_evidence_select_own on storage.objects;
create policy safety_evidence_select_own on storage.objects
 for select to authenticated
 using (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);

drop policy if exists safety_evidence_insert_own on storage.objects;
create policy safety_evidence_insert_own on storage.objects
 for insert to authenticated
 with check (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);

drop policy if exists safety_evidence_update_own on storage.objects;
create policy safety_evidence_update_own on storage.objects
 for update to authenticated
 using (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text)
 with check (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);

drop policy if exists safety_evidence_delete_own on storage.objects;
create policy safety_evidence_delete_own on storage.objects
 for delete to authenticated
 using (bucket_id = 'safety-evidence' and (storage.foldername(name))[1] = (select auth.uid())::text);
