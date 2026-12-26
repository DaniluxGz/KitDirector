'use strict';
const fs=require('node:fs'), path=require('node:path');
function build(){
 const [id,seconds,...args]=process.argv.slice(2), duration=Number(seconds);
 const demo=args[0]==='--demo', logos=demo?[]:args;
 const valid=s=>s && /^[a-z0-9]+(-[a-z0-9]+)*$/.test(s)&&!/^(con|prn|aux|nul|com[0-9]|lpt[0-9])$/.test(s);
 if(!valid(id)||!Number.isFinite(duration)||duration<=0||!logos.every(valid)||(demo&&args.length!==1)) throw Error('Formato: ID segundos [logos separados por espacios o --demo]');
 const root=path.dirname(__dirname), out=path.join(root,'componentes',id);
 if(fs.existsSync(out)) throw Error('Ya existe '+id+'. Usa un ID nuevo.');
 const files=new Map();
 // Resolve only requested files before creating the destination.
 function add(target,paths){
  const src=paths.map(p=>path.join(root,p)).find(p=>{const s=fs.statSync(p,{throwIfNoEntry:false});return s?.isFile()&&s.size>0});
  if(!src) throw Error('Falta '+target+' en '+paths.join(' o '));
  files.set(target,src);
 }
 for(const f of ['vendor/gsap.min.js','fonts/inter-latin.woff2'])
  add('assets/'+f,['motion'].map(p=>p+'/assets/'+f));
 for(const n of logos)add('assets/logos/'+n+'.png',['Logos-PNG/logos/'+n+'.png','motion/assets/logos/'+n+'.png']);
 for(const f of ['glass.css','core.js'])files.set(f,path.join(__dirname,f));
 const html=`<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=1920,height=1080">
<title>${id}</title><link rel="stylesheet" href="glass.css"><script src="assets/vendor/gsap.min.js"></script></head>
<body><main data-composition-id="${id}" data-width="1920" data-height="1080" data-duration="${duration}"></main>
<script src="core.js"></script><script src="scene.js"></script></body></html>`;
 fs.mkdirSync(out);
 for(const [name,source] of files){
  const dest=path.join(out,name);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.copyFileSync(source,dest,fs.constants.COPYFILE_EXCL);
 }
 fs.writeFileSync(path.join(out,'index.html'),html,{flag:'wx'});
 if(demo) fs.copyFileSync(path.join(__dirname,'demo.js'),path.join(out,'scene.js'),fs.constants.COPYFILE_EXCL);
 else fs.writeFileSync(path.join(out,'scene.js'),'// Write the choreography here.\n',{flag:'wx'});
 console.log('componentes/'+id+'/'+(demo?'index.html listo':'scene.js listo para escribir'));
}
try{build()}catch(e){console.error(e.message);process.exitCode=1}
