'use strict';
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
function build() {
  const [id, ...args] = process.argv.slice(2);
  const [total, percent, arrive = total*1.4/6, pause = total*2.2/6, hold = total*.65/6] = args.map(Number);
  const end = total-hold;
  if (!id || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id) || /^(con|prn|aux|nul|com[0-9]|lpt[0-9])$/.test(id))
    throw Error('Usa un identificador nuevo en minúsculas con guiones.');
  if (![2,5].includes(args.length) || args.some(x=>!x.trim() || !Number.isFinite(Number(x))) ||
      total<1 || percent<1 || percent>99 || !Number.isInteger(percent) ||
      arrive<=0 || pause<0 || hold<0 || arrive+pause>=end)
    throw Error('Usa ID segundos porcentaje [llegada pausa cierre]. Deja tiempo para llegar al 100%.');
  const out = path.join(root,'componentes',id);
  if (fs.existsSync(out)) throw Error('Ya existe '+id+'. Elige otro ID.');
  // Resolve dependencies without reading the project tree.
  const files = ['vendor/gsap.min.js','fonts/inter-latin.woff2'].map(file=>{
    const src = ['motion']
      .map(folder=>path.join(root,folder,'assets',file)).find(p=>{
        const stat=fs.statSync(p,{throwIfNoEntry:false});
        return stat?.isFile() && stat.size>0;
      });
    if (!src) throw Error('Falta assets/'+file);
    return [src,path.join(out,'assets',file)];
  });
  const html = `<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=1920,height=1080">
<title>Carga</title><script src="assets/vendor/gsap.min.js"></script>
<style>
@font-face{font-family:Inter;src:url('assets/fonts/inter-latin.woff2');font-weight:100 900}
body{margin:0;background:#08090e;color:#f6f7ff;font-family:Inter,sans-serif}
main{width:1920px;height:1080px;display:grid;place-items:center;background:radial-gradient(ellipse at 60% 36%,#363b6840,transparent 67%)}
section{width:1180px;padding:80px 104px 105px;border-radius:58px;border:2px solid transparent;
background:radial-gradient(ellipse 76% 140% at 92% 0%,#a0adf244,transparent 80%) padding-box,linear-gradient(145deg,#101117,#11121a) padding-box,linear-gradient(218deg,#d8e4ff,#a0adf243 24%,#181922 58%,#484c64) border-box;
box-shadow:0 42px 74px #0009;--light:#d8e4ff}
output{display:block;text-align:center;font-size:158px;font-weight:650;font-variant-numeric:tabular-nums;letter-spacing:-5px;margin-bottom:52px}
.track{height:24px;border-radius:20px;background:#05060b;box-shadow:inset 0 0 0 2px #ffffff15,0 1px 1px #ffffff24}
.fill{position:relative;height:100%;width:0;background:linear-gradient(90deg,#7988d4,var(--light));border-radius:20px;box-shadow:0 0 28px #a0adf25c}
i{position:absolute;right:0;top:50%;width:24px;height:24px;border-radius:50%;background:var(--light);box-shadow:0 0 26px var(--light)}
</style></head><body>
<main data-composition-id="${id}" data-width="1920" data-height="1080" data-duration="${total}">
<section><output>0%</output><div class="track"><div class="fill"><i></i></div></div></section></main>
<script>
(() => {
  const [total,stop,arrival,pause,end] = [${total},${percent},${arrive},${pause},${end}];
  const resume=arrival+pause;
  const panel=document.querySelector('section'), label=panel.querySelector('output');
  const fill=panel.querySelector('.fill'), tip=fill.querySelector('i');
  // Derive every visual property from the playhead for reproducible seeks.
  function draw(t) {
    const stuck=t>=arrival && t<resume;
    const p=t<arrival ? stop*(1-(1-t/arrival)**3) :
      t<resume ? stop : t>=end ? 100 : stop+(100-stop)*(t-resume)/(end-resume);
    label.textContent=(t>=end ? 100 : Math.min(99,Math.floor(p)))+'%';
    fill.style.width=p+'%';
    panel.style.setProperty('--light',stuck?'#ff944c':'#d8e4ff');
    tip.style.transform='translate(50%,-50%) scale('+(stuck?1.2-.2*Math.cos((t-arrival)*10):1)+')';
    tip.style.opacity=p>0?'1':'0';
  }
  const clock={t:0};
  const tl=gsap.timeline({paused:true});
  draw(0);
  tl.to(clock,{t:total,duration:total,ease:'none',onUpdate:()=>draw(clock.t)},0);
  window.__timelines=window.__timelines||{};
  window.__timelines['${id}']=tl;
})();
</script></body></html>`;
  fs.mkdirSync(out);
  for (const [src,dest] of files) {
    fs.mkdirSync(path.dirname(dest),{recursive:true});
    fs.copyFileSync(src,dest,fs.constants.COPYFILE_EXCL);
  }
  fs.writeFileSync(path.join(out,'index.html'),html,{flag:'wx'});
  console.log('Creado componentes/'+id+'/index.html · '+total+' s · pausa al '+percent+'% de '+pause.toFixed(2)+' s · sin renderizar.');
}
try { build(); } catch(e) { console.error(e.message); process.exitCode=1; }
