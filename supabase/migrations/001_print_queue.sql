-- Apply once in the Supabase SQL editor (runs as postgres).
-- No login: the website (publishable key) may only call submit_job with the
-- shared passcode. The Pi (secret key = service_role) claims and finishes jobs.
-- Tables live in a schema the Data API does not expose; nobody can browse notes.
begin;

create schema printie;
revoke all on schema printie from public;

create table printie.settings (
  id boolean primary key default true check (id),
  passcode_salt text not null,
  passcode_hash text not null,
  last_seen_at timestamptz
);

create table printie.print_jobs (
  id uuid primary key,
  message text not null check (char_length(message) between 1 and 1000
    and message ~ E'^[\x20-\x7e\n]+$' and btrim(message, E' \n') <> ''),
  status text not null default 'queued' check (status in ('queued','sending','sent','failed','uncertain','expired')),
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '24 hours',
  claimed_at timestamptz,
  finished_at timestamptz,
  error text check (char_length(error) <= 500)
);
create index print_jobs_queue on printie.print_jobs(created_at) where status in ('queued','sending');

create table printie.failed_attempts (at timestamptz not null default now());
create index failed_attempts_at on printie.failed_attempts(at);

-- Run as postgres in the SQL editor: select printie.set_passcode('your passcode');
create function printie.set_passcode(p_passcode text)
returns void language plpgsql set search_path = '' as $$
declare salt text := gen_random_uuid()::text;
begin
  if p_passcode is null or char_length(p_passcode) < 6 then raise exception 'Use at least 6 characters'; end if;
  insert into printie.settings(passcode_salt, passcode_hash)
    values (salt, encode(sha256(convert_to(salt || p_passcode, 'UTF8')), 'hex'))
    on conflict (id) do update set passcode_salt = excluded.passcode_salt, passcode_hash = excluded.passcode_hash;
  delete from printie.failed_attempts;
end;
$$;
revoke all on function printie.set_passcode(text) from public;

-- Returns the job id, or null when the passcode is wrong. A wrong passcode is
-- recorded (not raised) so the attempt survives; raising would roll it back.
create function public.submit_job(p_id uuid, p_message text, p_passcode text)
returns uuid language plpgsql security definer set search_path = '' as $$
declare
  cfg printie.settings;
  existing printie.print_jobs;
begin
  select * into cfg from printie.settings for update; -- also serializes submissions
  if not found then raise exception 'Printer passcode has not been set up yet'; end if;
  if (select count(*) from printie.failed_attempts where at > now() - interval '10 minutes') >= 20 then
    raise exception 'Too many wrong passcodes. Try again in 10 minutes.';
  end if;
  if p_passcode is null or encode(sha256(convert_to(cfg.passcode_salt || p_passcode, 'UTF8')), 'hex') <> cfg.passcode_hash then
    delete from printie.failed_attempts where at < now() - interval '1 day';
    insert into printie.failed_attempts default values;
    return null;
  end if;
  select * into existing from printie.print_jobs where id = p_id;
  if found then
    -- Retrying after a lost response must not create a second note.
    if existing.message = p_message then return existing.id; end if;
    raise exception 'Request ID already used';
  end if;
  if (select count(*) from printie.print_jobs where created_at > now() - interval '1 minute') >= 5 then
    raise exception 'Please wait a minute before sending more notes';
  end if;
  if (select count(*) from printie.print_jobs where status = 'queued' and expires_at > now()) >= 20 then
    raise exception 'Queue is full (20 notes waiting for the printer)';
  end if;
  insert into printie.print_jobs(id, message) values (p_id, p_message);
  return p_id;
end;
$$;

create function public.claim_job()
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

create function public.finish_job(p_job_id uuid, p_status text, p_error text default null)
returns void language plpgsql security definer set search_path = '' as $$
declare job printie.print_jobs;
begin
  if p_status is null or p_status not in ('sent','failed','uncertain') then raise exception 'Invalid result'; end if;
  select * into job from printie.print_jobs where id = p_job_id for update;
  if not found then raise exception 'Unknown job'; end if;
  if job.status = p_status then return; end if; -- A retried acknowledgement is harmless.
  if job.status not in ('sending','uncertain') then raise exception 'Job was not claimed'; end if;
  update printie.print_jobs set status = p_status, error = left(p_error, 500), finished_at = now() where id = p_job_id;
end;
$$;

-- Supabase grants new public functions to anon/authenticated by default.
revoke all on function public.submit_job(uuid,text,text), public.claim_job(), public.finish_job(uuid,text,text) from public, anon, authenticated;
grant execute on function public.submit_job(uuid,text,text) to anon, authenticated;
grant execute on function public.claim_job(), public.finish_job(uuid,text,text) to service_role;
commit;
