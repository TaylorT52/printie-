import { build } from 'esbuild';
import { mkdir, copyFile, writeFile } from 'node:fs/promises';

const url = process.env.SUPABASE_URL || '';
const key = process.env.SUPABASE_PUBLISHABLE_KEY || '';
const output = process.env.PRINTIE_BUILD_DIR || 'dist';
if (url && !/^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(url)) {
  throw new Error('SUPABASE_URL must be an https://PROJECT.supabase.co URL without a trailing slash.');
}
if (key && !key.startsWith('sb_publishable_')) {
  throw new Error('Use a Supabase publishable key (sb_publishable_...), never a secret or service-role key.');
}
if (Boolean(url) !== Boolean(key)) throw new Error('Set both public Supabase settings, or neither for an unconnected preview.');
await mkdir(output, { recursive: true });
await Promise.all(['index.html', 'style.css'].map(file => copyFile(`web/${file}`, `${output}/${file}`)));
await writeFile(`${output}/.nojekyll`, '');
await build({
  entryPoints: ['web/app.js'], bundle: true, minify: true, format: 'esm',
  outfile: `${output}/app.js`, target: ['es2022'],
  define: { __SUPABASE_URL__: JSON.stringify(url), __SUPABASE_KEY__: JSON.stringify(key) },
});
console.log(url ? `Built connected website in ${output}/.` : `Built unconnected preview in ${output}/. Configure Supabase before printing.`);
