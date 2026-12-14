import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { PGlite } from '@electric-sql/pglite';

const id = n => `55555555-5555-4555-8555-${String(n).padStart(12, '0')}`;

test('passcode-gated queue, secret-key-only worker, no browsing', async () => {
  const db = new PGlite();
  try {
    await db.exec('create role anon; create role authenticated; create role service_role;');
    await db.exec(await readFile(new URL('../supabase/migrations/001_print_queue.sql', import.meta.url), 'utf8'));
    const as = async role => { await db.exec('reset role'); await db.exec(`set role ${role}`); };
    const submit = (n, message = 'hi Taylor', passcode = 'paper-plane') =>
      db.query('select public.submit_job($1,$2,$3) as id', [id(n), message, passcode]).then(r => r.rows[0].id);
    const claim = () => db.query('select * from public.claim_job()').then(r => r.rows);
    const finish = (n, status) => db.query('select public.finish_job($1,$2,null)', [id(n), status]);
    const status = async n => { await db.exec('reset role'); return (await db.query('select status from printie.print_jobs where id=$1', [id(n)])).rows[0]?.status; };

    await as('anon');
    await assert.rejects(submit(1), /not been set up/);
    await db.exec('reset role');
    await db.query("select printie.set_passcode('paper-plane')");
    await assert.rejects(db.query("select printie.set_passcode('short')"), /6 characters/);
    const stored = (await db.query('select passcode_hash from printie.settings')).rows[0].passcode_hash;
    assert.notEqual(stored, 'paper-plane');

    // The website role can only submit: no reading, no worker operations, no passcode changes.
    await as('anon');
    await assert.rejects(db.query('select * from printie.print_jobs'));
    await assert.rejects(db.query('select * from printie.settings'));
    await assert.rejects(db.query("select printie.set_passcode('takeover1')"));
    await assert.rejects(claim());
    await assert.rejects(finish(1, 'sent'));
    for (const role of ['authenticated']) {
      await as(role);
      await assert.rejects(claim());
    }

    await as('anon');
    assert.equal(await submit(1, 'hi', 'wrong-code'), null);
    assert.equal(await status(1), undefined);
    await as('anon');
    assert.equal(await submit(1), id(1));
    assert.equal(await submit(1), id(1)); // Retry after a lost response.
    await assert.rejects(submit(1, 'different'), /already used/);
    for (const bad of ['\x1b@', 'emoji 👋', ' \n', 'a'.repeat(1001)]) await assert.rejects(submit(2, bad));

    await as('service_role');
    assert.deepEqual(await claim(), [{ id: id(1), message: 'hi Taylor' }]);
    assert.equal((await claim()).length, 0);
    await as('anon');
    await submit(2, 'second\nline');
    await as('service_role');
    assert.equal((await claim()).length, 0); // Only one job sending at a time.
    await finish(1, 'sent');
    await finish(1, 'sent'); // Retried acknowledgement.
    assert.equal((await claim())[0].id, id(2));
    await db.exec('reset role');
    await db.exec("update printie.print_jobs set claimed_at=now()-interval '3 minutes' where status='sending'");
    await as('service_role');
    assert.equal((await claim()).length, 0); // Never reclaim possibly-printed output.
    assert.equal(await status(2), 'uncertain');

    await as('anon');
    await submit(3);
    await db.exec('reset role');
    await db.query("update printie.print_jobs set expires_at=now()-interval '1 second' where id=$1", [id(3)]);
    await as('service_role');
    assert.equal((await claim()).length, 0);
    assert.equal(await status(3), 'expired');

    await as('anon');
    await submit(4); await submit(5);
    await assert.rejects(submit(6), /wait a minute/);
    await db.exec('reset role');
    await db.exec("update printie.print_jobs set created_at=now()-interval '2 minutes'");
    for (let n = 20; n < 40; n++) await db.query("insert into printie.print_jobs(id,message,created_at) values ($1,'x',now()-interval '2 minutes')", [id(n)]);
    await as('anon');
    await assert.rejects(submit(99), /Queue is full/);

    // 20 wrong guesses (one made earlier) lock submissions for everyone for 10 minutes.
    for (let n = 0; n < 19; n++) assert.equal(await submit(100 + n, 'x', `guess-${n}`), null);
    await assert.rejects(submit(200), /Too many wrong passcodes/);
    await db.exec('reset role');
    await db.exec("update printie.failed_attempts set at=now()-interval '11 minutes'");
    await db.exec('delete from printie.print_jobs where id::text like $$%00000000002_$$ or id::text like $$%00000000003_$$');
    await as('anon');
    assert.equal(await submit(201), id(201));
  } finally { await db.close(); }
});
