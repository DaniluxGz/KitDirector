'use strict';
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const [id, raw, ...names] = process.argv.slice(2);
const duration = Number(raw);
const slug = s => typeof s === 'string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s) &&
  !/^(con|prn|aux|nul|com[0-9]|lpt[0-9])$/i.test(s);
function fail(message) { throw new Error(message); }
function build() {
  if (!slug(id) || !Number.isFinite(duration) || duration < 1 ||
      names.length < 1 || names.length > 3 || !names.every(slug) ||
      new Set(names).size !== names.length)
    fail('Usa un ID nuevo en minúsculas, segundos (mínimo 1) y 1–3 nombres PNG distintos sin extensión.');
  const base = path.join(root,'componentes');
  const out = path.join(base,id);
  if (fs.existsSync(out)) fail('Ya existe componentes/'+id+'. Usa otro ID.');
  const resources = new Map();
  // Resolve only the named files before making any changes.
  function locate(target, candidates) {
    const src = candidates.map(p=>path.join(root,p)).find(p=>{
      const st = fs.statSync(p,{throwIfNoEntry:false});
      return st && st.isFile() && st.size > 0;
    });
    if (!src) fail('Falta '+target+'. Revisar '+candidates.join(' o '));
    resources.set(target,src);
  }
  for (const asset of ['vendor/gsap.min.js','fonts/inter-latin.woff2'])
    locate(asset,['motion/assets/'+asset]);
  for (const name of names) locate('logos/'+name+'.png',['Logos-PNG/logos/'+name+'.png',
    'motion/assets/logos/'+name+'.png']);
  const cards = names.map(n=>'<article class="glass"><img alt="'+n+'" src="assets/logos/'+n+'.png"><i></i></article>').join('\n    ');
  const html = fs.readFileSync(path.join(__dirname,'base.html'),'utf8')
    .replaceAll('@@ID@@',id).replaceAll('@@SECONDS@@',String(duration)).replace('@@CARDS@@',cards);
  // Exclusive creation protects existing work, including on repeated runs.
  fs.mkdirSync(out);
  try {
    for (const [target,src] of resources) {
      const dest = path.join(out,'assets',target);
      fs.mkdirSync(path.dirname(dest),{recursive:true});
      fs.copyFileSync(src,dest,fs.constants.COPYFILE_EXCL);
    }
    fs.writeFileSync(path.join(out,'index.html'),html,{flag:'wx'});
  } catch(e) {
    fail(e.message+' — Creación incompleta en '+out);
  }
  console.log('Creado componentes/'+id+'/index.html · '+duration+' s · sin renderizar.');
}
try { build(); } catch(e) { console.error(e.message); process.exitCode=1; }
