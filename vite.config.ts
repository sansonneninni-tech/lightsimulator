import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync, renameSync } from 'node:fs';
import { join } from 'node:path';

// I file dei personaggi vanno in una cartella col nome del loro contenuto: chi ha la pagina aperta
// durante una pubblicazione continua a leggere i suoi, senza mescolare versioni diverse.
const MH = 'public/human/mh';
const stamp = () => {
  const h = createHash('sha256');
  for (const f of readdirSync(MH).sort()) h.update(f).update(readFileSync(join(MH, f)));
  return 'mh-' + h.digest('hex').slice(0, 8);
};
function versionedPeople(dir: string): Plugin {
  return { name: 'versioned-people', apply: 'build', closeBundle() { if (existsSync('dist/human/mh')) renameSync('dist/human/mh', join('dist/human', dir)); } };
}

export default defineConfig(({ command }) => {
  const dir = command === 'build' ? stamp() : 'mh';
  return {
    plugins: [react(), versionedPeople(dir)],
    define: { __MH_DIR__: JSON.stringify(dir) },
    base: './',
    build: { target: 'es2022', chunkSizeWarningLimit: 4000 },
    optimizeDeps: { exclude: ['@huggingface/transformers'] },
  };
});
