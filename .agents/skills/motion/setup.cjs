'use strict';
const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
const root=path.dirname(__dirname);
const deps=[
 ['vendor/gsap.min.js','gsap/dist/gsap.min.js','gsap@3.13.0'],
 ['fonts/inter-latin.woff2','@fontsource-variable/inter/files/inter-latin-wght-normal.woff2','@fontsource-variable/inter@5']
];
function exists(p){const s=fs.statSync(p,{throwIfNoEntry:false});return s?.isFile()&&s.size>0}
function source([file,mod]){
 const paths=['motion','proyecto','componentes/streaming-logos-dark-glass','componentes/trio-streaming-6s','componentes/barra-carga-dark-glass','componentes/logos-dark-glass-6s'].map(p=>path.join(root,p,'assets',file));
 for(const folder of [__dirname,root,path.join(root,'proyecto')])paths.push(path.join(folder,'node_modules',mod));
 return paths.find(exists);
}
function setup(){
 const missing=deps.filter(d=>!source(d));
 console.log(['componentes','proyecto','Logos-PNG/logos'].map(p=>p+' '+(fs.existsSync(path.join(root,p))?'presente':'ausente')).join(' | '));
 if(missing.length){
  if(!process.argv.includes('--fetch'))throw Error('Faltan '+missing.map(d=>d[2]).join(', ')+'. Para descargarlos usa --fetch.');
  // Use fixed package identifiers only and never run package lifecycle scripts.
  const args=['install','--prefix',__dirname,'--ignore-scripts','--no-audit','--no-fund','--no-save',...missing.map(d=>d[2])];
  if(process.platform==='win32'){
    execFileSync('cmd.exe',['/d','/c','npm install --prefix . --ignore-scripts --no-audit --no-fund --no-save '+missing.map(d=>d[2]).join(' ')],{cwd:__dirname,stdio:'inherit'});
  }else execFileSync('npm',args,{cwd:__dirname,stdio:'inherit'});
 }
 for(const d of deps){
  const src=source(d),dest=path.join(__dirname,'assets',d[0]);
  if(!src)throw Error('Revisar '+d[0]);
  if(src!==dest){fs.mkdirSync(path.dirname(dest),{recursive:true});fs.copyFileSync(src,dest,fs.constants.COPYFILE_EXCL)}
 }
 fs.mkdirSync(path.join(root,'componentes'),{recursive:true});
 console.log('Recursos localizados. No se modificaron escenas ni proyecto.');
}
try{setup()}catch(e){console.error(e.message);process.exitCode=1}
