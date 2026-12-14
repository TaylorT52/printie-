-- Run once if 001 was applied before this fix. Supabase blocks UPDATE
-- without WHERE through its API. Existing permissions are kept.
create or replace function public.claim_job()
returns table(id uuid, message text) language plpgsql security definer set search_path = '' as $$
declare next_id uuid;
begin
  -- Lock the settings row to serialize workers.
  update printie.settings s set last_seen_at = now() where s.id; -- Supabase rejects UPDATE without WHERE
  update printie.print_jobs j set status = 'expired', finished_at = now()
    where j.status = 'queued' and j.expires_at <= now();
  -- Never return a previously claimed job to the queue: it may have printed.
  update printie.print_jobs j set status = 'uncertain', finished_at = now(), error = 'Worker stopped reporting. Check the paper before resending.'
    where j.status = 'sending' and j.claimed_at < now() - interval '2 minutes';
  if exists(select 1 from printie.print_jobs j where j.status = 'sending') then return; end if;
  select j.id into next_id from printie.print_jobs j where j.status = 'queued' and j.expires_at > now()
    order by j.created_at, j.id limit 1 for update skip locked;
  if next_id is not null then
    return query update printie.print_jobs j set status = 'sending', claimed_at = now() where j.id = next_id returning j.id, j.message;
  end if;
end;
$$;
